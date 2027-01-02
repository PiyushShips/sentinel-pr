# Notes on 005-fix-loop

The tuning runs are in `tuning/`. They use only tuning cases, so they aren't a score.

## First live fix (T4, 2027-01-02, prompt version 1)

File: `tuning/20270102T085259Z-fc6eb7.json`, from commit `b92c9da`. One finding, on `t8m2`.

- The result is "tested" on the first try: one line changed, and the new test fails without the patch and passes with it.
- It took 3 calls to OpenAI, 7 tool calls, 12.35 seconds with the tests, and $0.001423.
- "Tested" isn't "verified". The hidden test hasn't run on it yet.
- This is one fix, so it shows that the loop works with the real model, and nothing more.
