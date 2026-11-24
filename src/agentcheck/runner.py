"""Run a suite: every task k times, graded, saved one trial per line so an interrupted run resumes where it stopped.

Trials run in rounds (every task's 1st trial, then every task's 2nd, ...), so a run that stops on a daily quota
still has balanced data. Provider failures are recorded separately and retried later; they never count as an agent
failure.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .judge import Judge, JudgeCache, Rubric
from .llm import Models
from .suite import GraderSpec, Suite, Task, resolve
from .trace import Grade, Trace, trial_passed

Log = Callable[[str], None]


class RunStore:
    def __init__(self, run_dir: Path | str):
        self.dir = Path(run_dir)
        self.trials_path = self.dir / "trials.jsonl"
        self.meta_path = self.dir / "run.json"
        self.infra_path = self.dir / "infra_errors.jsonl"

    def meta(self) -> dict[str, Any]:
        return json.loads(self.meta_path.read_text()) if self.meta_path.exists() else {}

    def write_meta(self, meta: dict[str, Any]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False))

    def records(self) -> list[dict[str, Any]]:
        if not self.trials_path.exists():
            return []
        return [json.loads(x) for x in self.trials_path.read_text().splitlines() if x.strip()]

    def add(self, rec: dict[str, Any]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with self.trials_path.open("a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def rewrite(self, recs: list[dict[str, Any]]) -> None:
        self.trials_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))

    def infra(self, task_id: str, trial: int, error: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with self.infra_path.open("a") as fh:
            fh.write(json.dumps({"task": task_id, "trial": trial, "error": error[:500], "at": _now()}) + "\n")


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Grader:
    """Applies a suite's graders to one trace."""

    def __init__(self, specs: list[GraderSpec], models: Models | None, cache: JudgeCache | None,
                 skip_judges: bool = False):  # fmt: skip
        self.specs, self.models, self.cache, self.skip_judges = specs, models, cache, skip_judges
        self._judges: dict[str, Judge] = {}

    def judge(self, alias: str) -> Judge:
        if alias not in self._judges:
            if self.models is None:
                raise RuntimeError("judge graders need model access")
            self._judges[alias] = Judge(self.models.get(alias), self.cache)
        return self._judges[alias]

    async def grade(self, task: Task, trace: Trace) -> tuple[list[Grade], bool]:
        """Returns the grades and whether a judge hit its daily quota (then the trial must not be recorded)."""
        grades: list[Grade] = []
        for s in self.specs:
            if s.type == "code":
                out = resolve(s.fn)(task, trace)
                if isinstance(out, Grade):
                    out.name, out.required = s.name, s.required
                    grades.append(out)
                else:
                    passed, reason = out
                    grades.append(Grade(s.name, passed, reason, s.required, "code"))
                continue
            material = resolve(s.view)(task, trace) if s.view else {"output": trace.output}
            if self.skip_judges and material is not None:
                grades.append(Grade(s.name, None, "judge skipped (run regrade to apply it)", s.required, "judge"))
                continue
            if material is None:
                grades.append(Grade(s.name, None, "not applicable", s.required, "judge"))
                continue
            v = await self.judge(s.model).grade(Rubric.load(s.rubric), material, s.votes)
            if v.budget_exhausted:
                return grades, True
            reason = v.reason if v.passed is not None else f"judge error: {v.error[:200]}"
            grades.append(Grade(s.name, v.passed, reason, s.required, "judge", round(v.cost_usd, 6)))
        return grades, False


def make_record(task: Task, trial: int, trace: Trace, grades: list[Grade]) -> dict[str, Any]:
    return {
        "task": task.id,
        "trial": trial,
        "tags": task.tags,
        "passed": trial_passed(grades),
        "grades": [g.to_dict() for g in grades],
        "trace": trace.to_dict(),
        "at": _now(),
    }


