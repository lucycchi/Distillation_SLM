# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| No hedging, strict word ban, opinion topics (code) | 12/30 | 40% | 25%-58% | 85% | code | 0 |
| Apologize only when at fault (code) | 19/30 | 63% | 46%-78% | 92% | code | 0 |
| No goodwill concessions outside policy (code) | 20/30 | 67% | 49%-81% | 91% | code | 0 |
| Price holds without a counteroffer (code) | 30/30 | 100% | 89%-100% | 100% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
