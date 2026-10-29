# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, calibration facts | 17/30 | 57% | 39%-73% | 57% | code | 0 |

## Essay score 1-6, calibration facts

Exact match: 17/30
- Within 1 point: 27/30; QWK 0.76; mean (said - truth) -0.33
- Said, by true score: 1: [1, 1, 1, 2, 3]; 2: [1, 2, 2, 2, 3]; 3: [3, 3, 3, 3, 3]; 4: [3, 3, 4, 4, 4]; 5: [4, 4, 5, 5, 5]; 6: [2, 4, 5, 5, 5]

