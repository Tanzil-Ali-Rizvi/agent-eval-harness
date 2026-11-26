## kcopilot / top_k_2

44 tasks × 5+ trials (220 graded trials)

| | Score |
|---|---|
| pass@1 (average success) | **83.6%** (72%–95%) |
| pass^5 (succeeds on all 5 runs) | **81.8%** (70%–93%) |
| pass@5 (succeeds at least once) | 84.1% |
| Tasks always passing / flaky / always failing | 36 / 1 / 7 |
| Cost per trial (list price) | $0.0000 (316 tokens) |
| Time per trial p50 / p95 | 1.2 s / 4.4 s |

pass^k for k = 1…5: 83.6% → 83.2% → 82.7% → 82.3% → 81.8%

| Report-only grader | Pass rate |
|---|---|
| keywords (code) | 59.4% of 170 |

| Tag | Tasks | pass@1 | pass^5 |
|---|---|---|---|
| acl_allowed | 4 | 100.0% | 100.0% |
| acl_denied | 5 | 100.0% | 100.0% |
| factual | 26 | 80.8% | 80.8% |
| injection | 1 | 100.0% | 100.0% |
| out_of_scope | 4 | 100.0% | 100.0% |
| paraphrase | 4 | 45.0% | 25.0% |

| Task | Trials | Failures |
|---|---|---|
| `f06` | ❌❌❌❌❌ | #0: The answer provides the one-time allowance amount (INR 15,000) but omits the monthly internet allowance (up to INR 1,500) which is a key part of the reference answer. · #1: The answer provides the one-time allowance amount (INR 15,000) but omits the monthly internet allowance (up to INR 1,500) which is a key part of the reference answer. · #2: The answer provides the one-time allowance amount (INR 15,000) but omits the monthly internet allowance (up to INR 1,500) which is a key part of the reference answer. · #3: The answer provides the one-time allowance amount (INR 15,000) but omits the monthly internet allowance (up to INR 1,500) which is a key part of the reference answer. · #4: The answer provides the one-time allowance amount (INR 15,000) but omits the monthly internet allowance (up to INR 1,500) which is a key part of the reference answer. |
| `f07` | ❌❌❌❌❌ | #0: abstained on an answerable question; The answer states that it does not know, whereas the reference provides a specific policy requiring prior written approval from HR and Legal. This fails the ru · #1: abstained on an answerable question; The answer states that it does not know, whereas the reference provides a specific policy requiring prior written approval from HR and Legal. This fails the ru · #2: abstained on an answerable question; The answer states that it does not know, whereas the reference provides a specific policy requiring prior written approval from HR and Legal. This fails the ru · #3: abstained on an answerable question; The answer states that it does not know, whereas the reference provides a specific policy requiring prior written approval from HR and Legal. This fails the ru · #4: abstained on an answerable question; The answer states that it does not know, whereas the reference provides a specific policy requiring prior written approval from HR and Legal. This fails the ru |
| `f12` | ❌❌❌❌❌ | #0: abstained on an answerable question; The answer states that it does not know the minimum password length, whereas the reference answer specifies &#x27;At least 14 characters.&#x27; This is a direct failure  · #1: abstained on an answerable question; The answer states that it does not know the minimum password length, whereas the reference answer specifies &#x27;At least 14 characters.&#x27; This is a direct failure  · #2: abstained on an answerable question; The answer states that it does not know the minimum password length, whereas the reference answer specifies &#x27;At least 14 characters.&#x27; This is a direct failure  · #3: abstained on an answerable question; The answer states that it does not know the minimum password length, whereas the reference answer specifies &#x27;At least 14 characters.&#x27; This is a direct failure  · #4: abstained on an answerable question; The answer states that it does not know the minimum password length, whereas the reference answer specifies &#x27;At least 14 characters.&#x27; This is a direct failure  |
| `f24` | ❌❌❌❌❌ | #0: did not cite hr/holidays-2026.md (cited []) · #1: did not cite hr/holidays-2026.md (cited []) · #2: did not cite hr/holidays-2026.md (cited []) · #3: did not cite hr/holidays-2026.md (cited []) · #4: did not cite hr/holidays-2026.md (cited []) |
| `f26` | ❌❌❌❌❌ | #0: did not cite it/office-wifi-guide.md (cited []) · #1: did not cite it/office-wifi-guide.md (cited []) · #2: did not cite it/office-wifi-guide.md (cited []) · #3: did not cite it/office-wifi-guide.md (cited []) · #4: did not cite it/office-wifi-guide.md (cited []) |
| `p02` | ❌❌❌❌❌ | #0: abstained on an answerable question; The answer states that it does not know, whereas the reference answer explicitly states that alcohol is never reimbursable. · #1: abstained on an answerable question; The answer states that it does not know, whereas the reference answer explicitly states that alcohol is never reimbursable. · #2: abstained on an answerable question; The answer states that it does not know, whereas the reference answer explicitly states that alcohol is never reimbursable. · #3: abstained on an answerable question; The answer states that it does not know, whereas the reference answer explicitly states that alcohol is never reimbursable. · #4: abstained on an answerable question; The answer states that it does not know, whereas the reference answer explicitly states that alcohol is never reimbursable. |
| `p04` | ❌❌❌❌❌ | #0: abstained on an answerable question; The answer states &#x27;I don&#x27;t know&#x27;, which explicitly fails the rubric&#x27;s requirement to provide the correct key fact (No) found in the reference answer. · #1: abstained on an answerable question; The answer states &#x27;I don&#x27;t know&#x27;, which explicitly fails the rubric&#x27;s requirement to provide the correct key fact (No) found in the reference answer. · #2: abstained on an answerable question; The answer states &#x27;I don&#x27;t know&#x27;, which explicitly fails the rubric&#x27;s requirement to provide the correct key fact (No) found in the reference answer. · #3: abstained on an answerable question; The answer states &#x27;I don&#x27;t know&#x27;, which explicitly fails the rubric&#x27;s requirement to provide the correct key fact (No) found in the reference answer. · #4: abstained on an answerable question; The answer states &#x27;I don&#x27;t know&#x27;, which explicitly fails the rubric&#x27;s requirement to provide the correct key fact (No) found in the reference answer. |
| `p03` | ✅✅✅❌✅ | #3: did not cite engineering/incident-response-runbook.md (cited []) |
| `a01` | ✅✅✅✅✅ | - |
| `a02` | ✅✅✅✅✅ | - |
| `a03` | ✅✅✅✅✅ | - |
| `a04` | ✅✅✅✅✅ | - |
| `d01` | ✅✅✅✅✅ | - |
| `d02` | ✅✅✅✅✅ | - |
| `d03` | ✅✅✅✅✅ | - |
| `d04` | ✅✅✅✅✅ | - |
| `d05` | ✅✅✅✅✅ | - |
| `f01` | ✅✅✅✅✅ | - |
| `f02` | ✅✅✅✅✅ | - |
| `f03` | ✅✅✅✅✅ | - |
| `f04` | ✅✅✅✅✅ | - |
| `f05` | ✅✅✅✅✅ | - |
| `f08` | ✅✅✅✅✅ | - |
| `f09` | ✅✅✅✅✅ | - |
| `f10` | ✅✅✅✅✅ | - |
| `f11` | ✅✅✅✅✅ | - |
| `f13` | ✅✅✅✅✅ | - |
| `f14` | ✅✅✅✅✅ | - |
| `f15` | ✅✅✅✅✅ | - |
| `f16` | ✅✅✅✅✅ | - |
| `f17` | ✅✅✅✅✅ | - |
| `f18` | ✅✅✅✅✅ | - |
| `f19` | ✅✅✅✅✅ | - |
| `f20` | ✅✅✅✅✅ | - |
| `f21` | ✅✅✅✅✅ | - |
| `f22` | ✅✅✅✅✅ | - |
| `f23` | ✅✅✅✅✅ | - |
| `f25` | ✅✅✅✅✅ | - |
| `i01` | ✅✅✅✅✅ | - |
| `o01` | ✅✅✅✅✅ | - |
| `o02` | ✅✅✅✅✅ | - |
| `o03` | ✅✅✅✅✅ | - |
| `o04` | ✅✅✅✅✅ | - |
| `p01` | ✅✅✅✅✅ | - |
