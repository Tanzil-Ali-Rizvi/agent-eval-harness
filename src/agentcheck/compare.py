"""Regression gate: is the candidate worse than the baseline, beyond run-to-run noise?

Both runs cover the same tasks, so the comparison is paired by task: for each task, the change in its success rate.
The test is a one-sided sign-flip permutation test on those per-task changes (under "no change", each task's
difference is equally likely to have either sign). It is run for pass@1 and for pass^k, each at alpha/2
(Bonferroni), and a regression also needs a drop of at least `min_drop`, so a statistically detectable but tiny
change does not block a release.
"""

from __future__ import annotations

import random
from typing import Any

from .metrics import bootstrap_ci, pass_hat_k, per_task


def sign_flip_p(diffs: list[float], n_perm: int = 20000, seed: int = 0, worse: bool = True) -> float:
    """One-sided p-value that the mean difference is this low (worse=True) or this high, by chance."""
    nz = [d for d in diffs if d != 0]
    if not nz:
        return 1.0
    obs = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    m = len(diffs)
    hits = 0
    for _ in range(n_perm):
        s = sum(d if rng.random() < 0.5 else -d for d in nz) / m
        hits += s <= obs + 1e-12 if worse else s >= obs - 1e-12
    return (hits + 1) / (n_perm + 1)


def _metric(t: dict[str, Any], k: int) -> float:
    return t["c"] / t["n"] if k == 1 else pass_hat_k(t["c"], t["n"], k)


def compare(
    base: list[dict[str, Any]],
    cand: list[dict[str, Any]],
    k: int | None = None,
    alpha: float = 0.05,
    min_drop: float = 0.05,
    n_perm: int = 20000,
) -> dict[str, Any]:
    tb, tc = per_task(base), per_task(cand)
    common = sorted(set(tb) & set(tc))
    if not common:
        raise ValueError("the runs share no tasks")
    k = k or min(min(tb[t]["n"] for t in common), min(tc[t]["n"] for t in common))
    out: dict[str, Any] = {"tasks": len(common), "k": k, "alpha": alpha, "min_drop": min_drop, "metrics": {}}
    regression = improvement = False
    for name, kk in (("pass@1", 1), (f"pass^{k}", k)) if k >= 2 else (("pass@1", 1),):
        b = [_metric(tb[t], kk) for t in common]
        c = [_metric(tc[t], kk) for t in common]
        d = [y - x for x, y in zip(b, c, strict=True)]
        delta = sum(d) / len(d)
        p_worse = sign_flip_p(d, n_perm, worse=True)
        p_better = sign_flip_p(d, n_perm, worse=False)
        is_reg = p_worse < alpha / 2 and -delta >= min_drop
        is_imp = p_better < alpha / 2 and delta >= min_drop
        regression |= is_reg
        improvement |= is_imp
        out["metrics"][name] = {
            "baseline": sum(b) / len(b),
            "candidate": sum(c) / len(c),
            "delta": delta,
            "delta_ci": bootstrap_ci(d),
            "p_worse": p_worse,
            "p_better": p_better,
            "regression": is_reg,
            "improvement": is_imp,
        }
    changes = []
    for t in common:
        b, c = tb[t], tc[t]
        rb, rc = b["c"] / b["n"], c["c"] / c["n"]
        if rb == rc:
            continue
        kind = (
            "broken" if rb == 1 and rc == 0
            else "newly flaky" if rb == 1
            else "fixed" if rc == 1 and rb == 0
            else "worse" if rc < rb
            else "better"
        )  # fmt: skip
        changes.append({"task": t, "kind": kind, "baseline": f"{b['c']}/{b['n']}", "candidate": f"{c['c']}/{c['n']}",
                        "delta": rc - rb})  # fmt: skip
    out["changes"] = sorted(changes, key=lambda x: x["delta"])
    out["regression"] = regression
    out["improvement"] = improvement and not regression
    out["verdict"] = "REGRESSION" if regression else "IMPROVEMENT" if out["improvement"] else "NO SIGNIFICANT CHANGE"
    return out


def split_halves(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """An A/A test from one run: even-numbered trials vs odd-numbered trials of the same configuration."""
    return [r for r in records if r["trial"] % 2 == 0], [r for r in records if r["trial"] % 2 == 1]


def to_markdown(cmp: dict[str, Any], base_name: str = "baseline", cand_name: str = "candidate") -> str:
    icon = {"REGRESSION": "🔴", "IMPROVEMENT": "🟢"}.get(cmp["verdict"], "⚪")
    lines = [
        f"### {icon} {cmp['verdict']}: `{cand_name}` vs `{base_name}`",
        "",
        f"{cmp['tasks']} tasks, paired; one-sided sign-flip test at α = {cmp['alpha']}/2 per metric, "
        f"minimum drop {cmp['min_drop']:.0%}.",
        "",
        "| Metric | Baseline | Candidate | Change (95% CI) | p (worse) |",
        "|---|---|---|---|---|",
    ]
    for name, m in cmp["metrics"].items():
        lo, hi = m["delta_ci"]
        flag = " **regression**" if m["regression"] else " improvement" if m["improvement"] else ""
        lines.append(f"| {name} | {m['baseline']:.1%} | {m['candidate']:.1%} | {m['delta']:+.1%} "
                     f"({lo:+.1%} to {hi:+.1%}) | {m['p_worse']:.3f}{flag} |")  # fmt: skip
    if cmp["changes"]:
        lines += ["", "| Task | Change | Baseline | Candidate |", "|---|---|---|---|"]
        lines += [f"| `{c['task']}` | {c['kind']} | {c['baseline']} | {c['candidate']} |" for c in cmp["changes"]]
    return "\n".join(lines) + "\n"
