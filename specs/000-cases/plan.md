# 000-cases: plan

**Status:** Approved 2026-12-31
**Spec:** `spec.md`, approved 2026-12-31

## Approach

Build the sample app first and keep it fixed. Each case is then a small patch on top of it, stored as text. What the agent may see and what it must never see live in separate folders. One free command applies every patch in a temporary folder, runs the tests, and proves that each bug is real and each fix works. Nothing here calls OpenAI.

## Components and files

| File | Purpose |
|---|---|
| `pyproject.toml`, `uv.lock` | Project setup: Python 3.13, with pytest for development |
| `cases/app/splitapp/` | The sample app |
| `cases/app/tests/` | The app's own tests, which the agent may see |
| `cases/tuning/<id>/`, `cases/final/<id>/` | `pr.json` and `change.patch`: what the agent may see |
| `cases/answers/<id>/` | `answer.json`, and for bugs `fix.patch` and `test_hidden.py`: never shown |
| `cases/manifest.json`, `cases/changelog.md` | Version, checksums and reasons for changes |
| `sentinelpr/cases.py` | Loads a case and prepares the agent's folder. Later features reuse it |
| `scripts/cases/check.py` | Runs every automatic check and saves the report |
| `scripts/cases/freeze.py` | Sets the version and checksums |
| `tests/cases/` | Tests for the tools above |

**The sample app's modules (12):** `money`, `models`, `errors`, `validation`, `groups`, `expenses`, `splits`, `balances`, `settle`, `storage`, `reports`, `cli`.

Amounts are whole paise (1 rupee = 100 paise), so there are no decimal rounding surprises. Data is saved in a local JSON file.

## Data formats

`pr.json`, which the agent sees:

```json
{"id": "k4", "title": "Support splitting with selected members", "description": "Lets an expense be shared by some of the group."}
```

`answer.json`, which it never sees:

```json
{
  "id": "k4",
  "kind": "bug",
  "type": "wrong condition",
  "level": "easy",
  "file": "splitapp/splits.py",
  "lines": [41, 41],
  "function": "split_equally",
  "explanation": "Divides by the whole group instead of the selected members.",
  "needs_file": null,
  "expected_failure": "AssertionError"
}
```

- `lines` are line numbers after the PR is applied, and must be lines the PR added.
- A clean case has only `id` and `"kind": "clean"`.
- IDs are random, so they don't show which cases are clean.

## Planned mix of bugs

| Type | Final | Tuning |
|---|---|---|
| Wrong condition | 3 | 1 |
| Off by one | 2 | 1 |
| Missing empty or `None` check | 2 | 1 |
| Wrong error handling | 2 | 1 |
| Changed shared data | 2 | 1 |
| Broken caller after a function changed | 3 | 1 |
| Unsafe input handling | 1 | 0 |
| **Total bugs** | **15** | **6** |
| Clean | 5 | 2 |

At least 7 final and 2 tuning bugs need another file to understand. At most 3 final bugs and 1 tuning bug are easy. Clean cases include changes that look suspicious but are correct, to test for false alarms.

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| Cases as patches | A full copy of the app per case | Small and easy to review. The app must stay fixed, so it is finished first |
| Answers in a separate folder | Next to each case | One copying mistake can't leak an answer |
| Planted bugs | Bugs from real projects | We know every answer. The cost is realism, which the README must state |
| Temporary folder per check | Changing the app in place | A failed check can't damage the app |

## Risks

| Risk | How we find out early |
|---|---|
| **The bugs are too easy (main risk).** If the diff-only version finds nearly all of them, 004 can't show that tools help. PolicyLens had this problem: its baseline already scored 100% on Recall@5 | The user judges difficulty in each batch review. Most bugs are medium or hard (spec Change 1). Final cases are never changed after scores are seen |
| A hidden test fails for the wrong reason | The check requires the expected kind of failure, and rejects import and setup errors |
| A "clean" case has a real bug | The user reviews each one. An accidental bug is fixed before freezing |
| The app changes and patches stop applying | The app is finished in T2. The check reports any patch that doesn't apply |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 App size and working tests | T1, T2 |
| R2 No network or extra packages | T1, T2 |
| R3 Repeatable tests | T2 |
| R4 Case counts | T4, T5, T6, T7, T8 |
| R5 Looks like a real PR | T3-T7 |
| R6 One bug, on changed lines | T3-T7 |
| R7 Variety | T4-T8 |
| R8 Needs other files | T4-T8 |
| R9 No hints | T3-T8 |
| R10 Proven by a hidden test | T3-T8 |
| R11 Existing tests don't reveal it | T3-T8 |
| R12 Clean cases are clean | T3-T8 |
| R13 Agent can't reach answers | T3, T8 |
| R14 Frozen set | T8 |
| R15 One free command | T3, T8 |
