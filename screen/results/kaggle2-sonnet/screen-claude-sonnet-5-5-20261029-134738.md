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

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
