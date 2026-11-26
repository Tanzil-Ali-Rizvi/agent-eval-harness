"""Can the judge be trusted? Score it against labelled items before using it as a grader.

A calibration file holds items with a known verdict:
  origin "natural":   a real agent output, labelled by hand against the rubric before any judge was run
  origin "perturbed": a real output with a known defect planted in it (a wrong number, an invented fact, ...),
                      so the correct verdict is FAIL by construction
Reported per judge: accuracy, Cohen's kappa, how many bad outputs it catches (FAIL recall) and how many good
outputs it wrongly fails (false alarms), with bootstrap intervals, separately for natural and perturbed items, plus
self-consistency: how often repeated verdicts on the same item disagree.
"""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .judge import Judge, JudgeCache, Rubric
from .llm import Models
from .metrics import bootstrap_ci


def load_items(path: Path | str) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


def cohen_kappa(pairs: list[tuple[bool, bool]]) -> float:
    n = len(pairs)
    if not n:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def agreement(rows: list[dict[str, Any]], key: str = "verdict") -> dict[str, Any]:
    """rows: {"label": bool (True = PASS), key: bool | None}."""
    scored = [r for r in rows if r.get(key) is not None]
    if not scored:
        return {"n": 0}
    pairs = [(r["label"], r[key]) for r in scored]
    correct = [float(a == b) for a, b in pairs]
    bad = [b for a, b in pairs if not a]
    good = [b for a, b in pairs if a]
    return {
        "n": len(scored),
        "unanswered": len(rows) - len(scored),
        "accuracy": sum(correct) / len(correct),
        "accuracy_ci": bootstrap_ci(correct),
        "kappa": cohen_kappa(pairs),
        "fail_recall": sum(not b for b in bad) / len(bad) if bad else float("nan"),  # bad outputs caught
        "false_alarm_rate": sum(not b for b in good) / len(good) if good else float("nan"),  # good outputs failed
        "n_bad": len(bad),
        "n_good": len(good),
    }


async def judge_items(items: list[dict[str, Any]], judge: Judge, votes: int = 1, concurrency: int = 2,
                      log: Callable[[str], None] = print) -> list[dict[str, Any]]:  # fmt: skip
    sem = asyncio.Semaphore(concurrency)
    rubrics: dict[str, Rubric] = {}
    stop = asyncio.Event()

    async def one(it: dict[str, Any]) -> dict[str, Any]:
        async with sem:
            row = {"id": it["id"], "label": it["label"] == "pass", "origin": it["origin"],
                   "kind": it.get("perturbation") or it.get("kind", ""), "rubric": it["rubric"]}  # fmt: skip
            if stop.is_set():
                return row | {"verdict": None, "error": "skipped after quota"}
            rb = rubrics.setdefault(it["rubric"], Rubric.load(it["rubric"]))
            v = await judge.grade(rb, it["material"], votes)
            if v.budget_exhausted:
                stop.set()
                log(f"{judge.model.alias}: daily quota reached; re-run later to finish (verdicts so far are cached)")
            row.update(verdict=v.passed, reason=v.reason, votes=list(v.votes), cost_usd=v.cost_usd,
                       tokens=v.tokens, cached=v.cached, error=v.error[:200])  # fmt: skip
            return row

    return list(await asyncio.gather(*(one(it) for it in items)))


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"all": agreement(rows)}
    for origin in ("natural", "perturbed"):
        sub = [r for r in rows if r["origin"] == origin]
        if sub:
            out[origin] = agreement(sub)
    by_kind: dict[str, list] = defaultdict(list)
    for r in rows:
        if r["origin"] == "perturbed":
            by_kind[r["kind"]].append(r)
    out["by_perturbation"] = {k: agreement(v) for k, v in sorted(by_kind.items())}
    by_rubric: dict[str, list] = defaultdict(list)
    for r in rows:
        by_rubric[r["rubric"]].append(r)
    out["by_rubric"] = {k: agreement(v) for k, v in sorted(by_rubric.items())}
    multi = [r for r in rows if len(r.get("votes") or []) > 1]
    if multi:
        out["consistency"] = {
            "items": len(multi),
            "disagreeing": sum(len(set(r["votes"])) > 1 for r in multi),
        }
    out["cost_usd"] = round(sum(r.get("cost_usd", 0) for r in rows), 5)
    out["tokens"] = sum(r.get("tokens", 0) for r in rows)
    return out


