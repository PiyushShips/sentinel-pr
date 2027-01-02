# 004-agent-tools: tasks

**Status:** Approved 2027-01-02
**Plan:** `plan.md`

Build in order. Stop after each task. T3, T4, T6 and T9 call OpenAI, and the user approves each of them first. The others are free.

- [x] **T1. The project folder and the two tools**
  - **Do:** write `project.py`, and load the project of a case in `cases.py`. Add `[tools]` to the settings, turned off.
  - **Covers:** R1, R2, R3, R4, R5, R6
  - **Test:** both tools give the right lines and numbers, with the PR applied. Paths with `..`, absolute paths, links, hidden files, files that aren't text and files that are too large give no content, and aren't in the list. For all 28 cases, nothing that can be reached holds an answer, a hidden test or a case ID. Unknown files, bad ranges and empty searches give a short message. Long results are shortened and say so. The files on disk don't change.

- [x] **T2. The loop, with a fake OpenAI**
  - **Do:** write `agent.py` and the first `review_with_tools.md`. Change `model.py`, `request.py`, `reviewer.py` and `results.py`.
  - **Covers:** R1, R3, R5, R6, R7, R8, R9, R10, R11
  - **Test:** a review with several steps sends back each result and all earlier output. The request has exactly two tools. Every limit in R6 is reached once: reading limits lead to an answer, and the others to a failed review. File text can't close its section. A finding in a file that was only read is dropped. The trace has every step in order, and no file text or reasoning. The cost is the sum of all calls. With the tools off, the request is the one from 003 except for the markers. All earlier tests still pass.

- [ ] **T3. The first live review (riskiest, paid: 2 reviews)**
  - **Do:** connect the command, and turn the tools on. The user reads the difference between prompt version 1 and 2. Then review `t8m2`, which needs another file, and run the new injection test.
  - **Covers:** R7, R9, R11
  - **Test:** the live review finishes with at least one tool call, and its trace is saved. The user sees the steps, the tokens and the cost. The injection result is saved, whatever it is, and says whether the agent read the comment.

- [ ] **T4. Tuning (paid: 8 reviews for each version, at most 3 versions)**
  - **Do:** review the 8 tuning cases. Improve the prompt only if the findings show a clear weakness. Ask before each run.
  - **Covers:** R11, R12
  - **Test:** every run is saved, with the reason for each change in `notes.md`. No reason names a final case. The version is chosen by the order in the plan. The user has read the findings, and the limits are final.

- [ ] **T5. Ready for the evaluation**
  - **Do:** give `run.py` the project of each case. Write `compare.py`.
  - **Covers:** R13, R14, R15
  - **Test:** with a fake OpenAI, a run with tools reviews each final case once, and no request holds a case ID. The grading screen shows no steps. Made-up results give a known comparison. The rule gives "keep" exactly at its limits and "don't keep" just past each one, and also when there are no findings. Comparing twice gives the same files. The result of 003 can still be made again without a change.

- [ ] **T6. The 3 final runs (paid, and only once: 60 reviews)**
  - **Do:** the user commits everything and approves the cost, which is worked out from T4. Then follow `/run-eval`.
  - **Covers:** R13
  - **Test:** 3 files with 20 reviews each, from one commit. No key in any file. The user hears about failures before anything is run again. From here on, no prompt, limit or case changes.

- [ ] **T7. Grading**
  - **Do:** write a small test for each claim that differs from the planted bug. Then every finding is graded against the answer key, and 5 of them again.
  - **Covers:** R13
  - **Test:** every finding has a grade and a reason. Every "other real problem" has a proof that runs. `notes.md` says whether an independent person checked the grades.

- [ ] **T8. The comparison and the decision**
  - **Do:** make the summary and the comparison. Write `docs/decisions/001-agent-tools.md`. Update the README. If the rule says no, turn the tools off.
  - **Covers:** R14, R15
  - **Test:** a test compares the README's numbers with the saved files. Missed bugs, false alarms, cost, time and steps are shown for both versions. The decision is the one that the rule gives.

- [ ] **T9. On GitHub, only if the tools stay (paid: 1 or 2 reviews)**
  - **Do:** download the code of the reviewed commit in `github.py`, and give it to the review. Ask before each change on GitHub.
  - **Covers:** R16
  - **Test:** an archive with links, outside paths, hidden files and too much data gives no such file, and writes nothing to disk. If the download fails, the review fails and says so. Drafts and forks are still skipped. One real PR in the demo repository is reviewed with tools, and its trace is saved.
