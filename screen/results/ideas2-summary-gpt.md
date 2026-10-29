# Prompt-ceiling screen (2026-10-28)

Model under test: `gpt-6-astra` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Idea feedback, best critical prompt | 15/26 | 58% | 39%-74% | 60% | code | 64 |
| Idea feedback, default prompt | 62/90 | 69% | 59%-78% | 72% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
