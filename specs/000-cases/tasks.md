# 000-cases: tasks

**Status:** Approved 2026-12-31
**Plan:** `plan.md`

Build in order. Stop after each task. Every task is free: nothing here calls OpenAI.

- [x] **T1. Project setup and the core of the app**
  - **Do:** create `pyproject.toml`. Write `money`, `models`, `errors`, `validation`, `groups`, `expenses`, `splits` and `balances`, with their tests.
  - **Covers:** R1, R2
  - **Test:** all tests pass with the network blocked and only pytest installed. A ₹3,000 expense split three ways gives ₹1,000 each. ₹100 split three ways adds up to exactly ₹100. All balances in a group add up to zero.

- [x] **T2. Finish the app**
  - **Do:** write `settle`, `storage`, `reports` and `cli`, with their tests. After this the app stays fixed.
  - **Covers:** R1, R2, R3
  - **Test:** the app has 8-15 modules and 600-1,200 lines without tests. All tests pass 10 times in a row, with the network blocked and only pytest installed. A saved group loads back the same. After the suggested payments, every balance is zero.

- [x] **T3. The case checker, with the first 3 cases (riskiest)**
  - **Do:** write `sentinelpr/cases.py` and `scripts/cases/check.py`. Write 3 tuning cases: 2 with a bug, one of which needs another file, and 1 clean.
  - **Covers:** R5, R6, R9, R10, R11, R12, R13, R15
  - **Test:** all 3 cases pass. The checker rejects each of these broken examples: a hidden test that passes with the bug, one that fails from an import error, a fix that doesn't work, a bug the existing tests catch, a bug line outside the diff, a patch that doesn't apply, and a hint in the title. The agent's folder holds no answer file. The user reviews the 3 cases and the proposed numbers.

- [x] **T4. The other 5 tuning cases**
  - **Do:** write 4 with a bug and 1 clean.
  - **Covers:** R4, R5, R6, R7, R8, R9, R10, R11, R12
  - **Test:** all 8 tuning cases pass, with 6 bugs and 2 clean, at least 2 that need another file, and at most 1 easy. The user accepts each new case.

- [x] **T5. Final cases, batch 1 (7 cases)**
  - **Do:** write 5 with a bug and 2 clean.
  - **Covers:** R4, R5, R6, R7, R8, R9, R10, R11, R12
  - **Test:** all 7 pass, at least 3 bugs need another file, and at most 1 is easy. No bug is in the same function as a tuning bug. The user accepts each case and its difficulty.

- [x] **T6. Final cases, batch 2 (7 cases)**
  - **Do:** write 5 with a bug and 2 clean.
  - **Covers:** R4, R5, R6, R7, R8, R9, R10, R11, R12
  - **Test:** the same as T5.

- [x] **T7. Final cases, batch 3 (6 cases)**
  - **Do:** write 5 with a bug and 1 clean.
  - **Covers:** R4, R5, R6, R7, R8, R9, R10, R11, R12
  - **Test:** all 6 pass, at least 1 bug needs another file, and at most 1 is easy. No bug is in the same function as a tuning bug. The user accepts each case and its difficulty.

- [ ] **T8. Freeze and report**
  - **Do:** write `scripts/cases/freeze.py`. Add the count, variety and freeze checks to the checker. Freeze version 1.0 and save the report in `eval/results/000-cases/`. Update `CLAUDE.md`.
  - **Covers:** R4, R7, R8, R9, R10, R11, R12, R13, R14, R15
  - **Test:** one command passes for all 28 cases and saves the report. Counts, types and levels match the spec. Changing any case, answer or app file makes it fail until the version is raised and the changelog has an entry. It works with no key set. The user confirms that all 28 cases are reviewed.
