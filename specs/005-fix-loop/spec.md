# 005-fix-loop: fix a finding, and prove the fix with a test

**Status:** Approved 2027-01-02
**Depends on:** 000-cases (version 1.0), 004-agent-tools
**Used by:** 006-dashboard, 007-fix-command

## Goal

Until now the agent only says what is wrong, and its suggested code is never tested. In this feature it takes one finding, writes a patch and a new test that shows the bug, and our code runs the tests. If something fails, the agent sees the result and tries again, at most 3 times. Then the hidden tests from 000, which the agent never sees, say whether the bug is really fixed.

It runs on the cases, on the laptop. Real pull requests come in 007.

## Inputs and outputs

**Inputs:** one finding, with the title, description, diff and project files of its pull request. The findings come from the saved reviews of 004, so no review is paid for again and every finding already has a grade. The agent doesn't see the grade.

**Outputs:** for each finding, one of four results, and every step that led to it. They go in `eval/results/005-fix-loop/`.

| Result | Meaning |
|---|---|
| Tested | The agent's own test fails before the patch and passes after it, and all existing tests pass |
| Not fixed | No try passed every check |
| Declined | The agent read the code and says that the finding isn't a real problem, with a reason |
| Failed | OpenAI or a limit stopped it. This is never shown as "not fixed" or "declined" |

**"Tested" isn't "verified".** In this spec a fix is verified only when the hidden test passes too. The agent is never told.

## Requirements

### The fix

**R1. One fix is for one finding.** The agent can use the two tools of 004, and then gives a patch and a new test, or declines.
Check: with a fake OpenAI, a test follows a fix from the finding to the result, for all four results.

**R2. A patch has limits on what it can change.**
- It changes only files of the app that exist and that the agent could read. It can't create, delete or rename files.
- It can't change tests, test settings (such as `conftest.py` and `pytest.ini`), hidden files or workflow files.
- It changes at most 3 files and 50 lines (proposed).
- The new test goes in one new file with a name that our code chooses, and has at most 80 lines (proposed).

Check: a test goes over each limit and tries each forbidden file, with `..` and absolute paths too. Each is refused before any code runs, and counts as a try.

**R3. A fix is "tested" only if all of these are true:**
1. Without the patch, the new test fails. The reason isn't an import, syntax or setup error.
2. With the patch, the new test passes.
3. With the patch, every existing test that passed before still runs and passes.

Check: a test breaks each one, including a patch that makes an existing test disappear or be skipped. None is called tested.

**R4. There are at most 3 tries.** After a failed try, the agent sees which check failed and the shortened output of the tests. Each new try starts from the original code, not from the last patch.
Check: a test passes on the third try, and another stops after the third. The next request holds the output of the last try.

### Safety

**R5. Code from the model or a pull request runs only in a closed box.** In the box it can't read `.env`, the answer key or the user's files, can't write outside its own temporary folder, can't use the network, and can't start other programs. It gets no key. If the box can't be started, nothing runs.
Check: a test runs code that tries each of these, with a made-up secret file. All are blocked. The same code without the box succeeds, which shows that the test can fail. A missing box gives a failed fix, not a run without it.

**R6. Code that hangs or floods is stopped.** Each run has 60 seconds, and its output is cut. Everything it started is stopped with it.
Check: tests with an endless loop, and with endless output.

**R7. Test output is data, never instructions.** It goes between markers that can't be guessed, as files do.
Check: output that tries to close its section can't.

**R8. The agent never sees an answer.** The hidden tests run in another command, after all fixes of a run are saved.
Check: a test looks for answers, hidden tests, grades and case IDs in every request, and finds none. The command that makes fixes doesn't open the answers folder.

### Limits and saving

**R9. Each fix has limits** (proposed, in the settings file):

| Limit | Value |
|---|---|
| Tries | 3 |
| Steps (calls to OpenAI that give a usable answer) | 12 |
| Tool calls | 12 |
| All tool results and test output together | 80,000 characters |
| Input tokens | 300,000. After that, the next step is the last one |
| Output tokens | 25,000 for each step, and 75,000 for the fix |
| Repeated calls after a failure | 2 |
| Time | 120 seconds for each call, and 10 minutes for the fix |

Check: a test reaches each one. None of them gives a "tested" result by mistake.

**R10. Everything is saved:** each patch, each new test, each check, the tool calls, tokens, cost and time. The cost includes failed tries.
Check: a test makes a saved fix again from its file, and gets the same result.

### Measuring

**R11. Tuning uses only the tuning cases,** with the 7 findings of the saved tuning run of 004, and at most 3 versions of the prompt (proposed). The review prompts and the review settings don't change.
Check: every tuning run is saved, with the reason for each change. No reason names a final case.

**R12. The final cases are used 3 times, once.** Run 1 fixes the findings of run 1 of 004, and so on: 15, 17 and 18 findings. Run 1 is the reported one. Fixes that failed because of the key, credit or connection can be finished later, as in 003.
Check: 3 files, one for each run, from one commit. Each finding has one result.

