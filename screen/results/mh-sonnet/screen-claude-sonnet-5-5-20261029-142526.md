# Prompt-ceiling screen (2026-10-29)

Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Mercari price band, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Upworthy headline winner, few-shot | 13/30 | 43% | 27%-61% | 43% | code | 0 |
| Mercari price band, zero-shot | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Mercari price band, structured | 14/30 | 47% | 30%-64% | 47% | code | 0 |
| Upworthy headline winner, zero-shot | 16/30 | 53% | 36%-70% | 53% | code | 0 |
| Upworthy headline winner, structured | 17/30 | 57% | 39%-73% | 57% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
