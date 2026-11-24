"""How many trials does the gate need? A simulation grounded in a real run.

Takes the per-task success rates observed in a run as the "true" agent, then simulates pairs of runs with k trials
per task: (a) the same agent twice, to measure false alarms, and (b) the agent vs a degraded copy in which a share
of tasks gets worse, to measure how often the gate catches it. No API calls.

    python scripts/power.py runs/riya/baseline --out results/power_riya.md
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agentcheck.compare import compare  # noqa: E402
from agentcheck.metrics import per_task  # noqa: E402
from agentcheck.runner import RunStore  # noqa: E402


def simulate(p: dict[str, float], k: int, rng: random.Random) -> list[dict]:
    return [{"task": t, "trial": i, "passed": rng.random() < q, "tags": [], "grades": [], "trace": {}}
            for t, q in p.items() for i in range(k)]  # fmt: skip


def degrade(p: dict[str, float], share: float, drop: float, rng: random.Random) -> dict[str, float]:
    """`share` of the tasks (chosen at random) lose `drop` of their success probability."""
    hit = set(rng.sample(sorted(p), max(1, round(share * len(p)))))
    return {t: max(0.0, q - drop) if t in hit else q for t, q in p.items()}


def rates(p: dict[str, float], ks: list[int], scenarios: list[tuple[str, float, float]], sims: int) -> list[dict]:
    rng = random.Random(11)
    rows = []
    for k in ks:
        row = {"k": k}
        for name, share, drop in scenarios:
            hits = 0
            for _ in range(sims):
                cand = degrade(p, share, drop, rng) if share else p
                hits += compare(simulate(p, k, rng), simulate(cand, k, rng), n_perm=1000)["regression"]
            row[name] = hits / sims
        rows.append(row)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--out")
    a = ap.parse_args()
    tasks = per_task(RunStore(a.run_dir).records())
    # Shrink observed rates slightly toward 0.5 so a task never seen failing still has some chance to fail.
    p = {t: (v["c"] + 0.5) / (v["n"] + 1) for t, v in tasks.items()}
    scenarios = [("same agent (false alarm)", 0.0, 0.0), ("1 in 4 tasks drop 50 pts", 0.25, 0.5),
                 ("1 in 4 tasks drop 25 pts", 0.25, 0.25), ("1 in 10 tasks drop 50 pts", 0.10, 0.5)]  # fmt: skip
    rows = rates(p, [2, 3, 5, 8], scenarios, a.sims)
    lines = [
        f"# How often the gate fires, by trials per task ({len(p)} tasks, rates from `{a.run_dir}`)",
        "",
        f"{a.sims} simulated pairs of runs per cell. The first column should stay near or below 5%; the others are "
        "the chance a real regression of that size is caught.",
        "",
        "| Trials per task | " + " | ".join(n for n, *_ in scenarios) + " |",
        "|---|" + "---|" * len(scenarios),
    ]
    for r in rows:
        lines.append(f"| {r['k']} | " + " | ".join(f"{r[n]:.0%}" for n, *_ in scenarios) + " |")
    md = "\n".join(lines) + "\n"
    print(md)
    if a.out:
        Path(a.out).write_text(md)


if __name__ == "__main__":
    main()
