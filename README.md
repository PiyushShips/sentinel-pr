# SentinelPR

An AI agent that reviews GitHub pull requests, suggests fixes, tests its own patches and leaves every merge to a human.

**Status:** in development. It reviews real pull requests in a [demo repository](https://github.com/PiyushShips/sentinel-pr-demo/pulls?q=is%3Apr). Its scores are below.

## What works today

- **The reviewer:** reads the diff, title and description of one pull request. It can also read other files and search the code, with strict limits, and every step is saved. It returns findings with a file, lines, severity, reason and suggested code. A finding is dropped unless it starts and ends on lines that the pull request added. A review that fails is never shown as a clean one.
- **On GitHub:** opening or updating a pull request starts the agent. It comments on the lines of each finding, with code that a person can commit in one click, and keeps one summary. It can only comment. It never runs the pull request's code, and it skips drafts and forks. To read other files, it downloads the reviewed commit and reads it as text.
- **The fix loop:** writes a patch for a finding and a test that shows the bug, runs both, and tries again up to 3 times. The code runs in a sandbox without network, secrets or write access to the project. For now it works only on a Mac and only on the test cases, not on GitHub.
- **The test cases:** 28 pull requests against a small shared-expenses app in `cases/app/`. 21 have one planted bug each, proven by a hidden test, and 7 are clean. The set is frozen, so that scores can be compared. The app and its pull requests are synthetic.

In the first run over the 8 tuning cases, 8 of 8 reviews finished, for $0.0052 in total ([saved result](eval/results/001-reviewer/20270101T071747Z-a75d67.json)). This says nothing about how many findings are correct. That is measured below, on 20 other cases.

On GitHub, the version without tools made 7 reviews of 3 demo pull requests. All finished, for $0.0053 in total. Each took 8 to 11 seconds ([saved results](eval/results/002-github-review/)). The agent found both planted bugs and raised no problem on the clean pull request. It also raised 2 false alarms. These pull requests come from the tuning cases, so this isn't a score.

The version with tools then reviewed a [fourth pull request](https://github.com/PiyushShips/sentinel-pr-demo/pull/4), whose bug can be understood only by reading another file. It found the bug, with 11 tool calls, in 14.0 seconds and for $0.0024 ([saved result](eval/results/004-agent-tools/github/20270102T082304Z-9b0b5d.json)). This one comes from the tuning cases too.

## The first score

The agent reviewed 20 pull requests that were never used to tune it, 3 times each. 15 have one planted bug and 5 are clean. It saw only the diff, the title and the description. Every finding was graded against the answer key. The grades weren't checked by an independent person, so this score is provisional. The first run is the reported one, which was decided before the runs.

| Metric | Reported run | Lowest and highest of 3 runs | Target |
|---|---|---|---|
| Bugs caught | 10 of 15 (67%) | 10 of 15 (67%) to 11 of 15 (73%) | 11 of 15 |
| Precision | 12 of 15 (80%) | 12 of 15 (80%) to 12 of 15 (80%) | 70% |
| Clean pull requests with a false alarm | 2 of 5 (40%) | 2 of 5 (40%) to 2 of 5 (40%) | At most 1 |

So it misses two of the three targets. Three bugs were missed in all 3 runs. All 60 reviews finished, and the 3 runs cost $0.0360 together. The set is small and synthetic: one bug more or less changes "bugs caught" by 7 points. See the [full results](eval/results/003-baseline/summary.md) and the [notes on the grading](eval/results/003-baseline/notes.md).

## With tools to read the code

Then the agent got two tools: one reads a file, and one searches the code. The same 20 pull requests were reviewed 3 times again, with the same model and rules for grading. These grades are provisional too, because no independent person checked them.

| | Diff only | With tools |
|---|---|---|
| Bugs caught, reported run | 10 of 15 (67%) | 14 of 15 (93%) |
| Precision, reported run | 12 of 15 (80%) | 15 of 15 (100%) |
| Clean cases with a false alarm, reported run | 2 of 5 (40%) | 0 of 5 (0%) |
| Bugs caught, all runs | 32 of 45 (71%) | 42 of 45 (93%) |
| Precision, all runs | 36 of 45 (80%) | 49 of 50 (98%) |
| Clean cases with a false alarm, all runs | 6 of 15 (40%) | 1 of 15 (7%) |
| Caught, needs another file, all runs | 15 of 24 (62%) | 24 of 24 (100%) |
| Cost of a review | $0.0006 | $0.0014 |
| Seconds for a review | 4.15 (1.65 to 12.28) | 6.02 (2.34 to 15.91) |
| Steps in a review | 1.0 (1 to 1) | 2.48 (1 to 4) |

The reported run meets all three targets. The tools stay, by a rule that was fixed before these runs. One easy bug got worse: it was caught in 2 of 3 runs without tools, and in none with them. Three findings on clean pull requests were a matter of judgment. Counted as false alarms, they would raise 1 of 15 to 4 of 15, and the tools would still stay. The final cases had also been used once before, for the first score. See the [decision](docs/decisions/001-agent-tools.md), the [full comparison](eval/results/004-agent-tools/comparison.md) and the [notes on the grading](eval/results/004-agent-tools/notes.md).

## With a loop that tests its own fixes

Next, the agent tried to fix every finding of the version with tools, in 3 runs. It writes a patch and its own test, and sees the results. A fix is **verified** only if a hidden test passes too, which the agent never sees. A bug that the review missed counts as not fixed.

| Metric | Reported run | All 3 runs |
|---|---|---|
| Bugs with a verified fix | 14 of 15 (93%) | 42 of 45 (93%) |
| Bugs fixed by the suggested code of 004 | 7 of 15 (47%) | 20 of 45 (44%) |
| Tested fixes for planted bugs that are verified | 14 of 14 (100%) | 41 of 41 (100%) |
| Bugs fixed at the first try | 9 of 15 (60%) | 27 of 45 (60%) |
| Cost | $0.0264 | $0.0933 |

"The suggested code of 004" is the code that the reviewer adds to some findings, without running it. 20 of its 21 suggestions are right, but most findings have none.

Three bugs have no verified fix: `h8m1` in runs 1 and 3, where the agent fixed another problem at the same place, and `p7d6` in run 2, where the patch was right but the agent's own test was broken. In run 2, the fix for `h8m1` was partly luck, because the finding was about something else.

**The agent never declined a finding.** One of the 50 was graded wrong, and it still got a fix that passed its own test. So "tested" doesn't show that the finding was right, and a person has to decide. The cases are small and synthetic, and the grades behind the third row are provisional. See the [decision](docs/decisions/002-fix-loop.md), the [full results](eval/results/005-fix-loop/score.md) and the [notes](eval/results/005-fix-loop/notes.md).

## Run the tests

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
```

## Review a test case

Put your own OpenAI key in `.env`, as `.env.example` shows. Each review calls OpenAI and costs money.

```bash
uv run --env-file .env python -m sentinelpr.review w3k7
```

## How it is built

Each feature goes through a spec, a plan and small tested tasks before any code is written.

- `projectstackandspecs.md`: the full plan
- `docs/constitution.md`: the principles
- `docs/decisions/`: important choices, with their evidence
- `specs/`: one folder per feature
