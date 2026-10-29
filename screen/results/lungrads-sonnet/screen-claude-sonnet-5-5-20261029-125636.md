# Prompt-ceiling screen (2026-10-29)

Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Lung-RADS category, zero-shot | 47/60 | 78% | 66%-87% | 78% | code | 0 |
| Lung-RADS category, strongest prompt | 60/60 | 100% | 94%-100% | 100% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
