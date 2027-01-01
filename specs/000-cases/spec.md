# 000-cases: sample app and test cases

**Status:** Approved 2026-12-31 (Change 1 the same day)
**Depends on:** nothing
**Used by:** 001-reviewer, 003-baseline, 004-agent-tools, 005-fix-loop, and the demo repository in 002

## Goal

Create the code SentinelPR will be tested on: a small Python app, and a set of realistic pull requests against it. Some contain one planted bug and some are clean. Because we plant the bugs ourselves, we know the right answers before the agent exists, so its scores can be trusted.

## Inputs and outputs

**Inputs:** the metrics and rules in sections 2.5 and 2.6 of `projectstackandspecs.md`.

**Outputs**

| Output | Contents |
|---|---|
| Sample app | A small working Python app with its own tests, in `cases/app/` |
| Final cases | 15 with a bug and 5 clean, in `cases/final/` |
| Tuning cases | 6 with a bug and 2 clean, in `cases/tuning/` |
| Answer key | For each bug: file, lines, type, explanation and a correct fix |
| Hidden tests | One or more per bug, kept apart from what the agent can read |
| Case report | The result of every check below, in `eval/results/000-cases/` |

Each case is stored as files, not as a GitHub PR. The evaluation can then be repeated without GitHub, and without posting comments each time. A few cases also become real PRs in the demo repository, in 002.

## Requirements

### Sample app

**R1. The app works and is large enough to need searching.**
Check: it has 8-15 Python modules and 600-1,200 lines without tests (proposed), and all its tests pass.

**R2. The app needs no network, key, database server or package outside the Python standard library, except pytest.**
Check: all its tests pass with the network blocked, in an environment that has only pytest installed.

**R3. The app's tests are repeatable.**
Check: they pass 10 times in a row.

### Cases

**R4. There are 20 final and 8 tuning cases.** Final has 15 bugs and 5 clean. Tuning has 6 bugs and 2 clean.
Check: the counts match, and no bug appears in both sets in the same function.

**R5. Every case looks like a real pull request.** It has a title, a description and a change with a purpose, such as a small feature or cleanup. The bug is part of that change.
Check: each has a title and description, and changes 10-150 lines (proposed). Its change applies to the sample app without conflicts.

**R6. Each bug case has exactly one planted bug, on lines the PR changes.**
Check: the answer key lists one bug, and its lines are in the diff.

**R7. The bugs vary.**
Check: the final cases cover at least 5 types, with at most 4 of one type (proposed). Candidate types: wrong condition, off by one, missing empty or `None` check, wrong error handling, changed shared data, broken caller after a function changed, unsafe input handling.

Most bugs are not easy (Change 1). Each has a level in the answer key:

| Level | Meaning | Final | Tuning |
|---|---|---|---|
| Easy | Visible from the changed lines alone | At most 3 | At most 1 |
| Medium | Needs the rest of the file, or a rule of the app | The rest | The rest |
| Hard | Needs another file, or appears only with unusual input | At least 7 | At least 2 |

Check: every bug has a level, the counts match the table, and the user agrees with each level in review.

**R8. Some bugs can be understood only by reading another file.** These show whether the tools in 004 help.
Check: at least 7 final and 2 tuning bugs (proposed; final raised from 5 by Change 1) are marked "needs other files", with the file named in the answer key.

**R9. Nothing gives the answer away.**
Check: a search of titles, descriptions, code, comments and file names that the agent can read finds no case type, answer or hint such as "bug" or "planted". The user confirms this in review.

### Proof

**R10. Every bug is proven by a hidden test.**
Check: for each bug case, the hidden test fails with the PR applied, and passes with the correct fix applied. The failure is caused by the bug, and not by an import or setup error.

**R11. The app's existing tests don't reveal the bug.**
Check: for all 28 cases, every existing test passes with the PR applied.

**R12. Clean cases are really clean.**
Check: the user reviews each one and finds no bug. Anything found is fixed before the set is frozen.

**R13. The agent can't reach the answers.** The folder prepared for the agent holds only the app with the PR applied, the diff, the title and the description.
Check: a test prepares all 28 folders and finds no answer key, hidden test or correct fix in any of them.

### Freezing

**R14. The set is frozen before the agent is scored.** It has a version number and a checksum. Any later change needs a new version and a changelog entry.
Check: changing a case without raising the version makes the check fail.

**R15. All checks run with one free command.**
Check: it runs R1-R8, R10, R11, R13 and R14, saves the report, uses no key, and fails if any check fails.

## Metrics

| Metric | How it's measured | Target |
|---|---|---|
| Proven bugs | Bug cases that pass R10 and R11 | 21 of 21 |
| Reviewed cases | Cases the user has read and accepted | 28 of 28 |

## Out of scope

- The agent, prompts and any OpenAI call (001-reviewer)
- Real PRs and the demo repository (002-github-review)
- Scoring findings (003-baseline) and fixes (005-fix-loop)
- Languages other than Python
- Bugs taken from real projects. The README must say that these cases are synthetic
- Style problems. The agent is tested on bugs

## Decisions

Approved by the user on 2026-12-31, following the recommendations in the draft.

1. **Sample app:** a shared-expenses app, like a small Splitwise, with groups, expenses, splits, balances and settling up. Money rules give clear right and wrong answers.
2. **Writing:** Claude drafts the cases and the user reviews every one, in batches. The user should be able to explain each bug in an interview.
3. **Tuning cases:** 8 are added to the 20 from the planning chat, so that prompts are never tuned on the cases that give the final score.
4. **Proposed numbers:** they apply for now, and are reviewed after the first 3 cases. Any change is made here first.

**Change 1, 2026-12-31:** the user asked for harder bugs. R7 now sets difficulty levels, and R8 needs 7 final bugs instead of 5. The numbers are proposed, and are reviewed with the others after the first 3 cases. Bugs stay fair: a careful human reviewer could find each one from the code and the PR.

**Numbers approved, 2027-01-01:** after reviewing the first 3 cases, the user approved all the proposed numbers in this spec unchanged, including the levels in R7 and the counts in R8.

## Done when

- [x] Every check in R1-R15 passes
- [x] The user has reviewed all 28 cases
- [x] The set is frozen as version 1.0
- [x] The case report is saved
