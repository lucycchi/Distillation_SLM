# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Mercari price band, few-shot | 12/30 | 40% | 25%-58% | 40% | code | 0 |
| Mercari price band, structured | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Mercari price band, zero-shot | 16/30 | 53% | 36%-70% | 53% | code | 0 |
| Upworthy headline winner, structured | 16/30 | 53% | 36%-70% | 53% | code | 0 |
| Upworthy headline winner, zero-shot | 17/30 | 57% | 39%-73% | 57% | code | 0 |
| Upworthy headline winner, few-shot | 17/30 | 57% | 39%-73% | 57% | code | 0 |

## Mercari price band, zero-shot

Exact match: 16/30
- Within 1 point: 27/30; QWK 0.84; mean (said - truth) -0.17
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 2]; 3: [2, 3, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [4, 4, 5, 5, 5]; 6: [4, 4, 6, 6, 6]

## Mercari price band, few-shot

Exact match: 12/30
- Within 1 point: 28/30; QWK 0.83; mean (said - truth) -0.27
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 2]; 3: [2, 2, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [4, 4, 4, 4, 4]; 6: [4, 5, 6, 6, 6]

## Mercari price band, structured

Exact match: 14/30
- Within 1 point: 29/30; QWK 0.87; mean (said - truth) -0.30
- Said, by true score: 1: [1, 2, 2, 2, 2]; 2: [1, 2, 2, 2, 2]; 3: [2, 2, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [4, 4, 4, 4, 5]; 6: [4, 5, 6, 6, 6]

## Upworthy headline winner, zero-shot

Exact match: 17/30
- Said, by truth: A: {'B': 6, 'A': 9}; B: {'B': 8, 'A': 7}

## Upworthy headline winner, few-shot

Exact match: 17/30
- Said, by truth: A: {'B': 6, 'A': 9}; B: {'B': 8, 'A': 7}

## Upworthy headline winner, structured

Exact match: 16/30
- Said, by truth: A: {'B': 10, 'A': 5}; B: {'B': 11, 'A': 4}

