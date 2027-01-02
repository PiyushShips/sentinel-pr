# 003-baseline: plan

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Spec:** `spec.md`, approved 2027-01-01

## Approach

Nothing in `sentinelpr/` changes, because it is what we measure. The evaluation is a separate set of small commands in `scripts/eval/`: run, grade, summarize. They share only files, so the part that talks to OpenAI never needs the answers, and the scores can be worked out again at any time for free. Everything is built and tested with a fake OpenAI and the saved tuning results before the final cases are used.

**Change 1 (approved 2027-01-01):** every finding is graded against the answer key, and this plan no longer says who grades. The reason is in the spec.

## Components and files

| File | Purpose | Reads the answers? |
|---|---|---|
| `scripts/eval/run.py` | Reviews the 20 final cases, 3 times by default | No |
| `scripts/eval/findings.py` | Collects the findings of all runs, and gives each an ID and its place in the order | No |
| `scripts/eval/grade.py` | Shows one finding at a time and saves its grade | Yes |
| `scripts/eval/proofs.py` | Runs the test of a claim on the code of its PR | No |
| `scripts/eval/summary.py` | Works out the metrics and writes `summary.json` and `summary.md` | Yes |
| `eval/results/003-baseline/proofs/` | One small test for each "other real problem" | No |
| `.claude/skills/run-eval/SKILL.md` | The steps to measure a later version in the same way | |
| `tests/eval/` | Tests, with made-up runs and grades | |

**No new packages.**

## How the main parts work

**Running.** Before the first request, the command checks that:
- the cases match the frozen version
- `sentinelpr/`, `cases/`, `pyproject.toml` and `uv.lock` have no uncommitted changes
- the key is there, and the user gave the option `--spend`

Then it makes the 3 runs one after the other, each with its own result file. If it stops halfway, the file stays and the run is incomplete. `--finish <file>` then reviews only the cases that are missing, or that failed because of the key, the credit or the connection. This goes in a second file that names the first. Any other failure stays a failure. The command refuses a fourth run, and doesn't show the findings, so that the grading stays blind.

**A detail:** each result file has the field `uncommitted_changes`. It will say `true` from the second run on, because the first result file is itself new. The check above is what proves that the agent didn't change, and the summary explains this.

**Order of grading.** Each finding gets an ID made from its run, case and position. The cases come in a fixed mixed order, and so do the findings inside each case. Findings on the same case come together, so that each PR is read once and the same claim is graded in the same way. Nothing shows which run a finding is from.

**The grading screen.** For each finding, the terminal shows:
1. the PR's title, and the path of its diff
2. the code around the lines
3. the finding: file, lines, title and reason
4. for a case with a bug, the planted bug, its lines, and whether the finding is within 3 lines of them
5. what a proof showed, if there is one

A grade and a short reason are typed in. They are saved right away, so grading can stop and go on later.

**Proofs.** I go through the findings that don't point to the planted bug, and try each claim with a small test. I report only what the code did, not a grade. The tests are saved, and one command runs them all.

**Changed grades.** The grades file is a list that only grows. The newest grade for a finding counts, and a changed one needs a reason.

**The summary** refuses to start if a finding has no grade, if an "other real problem" has no proof that runs, or if the runs differ in commit, model, prompt, settings or case set version.

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| A grading screen in the terminal | A spreadsheet or a web page | It saves each grade with the right ID, and can't be filled in wrongly. A page would take longer to build and be used only a few times |
| Group findings by case | Mix everything | Reading a PR once saves a lot of time. The run stays hidden |
| The screen shows the planted bug | Hide it | Nobody can say "planted bug" without it |
| One review at a time | Several together | The times stay comparable with 001, and we stay far from any rate limit |
| Grade each finding by its meaning | A script that compares lines | The right line with the wrong reason isn't a correct finding. The script only shows whether the lines are close |

## Risks

| Risk | What we do |
|---|---|
| **A mistake in the evaluation shows up after the final cases were used (main risk).** | The whole path is tried first on the saved tuning results, for free |
| Grading gets careless after many findings | It can be spread over several days. At the end, 5 findings are graded again without showing the first grade, and the summary shows how many agree |
| The score is disappointing | It is published anyway. Improving it is the job of 004 |
| The credit runs out in the middle | `--finish` continues, and both files are kept |
| We are tempted to improve the prompt after seeing the results | Not in this feature. Later changes use only the tuning cases |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 Three runs | T1, T3 |
| R2 The same agent | T1, T2, T3 |
| R3 Every run is kept | T1, T2 |
| R4 Failed reviews | T1, T2 |
| R5 No answers for the agent | T1 |
| R6 No accidental cost | T1 |
| R7 Every finding is graded | T2, T4 |
| R8 Blind grading | T2 |
| R9 Grades can be checked | T2 |
| R10 Worked out from files | T2, T5 |
| R11 Listed by case | T2, T5 |
| R12 Published as they are | T5 |
