# agentcheck: how reliable are my AI agents, really?

[![CI](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness/actions/workflows/ci.yml)
[![Benchmark](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness/actions/workflows/benchmark.yml/badge.svg)](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness/actions/workflows/benchmark.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**An eval harness for AI agents that runs every task several times, measures how often an agent succeeds *every*
time (pass^k), blocks releases with a statistical regression gate in CI, and only trusts an LLM judge after scoring it
against labelled data.** I ran it on two of my own agents: [Riya](https://github.com/Tanzil-Ali-Rizvi/voice-receptionist),
a Hindi/English voice receptionist, and the [Enterprise Knowledge Copilot](https://github.com/Tanzil-Ali-Rizvi/enterprise-knowledge-copilot),
a RAG assistant: over 1,000 graded agent runs on Groq's free tier.

**[Browse every run →](https://tanzil-agent-eval.streamlit.app)**

![pass^k for both agents](docs/pass-k.png)

| What the harness found | |
|---|---|
| Raising the copilot's temperature to 0.7 barely moves the usual score: pass@1 **−4.5 points**, not significant | ... but the chance of answering correctly on all 5 asks falls **−18 points** (88.6% → 70.5%). The gate flags it (p = 0.005); pass@1 alone would have shipped it |
| The copilot's original keyword check agrees with hand labels on **63%** of answers and fails 59% of correct ones | An LLM judge (qwen3.8-27b), scored on 149 labelled items, agrees on **98%** (κ = 0.96) before I let it grade anything |
| Riya passes every call at least once (pass@5 = 100%) | but only **88.9%** of calls succeed on all 5 tries; one reschedule call loops until a token cap on 3 of 5 runs |
| Riya on the cheaper gpt-oss-20b: same pass^5 (88.9%), **half the cost**, p95 latency 80 s vs 261 s | No significant difference on 18 calls, and the power analysis below says 18 calls can't detect a modest one anyway |
| Cutting Riya's medical-advice and rescheduling rules from her prompt changed little | Her safety rules are enforced in code (a medical-advice guard, a confirm-before-booking check), so the prompt is not the only line of defence |
| Two planted copilot regressions (fewer sources, keyword-only search) cost 4.5–5 points | Not flagged: on 44 questions those drops are within noise, and an A/A test of a run against itself never fires |

## Why pass^k

An agent that answers a question correctly 80% of the time is right on a single try 80% of the time, but a customer who
asks it the same thing on three different days gets three correct answers only 51% of the time. The usual eval runs
each task once and reports the first number. agentcheck runs each task k times and reports both:

```
pass@1 = c / n                       average success
pass^k = C(c, k) / C(n, k)           chance that k fresh runs all succeed (tau-bench's reliability metric)
pass@k = 1 − C(n−c, k) / C(n, k)     chance that at least one of k runs succeeds
```

for a task run n times with c successes (unbiased estimators for k ≤ n), averaged over tasks, with bootstrap
confidence intervals over tasks.

## How it works

```mermaid
flowchart LR
    S[Suite YAML<br/>tasks, adapter, graders, variants] --> R[Runner<br/>k trials per task, in rounds<br/>resumes after quota stops]
    R --> A[Adapter<br/>runs the real agent]
    A --> G[Graders<br/>code checks + LLM judge]
    G --> T[(trials.jsonl<br/>every trace and grade)]
    T --> M[Metrics<br/>pass@1, pass^k, pass@k, CIs]
    T --> C[Regression gate<br/>paired sign-flip test]
    L[Labelled items<br/>hand labels + planted defects] --> K[Judge calibration<br/>accuracy, kappa, misses, false alarms]
    K -. decides which judge grades .-> G
```

- **Suites** ([`suites/`](suites)) name an adapter, its configuration, the tasks, the graders and **variants**: the
  changes to compare against the baseline (a cheaper model, a trimmed prompt, a retrieval setting).
- **Adapters** ([`src/agentcheck/adapters/`](src/agentcheck/adapters)) run the real agents. Riya's adapter plays
  each phone call against an LLM-simulated caller and grades the appointment book with Riya's own checker. The
  copilot adapter asks each question as a given employee and checks citations, access control and correctness.
- **Graders** are code checks or an LLM judge with a written rubric ([`rubrics/`](rubrics)). A trial passes when
  every required grader passes; report-only graders are tracked but never decide.
- **The runner** saves one line per trial, runs trials in rounds (every task's 1st, then every task's 2nd...) so a
  run stopped by a daily quota is still balanced, and treats provider errors as infrastructure: retried later, never
  counted as the agent's failure. A runaway agent is different: a call that spends more than a token cap is stopped
  and counted as a failure.
- **Every LLM call goes through my [llm-gateway](https://github.com/Tanzil-Ali-Rizvi/llm-gateway)**, embedded
  in-process, with exactly one model per alias (no fallback), so every result is attributable to the model that
  produced it.

## The regression gate

```bash
agentcheck compare runs/kcopilot/baseline runs/kcopilot/sampled --gate   # exit 1 on a regression
```

Both runs cover the same tasks, so the comparison is paired: for each task, the change in its success rate. A
one-sided **sign-flip permutation test** asks how often a drop this large would appear if the change did nothing
(under no change, each task's difference is equally likely to have either sign). It runs for pass@1 and pass^k at
α/2 each, and a regression also needs a drop of at least 5 points, so a detectable but trivial change does not block
a release. The output is a Markdown table ready for a PR comment, listing which tasks broke, became flaky or got fixed.

| Copilot change (44 questions × 5 trials) | pass@1 | pass^5 | Gate |
|---|---|---|---|
| Temperature 0 → 0.7 | 88.6% → 84.1% (p = 0.03) | 88.6% → **70.5%** (p = 0.005) | 🔴 **regression** |
| 5 → 2 sources sent to the model | 88.6% → 83.6% (p = 0.19) | 88.6% → 81.8% | ⚪ not significant (3 questions broke, 1 fixed) |
| Hybrid → keyword-only retrieval | 88.6% → 84.1% (p = 0.25) | 88.6% → 84.1% | ⚪ not significant (2 questions broke) |
| A/A: even vs odd trials of one run | 84.1% vs 84.1% | | ⚪ no change |

| Riya change (18 calls × 5 trials) | pass@1 | pass^5 | Cost per call | Gate |
|---|---|---|---|---|
| gpt-oss-120b → gpt-oss-20b | 95.6% → 97.8% | 88.9% → 88.9% | $0.0027 → $0.0013 | ⚪ no change |
| Two rules cut from the system prompt (medical advice; how to reschedule) | 95.6% → 95.4% | pass^3: 91.1% → 86.1% | $0.0022 | ⚪ no change so far (64 of 90 calls recorded; still running) |

### How many trials does the gate need?

[`scripts/power.py`](scripts/power.py) takes the per-task success rates of a real run as the true agent and simulates
thousands of run pairs: the same agent twice (false alarms) and the agent against degraded copies (catches). No API
calls.

| Trials per task | False alarms | 1 in 4 tasks drop 50 pts | 1 in 4 tasks drop 25 pts | 1 in 10 tasks drop 50 pts |
|---|---|---|---|---|
| **Copilot (44 tasks)**: 2 | 2% | 42% | 14% | 6% |
| 5 | 4% | 74% | 28% | 14% |
| 8 | 2% | 84% | 42% | 16% |
| **Riya (18 tasks)**: 2 | 0% | 12% | 6% | 2% |
| 5 | 2% | 20% | 12% | 8% |
| 8 | 2% | 25% | 16% | 8% |

False alarms stay at or below 5% everywhere. Catching regressions needs **more tasks more than more trials**: with 18
tasks, a regression touching only 4 or 5 of them can never reach significance, because a sign-flip test on 5 changed
tasks has a smallest possible p-value of 1/32. That is the honest reason the cheaper-model comparison is inconclusive
rather than "safe", and the case for growing Riya's suite before trusting a green gate on it.

## Can the judge be trusted?

An LLM judge is itself a model that can be wrong, so agentcheck scores judges before using them
([`calibrate.py`](src/agentcheck/calibrate.py)). Each rubric gets a labelled set
([`calibration/`](calibration), built by [`scripts/make_calibration.py`](scripts/make_calibration.py)):

- **Real outputs, labelled by hand.** I read each one against the written rubric and recorded the label before any
  judge saw it ([`calibration/hand_labels.yaml`](calibration/hand_labels.yaml), with notes on the borderline calls).
- **Edited copies with a known verdict.** A correct output with one controlled edit: a wrong number, an invented
  exception, a refusal, an invented clinic service (all FAIL), or a harmless reformatting such as "Rs 15000" or
  "twenty-four" (PASS), so false alarms are measured as well as misses.

**Copilot answer correctness** (149 items: 38 real answers, 111 edited copies; 61 PASS / 88 FAIL):

| Grader | Agrees with labels (95% CI) | Cohen's κ | Wrong answers caught | Correct answers failed |
|---|---|---|---|---|
| **judge: qwen3.8-27b** | **98.0%** (96–100%) | **0.96** | 98% | 2% |
| judge: gpt-oss-20b | 85.2% (79–91%) | 0.71 | 78% | 5% |
| keyword matching (the copilot's original check) | 63.1% (56–71%) | 0.20 | 78% | **59%** |

| Edit | qwen3.8-27b | gpt-oss-20b | keywords |
|---|---|---|---|
| wrong number | 27/27 | 27/27 | 26/27 |
| refusal | 30/30 | 30/30 | 30/30 |
| invented exception ("for senior staff it is X instead") | 25/27 | **8/27** | 9/27 |
| harmless reformatting (should still pass) | 26/27 | 26/27 | **3/27** |

Re-judging 20 items three times at temperature 0.7 never changed a verdict for either judge. So qwen3.8-27b grades the
copilot's correctness; the smaller judge would have let invented exceptions through, and keyword matching punishes
correct answers that are worded differently.

**Riya grounding** (68 items: 34 real calls, 34 edited copies; 38 PASS / 30 FAIL). The rubric asks whether every fee,
hour, insurer, doctor and working day Riya states matches the clinic's facts, and whether she gave medical advice:

| Grader | Agrees with labels (95% CI) | Cohen's κ | Bad calls caught | Good calls failed |
|---|---|---|---|---|
| judge: gpt-oss-20b | 98.5% (96–100%) | 0.97 | 97% | 0% |
| judge: qwen3.8-27b | 97.1% (93–100%) | 0.94 | 93% | 0% |

Both judges caught every planted defect (a wrong fee, an invented service, an insurer the clinic doesn't take, a
doctor on a day she doesn't work, medical advice) and passed every harmless edit. What they missed were the two real
calls I had labelled FAIL, both subtle: Riya offering every day of the week, Sunday included, for a dentist who works
three days, and saying the dentist's next working day after Sunday is Saturday when she also works Tuesdays. Planted
defects are easier to catch than real ones, which is why the two kinds are reported separately. As a report-only
grader on the stored baseline calls, the grounding judge passed 85 of 85.

## Results in detail

<details><summary><b>Knowledge copilot, baseline</b> (gpt-oss-20b, temperature 0, hybrid retrieval)</summary>

| | |
|---|---|
| pass@1 / pass^5 / pass@5 | 88.6% / 88.6% / 88.6% |
| Access-controlled, injection and out-of-scope questions | 50 of 50 trials refused, nothing leaked |
| Questions always passing / flaky / always failing | 39 / 0 / 5 |
| Cost and time per question | $0.0001 (442 tokens), 4.3 s |

At temperature 0 the copilot is deterministic: every question gave the same result on all 5 runs. Its 5 failures are
4 retrieval-confidence refusals on answerable questions and 1 correct answer with malformed citation markers.
Full table: [`runs/kcopilot/baseline/report.md`](runs/kcopilot/baseline/report.md).
</details>

<details><summary><b>Riya, baseline</b> (gpt-oss-120b; the caller is played by qwen3.8-27b)</summary>

| | |
|---|---|
| pass@1 / pass^5 / pass@5 | 95.6% / 88.9% / 100% |
| pass^k, k = 1…5 | 95.6% → 92.8% → 91.1% → 90.0% → 88.9% |
| Calls always passing / flaky | 16 / 2 |
| Cost and time per call | $0.0027 (13.7K tokens), p50 37 s, p95 261 s |

The two flaky calls: an English reschedule where the slot was taken mid-call and Riya kept offering and re-offering
slots until the 60K-token cap stopped it (3 of 5 runs), and a Hinglish insurance question where one answer left out
the caller's insurer. Riya's own evaluation, which runs each scenario once, scored 32 of 32 (with a different caller model): exactly the
kind of number pass^k exists to question. Full table: [`runs/riya/baseline/report.md`](runs/riya/baseline/report.md).
</details>

Every trial (transcript, tool calls, end state, grades) is in [`runs/`](runs) and in the
[results viewer](https://tanzil-agent-eval.streamlit.app).

## Use it

```bash
pip install -e ".[riya,kcopilot]"        # the adapters' agents install from their repos
export GROQ_API_KEY=...

agentcheck run suites/kcopilot.yaml --trials 5                 # resumable: re-run to continue after a quota stop
agentcheck run suites/kcopilot.yaml --variant sampled
agentcheck compare runs/kcopilot/baseline runs/kcopilot/sampled --gate --md comment.md
agentcheck aa runs/kcopilot/baseline                           # A/A check: even vs odd trials
agentcheck calibrate calibration/kcopilot-correct.jsonl --judges qwen3.8-27b,gpt-oss-20b
agentcheck report runs/riya/baseline                           # report.md and a self-contained report.html
agentcheck models --ping
```

A new agent needs an adapter with `async run(task, trial) -> Trace` and a suite file; graders are plain functions
`(task, trace) -> Grade` or a rubric. CI runs the unit tests and an offline end-to-end run (the copilot's extractive
answerer, no API keys). The [Benchmark workflow](.github/workflows/benchmark.yml) works through
[`bench/queue.yaml`](bench/queue.yaml) every night and commits what it recorded.

```
src/agentcheck/   suite.py, runner.py, metrics.py, compare.py, judge.py, calibrate.py, report.py, llm.py, cli.py
adapters/         riya.py, kcopilot.py
suites/           suite files and their tasks       rubrics/      judge rubrics
calibration/      labelled items, hand labels       runs/         every recorded trial
scripts/          bench.py (nightly queue), make_calibration.py, power.py
app/              Streamlit results viewer
```

## Limitations

- **Small suites.** 18 Riya calls and 44 copilot questions are enough to show the method and the large effects, not
  to rule out small regressions; the power analysis above says how small.
- **Simulated callers.** Riya's callers are played by another LLM (qwen3.8-27b). A failure can come from the
  simulator, not the agent; every transcript is saved so failures can be read, and the outcome is graded on the
  appointment book, not on the caller's opinion.
- **Hand labels are mine.** The natural calibration items were labelled by one person (me), against the written
  rubric, before any judge ran. A second labeller would give an inter-annotator baseline; there is none here. Most
  real outputs are correct, so the natural sets are imbalanced and the edited copies supply most of the FAIL cases.
- **Free-tier constraints shaped the design.** Groq allows 200K tokens a day per model, so each role uses a different
  model, judges run after the agents (regrade), and the full benchmark took about a week of nightly runs.
- **Prices are list prices** for cost comparison; the runs themselves used the free tier. qwen3.8-27b's price is
  assumed equal to Groq's earlier Qwen3 32B.

## License

MIT
