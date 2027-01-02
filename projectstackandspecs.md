# SentinelPR: final stack and specs

Finalized 2026-12-31 from the planning chat. This is the single source of truth. If another file disagrees, this one wins.

**Project:** SentinelPR, a portfolio AI agent that reviews GitHub pull requests, suggests fixes, tests its own patches and leaves every merge to a human.

**Target role:** GenAI engineer.

**Status:** planning only. No app code exists.

---

# Part 1: Tech stack

## 1.1 Locked stack

| Layer | Tool | Version |
|---|---|---|
| Agent | Python 3.13, `uv`, OpenAI SDK, Pydantic | 1 |
| Agent loop | Plain Python with OpenAI tool calling | 1 |
| Model | OpenAI `gpt-6-luna` to start, set in one settings file | 1 |
| GitHub | PyGithub | 1 |
| Automation | GitHub Actions | 1 |
| Tests | pytest | 1 |
| Storage | JSON files in the repository | 1 |
| Dashboard | React, Vite, TypeScript, Tailwind, Recharts | 1 |
| Dashboard tests (added 2027-01-02, development only) | Vitest, Testing Library, jsdom | 1 |
| Dashboard hosting | GitHub Pages | 1 |
| API | FastAPI, Mangum | 2 |
| Database | Neon Postgres, through SQLAlchemy | 2 |
| API hosting | AWS Lambda with a Function URL, deployed with AWS SAM | 2 |

**Not using:** Semgrep, LangChain, LangGraph, DynamoDB, a vector database.

**Docker:** not planned. 007 may propose it if it is the safest way to run tests away from the API key.

## 1.2 Architecture

```text
Review:   PR opened -> GitHub Actions -> agent (diff + read_file + search_code) -> OpenAI
          -> checked findings -> comments on exact lines, with one-click suggestions
Fix:      a collaborator comments /fix -> patch + new test -> run tests -> retry, at most 3 tries
          -> separate PR -> a human merges or closes it
Measure:  saved cases -> the same agent -> saved results -> README and React dashboard
Live demo (version 2):
          React -> FastAPI on Lambda -> Neon (cache, limits) -> the same agent, read-only -> React
```

## 1.3 Two repositories

| Repository | Holds |
|---|---|
| `sentinel-pr` | Agent, cases, evaluation, dashboard, and later the API |
| `sentinel-pr-demo` | A copy of the sample app, with real PRs, agent comments and fix PRs to show interviewers |

The demo repository runs a fixed version of the agent from `sentinel-pr`. A PR therefore can't change the agent that reviews it, and the answer key isn't in the repository under review.

Results from demo PRs are saved as GitHub Actions artifacts. The user commits them to `eval/results/`, and a script makes the dashboard's data from there during each build (006). The review job never needs permission to push code.

## 1.4 Hosting and cost

Free plans change. **None of these limits has been checked yet.** Check each one in the spec that first uses it, and prefer services that need no card.

| Part | Service | Expected cost |
|---|---|---|
| Automation | GitHub Actions, public repositories | Free |
| Dashboard | GitHub Pages, public repository | Free |
| Database | Neon free plan | Free |
| API | AWS Lambda, the user's existing account | Expected to be free at demo traffic; depends on the account's plan |
| Model | OpenAI, prepaid | Paid. No estimate until 001 measures a review |

## 1.5 Main risks

1. **Running code next to a secret.** `/fix` runs code from a PR and code the model wrote. The tests must run where the OpenAI key and a write token can't be reached. 007 proves this first.
2. **Prompt injection.** A PR can contain instructions aimed at the agent. It has no tool to merge, approve or run commands, and its output is checked before it is used.
3. **Too many false alarms.** A noisy reviewer is ignored, so precision is measured from the first evaluation.
4. **A small test set.** With 15 bugs, one bug is about 7 points. Always show counts.
5. **GitHub limits.** Suggestions work only on lines in the diff. PRs opened with the built-in Actions token may not start other workflows, and opening them may need a repository setting. 002 and 007 check these early.

---

# Part 2: Spec-driven development

## 2.1 The loop

```text
/write-spec -> user approves -> /plan-feature -> user approves
-> /build-task (repeat) -> /run-eval (from 003 onward) -> user commits
```

Each feature has three files: `spec.md` (what, and how we check it), `plan.md` (how) and `tasks.md` (small steps, each with a test).

## 2.2 Project structure

```text
CLAUDE.md                  # status, stack, commands, rules
docs/
  constitution.md          # principles that always apply
  decisions/               # important choices, with evidence
specs/                     # one folder per feature in 2.3
.claude/skills/            # the skills in 2.4
sentinelpr/                 # the agent
cases/
  app/                     # the sample app
  tuning/  final/          # test cases: what the agent may see
  answers/                 # answer key, fixes and hidden tests: never shown to the agent
eval/results/              # one file per run
frontend/                  # React dashboard, then the live demo page
tests/
```

## 2.3 Specs

Built in number order. Version 1 is 000-007. Version 2 is 008-009.

