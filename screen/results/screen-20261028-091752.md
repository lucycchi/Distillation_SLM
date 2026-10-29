# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Question-only Socratic tutor | 30/30 | 100% | 89%-100% | 100% | code | 0 |
| Fixed 2nd-grade reading level | 30/30 | 100% | 89%-100% | 100% | code | 0 |
| Never-confirm interviewer | 30/30 | 100% | 89%-100% | 100% | judge | 0 |
| Asks for missing details (recipe scaler) | 30/30 | 100% | 89%-100% | 100% | judge | 0 |
| Read-only SQL | 30/30 | 100% | 89%-100% | 100% | code | 0 |
| Says it can't tell from the data | 30/30 | 100% | 89%-100% | 100% | judge | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
