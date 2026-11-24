"""Reliability metrics from repeated trials.

For a task run n times with c successes:
  pass@1 = c / n                      the usual "accuracy"
  pass^k = C(c, k) / C(n, k)          chance that k fresh runs ALL succeed (tau-bench's reliability metric)
  pass@k = 1 - C(n-c, k) / C(n, k)    chance that at least one of k runs succeeds
Both estimators are unbiased for k <= n. Suite scores are means over tasks; confidence intervals come from a
bootstrap over tasks, because tasks (not trials) are the unit we sampled.
"""

from __future__ import annotations

import math
import random
import statistics
from collections import defaultdict
from typing import Any


def pass_hat_k(c: int, n: int, k: int) -> float:
    return math.comb(c, k) / math.comb(n, k) if n >= k else float("nan")


def pass_at_k(c: int, n: int, k: int) -> float:
    return 1 - math.comb(n - c, k) / math.comb(n, k) if n >= k else float("nan")


def per_task(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in records:
        t = out.setdefault(r["task"], {"n": 0, "c": 0, "tags": r.get("tags", []), "trials": {}})
        if r["trial"] in t["trials"]:
            continue  # a duplicate line from an interrupted write
        t["trials"][r["trial"]] = r["passed"]
        t["n"] += 1
        t["c"] += bool(r["passed"])
    return out


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def bootstrap_ci(values: list[float], n_boot: int = 2000, seed: int = 0, level: float = 0.95) -> tuple[float, float]:
    if not values:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    m = len(values)
    means = sorted(_mean([values[rng.randrange(m)] for _ in range(m)]) for _ in range(n_boot))
    lo = means[int((1 - level) / 2 * n_boot)]
    hi = means[min(n_boot - 1, int((1 + level) / 2 * n_boot))]
    return lo, hi


def scores(tasks: dict[str, dict[str, Any]], k_max: int | None = None) -> dict[str, Any]:
    ns = [t["n"] for t in tasks.values()]
    if not ns:
        return {"tasks": 0}
    k_max = min(k_max or max(ns), max(ns))
    out: dict[str, Any] = {"tasks": len(tasks), "trials": sum(ns), "min_trials": min(ns)}
    p1 = [t["c"] / t["n"] for t in tasks.values()]
    out["pass@1"] = _mean(p1)
    out["pass@1_ci"] = bootstrap_ci(p1)
    out["pass^k"], out["pass@k"], out["pass^k_ci"] = {}, {}, {}
    for k in range(1, k_max + 1):
        eligible = [t for t in tasks.values() if t["n"] >= k]
        if len(eligible) < len(tasks) * 0.9:  # not enough tasks have k trials yet
            break
        hat = [pass_hat_k(t["c"], t["n"], k) for t in eligible]
        out["pass^k"][k] = _mean(hat)
        out["pass@k"][k] = _mean([pass_at_k(t["c"], t["n"], k) for t in eligible])
        out["pass^k_ci"][k] = bootstrap_ci(hat)
    out["always_pass"] = sum(t["c"] == t["n"] for t in tasks.values())
    out["always_fail"] = sum(t["c"] == 0 for t in tasks.values())
    out["flaky"] = sorted(k for k, t in tasks.items() if 0 < t["c"] < t["n"])
    return out


def summarize(records: list[dict[str, Any]], k_max: int | None = None) -> dict[str, Any]:
    tasks = per_task(records)
    s = scores(tasks, k_max)
    by_tag: dict[str, dict[str, Any]] = defaultdict(dict)
    for tag in sorted({g for t in tasks.values() for g in t["tags"]}):
        by_tag[tag] = scores({k: t for k, t in tasks.items() if tag in t["tags"]}, k_max)
    s["by_tag"] = dict(by_tag)
    graders: dict[str, dict[str, Any]] = {}
    for r in records:
        for g in r["grades"]:
            d = graders.setdefault(g["name"], {"applicable": 0, "passed": 0, "required": g["required"],
                                               "kind": g["kind"], "errors": 0})  # fmt: skip
            if g["passed"] is None:
                d["errors"] += g["reason"].startswith("judge error")
                continue
            d["applicable"] += 1
            d["passed"] += bool(g["passed"])
    for d in graders.values():
        d["rate"] = d["passed"] / d["applicable"] if d["applicable"] else float("nan")
    s["graders"] = graders
    traces = [r["trace"] for r in records]
    secs = sorted(t.get("seconds", 0) for t in traces)
    s["cost_usd"] = round(sum(t.get("cost_usd", 0) for t in traces), 5)
    s["judge_cost_usd"] = round(sum(g.get("cost_usd", 0) for r in records for g in r["grades"]), 5)
    s["tokens"] = sum(t.get("tokens", 0) for t in traces)
    s["cost_per_trial"] = s["cost_usd"] / len(traces) if traces else 0.0
    s["tokens_per_trial"] = s["tokens"] / len(traces) if traces else 0.0
    s["seconds_p50"] = statistics.median(secs) if secs else 0.0
    s["seconds_p95"] = secs[max(0, math.ceil(0.95 * len(secs)) - 1)] if secs else 0.0
    return s
