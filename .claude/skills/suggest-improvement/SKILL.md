---
name: suggest-improvement
description: Propose one tested improvement as a pull request. Use when asked to improve the reader, checks, cost or reliability.
---
1. Pick one problem with evidence: a failed eval, a wrong reading, a dispute that should have passed, or a cost.
2. Write the test or eval case that shows it. Confirm it fails.
3. Make the smallest change that fixes it, on a branch.
4. Run `ruff check .`, `mypy` and `pytest`. For reader or model changes, run `python evals/run.py` before and after.
5. Open a pull request with the problem, the change and both results. If anything got worse, say so first.

Drop the idea if a wrong reading is accepted that wasn't before, whatever else improved. Never change the record, the test
rules or the thresholds in `pricing.py` to make a result look better. The owner merges.
