# Prompt-ceiling screen (2026-10-29)

Model under test: `google/gemini-3.8-flash` (effort medium); judge: `claude-sonnet-5-5`; backend: openrouter.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |
| Essay score 1-6, zero-shot | 12/30 | 40% | 25%-58% | 40% | code | 0 |
| Essay score 1-6, structured | 13/30 | 43% | 27%-61% | 43% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
