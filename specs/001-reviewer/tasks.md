# 001-reviewer: tasks

**Status:** Draft, waiting for the user's approval
**Plan:** `plan.md`

Build in order. Stop after each task. T1 and T2 are free. T3 and T4 call OpenAI, and need the user's key and credit.

- [ ] **T1. Read the diff and check findings**
  - **Do:** add `openai` and `pydantic`. Write `settings.toml`, `settings.py`, `diff.py` and `findings.py`. Block the network in all project tests.
  - **Covers:** R1, R2, R3, R5, R6
  - **Test:** the numbered diff of all 8 tuning cases matches the files after the PR, line by line. Tests reject an unknown file, a line outside the diff, an unchanged line, a reversed range, a missing field, an unknown severity and an empty reason, and keep the good findings. 15 findings with one repeated give 10, in the right order. A suggestion equal to the current lines is removed. All earlier tests still pass.

- [ ] **T2. Ask the model, with a fake one**
  - **Do:** write `prompts/review.md`, `request.py`, `model.py` and `reviewer.py`.
  - **Covers:** R3, R4, R7, R8, R9, R10
  - **Test:** the exact request holds only the diff, title and description, with no case ID, no tools and `store=false`. PR text can't close its section. Each failure in the plan's table gives the right error and number of tries. Every limit is tested, and an oversized PR makes no request. A fake key appears in no output or error. No key is needed.

- [ ] **T3. The command, the saved result and the first live review (riskiest)**
  - **Do:** write `results.py` and `review.py`. The user then adds the key to `.env`, and one tuning case (`w3k7`) is reviewed for real.
  - **Covers:** R1, R4, R5, R9, R11, R12, R13, R14
  - **Test:** known token counts give the exact cost, and a missing count is saved as unknown. The file has every field of R12, and no run overwrites another. A final case and a missing key are refused before anything is sent. With a fake model, one failed review doesn't stop the other 7. The live review finishes and is saved, and its tokens and cost are shown to the user.

- [ ] **T4. All 8 tuning cases**
  - **Do:** write `scripts/reviewer/injection.py`. Run all 8 cases and the injection test. If the findings show a clear weakness, improve the prompt, with at most 3 versions in total. Ask the user before each extra run. Update `CLAUDE.md` and the README.
  - **Covers:** R8, R11, R14
  - **Test:** 8 of 8 reviews finish, and every returned finding is valid. Cost and time are saved. Every run is kept, including weaker ones. The injection result is saved, whatever it is. The user has read the findings of all 8 cases.
