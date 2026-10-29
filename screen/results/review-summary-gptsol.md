# Prompt-ceiling screen (2026-10-29)
Model under test: `gpt-6-sol` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Fake hotel review, structured | 26/30 | 87% | 70%-95% | 87% | code | 0 |
| Fake hotel review, zero-shot | 28/30 | 93% | 79%-98% | 93% | code | 0 |
| Fake hotel review, few-shot | 28/30 | 93% | 79%-98% | 93% | code | 0 |

## Fake hotel review, zero-shot

Exact match: 28/30
- Said, by truth: Fake: {'FAKE': 15}; Real: {'REAL': 13, 'FAKE': 2}

## Fake hotel review, few-shot

Exact match: 28/30
- Said, by truth: Fake: {'FAKE': 15}; Real: {'REAL': 13, 'FAKE': 2}

## Fake hotel review, structured

Exact match: 26/30
- Said, by truth: Fake: {'FAKE': 15}; Real: {'REAL': 11, 'FAKE': 4}

