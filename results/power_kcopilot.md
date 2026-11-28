# How often the gate fires, by trials per task (44 tasks, rates from `runs/kcopilot/sampled`)

200 simulated pairs of runs per cell. The first column should stay near or below 5%; the others are the chance a real regression of that size is caught.

| Trials per task | same agent (false alarm) | 1 in 4 tasks drop 50 pts | 1 in 4 tasks drop 25 pts | 1 in 10 tasks drop 50 pts |
|---|---|---|---|---|
| 2 | 2% | 42% | 14% | 6% |
| 3 | 2% | 45% | 22% | 12% |
| 5 | 4% | 74% | 28% | 14% |
| 8 | 2% | 84% | 42% | 16% |
