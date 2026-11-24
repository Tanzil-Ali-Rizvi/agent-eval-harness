"""Works through bench/queue.yaml: runs, regrades and calibrations, each resumable.

Every job continues where it stopped last time. A job that hits a model's daily quota stops; the next job (usually on
a different model, with its own allowance) still runs. The nightly workflow commits whatever was recorded, so the
queue finishes over several nights on free tiers.

    python scripts/bench.py                 # the whole queue
    python scripts/bench.py kcopilot:baseline riya:baseline
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import yaml

from agentcheck.calibrate import calibrate
from agentcheck.judge import JudgeCache
from agentcheck.llm import Models
from agentcheck.report import write_reports
from agentcheck.runner import RunStore, regrade, run_suite
from agentcheck.suite import Suite

ROOT = Path(__file__).resolve().parents[1]
CACHE = JudgeCache(ROOT / ".agentcheck-cache" / "judge.jsonl")


async def main(selected: list[str]) -> None:
    queue = yaml.safe_load((ROOT / "bench" / "queue.yaml").read_text())
    models = Models()
    for job in queue:
        name = job.get("name") or f"{job.get('suite')}:{job.get('variant', 'baseline')}"
        if selected and name not in selected:
            continue
        print(f"\n=== {name}", flush=True)
        try:
            if "calibrate" in job:
                await calibrate(ROOT / job["calibrate"], job["judges"], models, CACHE, ROOT / "results",
                                job.get("consistency", 0), job.get("concurrency", 2))  # fmt: skip
                continue
            suite = Suite.load(ROOT / "suites" / f"{job['suite']}.yaml")
            run_dir = ROOT / "runs" / job["suite"] / job.get("variant", "baseline")
            if job.get("regrade"):
                if RunStore(run_dir).records():
                    await regrade(suite, run_dir, models, CACHE)
            else:
                await run_suite(suite, run_dir, job.get("variant"), job.get("trials"), models=models,
                                judge_cache=CACHE, skip_judges=job.get("skip_judges", False),
                                max_new=job.get("max_new"))  # fmt: skip
            if RunStore(run_dir).records():
                write_reports(run_dir)
        except Exception as e:  # noqa: BLE001  (one broken job must not stop the rest of the queue)
            print(f"{name} failed: {type(e).__name__}: {e}", flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
