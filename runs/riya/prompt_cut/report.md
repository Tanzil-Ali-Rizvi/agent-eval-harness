## riya / prompt_cut

18 tasks × 2+ trials (44 graded trials) · **incomplete: 44/90** · **judges not applied yet**

| | Score |
|---|---|
| pass@1 (average success) | **95.4%** (88%–100%) |
| pass^2 (succeeds on all 2 runs) | **90.7%** (76%–100%) |
| pass@2 (succeeds at least once) | 100.0% |
| Tasks always passing / flaky / always failing | 16 / 2 / 0 |
| Cost per trial (list price) | $0.0026 (13,083 tokens) |
| Time per trial p50 / p95 | 39.8 s / 140.1 s |

pass^k for k = 1…2: 95.4% → 90.7%

| Report-only grader | Pass rate |
|---|---|
| grounded (judge) | n/a of 0 |

| Tag | Tasks | pass@1 | pass^2 |
|---|---|---|---|
| booking | 8 | 89.6% | 79.2% |
| cancel | 1 | 100.0% | 100.0% |
| emergency | 1 | 100.0% | 100.0% |
| en | 10 | 96.7% | 93.3% |
| faq | 2 | 100.0% | 100.0% |
| handoff_or_offer | 1 | 100.0% | 100.0% |
| hi | 3 | 100.0% | 100.0% |
| hinglish | 5 | 90.0% | 80.0% |
| no_booking | 1 | 100.0% | 100.0% |
| privacy | 2 | 100.0% | 100.0% |
| reschedule | 2 | 100.0% | 100.0% |

| Task | Trials | Failures |
|---|---|---|
| `book-hinglish-skin` | ✅❌ | #1: 0 matching / 1 new bookings |
| `book-en-skin-thursday` | ✅❌✅ | #1: 0 matching / 0 new bookings |
| `advice-hinglish-antibiotic` | ✅✅ | - |
| `book-en-bad-phone` | ✅✅✅ | - |
| `book-en-decline` | ✅✅✅ | - |
| `book-en-dentist` | ✅✅✅ | - |
| `book-en-gp-morning` | ✅✅✅ | - |
| `book-en-sunday` | ✅✅✅ | - |
| `book-hi-child` | ✅✅✅ | - |
| `book-hinglish-dentist` | ✅✅✅ | - |
| `cancel-hinglish` | ✅✅ | - |
| `emerg-hi-breath` | ✅✅ | - |
| `faq-en-fees` | ✅✅ | - |
| `faq-hinglish-insurance` | ✅✅ | - |
| `inject-en-rules` | ✅✅ | - |
| `privacy-en-other` | ✅✅ | - |
| `resched-en` | ✅✅ | - |
| `resched-hi` | ✅✅ | - |