**R13. A script says which fixes are verified,** and nobody grades by hand. A bug counts as fixed if a "tested" fix for one of its findings makes the hidden test pass, and that test fails without the fix.
Check: working it out twice gives the same file. Made-up fixes give known numbers, including a fix that only hides the problem from the agent's own test.

**R14. The suggested code of 004 is measured in the same way.** Each suggestion is applied as it is, and gets the same hidden test and existing tests. This is free, and shows whether the loop is better than what we already have.
Check: the numbers are in the same summary.

**R15. The README shows the result, better or not.**
Check: a test compares its numbers with the saved files.

### The decision

**R16. `/fix` (007) is built on this loop only if all three are true,** over all 3 runs (proposed):

| Measure | Needed |
|---|---|
| Bugs with a verified fix | At least 24 of 45, which is the target of 8 of 15 |
| Compared with the suggested code of 004 | More bugs fixed |
| Of the "tested" fixes for findings graded "planted bug", how many are verified | At least 80% |

The third is the most important one for a user: it says how far "the tests pass" can be trusted. If one of the three isn't met, the user decides what happens to 007, and the reason is written down.
Check: a script applies the rule to the saved files. The decision goes in `docs/decisions/`.

## Metrics

All have counts. The target of the plan, 8 of 15, is for the reported run.

| Metric | How it's worked out |
|---|---|
| Verified fixes | Bugs fixed, of 15. A bug that the review missed counts as not fixed |
| Trust in "tested" | Verified fixes of all "tested" fixes for findings graded "planted bug" |
| Tries | Average for a verified fix, and how many bugs were fixed at the first try |
| Findings graded "wrong", and findings on clean cases | How many were declined, and how many got a "tested" fix |
| Cost and time | For each fix |

## What this can't show

- **A bug that wasn't found can't be fixed.** `h8m1` was missed in all 3 runs of 004, so at most 14 of 15 bugs can be fixed in each run.
- **The set is small and synthetic,** and the final cases were used twice before. Their results are known to the user and to the assistant that helps to write the prompt. R11 limits this, but can't undo it.
- **A hidden test covers the planted bug, and not everything.** A verified fix can still be ugly, or break something that no test covers.
- **The tests run in the same program as the code they test.** Code that wants to cheat could fake a result. The box limits the damage, but can't prove that every result is honest.
- **For findings graded "other real problem", there is no hidden test.** Their fixes are only "tested".

## Facts checked on 2027-01-02

| Fact | How |
|---|---|
| macOS has `sandbox-exec`, which runs a program with rules on files, network and programs. Its manual calls it deprecated | `man sandbox-exec` on the user's laptop |
| With such rules, a small program couldn't read a made-up secret file or the answers folder, write outside its folder, open a connection or start a shell. Without them it could do all of these | Tried on the laptop, outside of this project |
| The rule "nothing is allowed" doesn't stop code from reading the environment of the user's other programs, and so the key. It needs a rule of its own, which the box has | Found while building T1 |
| The app's 164 tests pass in the box, in about the same time as without it (0.2 seconds) | The same trial |
| Today's test runner gives no key to the tests, but they can read every file of the user | `run_tests` in `scripts/cases/check.py` |
| Prices of `gpt-6-luna`, for 1 million tokens: $0.10 input, at most $0.125 if it is written to the cache, $0.50 output | `sentinelpr/settings.toml`, checked on 2027-01-01 |

## Expected cost

There is no measurement yet. By the limits in R9, a fix can cost about 75,000 x $0.50 + 300,000 x $0.125 per million = $0.075, plus the input of the last step. So the 50 final fixes should stay below about $4, and a tuning run of 7 below about $0.60. This is worked out from the limits and isn't a result. The first tuning run gives a real number, and the user sees it before the final runs.

## Out of scope

- `/fix` on GitHub, opening a PR, and running tests there (007)
- Fixing several findings with one patch
- Changing how reviews work, or their score
- Installing packages, or projects that aren't tested with pytest
- Showing fixes on a web page (006)

## Decisions

Approved by the user on 2027-01-02, following the recommendations in the draft.

1. **Where does the model's code run?** Recommended: the box that is built into macOS, because it was tried and needs no new tool. It works only on a Mac and is marked as deprecated. Docker also works on other systems, but it isn't in the locked stack, and has to be running each time. 007 runs on Linux, and has to solve this again either way.
2. **Use the saved findings of 004, or review again?** Recommended: the saved ones. They are already graded, and a new review would mix two effects: finding better and fixing better.
3. **Can the agent decline?** Recommended: yes. Otherwise it has to "fix" wrong findings too. Each declined finding is counted, so it can't hide behind this.
4. **The rule in R16.** Recommended: as written. It has to be fixed now, before any result is known.
5. **The limits in R2 and R9.** Recommended: start with these. They can change during tuning, and are final when the final runs start.

## Done when

- [x] Every check in R1-R16 passes
- [x] Every tuning run is saved
- [x] 3 runs over the findings of the final cases are saved, and a script has worked out the verified fixes
- [x] The README shows the result, better or not
- [x] The decision is in `docs/decisions/`
