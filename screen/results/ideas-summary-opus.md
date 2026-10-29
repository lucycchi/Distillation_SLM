# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Idea feedback, default prompt | 77/90 | 86% | 77%-91% | 89% | code | 0 |
| Idea feedback, best critical prompt | 78/90 | 87% | 78%-92% | 88% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