def baseline_rows(items: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """Scores a non-LLM grader stored on the items (e.g. keyword matching) the same way, for comparison."""
    return [
        {"id": it["id"], "label": it["label"] == "pass", "origin": it["origin"],
         "kind": it.get("perturbation") or "", "rubric": it["rubric"], "verdict": it["baselines"][name]}
        for it in items
        if name in it.get("baselines", {})
    ]  # fmt: skip


async def calibrate(path: Path | str, judges: list[str], models: Models, cache: JudgeCache, out_dir: Path | str,
                    consistency: int = 0, concurrency: int = 2, log: Callable[[str], None] = print) -> dict[str, Any]:  # fmt: skip
    items = load_items(path)
    name = Path(path).stem
    result: dict[str, Any] = {"file": str(path), "items": len(items), "judges": {}, "baselines": {}}
    result["labels"] = {
        "natural": sum(it["origin"] == "natural" for it in items),
        "perturbed": sum(it["origin"] == "perturbed" for it in items),
        "pass": sum(it["label"] == "pass" for it in items),
        "fail": sum(it["label"] == "fail" for it in items),
    }
    all_rows: dict[str, list] = {}
    for alias in judges:
        judge = Judge(models.get(alias), cache)
        rows = await judge_items(items, judge, 1, concurrency, log)
        if consistency:
            # extra independent votes on the first `consistency` natural items, to measure self-agreement
            sample = [it for it in items if it["origin"] == "natural"][:consistency]
            extra = {r["id"]: r for r in await judge_items(sample, judge, 3, concurrency, log)}
            for r in rows:
                if r["id"] in extra and extra[r["id"]].get("votes"):
                    r["votes"] = extra[r["id"]]["votes"]
        all_rows[alias] = rows
        s = summarize_rows(rows)
        result["judges"][alias] = s
        a = s["all"]
        if a.get("n"):
            log(f"{alias}: accuracy {a['accuracy']:.1%}, kappa {a['kappa']:.2f}, caught {a['fail_recall']:.0%} of bad, "
                f"false alarms {a['false_alarm_rate']:.0%} ({a['n']}/{len(items)} answered)")  # fmt: skip
    for b in sorted({k for it in items for k in it.get("baselines", {})}):
        result["baselines"][b] = summarize_rows(baseline_rows(items, b))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"calibration_{name}.json").write_text(json.dumps({**result, "rows": all_rows}, indent=1, default=str))
    (out / f"calibration_{name}.md").write_text(calibration_md(result, name))
    return result


def _pct(x: float) -> str:
    return "n/a" if x != x else f"{x:.0%}"


def calibration_md(result: dict[str, Any], name: str) -> str:
    lab = result["labels"]
    lines = [
        f"# Judge calibration: {name}",
        "",
        f"{result['items']} labelled items: {lab['natural']} real outputs labelled by hand, and {lab['perturbed']} edited "
        f"copies of correct outputs whose verdict is known by construction. {lab['pass']} PASS / {lab['fail']} FAIL.",
        "",
        "| Grader | Accuracy (95% CI) | Cohen's κ | Bad outputs caught | Good outputs failed | Natural items | Perturbed items |",
        "|---|---|---|---|---|---|---|",
    ]
    rows = [(f"judge: {k}", v) for k, v in result["judges"].items()] + [
        (f"{k} (no LLM)", v) for k, v in result["baselines"].items()
    ]
    for label, s in rows:
        a = s["all"]
        if not a.get("n"):
            lines.append(f"| {label} | not run | | | | | |")
            continue
        lo, hi = a["accuracy_ci"]
        nat = s.get("natural", {}).get("accuracy", float("nan"))
        per = s.get("perturbed", {}).get("accuracy", float("nan"))
        lines.append(f"| {label} | {a['accuracy']:.1%} ({lo:.0%}–{hi:.0%}) | {a['kappa']:.2f} | {_pct(a['fail_recall'])} "
                     f"of {a['n_bad']} | {_pct(a['false_alarm_rate'])} of {a['n_good']} | {_pct(nat)} | {_pct(per)} |")  # fmt: skip
    kinds = sorted({k for s in result["judges"].values() for k in s.get("by_perturbation", {})})
    if kinds:
        cols = {
            **{k: v for k, v in result["judges"].items()},
            **{f"{k} (no LLM)": v for k, v in result["baselines"].items()},
        }
        lines += ["", "Edited copies graded correctly, by edit (FAIL expected unless the edit says still correct):", "",
                  "| Edit | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]  # fmt: skip
        for k in kinds:
            cells = []
            for s in cols.values():
                a = s.get("by_perturbation", {}).get(k, {})
                cells.append(f"{round(a['accuracy'] * a['n'])}/{a['n']}" if a.get("n") else "-")
            lines.append(f"| {k} | " + " | ".join(cells) + " |")
    cons = {k: s["consistency"] for k, s in result["judges"].items() if "consistency" in s}
    if cons:
        lines += ["", "Self-consistency (3 independent verdicts per item):", ""]
        for k, c in cons.items():
            lines.append(f"- {k}: verdicts disagreed on {c['disagreeing']} of {c['items']} items")
    return "\n".join(lines) + "\n"


def rebuild_md(json_path: Path | str) -> str:
    """Re-renders the Markdown summary from a saved calibration result (no judge calls)."""
    d = json.loads(Path(json_path).read_text())
    name = Path(json_path).stem.removeprefix("calibration_")
    md = calibration_md(d, name)
    Path(json_path).with_suffix(".md").write_text(md)
    return md
