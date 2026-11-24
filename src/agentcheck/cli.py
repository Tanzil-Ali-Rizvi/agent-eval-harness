"""agentcheck command line.

agentcheck run suites/riya.yaml --trials 4                 # resumable; re-run to continue after a quota stop
agentcheck run suites/riya.yaml --variant weak_model
agentcheck report runs/riya/baseline
agentcheck compare runs/riya/baseline runs/riya/weak_model --gate     # exit 1 on a regression
agentcheck aa runs/riya/baseline                           # A/A check: even vs odd trials of one run
agentcheck calibrate calibration/kcopilot-correct.jsonl --judges qwen3.8-27b,gpt-oss-120b
agentcheck regrade suites/kcopilot.yaml runs/kcopilot/baseline
agentcheck models --ping
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .compare import compare, split_halves, to_markdown
from .judge import JudgeCache
from .report import summary_md, tasks_md, write_reports
from .runner import RunStore, regrade, run_suite
from .suite import Suite

DEFAULT_CACHE = ".agentcheck-cache/judge.jsonl"


def _models():
    from .llm import Models

    return Models()


def _models_or_none(a: argparse.Namespace):
    """No model access is needed for an offline agent graded without judges."""
    try:
        return _models()
    except Exception as e:  # noqa: BLE001
        if getattr(a, "skip_judges", False):
            print(f"(no model access: {e})")
            return None
        raise


def cmd_run(a: argparse.Namespace) -> int:
    suite = Suite.load(a.suite)
    run_dir = Path(a.run_dir or f"runs/{suite.name}/{a.variant or 'baseline'}")
    meta = asyncio.run(
        run_suite(
            suite,
            run_dir,
            a.variant,
            a.trials,
            a.only.split(",") if a.only else None,
            a.tags.split(",") if a.tags else None,
            _models_or_none(a),
            max_new=a.max_new,
            judge_cache=JudgeCache(a.judge_cache),
            skip_judges=a.skip_judges,
        )  # fmt: skip
    )
    s = write_reports(run_dir)
    print(summary_md(meta, s))
    return 0


def cmd_regrade(a: argparse.Namespace) -> int:
    asyncio.run(regrade(Suite.load(a.suite), a.run_dir, _models(), JudgeCache(a.judge_cache)))
    write_reports(a.run_dir)
    return 0


def cmd_report(a: argparse.Namespace) -> int:
    s = write_reports(a.run_dir, a.out, a.name)
    store = RunStore(a.run_dir)
    print(summary_md(store.meta(), s))
    if a.tasks:
        print(tasks_md(store.records()))
    return 0


def _write(cmp: dict, md: str, a: argparse.Namespace) -> None:
    print(md)
    if a.md:
        Path(a.md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.md).write_text(md)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(cmp, indent=1, default=str))


def cmd_compare(a: argparse.Namespace) -> int:
    b, c = RunStore(a.baseline), RunStore(a.candidate)
    cmp = compare(b.records(), c.records(), a.k, a.alpha, a.min_drop)
    names = (b.meta().get("variant", a.baseline), c.meta().get("variant", a.candidate))
    _write(cmp, to_markdown(cmp, *names), a)
    return 1 if a.gate and cmp["regression"] else 0


def cmd_aa(a: argparse.Namespace) -> int:
    even, odd = split_halves(RunStore(a.run_dir).records())
    cmp = compare(even, odd, None, a.alpha, a.min_drop)
    _write(cmp, to_markdown(cmp, "even trials", "odd trials"), a)
    return 1 if a.gate and cmp["regression"] else 0


def cmd_calibrate(a: argparse.Namespace) -> int:
    from .calibrate import calibrate

    res = asyncio.run(calibrate(a.file, a.judges.split(","), _models(), JudgeCache(a.judge_cache), a.out,
                                a.consistency, a.concurrency))  # fmt: skip
    print(Path(a.out, f"calibration_{Path(a.file).stem}.md").read_text())
    return 0 if res else 1


def cmd_models(a: argparse.Namespace) -> int:
    async def go() -> None:
        m = _models()
        for alias, target in sorted(m.aliases.items()):
            status = "ready" if alias in m.available else "no API key"
            line = f"{alias:24s} {target:55s} {status}"
            if a.ping and alias in m.available:
                msgs = [{"role": "user", "content": "Reply with the word OK."}]
                r = await m.get(alias).chat(msgs, max_tokens=300)
                line += f"  ping: {'ok ' + repr(r.content[:20]) if r.ok else r.error[:160]}"
            print(line, flush=True)

    asyncio.run(go())  # one event loop: the gateway's HTTP client is bound to it
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="agentcheck", description="Reliability evals for AI agents.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("run", help="run a suite (resumable)")
    p.add_argument("suite")
    p.add_argument("--variant")
    p.add_argument("--run-dir")
    p.add_argument("--trials", type=int)
    p.add_argument("--only", help="comma-separated task ids")
    p.add_argument("--tags", help="comma-separated tags")
    p.add_argument("--max-new", type=int, help="stop after this many new trials")
    p.add_argument("--skip-judges", action="store_true", help="grade with code only; apply judges later with regrade")
    p.add_argument("--judge-cache", default=DEFAULT_CACHE)
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("regrade", help="re-apply a suite's graders to a stored run")
    p.add_argument("suite")
    p.add_argument("run_dir")
    p.add_argument("--judge-cache", default=DEFAULT_CACHE)
    p.set_defaults(fn=cmd_regrade)

    p = sub.add_parser("report", help="write report.md / report.html for a run")
    p.add_argument("run_dir")
    p.add_argument("--out")
    p.add_argument("--name")
    p.add_argument("--tasks", action="store_true", help="also print the per-task table")
    p.set_defaults(fn=cmd_report)

    for name, fn, helptext in (("compare", cmd_compare, "baseline vs candidate regression test"),
                               ("aa", cmd_aa, "A/A test: even vs odd trials of one run")):  # fmt: skip
        p = sub.add_parser(name, help=helptext)
        if name == "compare":
            p.add_argument("baseline")
            p.add_argument("candidate")
            p.add_argument("--k", type=int)
        else:
            p.add_argument("run_dir")
        p.add_argument("--alpha", type=float, default=0.05)
        p.add_argument("--min-drop", type=float, default=0.05)
        p.add_argument("--gate", action="store_true", help="exit 1 on a regression")
        p.add_argument("--md")
        p.add_argument("--json")
        p.set_defaults(fn=fn)

    p = sub.add_parser("calibrate", help="score judges against labelled items")
    p.add_argument("file")
    p.add_argument("--judges", required=True)
    p.add_argument("--out", default="results")
    p.add_argument("--consistency", type=int, default=0, help="items to judge 3 times for self-agreement")
    p.add_argument("--concurrency", type=int, default=2)
    p.add_argument("--judge-cache", default=DEFAULT_CACHE)
    p.set_defaults(fn=cmd_calibrate)

    p = sub.add_parser("models", help="list model aliases")
    p.add_argument("--ping", action="store_true")
    p.set_defaults(fn=cmd_models)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
