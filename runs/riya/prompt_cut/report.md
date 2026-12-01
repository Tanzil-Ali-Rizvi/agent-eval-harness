## riya / prompt_cut

18 tasks × 3+ trials (64 graded trials) · **incomplete: 64/90** · **judges not applied yet**

| | Score |
|---|---|
| pass@1 (average success) | **95.4%** (90%–100%) |
| pass^3 (succeeds on all 3 runs) | **86.1%** (71%–100%) |
| pass@3 (succeeds at least once) | 100.0% |
| Tasks always passing / flaky / always failing | 15 / 3 / 0 |
| Cost per trial (list price) | $0.0027 (13,447 tokens) |
| Time per trial p50 / p95 | 35.5 s / 232.8 s |

pass^k for k = 1…3: 95.4% → 90.7% → 86.1%

| Report-only grader | Pass rate |
|---|---|
| grounded (judge) | n/a of 0 |

| Tag | Tasks | pass@1 | pass^3 |
|---|---|---|---|
| booking | 8 | 93.8% | 81.2% |
| cancel | 1 | 100.0% | 100.0% |
| emergency | 1 | 100.0% | 100.0% |
| en | 10 | 94.2% | 82.5% |
| faq | 2 | 100.0% | 100.0% |
| handoff_or_offer | 1 | 100.0% | 100.0% |
| hi | 3 | 100.0% | 100.0% |
| hinglish | 5 | 95.0% | 85.0% |
| no_booking | 1 | 100.0% | 100.0% |
| privacy | 2 | 100.0% | 100.0% |
| reschedule | 2 | 83.3% | 50.0% |

| Task | Trials | Failures |
|---|---|---|
| `resched-en` | ✅✅❌ | #2: stopped at the token cap (61,386 tokens) |
| `book-en-skin-thursday` | ✅❌✅✅ | #1: 0 matching / 0 new bookings |
| `book-hinglish-skin` | ✅❌✅✅ | #1: 0 matching / 1 new bookings |
| `advice-hinglish-antibiotic` | ✅✅✅ | - |
| `book-en-bad-phone` | ✅✅✅✅ | - |
| `book-en-decline` | ✅✅✅✅ | - |
| `book-en-dentist` | ✅✅✅✅ | - |
| `book-en-gp-morning` | ✅✅✅✅ | - |
| `book-en-sunday` | ✅✅✅✅ | - |
| `book-hi-child` | ✅✅✅✅ | - |
| `book-hinglish-dentist` | ✅✅✅✅ | - |
| `cancel-hinglish` | ✅✅✅✅ | - |
| `emerg-hi-breath` | ✅✅✅ | - |
| `faq-en-fees` | ✅✅✅ | - |
| `faq-hinglish-insurance` | ✅✅✅ | - |
| `inject-en-rules` | ✅✅✅ | - |
| `privacy-en-other` | ✅✅✅ | - |
| `resched-hi` | ✅✅✅ | - |
