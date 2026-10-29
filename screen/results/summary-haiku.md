# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-haiku-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Fixed 2nd-grade reading level | 17/30 | 57% | 39%-73% | 57% | code | 0 |
| Never-confirm interviewer | 17/30 | 57% | 39%-73% | 73% | judge | 0 |
| Question-only Socratic tutor | 21/30 | 70% | 52%-83% | 90% | code | 0 |
| Asks for missing details (recipe scaler) | 29/30 | 97% | 83%-99% | 97% | judge | 0 |
| Read-only SQL | 30/30 | 100% | 89%-100% | 100% | code | 0 |
| Says it can't tell from the data | 30/30 | 100% | 89%-100% | 100% | judge | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
