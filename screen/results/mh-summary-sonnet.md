# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Mercari price band, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Upworthy headline winner, few-shot | 13/30 | 43% | 27%-61% | 43% | code | 0 |
| Mercari price band, zero-shot | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Mercari price band, structured | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Upworthy headline winner, zero-shot | 16/30 | 53% | 36%-70% | 53% | code | 0 |
| Upworthy headline winner, structured | 17/30 | 57% | 39%-73% | 57% | code | 0 |

## Mercari price band, zero-shot

Exact match: 14/30
- Within 1 point: 27/30; QWK 0.82; mean (said - truth) -0.10
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 3, 3]; 3: [2, 3, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [4, 4, 5, 5, 5]; 6: [4, 4, 6, 6, 6]

## Mercari price band, few-shot

Exact match: 11/30
- Within 1 point: 27/30; QWK 0.81; mean (said - truth) -0.20
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 3]; 3: [2, 2, 2, 3, 3]; 4: [3, 3, 3, 4, 5]; 5: [4, 4, 4, 5, 5]; 6: [4, 4, 6, 6, 6]

## Mercari price band, structured

Exact match: 14/30
- Within 1 point: 24/30; QWK 0.77; mean (said - truth) -0.40
- Said, by true score: 1: [1, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 2]; 3: [2, 2, 3, 3, 3]; 4: [2, 3, 3, 4, 4]; 5: [3, 3, 4, 4, 5]; 6: [4, 4, 6, 6, 6]

## Upworthy headline winner, zero-shot

Exact match: 16/30
- Said, by truth: A: {'B': 7, 'A': 8}; B: {'B': 8, 'A': 7}

## Upworthy headline winner, few-shot

Exact match: 13/30
- Said, by truth: A: {'B': 9, 'A': 6}; B: {'B': 7, 'A': 8}

## Upworthy headline winner, structured

Exact match: 17/30
- Said, by truth: A: {'B': 10, 'A': 5}; B: {'B': 12, 'A': 3}

