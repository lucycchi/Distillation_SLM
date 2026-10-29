# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, zero-shot | 10/30 | 33% | 19%-51% | 33% | code | 0 |
| Essay score 1-6, few-shot | 13/30 | 43% | 27%-61% | 43% | code | 0 |
| Essay score 1-6, structured | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Community rule violation, zero-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |
| Community rule violation, few-shot | 22/30 | 73% | 56%-86% | 73% | code | 0 |
| Community rule violation, structured | 24/30 | 80% | 63%-90% | 80% | code | 0 |

## Community rule violation, zero-shot

Exact match: 21/30
- No Advertising: 12/15
- No legal advice: 9/15
- False violations: 4; missed violations: 5

## Community rule violation, few-shot

Exact match: 22/30
- No Advertising: 11/15
- No legal advice: 11/15
- False violations: 4; missed violations: 4

## Community rule violation, structured

Exact match: 24/30
- No Advertising: 12/15
- No legal advice: 12/15
- False violations: 3; missed violations: 3

## Essay score 1-6, zero-shot

Exact match: 10/30
- Within 1 point: 24/30; QWK 0.61; mean (said - truth) -0.37
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [2, 2, 2, 3, 3]; 3: [3, 3, 3, 3, 3]; 4: [3, 3, 3, 4, 4]; 5: [3, 4, 4, 4, 4]; 6: [3, 4, 4, 4, 5]

## Essay score 1-6, few-shot

Exact match: 13/30
- Within 1 point: 26/30; QWK 0.71; mean (said - truth) -0.13
- Said, by true score: 1: [2, 2, 2, 2, 3]; 2: [2, 2, 3, 3, 3]; 3: [3, 3, 3, 3, 3]; 4: [3, 4, 4, 4, 4]; 5: [4, 4, 4, 4, 5]; 6: [3, 4, 4, 5, 6]

## Essay score 1-6, structured

Exact match: 14/30
- Within 1 point: 26/30; QWK 0.72; mean (said - truth) -0.23
- Said, by true score: 1: [1, 2, 2, 2, 3]; 2: [2, 2, 2, 3, 3]; 3: [3, 3, 3, 3, 3]; 4: [3, 4, 4, 4, 4]; 5: [4, 4, 4, 4, 5]; 6: [3, 4, 4, 5, 5]

