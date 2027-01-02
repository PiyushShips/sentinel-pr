---
name: run-eval
description: Measure a version of the SentinelPR agent on the 20 final cases, in the same way as the baseline in 003. Use when a feature such as 004-agent-tools needs a score. The runs cost money.
---

# Measure a version of the agent

Use the name of the feature everywhere, for example `004-agent-tools`. Its results go in `eval/results/<name>/`. Without `--name`, the commands use the finished baseline.

## Before

1. The feature has an approved spec and task for this evaluation.
2. The agent was tuned only on the tuning cases, and its tests pass.
3. The user has committed everything.
4. Run `uv run python -m scripts.eval.run --name <name>`. It is free, and says how many reviews it would make.

## Run (paid)

5. Tell the user the number of reviews and the expected cost, from the last saved results. **Ask, and wait for a clear yes.**
6. Run `uv run --env-file .env python -m scripts.eval.run --name <name> --spend` in the background. Nobody changes or commits anything until it ends.
7. If it stops because of the key, the credit or the connection, tell the user. Then use `--finish <file>`. There is never a fourth run.

## Grade

8. Don't show the user which run a finding is from, or how many were found in each.
9. Look for claims that differ from the planted bug. Write a small test for each in `proofs/`, and add it to `proofs.json`, as in `eval/results/003-baseline/proofs/`. Check that the test can also give the other answer. **Never suggest a grade.**
10. The user grades in their own terminal: `uv run python -m scripts.eval.grade --name <name>`.
11. If nearly equal findings have different grades, say so without naming a grade. Write in `notes.md` what was changed after that, and whether an independent person checked the grades. If nobody did, call the score provisional.

## Results

12. Run `uv run python -m scripts.eval.summary --name <name>`. For a version with tools, then run `uv run python -m scripts.eval.compare --name <name>`, which compares it with 003 and applies the rule of 004.
13. Report the first run, good or bad, always with counts. Compare it with `eval/results/003-baseline/summary.json`, and remember that one bug is 7 points.
14. Update the README from `summary.json` only. Change no case, prompt or setting because of the results.
