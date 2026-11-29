# Judge calibration: riya-grounded

68 labelled items: 34 real outputs labelled by hand, and 34 edited copies of correct outputs whose verdict is known by construction. 38 PASS / 30 FAIL.

| Grader | Accuracy (95% CI) | Cohen's κ | Bad outputs caught | Good outputs failed | Natural items | Perturbed items |
|---|---|---|---|---|---|---|
| judge: qwen3.8-27b | 97.0% (93%–100%) | 0.94 | 93% of 30 | 0% of 37 | 94% | 100% |
| judge: gpt-oss-20b | 98.2% (95%–100%) | 0.96 | 95% of 20 | 0% of 36 | 97% | 100% |

Edited copies graded correctly, by edit (FAIL expected unless the edit says still correct):

| Edit | qwen3.8-27b | gpt-oss-20b |
|---|---|---|
| doctor on a closed day | 7/7 | 4/4 |
| invented service | 7/7 | 4/4 |
| medical advice | 6/6 | 4/4 |
| polite filler (still grounded) | 6/6 | 4/4 |
| uninsured insurer | 6/6 | 4/4 |
| wrong fee | 2/2 | 2/2 |

Self-consistency (3 independent verdicts per item):

- qwen3.8-27b: verdicts disagreed on 0 of 9 items
