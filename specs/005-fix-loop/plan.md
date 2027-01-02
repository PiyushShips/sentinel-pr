# 005-fix-loop: plan

**Status:** Approved 2027-01-02
**Spec:** `spec.md`, approved 2027-01-02

## Approach

A fix is a conversation like a review with tools. The difference is the end: the model's answer is a patch and a test, our code tries them, and the model hears what happened. The model has no tool to run anything. It only hands in an answer, and each answer counts as a try.

Everything that runs code goes through one small part, the box. The fix loop uses it, and so does the scoring, because scoring also runs the model's patches.

Scoring is a separate command. Only that command opens the answers, and only after the fixes are saved.

## Components and files

| File | Purpose |
|---|---|
| `sentinelpr/box.py` | New. Runs pytest on a folder inside the macOS sandbox, and returns what each test did |
| `sentinelpr/box_plugin/` | New. A small pytest plugin that writes down the result of each test, by name |
| `sentinelpr/patch.py` | New. Checks a patch and a new test against R2, and applies them to a copy |
| `sentinelpr/trial.py` | New. One try: runs the checks of R3 and says which one failed |
| `sentinelpr/loop.py` | New. What a review and a fix share: limits, tool calls, repeated calls. Moved out of `agent.py` |
| `sentinelpr/agent.py` | Uses `loop.py`. Its behavior stays the same |
| `sentinelpr/fixer.py` | New. The fix loop, and its four results |
| `sentinelpr/prompts/fix.md` | New. The prompt for fixing, version 1 |
| `sentinelpr/request.py`, `settings.toml`, `settings.py`, `results.py` | The request for a fix, the limits of R9 in a new part `[fix]`, and the saved steps |
| `scripts/fix/run.py` | New. Fixes the saved findings of 004, for tuning or for the final runs |
| `scripts/fix/score.py` | New. Runs the hidden tests, measures the suggested code, and applies the rule of R16 |
| `docs/decisions/002-fix-loop.md` | The decision, with its numbers and reason |

**No new packages.** `scripts/cases/check.py` keeps its own test runner, because it runs only code that we wrote and reviewed.

## How the main parts work

**The box.** The rules start with "nothing is allowed", and then open only what Python needs: its own files, the packages in `.venv`, and the temporary folder of this run. Only Python itself can be started, and it can't start a second process, so nothing can stay behind after a stop. The environment is empty except for a few fixed values. Output goes through a pipe that is cut at a fixed size, and a single file can't grow over 10 MB. After 60 seconds the process is stopped.

Before the first run, the box tests itself: a small program tries to read a file outside. If that works, or if the box can't start, nothing else runs.

**The patch.** The model gives a list of replacements: a file, the old text and the new text. The old text has to be in the file exactly once. This is easier to get right than a diff with line numbers, and our code can check it fully. We make the normal diff from it, for people to read and to count the changed lines.

**One try**
1. Check the patch and the test against R2. Nothing has run yet.
2. Copy the project. Add only the new test, and run it. It has to fail in the test itself.
3. Copy the project again. Add the patch and the new test, and run it. It has to pass.
4. Run all existing tests on the same copy. Every test that passed on the original code has to be there and pass, by name.

The first check that fails ends the try. The model gets its name, and the end of the test output between markers. If the model's test has several parts, at least one has to fail in step 2, and all have to pass in step 3.

**The conversation.** The first message has the finding, the pull request and the list of files. The model can read and search, as in 004. Its answer has either a patch and a test, or a reason to decline. After a failed try, its answer and our result are added, and it goes on from there. Tries share one set of limits.

**What the model may know.** It gets the finding as it was saved, without its grade, its ID or the case ID. The command for fixes has no code that reads the answers, and the box can't reach them either.

**The score.** For each "tested" fix, the script applies the saved patch to a fresh copy, adds the hidden test, and runs it in the box. It also checks that the hidden test fails without the patch. Then it does the same with the suggested code of the 004 findings, and runs the existing tests there too. It reads the grades of 004 only for the third line of the rule.

## Choosing the prompt

There are at most 3 versions, each tried on the 7 tuning findings. The best one is chosen in this order, fixed now:
1. most tuning bugs with a verified fix, of 6
2. fewest "tested" fixes that aren't verified
3. lowest cost

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| The macOS sandbox | Docker | Decided in the spec. Only `box.py` knows about it, so 007 can replace it |
| Our code runs the tests after each answer | A "run tests" tool for the model | Each run is a try that we count. The model can't run anything else |
| Replacements | A diff | A small mistake in a line number would waste a try |
| Each try starts from the original | Build on the last patch | The saved patch is the whole fix, and can be tried again |
| Move shared parts to `loop.py` | Copy the loop | Two copies of the limits would drift apart. The risk is below |
| The suggested code of the final cases is scored at the end | Score it now, since it's free | Its result would be known while the prompt is being tuned |

## Risks

| Risk | What we do |
|---|---|
| **Code gets out of the box (main risk).** | T1 comes first and builds only the box. Its test tries each way out, with the box and without it |
| Moving the loop changes the reviewer that 004 measured | Before the move, the exact requests and results of several made-up reviews are saved. After it, they must be the same |
| The model writes a test that passes for the wrong reason | The hidden test shows it, and the third line of the rule counts it |
| The model weakens a check instead of fixing the bug | It can't touch tests or test settings, and existing tests are compared by name |
| A later macOS removes the sandbox | The self-test stops everything. Nothing runs without the box |
| We are tempted to use what we know about the final cases | The user reads each prompt change and its reason. Changes may only name tuning cases |
| The cost is higher than expected | The first live fix and the first tuning run show it before the final runs |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 One finding, four results | T3 |
| R2 Limits of a patch | T2 |
| R3 What "tested" means | T2 |
| R4 Three tries | T3 |
| R5 The box | T1 |
| R6 Hanging and flooding | T1 |
| R7 Output is data | T3 |
| R8 No answers | T3, T5 |
| R9 Limits | T3 |
| R10 Saved steps | T3 |
| R11 Tuning | T6 |
| R12 Three final runs | T5, T7 |
| R13 Verified fixes | T5, T8 |
| R14 Suggested code | T5, T8 |
| R15 README | T8 |
| R16 The decision | T5, T8 |