async def run_suite(
    suite: Suite,
    run_dir: Path | str,
    variant: str | None = None,
    trials: int | None = None,
    only: list[str] | None = None,
    tags: list[str] | None = None,
    models: Models | None = None,
    adapter: Any = None,
    max_new: int | None = None,
    judge_cache: JudgeCache | None = None,
    skip_judges: bool = False,
    log: Log = print,
) -> dict[str, Any]:
    store = RunStore(run_dir)
    k = trials or suite.trials
    cfg = suite.config_for(variant)
    fp = suite.fingerprint(variant)
    meta = store.meta()
    if meta and meta.get("fingerprint") != fp:
        raise SystemExit(
            f"{run_dir} holds a run of a different configuration ({meta.get('fingerprint')} vs {fp}). "
            "Use a new run directory."
        )
    tasks = suite.load_tasks(only, tags)
    adapter = adapter or resolve(suite.adapter)(cfg, models)
    meta = meta or {"suite": suite.name, "variant": variant or "baseline", "fingerprint": fp, "config": cfg,
                    "created": _now(), "adapter": suite.adapter}  # fmt: skip
    meta.update(trials=k, tasks=len(tasks), task_ids=[t.id for t in tasks], target=getattr(adapter, "describe", dict)())
    store.write_meta(meta)

    done = {(r["task"], r["trial"]) for r in store.records()}
    todo = [(t, i) for i in range(k) for t in tasks if (t.id, i) not in done]
    if max_new is not None:
        todo = todo[:max_new]
    grader = Grader(suite.graders, models, judge_cache, skip_judges)
    if skip_judges:
        meta["judges_pending"] = True
    sem = asyncio.Semaphore(max(1, suite.concurrency))
    stop = asyncio.Event()
    state = {"new": 0, "strikes": 0, "infra": 0, "reason": ""}

    async def work(task: Task, i: int) -> None:
        async with sem:
            if stop.is_set():
                return
            t0 = time.perf_counter()
            try:
                trace = await adapter.run(task, i)
            except Exception as e:  # noqa: BLE001  (an adapter crash is the agent's failure, recorded as such)
                trace = Trace(output="", state={"crash": f"{type(e).__name__}: {e}"[:500]})
            trace.seconds = trace.seconds or round(time.perf_counter() - t0, 2)
            if trace.budget_exhausted or trace.infra_error:
                state["infra"] += 1
                store.infra(task.id, i, trace.infra_error or "daily quota")
                state["strikes"] += 1
                if trace.budget_exhausted or state["strikes"] >= 3:
                    state["reason"] = "daily quota reached" if trace.budget_exhausted else "provider keeps failing"
                    stop.set()
                log(f"  {task.id} #{i}: provider error, will retry later ({(trace.infra_error or 'quota')[:120]})")
                return
            state["strikes"] = 0
            grades, judge_quota = await grader.grade(task, trace)
            if judge_quota:
                state["reason"] = "judge model's daily quota reached"
                stop.set()
                return
            rec = make_record(task, i, trace, grades)
            store.add(rec)
            state["new"] += 1
            flag = "PASS" if rec["passed"] else "FAIL"
            why = "; ".join(f"{g.name}: {g.reason}" for g in grades if g.required and g.passed is False)[:160]
            log(f"  {task.id} #{i}: {flag} {why} ({trace.seconds}s, ${trace.cost_usd:.4f})")
            if suite.pause_s:
                await asyncio.sleep(suite.pause_s)

    await asyncio.gather(*(work(t, i) for t, i in todo))
    if hasattr(adapter, "aclose"):
        await adapter.aclose()
    recs = store.records()
    expected = len(tasks) * k
    have = len({(r["task"], r["trial"]) for r in recs if r["task"] in {t.id for t in tasks}})
    meta.update(updated=_now(), complete=have >= expected, recorded=have, expected=expected)
    if state["reason"]:
        meta["stopped"] = state["reason"]
    else:
        meta.pop("stopped", None)
    store.write_meta(meta)
    log(f"{suite.name}/{meta['variant']}: {state['new']} new trials, {have}/{expected} recorded"
        + (f"; stopped: {state['reason']}" if state["reason"] else ""))  # fmt: skip
    return meta


async def regrade(suite: Suite, run_dir: Path | str, models: Models | None, judge_cache: JudgeCache | None,
                  log: Log = print) -> int:  # fmt: skip
    """Re-applies the suite's current graders to stored traces (e.g. after adding a judge). No agent calls."""
    store = RunStore(run_dir)
    tasks = {t.id: t for t in suite.load_tasks()}
    grader = Grader(suite.graders, models, judge_cache)
    out, changed, stopped = [], 0, False
    for r in store.records():
        task = tasks.get(r["task"])
        if task is None or stopped:
            out.append(r)
            continue
        grades, quota = await grader.grade(task, Trace.from_dict(r["trace"]))
        if quota:
            log("judge quota reached; keeping the remaining records as they were")
            stopped = True
            out.append(r)
            continue
        new = make_record(task, r["trial"], Trace.from_dict(r["trace"]), grades)
        new["at"] = r["at"]
        changed += new["passed"] != r["passed"]
        out.append(new)
    store.rewrite(out)
    meta = store.meta()
    meta["fingerprint"] = suite.fingerprint(meta.get("variant"))
    if not stopped:
        meta.pop("judges_pending", None)
    store.write_meta(meta)
    log(f"regraded {len(out)} trials; {changed} changed outcome")
    return changed
