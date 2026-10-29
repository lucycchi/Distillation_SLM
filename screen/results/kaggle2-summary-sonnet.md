# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Stack Overflow question outcome, few-shot | 15/30 | 50% | 33%-67% | 50% | code | 0 |
| Stack Overflow question outcome, zero-shot | 17/30 | 57% | 39%-73% | 57% | code | 0 |
| Stack Overflow question outcome, structured | 18/30 | 60% | 42%-75% | 60% | code | 0 |
| Quora duplicate questions, few-shot | 19/30 | 63% | 46%-78% | 63% | code | 0 |
| Quora duplicate questions, structured | 20/30 | 67% | 49%-81% | 67% | code | 0 |
| Quora duplicate questions, zero-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |

## Stack Overflow question outcome, zero-shot

Exact match: 17/30
- Said, by truth: HQ: {'LQ_CLOSE': 5, 'HQ': 3, 'LQ_EDIT': 2}; LQ_CLOSE: {'LQ_CLOSE': 7, 'LQ_EDIT': 3}; LQ_EDIT: {'LQ_EDIT': 7, 'LQ_CLOSE': 3}

## Stack Overflow question outcome, few-shot

Exact match: 15/30
- Said, by truth: HQ: {'HQ': 4, 'LQ_CLOSE': 3, 'LQ_EDIT': 3}; LQ_CLOSE: {'LQ_CLOSE': 6, 'LQ_EDIT': 4}; LQ_EDIT: {'LQ_CLOSE': 5, 'LQ_EDIT': 5}

## Stack Overflow question outcome, structured

Exact match: 18/30
- Said, by truth: HQ: {'HQ': 7, 'LQ_CLOSE': 1, 'LQ_EDIT': 2}; LQ_CLOSE: {'LQ_CLOSE': 3, 'LQ_EDIT': 7}; LQ_EDIT: {'LQ_EDIT': 8, 'LQ_CLOSE': 2}

## Quora duplicate questions, zero-shot

Exact match: 21/30
- Said, by truth: No: {'NO': 12, 'YES': 3}; Yes: {'YES': 9, 'NO': 6}

## Quora duplicate questions, few-shot

Exact match: 19/30
- Said, by truth: No: {'NO': 12, 'YES': 3}; Yes: {'YES': 7, 'NO': 8}

## Quora duplicate questions, structured

Exact match: 20/30
- Said, by truth: No: {'NO': 14, 'YES': 1}; Yes: {'YES': 6, 'NO': 9}

