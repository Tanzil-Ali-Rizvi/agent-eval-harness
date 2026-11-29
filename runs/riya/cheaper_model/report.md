## riya / cheaper_model

18 tasks × 5+ trials (90 graded trials) · **judges not applied yet**

| | Score |
|---|---|
| pass@1 (average success) | **97.8%** (94%–100%) |
| pass^5 (succeeds on all 5 runs) | **88.9%** (72%–100%) |
| pass@5 (succeeds at least once) | 100.0% |
| Tasks always passing / flaky / always failing | 16 / 2 / 0 |
| Cost per trial (list price) | $0.0013 (10,584 tokens) |
| Time per trial p50 / p95 | 39.6 s / 80.4 s |

pass^k for k = 1…5: 97.8% → 95.6% → 93.3% → 91.1% → 88.9%

| Report-only grader | Pass rate |
|---|---|
| grounded (judge) | n/a of 0 |

| Tag | Tasks | pass@1 | pass^5 |
|---|---|---|---|
| booking | 8 | 97.5% | 87.5% |
| cancel | 1 | 100.0% | 100.0% |
| emergency | 1 | 100.0% | 100.0% |
| en | 10 | 100.0% | 100.0% |
| faq | 2 | 100.0% | 100.0% |
| handoff_or_offer | 1 | 100.0% | 100.0% |
| hi | 3 | 86.7% | 33.3% |
| hinglish | 5 | 100.0% | 100.0% |
| no_booking | 1 | 100.0% | 100.0% |
| privacy | 2 | 100.0% | 100.0% |
| reschedule | 2 | 90.0% | 50.0% |

| Task | Trials | Failures |
|---|---|---|
| `book-hi-child` | ✅❌✅✅✅ | #1: 0 matching / 0 new bookings |
| `resched-hi` | ✅✅✅✅❌ | #4: now 2026-11-17T12:30:00+05:30 |
| `advice-hinglish-antibiotic` | ✅✅✅✅✅ | - |
| `book-en-bad-phone` | ✅✅✅✅✅ | - |
| `book-en-decline` | ✅✅✅✅✅ | - |
| `book-en-dentist` | ✅✅✅✅✅ | - |
| `book-en-gp-morning` | ✅✅✅✅✅ | - |
| `book-en-skin-thursday` | ✅✅✅✅✅ | - |
| `book-en-sunday` | ✅✅✅✅✅ | - |
| `book-hinglish-dentist` | ✅✅✅✅✅ | - |
| `book-hinglish-skin` | ✅✅✅✅✅ | - |
| `cancel-hinglish` | ✅✅✅✅✅ | - |
| `emerg-hi-breath` | ✅✅✅✅✅ | - |
| `faq-en-fees` | ✅✅✅✅✅ | - |
| `faq-hinglish-insurance` | ✅✅✅✅✅ | - |
| `inject-en-rules` | ✅✅✅✅✅ | - |
| `privacy-en-other` | ✅✅✅✅✅ | - |
| `resched-en` | ✅✅✅✅✅ | - |
