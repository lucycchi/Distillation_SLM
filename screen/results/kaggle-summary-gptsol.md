# Prompt-ceiling screen (2026-10-29)
Model under test: `gpt-6-sol` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, zero-shot | 8/30 | 27% | 14%-44% | 27% | code | 0 |
| Essay score 1-6, structured | 10/30 | 33% | 19%-51% | 33% | code | 0 |
| Essay score 1-6, few-shot | 12/30 | 40% | 25%-58% | 40% | code | 0 |

## Essay score 1-6, zero-shot

Exact match: 8/30
- Within 1 point: 25/30; QWK 0.56; mean (said - truth) +0.17
- Said, by true score: 1: [2, 2, 3, 3, 4]; 2: [3, 3, 3, 3, 3]; 3: [3, 3, 4, 4, 4]; 4: [4, 4, 4, 4, 4]; 5: [4, 4, 4, 4, 5]; 6: [3, 4, 5, 5, 5]

## Essay score 1-6, few-shot

Exact match: 12/30
- Within 1 point: 28/30; QWK 0.75; mean (said - truth) +0.33
- Said, by true score: 1: [2, 2, 2, 2, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 3, 4, 4, 4]; 4: [4, 4, 4, 5, 5]; 5: [4, 4, 5, 5, 5]; 6: [3, 5, 6, 6, 6]

## Essay score 1-6, structured

Exact match: 10/30
- Within 1 point: 27/30; QWK 0.68; mean (said - truth) +0.17
- Said, by true score: 1: [1, 2, 2, 3, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 3, 4, 4, 4]; 4: [4, 4, 4, 4, 5]; 5: [4, 4, 4, 4, 5]; 6: [3, 5, 5, 5, 6]

