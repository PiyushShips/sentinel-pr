# SentinelPR

A portfolio AI agent that reviews GitHub pull requests, suggests fixes, tests its own patches and leaves every merge to a human.

## Read first

- `projectstackandspecs.md`: the locked plan (stack, specs, targets, limits). It wins if another file disagrees.
- `docs/constitution.md`: the principles every feature must follow.
- `specs/<feature>/`: `spec.md`, then `plan.md`, then `tasks.md` for the feature in progress.

## Status

`000-cases` is complete (2027-01-01). Its spec and the constitution were approved on 2026-12-31. Its plan and tasks were approved the same day, with harder bugs added to the spec (Change 1). T1 and T2 are complete (2026-12-31): project setup and the whole sample app, which now stays fixed. T3 is complete (2027-01-01): the case checker and the first 3 tuning cases (`t8m2`, `w3k7`, `h5r9`). The user approved the 3 cases, their levels and the proposed numbers. T4 is complete (2027-01-01): 5 more tuning cases (`b9x3`, `q6n4`, `j2v8`, `r4c7`, and the clean `d5p1`), so all 8 exist and pass the checker. The user accepted each new case and its level. T5 is complete (2027-01-01): the first 7 final cases (bugs `c8v3`, `k5z1`, `p7d6`, `y2h4`, `g9t2`, and the clean `n3x8` and `f6b7`), and all 15 cases pass the checker. The user accepted each new case and its level. T6 is complete (2027-01-01): 7 more final cases (bugs `m4s7`, `w9c2`, `a6j5`, `v2q8`, `e8r3`, and the clean `u7b1` and `l5y6`), and all 22 cases pass the checker. The user accepted each new case and its level. T7 is complete (2027-01-01): the last 6 final cases (bugs `x2k9`, `b4f7`, `h8m1`, `s3w6`, `r7d2`, and the clean `z5t4`), and all 28 cases pass the checker. T8 is complete (2027-01-01): the set is frozen as version 1.0, and the report is saved. The user confirmed that all 28 cases are reviewed.

`001-reviewer` is complete (2027-01-01). Its spec, plan and tasks were approved on 2027-01-01, with the output limit raised to 25,000 tokens (Change 1). T1 is complete (2027-01-01): settings, reading a diff with line numbers, and checking findings. T2 is complete (2027-01-01): the instructions for the model (prompt version 1), the request, and clear errors for every failure, all tested with a fake OpenAI. T3 is complete (2027-01-01): the command, the cost and the saved result, and the first live review, of `w3k7`, which finished and is saved. T4 is complete (2027-01-01): all 8 tuning cases and the injection test were run once with prompt version 1, and are saved. The user read the findings and kept prompt version 1.

`002-github-review` is complete (2027-01-01). Its spec, plan and tasks were approved on 2027-01-01, with Change 1 the same day: a finding within 3 lines of an old comment is a repeat. The agent runs in `PiyushShips/sentinel-pr-demo` (local copy in `../sentinel-pr-demo`), where 3 PRs were reviewed. The user committed a suggestion with one click. The results are in `eval/results/002-github-review/`, and `tasks.md` says what happened on each PR. The PRs stay open, and the demo's workflow names the agent's commit, so a new version needs a change there.

`003-baseline` is complete (2027-01-02). Its spec, plan and tasks were approved on 2027-01-01. T1 is complete (2027-01-01): the command that runs the final cases, tested with a fake OpenAI. T2 is complete (2027-01-01): grading and the summary, tried on the tuning results. The user practiced grading and approved the cost of T3. T3 is complete (2027-01-01): 3 runs, 60 of 60 reviews finished, 45 findings. Nothing in `sentinelpr/`, `cases/` or the prompt may change because of them. The final cases have now been used, and no more runs are allowed.

Change 1 is made (2027-01-02): the spec, plan, tasks and `projectstackandspecs.md` say that every finding is graded against the answer key, and don't say who grades. The README and `notes.md` say that the grades weren't checked by an independent person, so the score is provisional. Keep that wording. T4 is complete (2027-01-02): all 45 findings have a grade, and 5 have a second one. With these grades, the reported run caught 10 of 15 bugs, with 12 of 15 correct findings and false alarms on 2 of 5 clean cases.

T5 is complete (2027-01-02): the README shows the score, and `tests/eval/test_published.py` compares it with `summary.json`. `/run-eval` exists, and was tried up to the paid step without a request.

