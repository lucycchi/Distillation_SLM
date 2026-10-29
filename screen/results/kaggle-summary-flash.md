# Prompt-ceiling screen (2026-10-29)
Model under test: `google/gemini-3.8-flash` (effort medium); judge: `claude-sonnet-5-5`; backend: openrouter.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Essay score 1-6, zero-shot | 12/30 | 40% | 25%-58% | 40% | code | 0 |
| Essay score 1-6, structured | 13/30 | 43% | 27%-61% | 43% | code | 0 |

## Essay score 1-6, zero-shot

Exact match: 12/30
- Within 1 point: 25/30; QWK 0.61; mean (said - truth) -0.23
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [2, 2, 3, 3, 3]; 3: [3, 3, 3, 3, 3]; 4: [3, 4, 4, 4, 4]; 5: [3, 4, 4, 4, 5]; 6: [2, 4, 4, 5, 5]

## Essay score 1-6, few-shot

Exact match: 11/30
- Within 1 point: 28/30; QWK 0.69; mean (said - truth) +0.13
- Said, by true score: 1: [1, 2, 2, 2, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 3, 3, 3, 4]; 4: [4, 4, 4, 5, 5]; 5: [4, 4, 4, 4, 6]; 6: [2, 5, 5, 6, 6]

## Essay score 1-6, structured

Exact match: 13/30
- Within 1 point: 28/30; QWK 0.73; mean (said - truth) -0.03
- Said, by true score: 1: [1, 2, 2, 2, 3]; 2: [2, 2, 3, 3, 3]; 3: [3, 3, 3, 3, 3]; 4: [4, 4, 4, 5, 5]; 5: [4, 4, 4, 5, 5]; 6: [2, 5, 5, 5, 5]

