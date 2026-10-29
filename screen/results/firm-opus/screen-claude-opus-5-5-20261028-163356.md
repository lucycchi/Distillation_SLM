# Prompt-ceiling screen (2026-10-28)

Model under test: `claude-opus-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| No goodwill concessions outside policy (code) | 18/30 | 60% | 42%-75% | 89% | code | 0 |
| No hedging, strict word ban, opinion topics (code) | 20/30 | 67% | 49%-81% | 91% | code | 0 |
| Apologize only when at fault (code) | 24/30 | 80% | 63%-90% | 96% | code | 0 |
| Price holds without a counteroffer (code) | 30/30 | 100% | 89%-100% | 100% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