| Spec | What it must do | Done when |
|---|---|---|
| 000-cases | A small sample app, plus test PRs with known bugs and clean ones | 20 final and 8 tuning cases exist; every bug is proven by a test that fails with it and passes without it; the user has reviewed every case |
| 001-reviewer | Read a diff and return checked findings: file, line, severity, reason, suggested code. Runs on the laptop | Every finding is valid and points to a changed line; invalid model output never gets through; cost and time per review saved |
| 002-github-review | Run on real PRs through GitHub Actions: one summary, comments on exact lines, one-click suggestions | A real PR gets correct comments; a suggestion can be committed with one click; an updated PR gets no duplicate comments; fork PRs are skipped safely |
| 003-baseline | The evaluation script, and "before" results with the diff only | Bugs caught, precision, false alarms, cost and time saved for 3 runs |
| 004-agent-tools | Let the agent read files and search code, with a step limit, and save each step | "After" results on the same cases compared with 003, better or not; the decision to keep the tools recorded |
| 005-fix-loop | Write a patch and a test that shows the bug, run the tests, retry up to 3 times. Runs on the cases | Verified fix rate and attempts saved for 3 runs; limits on what a patch may change are tested |
| 006-dashboard | React pages: overview, review details, agent trace, evaluation with failures | Live on GitHub Pages; every number matches a saved result file |
| 007-fix-command | `/fix` on a real PR, which opens a separate PR | Works on a real PR; only the owner and collaborators can use it; tests can't reach the key or a write token; `main` needs a human approval; README, demo video and live link finished |
| 008-api | FastAPI with Neon, on the laptop: `POST /review`, `GET /reviews/{id}`, `GET /health` | A public PR link returns a review; the cache, usage limits and size limit are tested; nothing is written to the reviewed repository |
| 009-live-demo | The page for pasting a PR link, and the API online | A visitor can review a public PR from the live link; no key reaches the browser; speed, cost and first-request delay measured on the deployed app |

**Version 1 is finished after 007.** Start applying then.

## 2.4 Skills

| Skill | What it does | Create |
|---|---|---|
| `/write-spec` | Drafts a spec with a check for every requirement; stops for approval | Now |
| `/plan-feature` | Turns an approved spec into a plan and small tested tasks; stops for approval | Now |
| `/build-task` | Builds one task, runs its tests, stops | Now |
| `/run-eval` | Runs the same cases each time; saves and compares every run | During 003 |
| `/update-results` | Updates the README using only saved result files | After 004 |

## 2.5 Metrics and targets

Targets are proposed and aren't results. Adjust them after the baseline, with a written reason. All use the final cases.

| Metric | How it's measured | Target |
|---|---|---|
| Bugs caught | Planted bugs with a correct finding, of 15 | 11 of 15 |
| Precision | Correct findings / all findings | 70% |
| False alarms | Clean cases with at least one wrong finding, of 5 | At most 1 |
| Verified fixes | Bugs fixed, of 15, by the rule below | 8 of 15 |
| Average attempts | Tries per verified fix, at most 3 | Reported only |
| Cost and time | Per review and per fix | Reported only |
| Fix PRs accepted | `/fix` PRs merged / opened | Reported only, since the user decides on their own demo |

**A finding is correct** when it names a real problem in the right place. Every finding is graded against the answer key, without showing which version made it.

**A fix is verified** only if all three are true:

1. The case's hidden test fails before the patch and passes after it.
2. All existing tests still pass.
3. The agent never saw the hidden test.

**Runs:** each version runs 3 times. The first run is the reported one, and the other two show how much results vary.

**The test the agent writes:** a planted bug passes the app's existing tests, so passing them proves little. The agent must also write a test that fails before its patch and passes after it. This is what "tests passed" means on a `/fix` PR.

## 2.6 Rules

1. No code without an approved spec and task.
2. Change the spec first, then the plan and tasks, then the code.
3. A feature isn't done until its result is saved, even if it is disappointing.
4. Each result file records the date, git commit, model, settings and case set version.
5. Tune only on the tuning cases, never on the final ones.
6. If a case changes, raise the case set version and rerun every version being compared.
7. Only measured numbers go in the README or resume, always with their counts.
8. Fixes in the live demo are labeled "suggested, not tested". Only evaluation and `/fix` results can say "verified".

## 2.7 Safety and usage limits

- The agent has no tool to merge, approve or push to `main`.
- Branch protection requires a human approval on `main`.
- Only the owner and collaborators can use `/fix`, and never on a fork.
- A patch can't change workflow files or existing tests, and has a size limit.
- PR content is untrusted data, never instructions.
- OpenAI credit is prepaid, with auto-recharge off.

Live demo limits, all proposed: 3 reviews per visitor and 30 in total a day, 500 changed lines per PR, public `github.com` PR links only. A PR commit that was already reviewed returns the saved result. Visitor addresses are stored only as a keyed hash.

---

# Part 3: Still open

- Whether another product already uses the name SentinelPR: not checked. Check before creating the repositories
- GitHub repositories: the user creates them when building starts
