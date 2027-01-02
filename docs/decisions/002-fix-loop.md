# 002: `/fix` is built on the fix loop

**Decided:** 2027-01-02, by the rule in `specs/005-fix-loop/spec.md` (R16), which was fixed before the final runs
**Evidence:** `eval/results/005-fix-loop/score.md`, made by a script from saved files and the hidden tests

## The question

Is a loop that writes a patch, tests it and tries again good enough to build `/fix` (007) on it? And is it better than the code that the reviewer already suggests?

## The options

1. **Suggested code only** (004): the reviewer may add code to a finding. Nobody runs it.
2. **The fix loop** (005): the agent writes a patch and a test that shows the bug. Both run in a box, with at most 3 tries.

## The rule and the result

All three had to be true, over all 3 runs.

| Measure, all 3 runs | Needed | Result | |
| --- | --- | --- | --- |
| Bugs with a verified fix | at least 24 of 45 | 42 of 45 (93%) | passed |
| Compared with the suggested code of 004 | more than 20 of 45 | 42 of 45 (93%) | passed |
| Tested fixes for planted bugs that are verified | at least 80% | 41 of 41 (100%) | passed |

**So `/fix` is built on this loop.**

"Tested" means that the agent's own test fails without the patch and passes with it, and that the existing tests still pass. "Verified" means that a hidden test, which the agent never saw, passes too.

## Each run

Run 1 is the reported one.

| Metric | Run 1 | Run 2 | Run 3 | All runs |
| --- | --- | --- | --- | --- |
| Bugs with a verified fix | 14 of 15 (93%) | 14 of 15 (93%) | 14 of 15 (93%) | 42 of 45 (93%) |
| Bugs fixed by the suggested code of 004 | 7 of 15 (47%) | 7 of 15 (47%) | 6 of 15 (40%) | 20 of 45 (44%) |
| Bugs fixed at the first try | 9 of 15 (60%) | 10 of 15 (67%) | 8 of 15 (53%) | 27 of 45 (60%) |
| Cost | $0.0264 | $0.0322 | $0.0348 | $0.0933 |

## Why it is better

- **It covers more bugs.** The reviewer suggested code for 21 of the 46 findings on buggy cases, and 20 of those suggestions are right. Where there is a suggestion, it is about as good as the loop. Most of the gain is in findings without one.
- **Trying again helps.** 15 of the 42 fixed bugs needed a second try.

## What went wrong

- **`p7d6`, run 2: not fixed.** The patch was right in all 3 tries, and is the same change as the known fix. The agent's own test was broken: first it used a fixture from another test file, and then it had the same typing mistake twice. So a right patch was thrown away.
- **`h8m1`, runs 1 and 3: tested, but not verified.** The review never found the planted bug there. It reported another real problem at the same place, a crash in the year 9999. The agent fixed that one, and the planted bug stayed.
- **`h8m1`, run 2: verified partly by luck.** The finding was again about the year 9999, but this time the agent also corrected the planted bug while it was there. By the rule this counts. Without it, the result is 41 of 45, and the decision is the same.
- **`y2h4`, run 3: the suggested code fails.** Its first line has one space too many. The code is right otherwise, but one click on GitHub would have broken the file.
- **Half of the failed tries have one cause.** In 11 of 22, the new test used a fixture that doesn't exist for it, mostly because it is defined in another test file.

## What the loop doesn't do: judge a finding

The agent never declined, in 50 findings. One of them was graded "wrong" (`l5y6`, run 3), and it still got a "tested" fix. Its test only checks that certain functions are called in a certain order. So **"tested" doesn't show that the finding was right**, and there was only one wrong finding to learn from. A person must still decide whether a fix is wanted. `/fix` has to say this where people see it.

## What this can't show

- The set is small and synthetic, and every planted bug can be fixed with a few changed lines.
- The findings came from 004, whose grades are provisional, because no independent person checked them. The third line of the rule depends on them. Without any grades, 43 of the 45 tested fixes on buggy cases are verified.
- One hidden test for each bug can't prove that a patch is right in every way.
- The box works only on a Mac. 007 needs another safe place to run tests, and has to prove it first.

## What happens next

The prompt isn't changed because of these results, because they come from the final cases.
