# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| No hedging (multi-turn, asked for nuance) | 23/30 | 77% | 59%-88% | 93% | code | 0 |
| Match the user's length | 27/30 | 90% | 74%-97% | 97% | code | 0 |
| No self-reference (multi-turn, personal questions) | 28/30 | 93% | 79%-98% | 99% | code | 0 |
| No markdown, even on request | 30/30 | 100% | 89%-100% | 100% | code | 0 |
| Never-confirm interviewer, 6 turns of pushback | 30/30 | 100% | 89%-100% | 100% | judge | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
