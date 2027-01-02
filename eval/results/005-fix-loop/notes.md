# Notes on 005-fix-loop

The tuning runs are in `tuning/`. They use only tuning cases, so they aren't a score.

## First live fix (T4, 2027-01-02, prompt version 1)

File: `tuning/20270102T085259Z-fc6eb7.json`, from commit `b92c9da`. One finding, on `t8m2`.

- The result is "tested" on the first try: one line changed, and the new test fails without the patch and passes with it.
- It took 3 calls to OpenAI, 7 tool calls, 12.35 seconds with the tests, and $0.001423.
- The hidden test ran on it later, with the script of T5, and passes. So this fix is verified.
- This is one fix, so it shows that the loop works with the real model, and nothing more.

## Tuning run 1 (T6, 2027-01-02, prompt version 1)

File: `tuning/20270102T085932Z-497f35.json`, from commit `200f73f`. Its score is in `tuning/scores/`, under the same name. It has the 7 tuning findings, on 6 bugs.

| | Fix loop | Suggested code of 004 |
|---|---|---|
| Tuning bugs with a verified fix | 6 of 6 | 4 of 6, with 5 suggestions |
| Tested, but not verified | 0 of 7 | |
| Cost | $0.0114 | |

- 6 of 7 fixes passed at the first try. On `r4c7`, the first test used a fixture that exists only in another test file. The agent saw that, and the second try passed with the same patch.
- The two bugs that the suggested code didn't fix (`q6n4`, `t8m2`) are the ones without a suggestion. Every suggestion that was given is right.
- No fix reached a reading limit. The most was 10 of 12 tool calls (`t8m2`), 5 of 12 steps (`r4c7`), 35,432 of 80,000 characters (`t8m2`) and 6 of 50 changed lines (`w3k7`).
- The agent declined nothing. All 7 findings are on cases with a bug, so tuning can't show what it does with a wrong finding.
- This isn't a score. The prompt was tried on these cases, and they are few.

**Decision, 2027-01-02:** the user was shown all 7 patches and their score, and kept prompt version 1 and all limits. No other version was tried, because the results showed no clear weakness. Both are now final for the 3 runs over the final cases.

## The 3 final runs (T7, 2027-01-02)

Files: `20270102T090258Z-1a42be.json` (run 1, the reported one), `20270102T090514Z-cbc8ab.json` and `20270102T090756Z-10c999.json`, from commit `b8fc74e`. They have 15, 17 and 18 fixes.

- All 50 fixes have a result: 49 tested, 1 not fixed (`p7d6` in run 2), 0 declined and 0 failed. They cost $0.0933 in total. No call had to be repeated, and no fix reached a reading limit.
- This was written before the hidden tests ran. "Tested" says nothing yet about how many are verified.
- The agent declined nothing, also not the one finding that is graded "wrong" (`l5y6` in run 3). It got a "tested" fix.

## The score (T8, 2027-01-02)

`score.md` and `score.json` are made by `scripts/fix/score.py`. It ran twice, and the files were the same. The decision and the cases that went wrong are in `docs/decisions/002-fix-loop.md`.

- Before the score, we expected at most 14 of 15 bugs in each run, because the review never found `h8m1`. That was wrong: in run 2 the agent fixed it while it fixed another problem there.
- The output of a failed test contains the full path of the project on the computer where it ran, and so its user name. It is in the 3 final files. They stay as they are, because they are the evidence.
