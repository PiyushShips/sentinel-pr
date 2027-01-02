# 001: the agent keeps its tools

**Decided:** 2027-01-02, by the rule in `specs/004-agent-tools/spec.md` (R15), which was fixed before the final runs
**Evidence:** `eval/results/004-agent-tools/comparison.md`, made by a script from saved files

## The question

Should the agent be able to read other files and search the code, or see only the diff? A new part stays only if a measured result shows that it helps.

## The options

1. **Diff only** (003): one question and one answer. Simpler, faster and cheaper.
2. **With tools** (004): `read_file` and `search_code`, in a loop with strict limits.

## The rule and the result

All three had to be true, over all 3 runs.

| Measure, all 3 runs | Needed | Result | |
| --- | --- | --- | --- |
| Bugs caught | at least 36 of 45 | 42 of 45 (93%) | passed |
| Clean cases with a false alarm | at most 6 of 15 | 1 of 15 (7%) | passed |
| Precision | at least 70% | 49 of 50 (98%) | passed |

**So the tools stay.**

## Both versions

| | 003-baseline | 004-agent-tools |
| --- | --- | --- |
| Bugs caught, reported run | 10 of 15 (67%) | 14 of 15 (93%) |
| Precision, reported run | 12 of 15 (80%) | 15 of 15 (100%) |
| Clean cases with a false alarm, reported run | 2 of 5 (40%) | 0 of 5 (0%) |
| Bugs caught, all runs | 32 of 45 (71%) | 42 of 45 (93%) |
| Precision, all runs | 36 of 45 (80%) | 49 of 50 (98%) |
| Clean cases with a false alarm, all runs | 6 of 15 (40%) | 1 of 15 (7%) |
| Caught, needs another file, all runs | 15 of 24 (62%) | 24 of 24 (100%) |
| Caught, needs no other file, all runs | 17 of 21 (81%) | 18 of 21 (86%) |
| Failed reviews | 0 of 60 (0%) | 0 of 60 (0%) |
| Cost of a review | $0.0006 | $0.0014 |
| Cost of all runs | $0.0360 | $0.0833 |
| Seconds for a review | 4.15 (1.65 to 12.28) | 6.02 (2.34 to 15.91) |
| Steps in a review | 1.0 (1 to 1) | 2.48 (1 to 4) |
| Tool calls in a review | 0.0 (0 to 0) | 5.2 (0 to 11) |
| Reviews that reached a reading limit | 0 of 60 (0%) | 0 of 60 (0%) |

## Why

- **It helps where it should.** Most of the gain is in bugs that need another file, which is what the tools are for.
- **It raises fewer false alarms.** The plan feared more of them. On `u7b1`, a wrong claim that came back in every run of 003 is gone.
- **The price is small.** A review costs about 2.3 times as much and takes about 2 seconds longer, and is still far below one cent.

## What got worse

`h8m1`, an easy bug, was caught in 2 of 3 runs without tools and in none with them. Each time, the agent read several files and reported another problem at the same place: a crash in the year 9999. It missed that the same calculation fails for every December. The bug can be seen in the diff alone. Three runs of one case can't show whether the tools caused this. The prompt isn't changed because of it, because `h8m1` is a final case.

## How much this depends on the grades

The grades are provisional, because no independent person checked them. So the rule was also worked out with stricter grades:

| If these were graded "wrong" | Bugs caught | Clean cases with a false alarm | Correct findings | Rule |
| --- | --- | --- | --- | --- |
| Nothing: the saved grades | 42 of 45 | 1 of 15 | 49 of 50 | keep |
| The 3 judgment grades on clean cases (`z5t4` twice, `f6b7`) | 42 of 45 | 4 of 15 | 46 of 50 | keep |
| Every "other real problem" | 42 of 45 | 4 of 15 | 42 of 50 | keep |
| Every "planted bug" more than 3 lines away from it | 39 of 45 | 1 of 15 | 46 of 50 | keep |

**The decision doesn't depend on the three judgment grades. The false alarms do:** with the stricter view they go from 1 to 4 of 15, and runs 2 and 3 would each have 2 of 5, which misses the target of 1. The reported run has none of the three findings, so its numbers stay the same.

## What this can't show

- The set is small and synthetic, and the app has 13 source files. A large project is harder to search.
- The final cases were used once before, in 003. Its results were known when the prompt with tools was written. Only tuning cases were used to choose it, but that can't undo this.
- The model has no dated version, so it could have changed between the two evaluations, which were one day apart.

## What happened next

The tools stay on for the command, and since 2027-01-02 also for the GitHub job. The first real review with them, of demo PR #4, found the planted bug. The result is in `eval/results/004-agent-tools/github/`.
