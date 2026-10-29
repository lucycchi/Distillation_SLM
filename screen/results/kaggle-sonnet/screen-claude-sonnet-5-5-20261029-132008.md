# Prompt-ceiling screen (2026-10-29)

Model under test: `claude-sonnet-5-5` (effort medium); judge: `claude-sonnet-5-5`; backend: claude-code.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, zero-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Essay score 1-6, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Essay score 1-6, structured | 12/30 | 40% | 25%-58% | 40% | code | 0 |
| Community rule violation, zero-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |
| Community rule violation, few-shot | 21/30 | 70% | 52%-83% | 70% | code | 0 |
| Community rule violation, structured | 22/30 | 73% | 56%-86% | 73% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