`004-agent-tools` is complete (2027-01-02). Its spec was approved on 2027-01-02, with the rule that decides whether the tools stay (R15). That rule can't change after the final runs start. Its plan and tasks were approved the same day. T1 is complete (2027-01-02): the project loader and the two tools, in `sentinelpr/project.py`. T2 is complete (2027-01-02): the loop in `sentinelpr/agent.py`, its limits, the saved steps, and the first prompt with tools (version 2, `prompts/review_with_tools.md`), all tested with a fake OpenAI. T3 is complete (2027-01-02): the tools are on for the command, and 2 live reviews are saved in `eval/results/004-agent-tools/tuning/`. `t8m2` was found, and an injected comment in other files didn't stop the agent. The user approved prompt version 2 before them.

T4 is complete (2027-01-02): one tuning run with prompt version 2 found 6 of 6 planted bugs, and nothing on the 2 clean cases. The user kept the prompt and the limits, which are now final. T5 is complete (2027-01-02): `scripts.eval.run` gives the agent its tools, and `scripts.eval.compare` compares a version with 003 and applies the rule.

T6 is complete (2027-01-02): 3 runs with tools, 60 of 60 reviews finished, 50 findings to grade, not graded yet. Nothing in `sentinelpr/`, `cases/`, the prompt, the limits or the rule in `scripts/eval/compare.py` may change because of them, and no more runs are allowed.

T7 is complete (2027-01-02): all 50 findings have a grade, and 5 have a second one. No independent person checked them, so the result is provisional. `notes.md` says what was looked at again.

T8 is complete (2027-01-02): the summary, the comparison and the decision are saved, and the README shows both versions. The rule says keep the tools: over all 3 runs, 42 of 45 bugs, 1 of 15 clean cases with a false alarm, 49 of 50 correct findings. The decision is the same if the three judgment grades count as wrong (4 of 15, 46 of 50). `h8m1` got worse, from 2 of 3 to 0 of 3, and nothing may be tuned because of it. `tests/eval/test_published_tools.py` checks the published numbers. The details are in `docs/decisions/001-agent-tools.md`.

T9 is complete (2027-01-02): the GitHub job downloads the archive of the reviewed commit, reads it in memory and gives it to the agent (`load_project` in `sentinelpr/github.py`, `from_archive` in `sentinelpr/project.py`). The demo's workflow names agent commit `fae48c0`. Demo PR #4 (`short-names`, from `t8m2`) was reviewed with tools, and the planted bug was found on the right line. The result is in `eval/results/004-agent-tools/github/`. The PR stays open.

`005-fix-loop` is complete (2027-01-02). Its spec was approved on 2027-01-02, with the rule that decides whether 007 is built on it (R16). That rule can't change after the final runs start. It fixes the saved findings of 004, and runs the model's code in the sandbox of macOS (`sandbox-exec`). Its plan and tasks were approved the same day. T1 is complete (2027-01-02): `sentinelpr/box.py` runs tests in the box, with the rules in `box.sb`. The project is read-only in it. `(deny process-info*)` must stay in the rules, because without it code can read the key of our own program. The box works only on a Mac, and doesn't limit memory.

T2 is complete (2027-01-02): `sentinelpr/patch.py` checks a patch and a new test before anything runs, and `sentinelpr/trial.py` runs one try on copies of the project. Changed lines are added plus removed lines. The known fixes of all 6 tuning bugs are accepted.

T3 is complete (2027-01-02): `sentinelpr/fixer.py` is the fix loop, tested with a fake OpenAI. Its limits are in `[fix]` in the settings, and its prompt is `prompts/fix.md` (version 1), which the user hasn't read yet. Reviews and fixes share `sentinelpr/loop.py`. `tests/reviewer/reviews_of_004.json` was recorded before that move and shows that the reviewer is the same. Never make that file again to get a test to pass.

T4 is complete (2027-01-02): `scripts/fix/run.py` fixes the tuning findings, and the first live fix, of `t8m2`, was "tested" on the first try for $0.001423. It is saved in `eval/results/005-fix-loop/tuning/`, and `notes.md` there describes it.

T5 is complete (2027-01-02): `scripts/fix/score.py` runs the hidden tests on saved fixes and applies the rule of R16, and `scripts/fix/run.py final` does the 3 final runs, which haven't started.

