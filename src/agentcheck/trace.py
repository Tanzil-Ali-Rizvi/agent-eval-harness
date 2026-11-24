"""What one trial of an agent produced, and how it was graded."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Trace:
    """Everything an adapter returns for one trial. Graders read it; reports show it."""

    output: str = ""  # the final answer or last reply
    messages: list[dict[str, str]] = field(default_factory=list)  # {"role": ..., "content": ...}
    tool_calls: list[dict[str, Any]] = field(default_factory=list)  # {"name", "args", "ok", "error"}
    state: dict[str, Any] = field(default_factory=dict)  # adapter-specific end state for code graders
    cost_usd: float = 0.0
    tokens: int = 0
    llm_calls: int = 0
    models: list[str] = field(default_factory=list)
    seconds: float = 0.0
    # Set when the provider failed (rate limit, outage). The trial is not counted and is retried on the next run.
    infra_error: str = ""
    budget_exhausted: bool = False  # the provider's daily quota is used up: stop the run and resume later

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Trace:
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class Grade:
    name: str
    passed: bool | None  # None = not applicable to this task
    reason: str = ""
    required: bool = True  # required graders decide whether the trial passes
    kind: str = "code"  # "code" or "judge"
    cost_usd: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def trial_passed(grades: list[Grade]) -> bool:
    return all(g.passed is not False for g in grades if g.required)
