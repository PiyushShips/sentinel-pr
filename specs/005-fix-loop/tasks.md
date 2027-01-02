# 005-fix-loop: tasks

**Status:** Approved 2027-01-02
**Plan:** `plan.md`

Build in order. Stop after each task. T4, T6 and T7 call OpenAI, and the user approves each of them first. The others are free.

- [x] **T1. The box (riskiest)**
  - **Do:** write `box.py` and its pytest plugin.
  - **Covers:** R5, R6
  - **Test:** code in the box tries to read a made-up secret, the answers and the user's folder, to write outside, to use the network, and to start a program or a second process. All are blocked, and the same code without the box succeeds. An endless loop and endless output are stopped, and nothing keeps running. No key is in the environment. Without a working box, nothing runs. The app's own tests pass in it, and each test is reported by name.

- [x] **T2. The patch and one try**
  - **Do:** write `patch.py` and `trial.py`.
  - **Covers:** R2, R3
  - **Test:** each limit is reached and passed once. Tests, test settings, hidden files, new files, `..` and absolute paths are refused before anything runs. Old text that is missing or there twice is refused. A test that passes without the patch, fails with it, or fails through an import or syntax error isn't accepted. A patch that breaks, skips or removes an existing test isn't accepted. The known fixes of the tuning cases, with their hidden tests as the new test, are accepted. The original folder doesn't change.

- [x] **T3. The fix loop, with a fake OpenAI**
  - **Do:** save the requests of made-up reviews, then move the shared parts to `loop.py`. Write `fixer.py` and the first `fix.md`. Add the settings and the saved steps.
  - **Covers:** R1, R4, R7, R8, R9, R10
  - **Test:** reviews send exactly the same requests as before the move, except for the markers. A fix ends in each of the four results. One passes on the third try, and another stops after it. The next request holds the last output, which can't close its section. Every limit in R9 is reached once, and none gives "tested". No request holds a grade, a finding ID, a case ID or an answer. A saved fix can be tried again with the same result. The cost is the sum of all calls.

- [x] **T4. The first live fix (paid: 1 or 2 fixes)**
  - **Do:** write `scripts/fix/run.py` for the tuning findings. The user reads the prompt first. Then fix the finding on `t8m2`.
  - **Covers:** R1, R10
  - **Test:** the fix finishes with any of the results except "failed", and every step is saved. The user sees the patch, the test, the tries and the cost.

- [x] **T5. The score**
  - **Do:** write `scripts/fix/score.py`, and the part of `run.py` for the final runs.
  - **Covers:** R8, R12, R13, R14, R16
  - **Test:** made-up fixes give known numbers, including one that passes only the agent's own test. The rule gives "yes" exactly at its limits and "no" just past each one, and when there are no fixes. Scoring twice gives the same file. `run.py` never opens the answers or the grades. A fourth run is refused, and so is a run with changes that aren't committed. Scoring the final cases is refused until all 3 runs are complete.

- [x] **T6. Tuning (paid: 7 fixes for each version, at most 3 versions)**
  - **Do:** fix the 7 tuning findings, and score them. Change the prompt only if the results show a clear weakness. Ask before each run.
  - **Covers:** R11
  - **Test:** every run is saved, with the reason for each change in `notes.md`. No reason names a final case. The version is chosen by the order in the plan. The user has read the patches, and the limits are final.

- [x] **T7. The 3 final runs (paid, and only once: 50 fixes)**
  - **Do:** the user commits everything and approves the cost, which is worked out from T6.
  - **Covers:** R12
  - **Test:** 3 files with 15, 17 and 18 fixes, from one commit. No key in any file. The user hears about failures before anything is run again. From here on, no prompt, limit, rule or case changes.

- [x] **T8. The result and the decision**
  - **Do:** score the 3 runs and the suggested code. Write `docs/decisions/002-fix-loop.md`. Update the README.
  - **Covers:** R13, R14, R15, R16
  - **Test:** a test compares the README's numbers with the saved files. Bugs that weren't fixed and "tested" fixes that aren't verified are shown too. The decision is the one that the rule gives.
