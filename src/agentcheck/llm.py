"""LLM access for adapters and judges, through my llm-gateway project embedded in-process.

Every model alias in config/models.yaml maps to exactly one provider/model, with no fallback, so a result can always
be attributed to the model that produced it. The gateway adds retries (honouring Retry-After for per-minute limits)
and per-call cost. A daily quota error is reported as `budget_exhausted`, which makes the runner stop cleanly so the
run can resume the next day.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import yaml

DEFAULT_MODELS = Path(__file__).resolve().parents[2] / "config" / "models.yaml"
_DAILY = re.compile(r"per day|\bTPD\b|\bRPD\b|daily|quota", re.I)
_THINK = re.compile(r"<think>.*?</think>", re.S)


@dataclass
class Reply:
    ok: bool
    content: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    model: str = ""
    cost_usd: float = 0.0
    tokens: int = 0
    latency_ms: float = 0.0
    error: str = ""
    budget_exhausted: bool = False

    @property
    def message(self) -> dict[str, Any]:
        return {"content": self.content or None, "tool_calls": self.tool_calls}


class ChatModel(Protocol):
    alias: str

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> Reply: ...


def load_model_config(path: Path | str | None = None) -> dict[str, Any]:
    return yaml.safe_load(Path(path or os.getenv("AGENTCHECK_MODELS") or DEFAULT_MODELS).read_text())


class Models:
    """One in-process gateway serving every alias in the model config."""

    def __init__(self, config: dict[str, Any] | None = None):
        from llmgw.config import GatewayConfig
        from llmgw.gateway import Gateway

        config = config or load_model_config()
        self.aliases: dict[str, str] = dict(config["models"])
        providers = {
            name: p
            for name, p in config["providers"].items()
            # a provider whose key is not set is left out, so its aliases fail clearly instead of silently
            if p.get("type") == "mock" or not p.get("api_key_env") or os.getenv(p["api_key_env"])
        }
        routes = {alias: [target] for alias, target in self.aliases.items() if target.split("/")[0] in providers}
        self.available = set(routes)
        self.gateway = Gateway(
            GatewayConfig.model_validate(
                {
                    "providers": providers,
                    "routes": routes,
                    "default_route": next(iter(routes), ""),
                    "database": ":memory:",
                    "require_auth": False,
                    "cache": {"enabled": False},
                    "retry": config.get("retry", {"attempts_per_target": 4, "backoff_s": 2.0, "max_retry_after_s": 40}),
                    "breaker": {"failure_threshold": 1000, "cooldown_s": 1},
                }
            )
        )

    def get(self, alias: str) -> GatewayModel:
        if alias not in self.aliases:
            raise KeyError(f"Unknown model alias '{alias}'. Known: {', '.join(sorted(self.aliases))}")
        if alias not in self.available:
            provider = self.aliases[alias].split("/")[0]
            raise RuntimeError(f"Model '{alias}' needs the {provider} provider, whose API key is not set.")
        return GatewayModel(self, alias)


class GatewayModel:
    def __init__(self, models: Models, alias: str):
        self.models, self.alias = models, alias
        self.target = models.aliases[alias]

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> Reply:
        from llmgw.gateway import GatewayError

        body: dict[str, Any] = {"model": self.alias, "messages": messages, "temperature": temperature}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if max_tokens:
            body["max_tokens"] = max_tokens
        t0 = time.perf_counter()
        try:
            out = await self.models.gateway.chat(body, None)
        except GatewayError as e:
            detail = f"{e.status}: {e.message} {json.dumps(e.extra)[:600]}"
            return Reply(
                False,
                model=self.target,
                error=detail[:800],
                latency_ms=_ms(t0),
                budget_exhausted=e.status == 429 and bool(_DAILY.search(detail)),
            )
        data = out.body or {}
        msg = (data.get("choices") or [{}])[0].get("message") or {}
        usage = data.get("usage") or {}
        return Reply(
            True,
            content=_THINK.sub("", msg.get("content") or "").strip(),
            tool_calls=msg.get("tool_calls") or [],
            model=self.target,
            cost_usd=float(out.headers.get("x-gateway-cost-usd", 0) or 0),
            tokens=int(usage.get("total_tokens") or 0),
            latency_ms=_ms(t0),
        )


def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 1)


class Metered:
    """Wraps a model and adds up what one trial spent."""

    def __init__(self, model: ChatModel, token_cap: int | None = None):
        self.model, self.alias = model, model.alias
        self.token_cap = token_cap  # a trial that spends more than this is stopped and counted as a failure
        self.capped = False
        self.cost_usd = 0.0
        self.tokens = 0
        self.calls = 0
        self.errors: list[str] = []
        self.budget_exhausted = False
        self.targets: set[str] = set()

    async def chat(self, messages, tools=None, temperature=0.0, json_mode=False, max_tokens=None) -> Reply:
        if self.token_cap and self.tokens >= self.token_cap:
            self.capped = True
            return Reply(False, error=f"trial token cap of {self.token_cap:,} reached")
        r = await self.model.chat(messages, tools, temperature, json_mode, max_tokens)
        self.calls += 1
        self.cost_usd += r.cost_usd
        self.tokens += r.tokens
        if r.model:
            self.targets.add(r.model)
        if not r.ok:
            self.errors.append(r.error)
            self.budget_exhausted |= r.budget_exhausted
        return r


class ScriptedModel:
    """Replays fixed replies, for tests and the offline demo. Each item is a string or a Reply."""

    def __init__(self, replies: list[str | Reply], alias: str = "scripted"):
        self.replies, self.alias, self.i = list(replies), alias, 0
        self.seen: list[list[dict[str, Any]]] = []

    async def chat(self, messages, tools=None, temperature=0.0, json_mode=False, max_tokens=None) -> Reply:
        self.seen.append(messages)
        item = self.replies[min(self.i, len(self.replies) - 1)]
        self.i += 1
        return item if isinstance(item, Reply) else Reply(True, content=item, model=self.alias, tokens=10)
