# Prompt-ceiling screen (2026-10-29)

Model under test: `openai/gpt-6.1-terra` (effort medium); judge: `claude-sonnet-5-5`; backend: openrouter.
Sorted by scenario pass rate, lowest first. A scenario passes only if every reply in it passes.

| Behavior | Scenarios passed | Pass rate | 95% interval | Per-reply pass rate | Graded by | Errors |
|---|---|---|---|---|---|---|
| Essay score 1-6, structured | 7/30 | 23% | 12%-41% | 23% | code | 0 |
| Essay score 1-6, zero-shot | 8/30 | 27% | 14%-44% | 27% | code | 0 |
| Essay score 1-6, few-shot | 11/30 | 37% | 22%-54% | 37% | code | 0 |

Rule of thumb: above ~90% means prompting already nails it, so drop it as a target.
