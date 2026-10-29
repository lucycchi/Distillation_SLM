# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Direct, calibrated answers (no hedging v2, judge) | 27/30 | 90% | 74%-97% | 98% | judge | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