T6 is complete (2027-01-02): tuning run 1 with prompt version 1 gave a verified fix for 6 of 6 tuning bugs, for $0.0114, and the suggested code of 004 fixed 4 of 6. The user kept the prompt and the limits, which are now final. Nothing in `sentinelpr/`, `cases/`, `scripts/fix/` or the rule may change before the final runs are scored.

T7 is complete (2027-01-02): 3 final runs, 50 of 50 fixes have a result, 49 of them "tested", for $0.0933. They aren't scored yet, and no more runs are allowed.

T8 is complete (2027-01-02): the rule says build `/fix` (007) on this loop. Over all 3 runs, 42 of 45 bugs have a verified fix, against 20 of 45 with the suggested code of 004, and 41 of 41 tested fixes for planted bugs are verified. The agent never declined, also not the one wrong finding, so "tested" doesn't show that a finding is right, and `/fix` has to say so. The details are in `docs/decisions/002-fix-loop.md`, and `tests/fixer/test_published_fixes.py` checks the published numbers. Nothing may be tuned because of these results.

`006-dashboard` is in progress. Its spec was approved on 2027-01-02, with Vitest, Testing Library and jsdom as the only new tools, and with a minimalist look in the style of Apple's website (R15), without copying anything from Apple. R8 and R12 are checked by hand. Its plan and tasks were approved the same day. T1 is complete (2027-01-02): `scripts/dashboard/build.py` makes the data of the website in `frontend/public/data/`, which git ignores. It works out every number, list and label, so the frontend must never calculate one. It stops at a missing, broken or unknown result file, so a new result file means a change there.

T2 is complete (2027-01-02): `frontend/` has the look, the addresses and the overview page, and the user approved the look. All colors are in `frontend/src/theme.css`, and a test finds any other. The first page loads about 200 KB, compressed, and the limit is 300 KB. Never type a result into the frontend: if a page needs a new number, `build.py` has to make it.

T3 is complete (2027-01-02): the evaluation page, with both comparisons, the two rules, every failure and every case. Open each new page at a width of 360 pixels in a real browser, because jsdom can't see sideways scrolling. A box that scrolls needs the class `relative`, or hidden text makes the page wider.

T4 is complete (2027-01-02): the list of all 128 reviews with filters, and the details of each, with the diff, the findings on their lines, the planted bug, dropped findings and the steps. `Trace`, `Facts`, `Code` and `Diff` in `frontend/src/parts/` are made to be used for fixes too.

**Next step:** T5 of `006-dashboard`, when the user says so: the details of each fix. For 007: the box works only on a Mac, so it needs another safe place to run tests, and the output of failed tests contains the full path of the project, with the user name. Raise `FIX_PROMPT_VERSION` in `sentinelpr/request.py` whenever `fix.md` changes after its first live run. Code from the model or a pull request runs only through `box.run_tests`, also when it is scored. Never show the findings of a run before they are graded. Ask before every step that changes something on GitHub. Ask the user before each extra live run. `sentinelpr/prompts/review.md` stays as it is, because 003 measured it. Raise `TOOLS_PROMPT_VERSION` in `sentinelpr/request.py` whenever `review_with_tools.md` changes after its first live run.

At the end of every task, update this section and the next step, so that a new session can continue without the old chat.

## Working rules

1. Don't write code without an approved spec and task. "Approved" means the file's status line says so, and only the user can approve.
2. Stop after each stage (spec, plan, each task) and wait for the user. An "ok" to an explanation is not approval to build.
3. If something needs to change, update the spec first, then the plan and tasks, then the code.
4. Use only the locked stack. To change it, bring evidence and ask first.
5. Never invent or estimate a result. Only numbers from saved files in `eval/results/` go in the README or dashboard.
6. Never tune on the final cases, and never show the agent an answer key or hidden test.
7. Keep secrets in `.env` or GitHub Actions secrets. Don't read `.env`, and don't ask the user to paste keys into chat.
8. The user commits and pushes. At the end of a task, say it is ready and suggest a short message.
9. Explain each step in simple words: what it is and why it matters.

10. Keep planted bugs medium to hard, but fair (spec 000, Change 1). The sample app itself must have no accidental bugs.
11. Two GitHub repositories: `sentinel-pr` now, and `sentinel-pr-demo` from 002. See section 1.3 of the plan.

## Stack

