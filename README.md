# SentinelPR

An AI agent that reviews GitHub pull requests, suggests fixes, tests its own patches and leaves every merge to a human.

**Status:** in development. The agent isn't built yet, and there are no results to report.

## What works today

The sample app that the agent will be tested on: a small shared-expenses app in `cases/app/`. Next come realistic pull requests with planted bugs, so that the agent can be scored against known answers. The app and its pull requests are synthetic.

## Run the tests

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
```

## How it is built

Each feature goes through a spec, a plan and small tested tasks before any code is written.

- `projectstackandspecs.md`: the full plan
- `docs/constitution.md`: the principles
- `specs/`: one folder per feature
