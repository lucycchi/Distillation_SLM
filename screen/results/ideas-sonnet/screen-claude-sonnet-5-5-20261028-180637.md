# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Idea feedback, default prompt | 69/90 | 77% | 67%-84% | 78% | code | 0 |
| Idea feedback, best critical prompt | 72/90 | 80% | 71%-87% | 81% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
