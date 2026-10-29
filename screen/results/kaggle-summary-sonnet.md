# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, zero-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Essay score 1-6, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Essay score 1-6, structured | 12/30 | 40% | 25%-58% | 40% | code | 0 |
| Community rule violation, zero-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |
| Community rule violation, few-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |
| Community rule violation, structured | 22/30 | 73% | 56%-86% | 73% | code | 0 |

## Community rule violation, zero-shot

Exact match: 21/30
- No Advertising: 11/15
- No legal advice: 10/15
- False violations: 5; missed violations: 4

## Community rule violation, few-shot

Exact match: 21/30
- No Advertising: 11/15
- No legal advice: 10/15
- False violations: 4; missed violations: 5

## Community rule violation, structured

Exact match: 22/30
- No Advertising: 11/15
- No legal advice: 11/15
- False violations: 4; missed violations: 4

## Essay score 1-6, zero-shot

Exact match: 11/30
- Within 1 point: 21/30; QWK 0.55; mean (said - truth) -0.50
- Said, by true score: 1: [1, 2, 2, 2, 3]; 2: [2, 2, 2, 3, 3]; 3: [3, 3, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [3, 3, 3, 4, 4]; 6: [3, 4, 4, 4, 4]

## Essay score 1-6, few-shot

Exact match: 11/30
- Within 1 point: 27/30; QWK 0.66; mean (said - truth) +0.00
- Said, by true score: 1: [2, 2, 2, 2, 4]; 2: [2, 3, 3, 3, 3]; 3: [3, 3, 3, 3, 4]; 4: [4, 4, 4, 4, 4]; 5: [4, 4, 4, 4, 5]; 6: [3, 4, 5, 5, 5]

## Essay score 1-6, structured

Exact match: 12/30
- Within 1 point: 27/30; QWK 0.72; mean (said - truth) -0.07
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [2, 2, 3, 3, 3]; 3: [3, 3, 3, 3, 4]; 4: [4, 4, 4, 4, 4]; 5: [4, 4, 4, 4, 5]; 6: [3, 4, 5, 5, 5]

