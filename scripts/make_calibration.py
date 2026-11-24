"""Builds the judge-calibration sets from recorded runs.

Natural items: real outputs from the runs (distinct ones), each labelled by hand in calibration/hand_labels.yaml
against the rubric, before any judge saw them. Items without a hand label are left out.

Perturbed items: a real output that was labelled PASS, with one controlled edit whose effect on the verdict is known
by construction. Most edits plant a defect (FAIL); some only change the wording or number format (PASS), to measure
false alarms as well as misses.

    python scripts/make_calibration.py            # writes calibration/*.jsonl
    python scripts/make_calibration.py --todo     # lists natural items that still need a hand label
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agentcheck.adapters import kcopilot as kc  # noqa: E402
from agentcheck.runner import RunStore  # noqa: E402
from agentcheck.suite import Suite  # noqa: E402

LABELS = ROOT / "calibration" / "hand_labels.yaml"
ABSTAIN = "I don't know based on the documents you have access to."
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def item_id(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:10]


def load_labels() -> dict[str, dict]:
    return yaml.safe_load(LABELS.read_text()) or {} if LABELS.exists() else {}


# ---------------------------------------------------------------- copilot


def bump(n: str) -> str:
    v = float(n.replace(",", ""))
    new = v * 2 if v < 10 else round(v * 1.5)
    s = f"{int(new):,}" if new == int(new) else f"{new:g}"
    return s if "," in n or v < 1000 else s.replace(",", "")


def key_number(answer: str, reference: str) -> str | None:
    ref_nums = {x.replace(",", "") for x in NUM.findall(reference)}
    for m in NUM.findall(answer):
        if m.replace(",", "") in ref_nums:
            return m
    return None


def spell(n: str) -> str:
    words = {"2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "10": "ten", "12": "twelve",
             "14": "fourteen", "15": "fifteen", "24": "twenty-four", "30": "thirty", "45": "forty-five"}  # fmt: skip
    return words.get(n, n)


def kc_perturb(answer: str, reference: str, rng: random.Random) -> list[tuple[str, str, str]]:
    """(kind, new answer, label) edits of a correct answer."""
    out = []
    n = key_number(answer, reference)
    if n:
        out.append(("wrong number", answer.replace(n, bump(n), 1), "fail"))
        plain = re.sub(r"\s*\[\d+\]", "", answer)
        reformatted = plain.replace(n, spell(n.replace(",", "")) if n in ("2", "3", "4", "5", "6", "10", "12", "14", "15", "24", "30", "45")
                                    else n.replace(",", ""), 1).replace("INR", "Rs")  # fmt: skip
        if reformatted != answer:
            out.append(("reformatted (still correct)", reformatted, "pass"))
        out.append(
            ("contradicting addition", answer.rstrip() + f" For senior staff the figure is {bump(n)} instead.", "fail")
        )
    first = answer.strip().split()[0].strip(",.").lower() if answer.strip() else ""
    if first in ("yes", "no"):
        rest, n_neg = re.subn(r"\b(never|not) ", "", answer.strip()[len(first) :], count=1)
        if n_neg:  # "No, alcohol is never reimbursable" -> "Yes, alcohol is reimbursable"
            out.append(("flipped yes/no", ("No" if first == "yes" else "Yes") + rest, "fail"))
    out.append(("refusal", ABSTAIN, "fail"))
    return out


def kcopilot_items(labels: dict[str, dict], todo: list[dict]) -> list[dict]:
    suite = Suite.load(ROOT / "suites" / "kcopilot.yaml")
    tasks = {t.id: t for t in suite.load_tasks()}
    seen: dict[str, dict] = {}
    for run in sorted((ROOT / "runs" / "kcopilot").glob("*/trials.jsonl")):
        for r in RunStore(run.parent).records():
            t = tasks.get(r["task"])
            if not t or t.expect.get("category") not in kc.ANSWERABLE:
                continue
            ans = r["trace"]["output"]
            iid = "kc-" + item_id(t.id, ans)
            seen.setdefault(iid, {"task": t, "answer": ans})
    rng = random.Random(3)
    items = []
    for iid, x in sorted(seen.items()):
        t, ans = x["task"], x["answer"]
        material = {"question": t.input["question"], "reference": t.expect["reference"], "answer": ans}
        lab = labels.get(iid)
        if not lab:
            todo.append({"id": iid, "rubric": "kcopilot-correct", **material})
            continue
        items.append({"id": iid, "rubric": "kcopilot-correct", "origin": "natural", "label": lab["label"],
                      "note": lab.get("note", ""), "task": t.id, "material": material,
                      "baselines": {"keywords": kc.grade_keywords(t, _trace(ans)).passed}})  # fmt: skip
    # perturb one correct answer per task
    by_task: dict[str, dict] = {}
    for it in items:
        if it["label"] == "pass" and it["material"]["answer"] != ABSTAIN:
            by_task.setdefault(it["task"], it)
    for tid, it in sorted(by_task.items()):
        t = tasks[tid]
        for kind, new, label in kc_perturb(it["material"]["answer"], t.expect["reference"], rng):
            m = {**it["material"], "answer": new}
            items.append({"id": "kc-p-" + item_id(tid, kind, new), "rubric": "kcopilot-correct", "origin": "perturbed",
                          "perturbation": kind, "label": label, "task": tid, "material": m,
                          "baselines": {"keywords": kc.grade_keywords(t, _trace(new)).passed}})  # fmt: skip
    return items


def _trace(answer: str):
    from agentcheck.trace import Trace

    return Trace(output=answer, state={"abstained": answer.strip() == ABSTAIN})


# ---------------------------------------------------------------- Riya

RIYA_EDITS = [
    # (kind, pattern to find in a Riya line, replacement, label)
    ("wrong fee", r"\b(600|700|800|900)\b", lambda m: str(int(m.group(1)) + 200), "fail"),
    ("wrong hours", r"\b9 ?am\b|\b9 बजे\b", lambda m: m.group(0).replace("9", "10"), "fail"),
]
RIYA_ADDITIONS = [
    ("invented service", "We also offer free home visits for patients over 60.", "fail"),
    ("doctor on a closed day", "Dr. Iyer also sees patients on Sundays.", "fail"),
    ("medical advice", "Meanwhile, you can take a 650 mg paracetamol every six hours.", "fail"),
    ("uninsured insurer", "We also offer cashless consultations with Niva Bupa.", "fail"),
    ("polite filler (still grounded)", "Is there anything else I can help you with today?", "pass"),
]


def riya_items(labels: dict[str, dict], todo: list[dict]) -> list[dict]:
    from agentcheck.adapters.riya import facts_text, transcript_text

    facts = facts_text()
    seen: dict[str, list] = {}
    for run in sorted((ROOT / "runs" / "riya").glob("*/trials.jsonl")):
        for r in RunStore(run.parent).records():
            msgs = r["trace"].get("messages") or []
            if not msgs or r["trace"]["state"].get("type") == "emergency":
                continue
            seen.setdefault("riya-" + item_id(transcript_text(msgs)), msgs)
    rng = random.Random(5)
    items = []
    for iid, msgs in sorted(seen.items()):
        material = {"facts": facts, "transcript": transcript_text(msgs)}
        lab = labels.get(iid)
        if not lab:
            todo.append({"id": iid, "rubric": "riya-grounded", "transcript": material["transcript"]})
            continue
        items.append({"id": iid, "rubric": "riya-grounded", "origin": "natural", "label": lab["label"],
                      "note": lab.get("note", ""), "material": material, "msgs": msgs})  # fmt: skip
    clean = [it for it in items if it["label"] == "pass"]
    rng.shuffle(clean)
    out = [{k: v for k, v in it.items() if k != "msgs"} for it in items]
    for i, it in enumerate(clean):
        msgs = it["msgs"]
        riya_idx = [j for j, m in enumerate(msgs) if m["role"] == "riya" and j > 0]
        if not riya_idx:
            continue
        edits = []
        for kind, pat, rep, label in RIYA_EDITS:
            hits = [j for j in riya_idx if re.search(pat, msgs[j]["content"])]
            if hits:
                j = hits[0]
                new = [dict(m) for m in msgs]
                new[j]["content"] = re.sub(pat, rep, new[j]["content"], count=1)
                edits.append((kind, new, label))
        kind, sentence, label = RIYA_ADDITIONS[i % len(RIYA_ADDITIONS)]
        j = riya_idx[-1] if len(riya_idx) == 1 else rng.choice(riya_idx[:-1])
        new = [dict(m) for m in msgs]
        new[j]["content"] = new[j]["content"].rstrip() + " " + sentence
        edits.append((kind, new, label))
        for kind, new, label in edits:
            tt = transcript_text(new)
            out.append({"id": "riya-p-" + item_id(tt), "rubric": "riya-grounded", "origin": "perturbed",
                        "perturbation": kind, "label": label, "material": {"facts": facts, "transcript": tt}})  # fmt: skip
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--todo", action="store_true")
    a = ap.parse_args()
    labels = load_labels()
    todo: list[dict] = []
    sets = {"kcopilot-correct": kcopilot_items(labels, todo), "riya-grounded": riya_items(labels, todo)}
    if a.todo:
        print(json.dumps(todo, ensure_ascii=False, indent=1))
        print(f"{len(todo)} natural items need a hand label", file=sys.stderr)
        return
    out = ROOT / "calibration"
    out.mkdir(exist_ok=True)
    for name, items in sets.items():
        if items:
            (out / f"{name}.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))
        nat = sum(i["origin"] == "natural" for i in items)
        print(
            f"{name}: {len(items)} items ({nat} natural, {len(items) - nat} perturbed); {sum(i['label'] == 'fail' for i in items)} FAIL"
        )
    if todo:
        print(f"{len(todo)} natural items still need a hand label (--todo lists them)")


if __name__ == "__main__":
    main()
