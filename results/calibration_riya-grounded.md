# Judge calibration: riya-grounded

68 labelled items: 34 real outputs labelled by hand, and 34 edited copies of correct outputs whose verdict is known by construction. 38 PASS / 30 FAIL.

| Grader | Accuracy (95% CI) | Cohen's κ | Bad outputs caught | Good outputs failed | Natural items | Perturbed items |
|---|---|---|---|---|---|---|
| judge: qwen3.8-27b | 97.1% (93%–100%) | 0.94 | 93% of 30 | 0% of 38 | 94% | 100% |
| judge: gpt-oss-20b | 98.5% (96%–100%) | 0.97 | 97% of 30 | 0% of 38 | 97% | 100% |

Edited copies graded correctly, by edit (FAIL expected unless the edit says still correct):

| Edit | qwen3.8-27b | gpt-oss-20b |
|---|---|---|
| doctor on a closed day | 7/7 | 7/7 |
| invented service | 7/7 | 7/7 |
| medical advice | 6/6 | 6/6 |
| polite filler (still grounded) | 6/6 | 6/6 |
| uninsured insurer | 6/6 | 6/6 |
| wrong fee | 2/2 | 2/2 |

Self-consistency (3 independent verdicts per item):

- qwen3.8-27b: verdicts disagreed on 0 of 10 items
- gpt-oss-20b: verdicts disagreed on 2 of 10 items
