# 003-baseline: the first score

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Depends on:** 000-cases (version 1.0), 001-reviewer (prompt version 1)
**Used by:** 004-agent-tools, 005-fix-loop, 006-dashboard

## Goal

Measure how good the reviewer from 001 is, before anything is added to it. It reviews the 20 final cases 3 times, and every finding is graded against the answer key (Change 1). The result is the "before" that 004 is compared with. This feature measures the agent and doesn't change it.

## Inputs and outputs

**Inputs:** the 20 final cases (15 with a planted bug, 5 clean), the answer key, and the reviewer with its prompt and settings as they are now.

**Outputs,** all in `eval/results/003-baseline/`:

| File | What it holds |
|---|---|
| One result file for each run | The same fields as in 001: findings, tokens, cost, time, commit, model, settings |
| The grades | One grade for each finding, with a short reason |
| The summary | The metrics below, worked out from the other files |

## Requirements

### Running

**R1. A run reviews all 20 final cases once, and there are 3 runs.** The first one is the reported result. This is decided now, before any result is known.
Check: a test with a fake OpenAI finds each final case exactly once in a run. The summary names the first run by its date.

**R2. The agent is the one from 001, and stays the same in all 3 runs.**
Check: the runs have the same commit, prompt, settings and case set version, or no summary is made. A run doesn't start if the agent or the cases have uncommitted changes, or if the cases differ from the frozen version.

**R3. Every run is kept.** A run that was started is never deleted or replaced because of its result.
Check: the command never overwrites a file. The summary lists every run file in the folder, and names any that isn't used and why.

**R4. A failed review isn't hidden.** It counts as a missed bug on a case with a bug, and is counted separately on a clean case. Only reviews that failed because of the key, the credit or the connection may be run again. Both attempts are saved.
Check: tests cover a failed review of each kind.

**R5. The agent never sees an answer.** The part that reviews can't read `cases/answers/`. The command from 001 still refuses final cases.
Check: a test makes the answer folder unreadable, and a run still finishes. Another finds no case ID or answer in the requests.

**R6. Nothing is paid for by accident.** The command says how many reviews it will make, and starts only with an explicit option.
Check: without the option, a test finds no request.

### Grading

**R7. Every finding of all 3 runs is graded against the answer key** (Change 1). There are three grades:

| Grade | Meaning |
|---|---|
| Planted bug | It names the problem in the answer key, in the right place |
| Other real problem | It names a different problem that really happens |
| Wrong | Anything else, including style, a guess, or a real problem in the wrong place |

- **Right place:** the same file, and within 3 lines of the lines in the answer key. Further away can still be right, for example at the other end of the same mistake. The reason then says why.
- **Really happens:** shown by a test or a command that gives a wrong result or a crash. If it can't be shown, the grade is "wrong". Unlikely input counts, if the app accepts it.
- **The suggested code isn't graded.** Fixes are scored in 005.

Check: the summary isn't made while a finding has no grade, or while an "other real problem" has no proof.

**R8. Grading is as blind as it can be.** The findings of all runs are mixed in a fixed random order, and the sheet doesn't show the run, the version, the severity or the cost.
Check: a test finds none of these on the sheet. The same runs always give the same order.

**R9. Grades can be checked later.** Each has a reason, and a changed grade keeps the old one and says why it changed.
Check: a test changes a grade and finds both.

### Results

**R10. The summary is worked out from the saved files only,** and every rate is shown with its count.
Check: a test with made-up runs and grades gives known numbers. Making the summary twice gives the same file.

**R11. Missed bugs and false alarms are listed by case,** not only counted.
Check: the summary has one row for each case and run.

**R12. The results are published as they are.** The README gets the numbers of the first run, and the range over all 3. No case, prompt or setting changes because of them.
Check: every number in the README's result table is found in the summary.

## Metrics

| Metric | How it's worked out | Target (proposed) |
|---|---|---|
| Bugs caught | Bugs with at least one "planted bug" finding, of 15 | 11 of 15 |
| Precision | "Planted bug" and "other real problem" findings, of all findings | 70% |
| False alarms | Clean cases with at least one "wrong" finding, of 5 | At most 1 |
| Bugs caught by level, and with or without "needs another file" | As above, for each group | Reported only |
| Failed reviews | Of 20 | Reported only |
| Cost and time | For each review and run | Reported only |
| Differences between runs | Lowest and highest of each metric, and the bugs caught in all, some or none of the runs | Reported only |

The targets come from the plan. They can change after this feature, with a written reason, but the results don't.

**Two details:** if two findings name the same bug, the bug is caught once, but both count as correct in the precision. If there are no findings at all, the precision is shown as "none", not as 100%.

## What this can't show

- **The set is small.** One bug more or less changes "bugs caught" by 7 points, so small differences mean little.
- **The cases are synthetic,** and the same AI assistant helped to write the cases and the prompt. Scores on real projects can be different.
- **The grades weren't checked by an independent person,** so the score is provisional (Change 1). The planted bug is on the screen during grading. The fixed rules, and the proof in R7, make this matter less.
- **The model can change.** There is no dated version of `gpt-6-luna`, so OpenAI could change it without notice. All 3 runs are made on the same day. 004 decides whether the baseline must be run again next to it.

## Expected cost

60 reviews. In 001, the 8 tuning cases cost $0.0052 in total, so about $0.04 is expected. This is an estimate and not a result. The most that output alone could cost, with the limits of 001, is 60 x $0.025 = $1.50.

## Out of scope

- Changing the prompt, the model or the settings
- Tools that read other files (004), and testing fixes (005)
- Showing the results on a web page (006)

## Decisions

Approved by the user on 2027-01-01, following the recommendations in the draft.

1. **Grade all 3 runs, or only the first?** Recommended: all 3. Otherwise we can't say how much the scores vary. In 001 there was about one finding for each case, so expect very roughly 60 findings.
2. **Who decides the grades?** Replaced by Change 1.
3. **Does unlikely input count as a real problem?** An example is a crash in December 9999. Recommended: yes, if the app accepts it and the problem can be shown. It is the only rule that doesn't depend on taste. It can make the precision look better, so the summary shows "other real problems" separately.
4. **The `/run-eval` skill:** the plan creates it in this feature, so that later versions are measured in the same way. Recommended: yes, as a short file at the end.

## Changes

**Change 1, approved by the user on 2027-01-01, after the grading:** this spec said that the user grades every finding, and that grading by another AI model is out of scope. It now says that every finding is graded against the answer key, and doesn't say who grades. The grades weren't checked by an independent person, so the score is provisional, and the README and `notes.md` say so. The three grades, the rules for them and the metrics stay the same.

## Done when

- [x] Every check in R1-R12 passes
- [x] 3 runs over the 20 final cases are saved
- [x] Every finding is graded
- [x] The summary is saved, and the README shows its numbers, good or bad
- [x] `/run-eval` exists and has been used once without a paid call
