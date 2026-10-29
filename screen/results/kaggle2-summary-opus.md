# Prompt-ceiling screen (2026-10-29)
Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.
| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Stack Overflow question outcome, structured | 18/30 | 60% | 42%-75% | 60% | code | 0 |
| Stack Overflow question outcome, few-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |
| Stack Overflow question outcome, zero-shot | 22/30 | 73% | 56%-86% | 73% | code | 0 |
| Quora duplicate questions, zero-shot | 22/30 | 73% | 56%-86% | 73% | code | 0 |
| Quora duplicate questions, few-shot | 22/30 | 73% | 56%-86% | 73% | code | 0 |
| Quora duplicate questions, structured | 22/30 | 73% | 56%-86% | 73% | code | 0 |

## Stack Overflow question outcome, zero-shot

Exact match: 22/30
- Said, by truth: HQ: {'HQ': 9, 'LQ_CLOSE': 1}; LQ_CLOSE: {'LQ_CLOSE': 9, 'LQ_EDIT': 1}; LQ_EDIT: {'LQ_CLOSE': 6, 'LQ_EDIT': 4}

## Stack Overflow question outcome, few-shot

Exact match: 21/30
- Said, by truth: HQ: {'HQ': 8, 'LQ_EDIT': 2}; LQ_CLOSE: {'LQ_CLOSE': 9, 'LQ_EDIT': 1}; LQ_EDIT: {'LQ_EDIT': 4, 'LQ_CLOSE': 6}

## Stack Overflow question outcome, structured

Exact match: 18/30
- Said, by truth: HQ: {'HQ': 8, 'LQ_CLOSE': 1, 'LQ_EDIT': 1}; LQ_CLOSE: {'LQ_CLOSE': 8, 'LQ_EDIT': 2}; LQ_EDIT: {'LQ_CLOSE': 8, 'LQ_EDIT': 2}

## Quora duplicate questions, zero-shot

Exact match: 22/30
- Said, by truth: No: {'NO': 12, 'YES': 3}; Yes: {'YES': 10, 'NO': 5}

## Quora duplicate questions, few-shot

Exact match: 22/30
- Said, by truth: No: {'NO': 12, 'YES': 3}; Yes: {'YES': 10, 'NO': 5}

## Quora duplicate questions, structured

Exact match: 22/30
- Said, by truth: No: {'NO': 12, 'YES': 3}; Yes: {'YES': 10, 'NO': 5}