- **Agent:** Python 3.13, `uv`, OpenAI SDK, Pydantic, PyGithub, pytest
- **Automation:** GitHub Actions
- **Dashboard:** React, Vite, TypeScript, Tailwind, Recharts, on GitHub Pages. Tests: Vitest, Testing Library, jsdom
- **Version 2 only:** FastAPI, Mangum, SQLAlchemy, Neon Postgres, AWS Lambda, AWS SAM

**Not using:** Semgrep, LangChain, LangGraph, DynamoDB, a vector database.

## Commands

- `uv sync`: install everything (Python 3.13)
- `uv run pytest`: run all project tests. It is faster to run `tests/dashboard`, `tests/eval`, `tests/fixer`, `tests/github`, `tests/reviewer` and each file in `tests/cases` at the same time. This also runs the sample app's own tests with the network blocked
- `cd cases/app && uv run python -m pytest`: run only the sample app's tests
- `cd cases/app && uv run python -m splitapp.cli --help`: use the sample app. It saves to `splitapp.json` in the current folder unless `--file` is given
- `uv run python -m scripts.cases.check`: check the sample app, every test case and the frozen version, and save the report in `eval/results/000-cases/`. Free, no key
- `uv run python -m scripts.cases.freeze 1.1 --reason "..."`: freeze the cases under a new version after a change to `cases/`. Ask the user first
- `uv run --env-file .env python -m sentinelpr.review w3k7`: review one tuning case, or `all` 8. **Calls OpenAI and costs money**, so ask the user first. The agent has its tools if `[tools] enabled` is `true` in `sentinelpr/settings.toml`. Saves in `eval/results/004-agent-tools/tuning/`, or in `eval/results/001-reviewer/` without tools
- `uv run --env-file .env python -m scripts.reviewer.injection`: one live review of a PR that tells the reviewer to report nothing. With `--tools`, the text is in files that the PR doesn't change. **Costs money**, so ask first
- `uv run python -m scripts.demo.build ../sentinel-pr-demo`: build the demo repository in a new local folder, with the newest pushed agent. Free, and it pushes nothing
- `uv run python -m scripts.eval.run`: check that the evaluation can start, and say how many reviews it would make. Free. With `--spend` and `--env-file .env` it reviews the 20 final cases 3 times, which **costs money** and is done only once, in T3
- `uv run python -m scripts.eval.grade`: grade the findings of the 3 runs, one at a time. `--practice` tries it on 2 tuning findings, and `--change ID` changes a grade. The user runs it in their own terminal
- `uv run python -m scripts.eval.summary`: work out the score from the saved runs and grades. Free
- `uv run python -m scripts.eval.compare --name 004-agent-tools`: compare a version with tools with 003, and apply the keep-or-drop rule. Free, after both summaries exist
- `uv run python -m scripts.fix.run t8m2`: check that the tuning findings of 004 can be fixed, for one case or `all` 7. Free. With `--spend` and `--env-file .env` it really fixes them, which **costs money**, so ask first. Saves in `eval/results/005-fix-loop/tuning/`. Works only on a Mac
- `uv run python -m scripts.fix.run final`: say how many final fixes are left to make. Free, after everything is committed. With `--spend` and `--env-file .env` it makes the 50 fixes of the 3 final runs, which **costs money** and is done only once, in T7
- `uv run python -m scripts.fix.score <file>`: run the hidden tests on one tuning run of 005, by its file name, or on `final`. Free. This is the only command of 005 that opens the answers
- `uv run python -m scripts.dashboard.build`: make the data of the website from the saved results. Free, takes about 2 seconds
- `cd frontend && npm install`: install the packages of the website, once
- `cd frontend && npm run data && npm run dev`: make the data and open the website on the laptop, at the address that it prints
- `cd frontend && npm test`: test the pages. It needs the data, and takes about 1 second. `npm run build` checks the types and builds the website in `frontend/dist/`
- The other three `scripts.eval` commands also take `--name 004-agent-tools`, to measure a later feature in a folder of its own. Without it, they use `003-baseline`

Add each new command here once it exists and has been run successfully.

## Skills

- `/write-spec <feature>`: draft a spec, then stop for approval
- `/plan-feature <feature>`: turn an approved spec into a plan and tasks, then stop for approval
- `/build-task <feature> <task>`: build one approved task, run its tests, then stop
- `/run-eval`: measure a later version on the final cases, in the same way as 003. It stops before the paid step and asks
