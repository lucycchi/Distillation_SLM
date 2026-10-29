# Prompt-ceiling screen (2026-10-29)
Model under test: `gpt-6-sol` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Mercari price band, zero-shot | 13/30 | 43% | 27%-61% | 43% | code | 0 |
| Mercari price band, structured | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Mercari price band, few-shot | 15/30 | 50% | 33%-67% | 50% | code | 0 |
| Upworthy headline winner, structured | 16/30 | 53% | 36%-70% | 53% | code | 0 |
| Upworthy headline winner, zero-shot | 18/30 | 60% | 42%-75% | 60% | code | 0 |
| Upworthy headline winner, few-shot | 18/30 | 60% | 42%-75% | 60% | code | 0 |

## Mercari price band, zero-shot

Exact match: 13/30
- Within 1 point: 28/30; QWK 0.84; mean (said - truth) -0.03
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 3]; 3: [2, 3, 3, 4, 4]; 4: [3, 3, 3, 4, 4]; 5: [4, 4, 5, 5, 5]; 6: [4, 5, 6, 6, 6]

## Mercari price band, few-shot

Exact match: 15/30
- Within 1 point: 29/30; QWK 0.88; mean (said - truth) -0.07
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 3]; 3: [2, 3, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [4, 4, 5, 5, 5]; 6: [5, 5, 6, 6, 6]

## Mercari price band, structured

Exact match: 14/30
- Within 1 point: 28/30; QWK 0.85; mean (said - truth) -0.20
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [1, 2, 2, 2, 2]; 3: [2, 3, 3, 3, 3]; 4: [3, 3, 3, 3, 4]; 5: [4, 4, 4, 5, 5]; 6: [4, 5, 6, 6, 6]

## Upworthy headline winner, zero-shot

Exact match: 18/30
- Said, by truth: A: {'B': 7, 'A': 8}; B: {'B': 10, 'A': 5}

## Upworthy headline winner, few-shot

Exact match: 18/30
- Said, by truth: A: {'B': 6, 'A': 9}; B: {'B': 9, 'A': 6}

## Upworthy headline winner, structured

Exact match: 16/30
- Said, by truth: A: {'B': 9, 'A': 6}; B: {'B': 10, 'A': 5}

