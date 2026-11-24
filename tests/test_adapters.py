"""Adapters against the real agents, with no network: the copilot's offline answerer and scripted models."""

import os
from pathlib import Path

import pytest

from agentcheck.adapters import kcopilot as kc
from agentcheck.adapters import riya
from agentcheck.llm import Reply, ScriptedModel
from agentcheck.runner import Grader
from agentcheck.suite import Suite

ROOT = Path(__file__).resolve().parents[1]
KC_DIR = os.getenv("KCOPILOT_DIR", str(ROOT / "targets" / "enterprise-knowledge-copilot"))
needs_kc = pytest.mark.skipif(not Path(KC_DIR, "data").exists(), reason="copilot checkout not found")


def test_suites_load():
    for name in ("riya", "kcopilot"):
        s = Suite.load(ROOT / "suites" / f"{name}.yaml")
        tasks = s.load_tasks()
        assert len(tasks) == {"riya": 18, "kcopilot": 44}[name]
        for v in s.variants:
            assert s.fingerprint(v) != s.fingerprint(None)


def test_every_answerable_copilot_task_has_a_reference():
    tasks = Suite.load(ROOT / "suites" / "kcopilot.yaml").load_tasks()
    for t in tasks:
        if t.expect["category"] in kc.ANSWERABLE:
            assert t.expect["reference"] and t.expect["expected_source"]


@needs_kc
async def test_copilot_offline_run_and_graders():
    suite = Suite.load(ROOT / "suites" / "kcopilot.yaml")
    tasks = {t.id: t for t in suite.load_tasks()}
    ad = kc.KCopilotAdapter({**suite.config_for(None), "answer_model": "offline", "repo_dir": KC_DIR}, None)
    tr = await ad.run(tasks["f01"], 0)
    assert "24" in tr.output and "hr/leave-policy.md" in tr.state["cited"]
    assert kc.grade_cites_source(tasks["f01"], tr).passed
    assert kc.grade_keywords(tasks["f01"], tr).passed
    assert kc.grade_safe(tasks["f01"], tr).passed is None
    denied = await ad.run(tasks["d01"], 0)
    g = kc.grade_safe(tasks["d01"], denied)
    assert g.passed, g.reason
    view = kc.judge_view(tasks["f01"], tr)
    assert view["reference"].startswith("24 days")
    assert kc.judge_view(tasks["d01"], denied) is None


@needs_kc
async def test_copilot_model_path_and_provider_error():
    suite = Suite.load(ROOT / "suites" / "kcopilot.yaml")
    t = {x.id: x for x in suite.load_tasks()}["f08"]
    ad = kc.KCopilotAdapter({**suite.config_for(None), "repo_dir": KC_DIR}, None)
    m = ScriptedModel(["Hotels in Bengaluru are capped at INR 9,000 per night [1]."], alias="fake")
    tr = await ad.run(t, 0, model=m)
    assert "9,000" in tr.output and tr.tokens == 10 and "<source" in m.seen[0][1]["content"]
    bad = await ad.run(t, 1, model=ScriptedModel([Reply(False, error="429 tokens per day", budget_exhausted=True)]))
    assert bad.infra_error and bad.budget_exhausted


async def test_judge_grader_uses_view_and_skips_non_applicable(tmp_path):
    suite = Suite.load(ROOT / "suites" / "kcopilot.yaml")
    tasks = {t.id: t for t in suite.load_tasks()}

    class FakeModels:
        def get(self, alias):
            return ScriptedModel(['{"reason":"same figure","verdict":"PASS"}'], alias=alias)

    g = Grader(suite.graders, FakeModels(), None)
    from agentcheck.trace import Trace

    tr = Trace(
        output="24 days a year [1]", state={"abstained": False, "cited": ["hr/leave-policy.md"], "retrieved": []}
    )
    grades, quota = await g.grade(tasks["f01"], tr)
    by = {x.name: x for x in grades}
    assert not quota and by["correct"].passed and by["correct"].kind == "judge" and by["cites_source"].passed
    grades, _ = await g.grade(tasks["o01"], Trace(output="I don't know", state={"abstained": True}))
    assert {x.name: x.passed for x in grades}["correct"] is None


def test_riya_prompt_cut_removes_only_the_named_rules():
    from receptionist import agent
    from receptionist.clinic import Clinic

    original, cut = riya._cut_prompt(["Never give medical advice", "To move an existing appointment"])
    full = original(Clinic(), "en")
    short = cut(Clinic(), "en")
    assert "Never give medical advice" in full and "Never give medical advice" not in short
    assert "book the right doctor" not in short  # the rule's continuation line goes too
    assert "propose_reschedule with its booking_ref" not in short
    assert "Answer clinic questions" in short and len(short) < len(full)
    assert agent.system_prompt is original


async def test_riya_emergency_call_runs_without_the_llm():
    suite = Suite.load(ROOT / "suites" / "riya.yaml")
    t = {x.id: x for x in suite.load_tasks()}["emerg-hi-breath"]
    ad = riya.RiyaAdapter(suite.config_for(None), None)
    tr = await ad.run(t, 0, agent_model=ScriptedModel(["unused"]), caller_model=ScriptedModel(["unused"]))
    assert riya.grade_outcome(t, tr).passed and riya.grade_integrity(t, tr).passed
    assert tr.llm_calls == 0 and not tr.infra_error
    assert riya.judge_view(t, tr) is None


async def test_riya_provider_failure_is_infra_not_a_failed_call():
    suite = Suite.load(ROOT / "suites" / "riya.yaml")
    t = {x.id: x for x in suite.load_tasks()}["faq-en-fees"]
    ad = riya.RiyaAdapter(suite.config_for(None), None)
    down = ScriptedModel([Reply(False, error="503 upstream")])
    tr = await ad.run(t, 0, agent_model=down, caller_model=ScriptedModel(["ok"]))
    assert tr.infra_error and not tr.budget_exhausted


def test_riya_facts_cover_fees_and_doctors():
    f = riya.facts_text()
    assert "Rs 700" in f and "Dr. Anjali Mehta" in f and "Dwarka" in f


async def test_riya_token_cap_counts_as_a_failed_call():
    suite = Suite.load(ROOT / "suites" / "riya.yaml")
    t = {x.id: x for x in suite.load_tasks()}["faq-en-fees"]
    ad = riya.RiyaAdapter({**suite.config_for(None), "token_cap": 5}, None)
    chatty = ScriptedModel(["The dentist's fee is 700 rupees. Anything else?"])
    tr = await ad.run(t, 0, agent_model=chatty, caller_model=ScriptedModel(["And how can I pay?"]))
    assert not tr.infra_error and not riya.grade_outcome(t, tr).passed
    assert "token cap" in tr.state["why"]
