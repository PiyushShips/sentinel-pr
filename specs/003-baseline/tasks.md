# 003-baseline: tasks

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Plan:** `plan.md`

Build in order. Stop after each task. T1, T2, T4 and T5 are free. Only T3 calls OpenAI.

- [x] **T1. The run command, with a fake OpenAI**
  - **Do:** write `scripts/eval/run.py`.
  - **Covers:** R1, R2, R3, R4, R5, R6
  - **Test:** 3 runs review each of the 20 final cases once per run, and save 3 files. Without `--spend`, with changed agent code, or with a changed case, no request is made. A run works while the answer folder can't be read, and no request holds a case ID. `--finish` reviews only missing cases and connection, key or credit failures, and leaves the first file as it was. The command from 001 still refuses final cases.

- [x] **T2. Grading and the summary**
  - **Do:** write `findings.py`, `grade.py` and `summary.py`. Try them on the saved tuning results from 001, in a temporary folder.
  - **Covers:** R2, R3, R4, R7, R8, R9, R10, R11
  - **Test:** made-up runs and grades give numbers that were worked out by hand, including no findings at all, two findings on one bug, a failed review on a bug case and on a clean case, and a real problem on a clean case. The screen shows no run, version, severity or cost. The order is always the same. Stopping and starting again loses no grade. A changed grade keeps the old one. The summary refuses missing grades, missing proofs and runs that differ. The user grades 2 tuning findings to try the screen.

- [x] **T3. The 3 runs on the final cases (paid, and only once)**
  - **Do:** the user commits T1 and T2, and approves the cost. Then all 3 runs are made in one go.
  - **Covers:** R1, R2
  - **Test:** 3 files with 20 reviews each, from the same commit. No key in any file. Failures are reported to the user before anything is run again. Nothing in `sentinelpr/` or `cases/` changes from here on.

- [x] **T4. Grading**
  - **Do:** try the claims that don't point to the planted bug, and save the proofs. Then every finding is graded against the answer key, and 5 of them again (Change 1).
  - **Covers:** R7
  - **Test:** every finding has a grade and a reason. Every "other real problem" has a proof that runs. The number of equal grades in the second look is saved.

- [x] **T5. The results**
  - **Do:** make the summary. Update the README and `CLAUDE.md`. Write the `/run-eval` skill.
  - **Covers:** R10, R11, R12
  - **Test:** making the summary twice gives the same files. A test compares every number in the README's result table with `summary.json`. Missed bugs and false alarms are listed. Following `/run-eval` up to the paid step works, and makes no request.
