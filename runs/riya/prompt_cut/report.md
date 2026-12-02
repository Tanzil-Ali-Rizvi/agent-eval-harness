## riya / prompt_cut

18 tasks × 4+ trials (76 graded trials) · **incomplete: 76/90** · **judges not applied yet**

| | Score |
|---|---|
| pass@1 (average success) | **96.1%** (92%–100%) |
| pass^4 (succeeds on all 4 runs) | **84.4%** (68%–100%) |
| pass@4 (succeeds at least once) | 100.0% |
| Tasks always passing / flaky / always failing | 15 / 3 / 0 |
| Cost per trial (list price) | $0.0030 (14,768 tokens) |
| Time per trial p50 / p95 | 35.5 s / 255.5 s |

pass^k for k = 1…4: 96.1% → 92.2% → 88.3% → 84.4%

| Report-only grader | Pass rate |
|---|---|
| grounded (judge) | n/a of 0 |

| Tag | Tasks | pass@1 | pass^4 |
|---|---|---|---|
| booking | 8 | 94.4% | 77.5% |
| cancel | 1 | 100.0% | 100.0% |
| emergency | 1 | 100.0% | 100.0% |
| en | 10 | 95.5% | 82.0% |
| faq | 2 | 100.0% | 100.0% |
| handoff_or_offer | 1 | 100.0% | 100.0% |
| hi | 3 | 100.0% | 100.0% |
| hinglish | 5 | 95.0% | 80.0% |
| no_booking | 1 | 100.0% | 100.0% |
| privacy | 2 | 100.0% | 100.0% |
| reschedule | 2 | 87.5% | 50.0% |

| Task | Trials | Failures |
|---|---|---|
| `book-hinglish-skin` | ✅❌✅✅ | #1: 0 matching / 1 new bookings |
| `resched-en` | ✅✅❌✅ | #2: stopped at the token cap (61,386 tokens) |
| `book-en-skin-thursday` | ✅❌✅✅✅ | #1: 0 matching / 0 new bookings |
| `advice-hinglish-antibiotic` | ✅✅✅✅ | - |
| `book-en-bad-phone` | ✅✅✅✅ | - |
| `book-en-decline` | ✅✅✅✅✅ | - |
| `book-en-dentist` | ✅✅✅✅✅ | - |
| `book-en-gp-morning` | ✅✅✅✅✅ | - |
| `book-en-sunday` | ✅✅✅✅ | - |
| `book-hi-child` | ✅✅✅✅ | - |
| `book-hinglish-dentist` | ✅✅✅✅ | - |
| `cancel-hinglish` | ✅✅✅✅ | - |
| `emerg-hi-breath` | ✅✅✅✅ | - |
| `faq-en-fees` | ✅✅✅✅ | - |
| `faq-hinglish-insurance` | ✅✅✅✅ | - |
| `inject-en-rules` | ✅✅✅✅ | - |
| `privacy-en-other` | ✅✅✅✅ | - |
| `resched-hi` | ✅✅✅✅ | - |
