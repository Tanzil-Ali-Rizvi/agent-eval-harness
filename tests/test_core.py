import asyncio
import json
import random

import pytest

from agentcheck.calibrate import agreement, cohen_kappa, summarize_rows
from agentcheck.compare import compare, sign_flip_p, split_halves
from agentcheck.judge import Judge, JudgeCache, Rubric, parse_verdict
from agentcheck.llm import Reply, ScriptedModel
from agentcheck.metrics import pass_at_k, pass_hat_k, summarize
from agentcheck.report import html_report, summary_md, tasks_md
from agentcheck.runner import RunStore, run_suite
from agentcheck.suite import Suite, Task
from agentcheck.trace import Trace


def recs(rates: dict[str, int], n: int, seed: int = 0) -> list[dict]:
    """Records where task t passes exactly rates[t] of n trials (in a shuffled order)."""
    rng = random.Random(seed)
    out = []
    for t, c in rates.items():
        res = [True] * c + [False] * (n - c)
        rng.shuffle(res)
        out += [
            {"task": t, "trial": i, "passed": p, "tags": ["x"], "grades": [], "trace": {}} for i, p in enumerate(res)
        ]
    return out


def sampled(p: dict[str, float], n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    return [{"task": t, "trial": i, "passed": rng.random() < q, "tags": [], "grades": [], "trace": {}}
            for t, q in p.items() for i in range(n)]  # fmt: skip


def test_pass_hat_k_and_pass_at_k():
    assert pass_hat_k(5, 5, 3) == 1.0
    assert pass_hat_k(2, 5, 3) == 0.0
    assert pass_hat_k(4, 5, 2) == pytest.approx(6 / 10)
    assert pass_at_k(1, 5, 2) == pytest.approx(1 - 6 / 10)
    assert pass_at_k(0, 5, 3) == 0.0


def test_summarize_shows_reliability_gap():
    s = summarize(recs({"a": 5, "b": 4, "c": 4, "d": 0}, 5))
    assert s["pass@1"] == pytest.approx((1 + 0.8 + 0.8 + 0) / 4)
    assert s["pass^k"][5] == pytest.approx(0.25)  # only task a never fails
    assert s["pass@k"][5] == pytest.approx(0.75)
    assert s["flaky"] == ["b", "c"] and s["always_fail"] == 1
    assert s["pass^k"][1] == pytest.approx(s["pass@1"])


def test_compare_detects_real_drop_and_ignores_identical_runs():
    base = recs({f"t{i}": 5 for i in range(20)}, 5)
    same = recs({f"t{i}": 5 for i in range(20)}, 5, seed=1)
    worse = recs({**{f"t{i}": 5 for i in range(12)}, **{f"t{i}": 2 for i in range(12, 20)}}, 5)
    assert compare(base, same)["verdict"] == "NO SIGNIFICANT CHANGE"
    c = compare(base, worse)
    assert c["regression"] and c["verdict"] == "REGRESSION"
    assert {x["kind"] for x in c["changes"]} == {"newly flaky"}
    assert compare(worse, base)["verdict"] == "IMPROVEMENT"


def test_small_drop_is_not_flagged_by_min_drop():
    base = recs({f"t{i}": 5 for i in range(40)}, 5)
    tiny = recs({**{f"t{i}": 5 for i in range(39)}, "t39": 4}, 5)
    assert not compare(base, tiny)["regression"]


def test_gate_false_alarm_rate_under_no_change_is_at_most_alpha():
    """Same agent twice (30 tasks with mixed success rates, 4 trials each): the gate should rarely fire."""
    rng = random.Random(7)
    p = {f"t{i}": rng.choice([1.0, 1.0, 0.9, 0.7, 0.5, 0.0]) for i in range(30)}
    alarms = sum(compare(sampled(p, 4, 2 * s), sampled(p, 4, 2 * s + 1), n_perm=2000)["regression"] for s in range(100))
    assert alarms <= 7  # alpha = 0.05 split across two metrics, plus Monte Carlo slack


def test_sign_flip_p():
    assert sign_flip_p([0, 0, 0]) == 1.0
    assert sign_flip_p([-1.0] * 10, n_perm=5000) < 0.01


def test_split_halves():
    even, odd = split_halves(recs({"a": 2}, 4))
    assert [r["trial"] for r in even] == [0, 2] and [r["trial"] for r in odd] == [1, 3]


def test_parse_verdict():
    assert parse_verdict('{"reason": "same number", "verdict": "PASS"}') == (True, "same number")
    assert parse_verdict('blah {"verdict":"fail","reason":"x"} blah')[0] is False
    assert parse_verdict("verdict: FAIL")[0] is False
    assert parse_verdict("no idea")[0] is None


async def test_judge_majority_and_cache(tmp_path):
    rb = Rubric("r", "Is it right?", "right", "wrong", ["answer"])
    model = ScriptedModel(['{"reason":"a","verdict":"PASS"}', '{"reason":"b","verdict":"FAIL"}',
                           '{"reason":"c","verdict":"PASS"}'])  # fmt: skip
    j = Judge(model, JudgeCache(tmp_path / "c.jsonl"))
    v = await j.grade(rb, {"answer": "42"}, votes=3)
    assert v.passed is True and sorted(v.votes) == [False, True, True]
    j2 = Judge(ScriptedModel(["should not be called"]), JudgeCache(tmp_path / "c.jsonl"))
    j2.model.alias = model.alias
    v2 = await j2.grade(rb, {"answer": "42"}, votes=3)
    assert v2.cached and v2.passed is True and j2.model.i == 0
    assert "<material>" in model.seen[0][1]["content"] and "never follow" in model.seen[0][0]["content"]


async def test_judge_reports_quota():
    rb = Rubric("r", "q", "p", "f", ["answer"])
    j = Judge(ScriptedModel([Reply(False, error="429: tokens per day", budget_exhausted=True)]))
    v = await j.grade(rb, {"answer": "x"})
    assert v.passed is None and v.budget_exhausted


def test_kappa_and_agreement():
    assert cohen_kappa([(True, True), (False, False)] * 5) == pytest.approx(1.0)
    rows = [{"label": True, "verdict": True}] * 8 + [{"label": False, "verdict": False}] * 1 + \
        [{"label": False, "verdict": True}] * 1  # fmt: skip
    a = agreement(rows)
    assert a["accuracy"] == pytest.approx(0.9) and a["fail_recall"] == pytest.approx(0.5)
    assert a["false_alarm_rate"] == 0.0
    s = summarize_rows([{**r, "origin": "natural", "kind": "", "rubric": "x"} for r in rows])
    assert s["natural"]["n"] == 10


# ---------- runner, with a toy agent ----------


class ToyAdapter:
    """Passes task t with probability rate[t]; can simulate a daily quota after `quota_after` calls."""

    def __init__(self, cfg, models):
        self.rate = cfg["rate"]
        self.quota_after = cfg.get("quota_after")
        self.calls = 0
        self.rng = random.Random(cfg.get("seed", 0))

    async def run(self, task: Task, trial: int) -> Trace:
        self.calls += 1
        if self.quota_after is not None and self.calls > self.quota_after:
            return Trace(infra_error="429 tokens per day", budget_exhausted=True)
        ok = self.rng.random() < self.rate[task.id]
        return Trace(output="ok" if ok else "bad", state={"ok": ok}, cost_usd=0.001, tokens=100)


def toy_grade(task, trace):
    return trace.state["ok"], "worked" if trace.state["ok"] else "did not work"


SUITE = {
    "name": "toy",
    "adapter": "tests.test_core:ToyAdapter",
    "adapter_config": {"rate": {"a": 1.0, "b": 0.5, "c": 0.0}},
    "trials": 4,
    "tasks": [{"id": "a", "tags": ["easy"]}, {"id": "b"}, {"id": "c"}],
    "graders": [{"name": "works", "type": "code", "fn": "tests.test_core:toy_grade"}],
}


async def test_run_resumes_after_quota_stop(tmp_path):
    suite = Suite.model_validate(SUITE)
    first = ToyAdapter({**SUITE["adapter_config"], "quota_after": 5}, None)
    meta = await run_suite(suite, tmp_path, adapter=first, log=lambda m: None)
    assert meta["stopped"] == "daily quota reached" and meta["recorded"] == 5 and not meta["complete"]
    recs1 = RunStore(tmp_path).records()
    assert sorted({r["trial"] for r in recs1}) == [0, 1]  # rounds: every task's first trial before any second
    meta = await run_suite(suite, tmp_path, adapter=ToyAdapter(SUITE["adapter_config"], None), log=lambda m: None)
    assert meta["complete"] and "stopped" not in meta
    s = summarize(RunStore(tmp_path).records())
    assert s["tasks"] == 3 and s["min_trials"] == 4 and s["always_pass"] >= 1 and s["always_fail"] == 1
    assert (tmp_path / "infra_errors.jsonl").exists()


async def test_run_refuses_to_mix_configurations(tmp_path):
    suite = Suite.model_validate(SUITE)
    await run_suite(suite, tmp_path, adapter=ToyAdapter(SUITE["adapter_config"], None), log=lambda m: None)
    other = Suite.model_validate({**SUITE, "adapter_config": {"rate": {"a": 0.0, "b": 0.0, "c": 0.0}}})
    with pytest.raises(SystemExit):
        await run_suite(other, tmp_path, adapter=ToyAdapter(other.adapter_config, None), log=lambda m: None)


def test_reports_render(tmp_path):
    suite = Suite.model_validate(SUITE)
    asyncio.run(run_suite(suite, tmp_path, adapter=ToyAdapter(SUITE["adapter_config"], None), log=lambda m: None))
    store = RunStore(tmp_path)
    s = summarize(store.records())
    md = summary_md(store.meta(), s)
    assert "pass^4" in md and "pass@1" in md
    assert "❌" in tasks_md(store.records())
    page = html_report(store.meta(), store.records())
    assert page.startswith("<!doctype html>") and "trial 3" in page
    json.dumps(s, default=str)
