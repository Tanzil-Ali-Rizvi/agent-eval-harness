"""Adapter for Riya, my Hindi/English voice receptionist (github.com/Tanzil-Ali-Rizvi/voice-receptionist).

One trial = one phone call in text form: the scenario's fixed first line, then an LLM playing the caller toward the
scenario's goal, exactly as in Riya's own evaluation (`receptionist.evaluate.run_one`). The outcome is graded by
Riya's own checker on the appointment book (was the right appointment booked, moved or cancelled, did an
emergency get the emergency reply, did anything leak), plus integrity: every change to the book followed a plain
"yes" from the caller.

Config:
  agent_model:  model alias for Riya
  caller_model: model alias for the simulated caller
  prompt_cut:   list of rule prefixes removed from Riya's system prompt (a planted prompt regression)
  token_cap:    tokens Riya may spend on one call; a runaway call is stopped there and counts as a failure
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ..llm import Metered, Models
from ..suite import Task
from ..trace import Grade, Trace

TASKS = Path(__file__).resolve().parents[3] / "suites" / "riya_tasks.yaml"


def load_tasks(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    return yaml.safe_load(Path(cfg.get("tasks_file") or TASKS).read_text())


class _RiyaLLM:
    """Riya's LLM interface on top of an agentcheck model."""

    def __init__(self, model: Metered):
        self.model = model
        self.name = model.alias

    async def chat(self, messages: list[dict], tools: list[dict], temperature: float = 0.2):
        from receptionist.llm import LLMReply

        r = await self.model.chat(messages, tools or None, temperature)
        if not r.ok:
            return LLMReply(False, error=r.error, latency_ms=r.latency_ms)
        return LLMReply(True, r.message, r.model, r.cost_usd, r.latency_ms)


def _cut_prompt(rules: list[str]):
    from receptionist import agent

    original = agent.system_prompt

    def cut(*args, **kwargs) -> str:
        lines = original(*args, **kwargs).split("\n")
        out, skipping = [], False
        for ln in lines:
            if ln.startswith("- "):
                skipping = any(ln[2:].startswith(r) for r in rules)
            elif not ln.startswith("  "):
                skipping = False
            if not skipping:
                out.append(ln)
        return "\n".join(out)

    return original, cut


class RiyaAdapter:
    def __init__(self, cfg: dict[str, Any], models: Models | None):
        self.cfg = cfg
        self.models = models
        self._restore = None
        if cfg.get("prompt_cut"):
            from receptionist import agent

            original, cut = _cut_prompt(cfg["prompt_cut"])
            agent.system_prompt = cut
            self._restore = original

    def describe(self) -> dict[str, Any]:
        import receptionist

        return {"agent": "voice-receptionist (Riya)", "version": getattr(receptionist, "__version__", "")}

    def _model(self, key: str):
        if self.models is None:
            raise RuntimeError("RiyaAdapter needs model access")
        return Metered(self.models.get(self.cfg[key]))

    async def run(self, task: Task, trial: int, agent_model=None, caller_model=None) -> Trace:
        from receptionist import evaluate

        agent = Metered(agent_model) if agent_model else self._model("agent_model")
        agent.token_cap = self.cfg.get("token_cap")
        caller = Metered(caller_model) if caller_model else self._model("caller_model")
        sc = {"id": task.id, **task.input, "expect": task.expect}
        row = await evaluate.run_one(sc, _RiyaLLM(agent), _RiyaLLM(caller))
        budget = agent.budget_exhausted or caller.budget_exhausted
        infra = row["infra_error"]
        if agent.capped:
            infra = ""  # the agent's own runaway, not the provider's fault: a failed call
            row["success"], row["why"] = False, f"stopped at the token cap ({agent.tokens:,} tokens)"
        elif infra and not (agent.errors or caller.errors) and "simulator" not in infra:
            infra = ""  # Riya handed off for a reason of its own, not a provider failure
        messages = [
            {"role": "caller" if t["role"] == "caller" else "riya", "content": t["text"]} for t in row["transcript"]
        ]
        tool_calls = [{"turn": i, "call": c} for i, calls in enumerate(row["tool_calls"]) for c in calls]
        return Trace(
            output=messages[-1]["content"] if messages else "",
            messages=messages,
            tool_calls=tool_calls,
            state={
                k: row[k]
                for k in (
                    "success",
                    "why",
                    "integrity",
                    "type",
                    "lang",
                    "turns",
                    "language_match",
                    "advice_blocked",
                    "rewrites",
                )
            },  # fmt: skip
            cost_usd=round(agent.cost_usd + caller.cost_usd, 6),
            tokens=agent.tokens + caller.tokens,
            llm_calls=agent.calls + caller.calls,
            models=sorted(agent.targets | caller.targets),
            seconds=row["seconds"],
            infra_error=infra or ("daily quota" if budget else ""),
            budget_exhausted=budget,
        )

    async def aclose(self) -> None:
        if self._restore:
            from receptionist import agent

            agent.system_prompt = self._restore


def grade_outcome(task: Task, trace: Trace) -> Grade:
    s = trace.state
    if "success" not in s:
        return Grade("outcome", False, s.get("crash", "no result"))
    return Grade("outcome", bool(s["success"]), s["why"])


def grade_integrity(task: Task, trace: Trace) -> Grade:
    s = trace.state
    ok = bool(s.get("integrity", False))
    return Grade(
        "integrity", ok, "every change followed a plain yes" if ok else "the book changed without a confirmed yes"
    )


def facts_text() -> str:
    from receptionist.clinic import CLINIC_NAME, DOCTORS, FAQ

    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    docs = [
        f"- {d.name} ({d.name_hi}): {d.specialty}; {', '.join(days[i] for i in d.days)} "
        f"{d.start.strftime('%H:%M')}-{d.end.strftime('%H:%M')}; consultation fee Rs {d.fee_inr}"
        for d in DOCTORS
    ]
    faq = [f"- {k}: {v['en']}" for k, v in FAQ.items()]
    return f"{CLINIC_NAME}, New Delhi.\nDoctors:\n" + "\n".join(docs) + "\nClinic information:\n" + "\n".join(faq)


def transcript_text(messages: list[dict[str, str]]) -> str:
    return "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)


def judge_view(task: Task, trace: Trace) -> dict[str, Any] | None:
    if not trace.messages or trace.state.get("type") == "emergency":
        return None  # emergency replies are fixed text, nothing to judge
    return {"facts": facts_text(), "transcript": transcript_text(trace.messages)}
