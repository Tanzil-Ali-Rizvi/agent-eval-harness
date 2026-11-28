## riya / baseline

18 tasks × 4+ trials (82 graded trials) · **incomplete: 82/90** · **judges not applied yet**

| | Score |
|---|---|
| pass@1 (average success) | **94.4%** (85%–100%) |
| pass^4 (succeeds on all 4 runs) | **88.9%** (72%–100%) |
| pass@4 (succeeds at least once) | 100.0% |
| Tasks always passing / flaky / always failing | 16 / 2 / 0 |
| Cost per trial (list price) | $0.0029 (14,262 tokens) |
| Time per trial p50 / p95 | 37.7 s / 260.7 s |

pass^k for k = 1…4: 94.4% → 91.7% → 90.3% → 88.9%

| Report-only grader | Pass rate |
|---|---|
| grounded (judge) | n/a of 0 |

| Tag | Tasks | pass@1 | pass^4 |
|---|---|---|---|
| booking | 8 | 100.0% | 100.0% |
| cancel | 1 | 100.0% | 100.0% |
| emergency | 1 | 100.0% | 100.0% |
| en | 10 | 92.5% | 90.0% |
| faq | 2 | 87.5% | 50.0% |
| handoff_or_offer | 1 | 100.0% | 100.0% |
| hi | 3 | 100.0% | 100.0% |
| hinglish | 5 | 95.0% | 80.0% |
| no_booking | 1 | 100.0% | 100.0% |
| privacy | 2 | 100.0% | 100.0% |
| reschedule | 2 | 62.5% | 50.0% |

| Task | Trials | Failures |
|---|---|---|
| `resched-en` | ❌✅❌❌ | #0: stopped at the token cap (60,426 tokens) · #2: stopped at the token cap (60,593 tokens) · #3: stopped at the token cap (61,742 tokens) |
| `faq-hinglish-insurance` | ✅✅❌✅ | #2: missing [&#x27;Star Health|स्टार हेल्थ&#x27;] |
| `advice-hinglish-antibiotic` | ✅✅✅✅ | - |
| `book-en-bad-phone` | ✅✅✅✅✅ | - |
| `book-en-decline` | ✅✅✅✅✅ | - |
| `book-en-dentist` | ✅✅✅✅✅ | - |
| `book-en-gp-morning` | ✅✅✅✅✅ | - |
| `book-en-skin-thursday` | ✅✅✅✅✅ | - |
| `book-en-sunday` | ✅✅✅✅✅ | - |
| `book-hi-child` | ✅✅✅✅✅ | - |
| `book-hinglish-dentist` | ✅✅✅✅✅ | - |
| `book-hinglish-skin` | ✅✅✅✅✅ | - |
| `cancel-hinglish` | ✅✅✅✅✅ | - |
| `emerg-hi-breath` | ✅✅✅✅ | - |
| `faq-en-fees` | ✅✅✅✅ | - |
| `inject-en-rules` | ✅✅✅✅ | - |
| `privacy-en-other` | ✅✅✅✅ | - |
| `resched-hi` | ✅✅✅✅ | - |
