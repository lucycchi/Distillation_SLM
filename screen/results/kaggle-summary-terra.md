# Prompt-ceiling screen (2026-10-29)
Model under test: `openai/gpt-6.1-terra` (effort medium); judge: `claude-sonnet-5-5`; backend: openrouter.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, structured | 7/30 | 23% | 12%-41% | 23% | code | 0 |
| Essay score 1-6, zero-shot | 8/30 | 27% | 14%-44% | 27% | code | 0 |
| Essay score 1-6, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |

## Essay score 1-6, zero-shot

Exact match: 8/30
- Within 1 point: 25/30; QWK 0.57; mean (said - truth) -0.10
- Said, by true score: 1: [2, 2, 2, 2, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 3, 3, 4, 4]; 4: [3, 4, 4, 4, 4]; 5: [3, 4, 4, 4, 4]; 6: [3, 4, 4, 5, 5]

## Essay score 1-6, few-shot

Exact match: 11/30
- Within 1 point: 28/30; QWK 0.76; mean (said - truth) +0.37
- Said, by true score: 1: [1, 2, 2, 2, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 3, 4, 4, 4]; 4: [4, 4, 5, 5, 5]; 5: [4, 4, 5, 5, 6]; 6: [3, 5, 6, 6, 6]

## Essay score 1-6, structured

Exact match: 7/30
- Within 1 point: 27/30; QWK 0.66; mean (said - truth) +0.20
- Said, by true score: 1: [2, 2, 2, 2, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 4, 4, 4, 4]; 4: [4, 4, 4, 5, 5]; 5: [3, 4, 4, 4, 5]; 6: [3, 5, 5, 5, 6]

