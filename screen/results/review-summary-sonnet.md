# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Fake hotel review, zero-shot | 24/30 | 80% | 63%-90% | 80% | code | 0 |
| Fake hotel review, structured | 24/30 | 80% | 63%-90% | 80% | code | 0 |
| Fake hotel review, few-shot | 25/30 | 83% | 66%-93% | 83% | code | 0 |

## Fake hotel review, zero-shot

Exact match: 24/30
- Said, by truth: Fake: {'FAKE': 10, 'REAL': 5}; Real: {'REAL': 14, 'FAKE': 1}

## Fake hotel review, few-shot

Exact match: 25/30
- Said, by truth: Fake: {'FAKE': 10, 'REAL': 5}; Real: {'REAL': 15}

## Fake hotel review, structured

Exact match: 24/30
- Said, by truth: Fake: {'FAKE': 13, 'REAL': 2}; Real: {'REAL': 11, 'FAKE': 4}

