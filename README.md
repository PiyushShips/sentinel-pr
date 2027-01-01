# SentinelPR

An AI agent that reviews GitHub pull requests, suggests fixes, tests its own patches and leaves every merge to a human.

**Status:** in development. It reviews real pull requests in a [demo repository](https://github.com/PiyushShips/sentinel-pr-demo/pulls?q=is%3Apr). How often it is right hasn't been scored yet.

## What works today

- **The reviewer:** reads the diff, title and description of one pull request, and returns findings with a file, lines, severity, reason and suggested code. A finding is dropped unless it starts and ends on lines that the pull request added. A review that fails is never shown as a clean one.
- **On GitHub:** opening or updating a pull request starts the agent. It comments on the lines of each finding, with code that a person can commit in one click, and keeps one summary. It can only comment. It never runs the pull request's code, and it skips drafts and forks.
- **The test cases:** 28 pull requests against a small shared-expenses app in `cases/app/`. 21 have one planted bug each, proven by a hidden test, and 7 are clean. The set is frozen, so that scores can be compared. The app and its pull requests are synthetic.

In the first run over the 8 tuning cases, 8 of 8 reviews finished, for $0.0052 in total ([saved result](eval/results/001-reviewer/20270101T071747Z-a75d67.json)). This says nothing about how many findings are correct. That is measured next, on 20 other cases.

On GitHub, 7 reviews of 3 demo pull requests all finished, for $0.0053 in total. Each took 8 to 11 seconds ([saved results](eval/results/002-github-review/)). The agent found both planted bugs and raised no problem on the clean pull request. It also raised 2 false alarms. These pull requests come from the tuning cases, so this isn't a score.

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
- `specs/`: one folder per feature
