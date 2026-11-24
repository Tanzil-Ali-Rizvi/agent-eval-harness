"""Suite files: which agent to run (an adapter), on which tasks, graded how.

    name: riya
    adapter: agentcheck.adapters.riya:RiyaAdapter
    adapter_config: {agent_model: gpt-oss-120b, caller_model: qwen3.8-27b}
    trials: 4
    tasks_from: agentcheck.adapters.riya:load_tasks     # or an inline `tasks:` list
    graders:
      - {name: outcome, type: code, fn: agentcheck.adapters.riya:grade_outcome}
      - {name: grounded, type: judge, rubric: riya-grounded, model: qwen3.8-27b, view: agentcheck.adapters.riya:judge_view, required: false}

Variants override adapter_config, so one file describes the baseline and the changes compared against it.
"""

from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field


class Task(BaseModel):
    id: str
    input: dict[str, Any] = Field(default_factory=dict)
    expect: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class GraderSpec(BaseModel):
    name: str
    type: Literal["code", "judge"]
    fn: str | None = None  # code: "module:function(task, trace) -> Grade | (bool|None, reason)"
    rubric: str | None = None  # judge: rubrics/<rubric>.yaml
    model: str | None = None  # judge: model alias
    view: str | None = None  # judge: "module:function(task, trace) -> dict of rubric fields" (None = skip task)
    votes: int = 1
    required: bool = True


class Suite(BaseModel):
    name: str
    description: str = ""
    adapter: str
    adapter_config: dict[str, Any] = Field(default_factory=dict)
    variants: dict[str, dict[str, Any]] = Field(default_factory=dict)
    trials: int = 3
    concurrency: int = 1
    pause_s: float = 0.0
    tasks: list[Task] = Field(default_factory=list)
    tasks_from: str | None = None
    graders: list[GraderSpec]
    path: str = ""

    @classmethod
    def load(cls, path: Path | str) -> Suite:
        data = yaml.safe_load(Path(path).read_text())
        data["path"] = str(path)
        return cls.model_validate(data)

    def load_tasks(self, only: list[str] | None = None, tags: list[str] | None = None) -> list[Task]:
        tasks = list(self.tasks)
        if self.tasks_from:
            tasks += [Task.model_validate(t) for t in resolve(self.tasks_from)(self.adapter_config)]
        if only:
            tasks = [t for t in tasks if t.id in only]
        if tags:
            tasks = [t for t in tasks if set(tags) & set(t.tags)]
        ids = [t.id for t in tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate task ids in suite")
        return tasks

    def config_for(self, variant: str | None) -> dict[str, Any]:
        if variant and variant != "baseline":
            if variant not in self.variants:
                raise KeyError(f"Unknown variant '{variant}'. Known: baseline, {', '.join(self.variants)}")
            return {**self.adapter_config, **self.variants[variant]}
        return dict(self.adapter_config)

    def fingerprint(self, variant: str | None) -> str:
        """Changes whenever anything that affects results changes; runs with different fingerprints don't mix."""
        blob = json.dumps(
            {
                "adapter": self.adapter,
                "config": self.config_for(variant),
                "graders": [g.model_dump() for g in self.graders],
            },
            sort_keys=True,
        )
        return hashlib.sha256(blob.encode()).hexdigest()[:12]


def resolve(ref: str) -> Any:
    module, _, attr = ref.partition(":")
    obj = importlib.import_module(module)
    for part in attr.split("."):
        obj = getattr(obj, part)
    return obj
