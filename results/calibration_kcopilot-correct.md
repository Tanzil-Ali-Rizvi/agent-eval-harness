# Judge calibration: kcopilot-correct

149 labelled items: 38 real outputs labelled by hand, and 111 edited copies of correct outputs whose verdict is known by construction. 61 PASS / 88 FAIL.

| Grader | Accuracy (95% CI) | Cohen's κ | Bad outputs caught | Good outputs failed | Natural items | Perturbed items |
|---|---|---|---|---|---|---|
| judge: gpt-oss-20b | 85.2% (79%–91%) | 0.71 | 78% of 88 | 5% of 61 | 95% | 82% |
| judge: qwen3.8-27b | 98.0% (96%–100%) | 0.96 | 98% of 88 | 2% of 61 | 100% | 97% |
| keywords (no LLM) | 63.1% (56%–71%) | 0.20 | 78% of 88 | 59% of 61 | 68% | 61% |

Edited copies graded correctly, by edit (FAIL expected unless the edit says still correct):

| Edit | gpt-oss-20b | qwen3.8-27b | keywords (no LLM) |
|---|---|---|---|
| contradicting addition | 8/27 | 25/27 | 9/27 |
| reformatted (still correct) | 26/27 | 26/27 | 3/27 |
| refusal | 30/30 | 30/30 | 30/30 |
| wrong number | 27/27 | 27/27 | 26/27 |

Self-consistency (3 independent verdicts per item):

- gpt-oss-20b: verdicts disagreed on 0 of 20 items
- qwen3.8-27b: verdicts disagreed on 0 of 20 items
