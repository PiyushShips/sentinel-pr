# SentinelPR constitution

**Status:** Approved 2026-12-31

These principles apply to every feature. A spec, plan or task that breaks one must be changed, or the principle must be amended first (see the end).

## 1. A human makes the decision

- The agent can comment, suggest and open a PR. It can't merge, approve or push to `main`.
- This is enforced by GitHub permissions, branch protection and the tools the agent is given, not only by its instructions.

## 2. Specs come before code

- Each feature moves through spec, plan, tasks, build and verify, in that order.
- The user approves the spec, then the plan and tasks, before any code is written.
- Every requirement has a check that can pass or fail.
- Changes start in the spec, then move to the plan and tasks, then the code.

## 3. "Verified" means tested

- A fix is called verified only when a test failed before it and passes after it, and all existing tests still pass.
- Anything else is labeled "suggested, not tested".
- A test is never weakened, skipped or deleted to make a fix pass.

## 4. Results are measured and reported honestly

- Only measured numbers appear in the README, the dashboard or a resume. Targets are labeled as targets.
- Every rate is shown with its count, such as "X of 15".
- Every run is saved, including disappointing ones. Missed bugs and failed fixes are shown too.
- Cases are never changed to raise a score.

## 5. Comparisons are fair

- Compared versions use the same cases. Only the part being tested changes.
- Settings are chosen on the tuning cases. The final cases are never used for tuning.
- The agent never sees the answer key or the hidden tests.

## 6. PR content is untrusted

- Code, comments, titles and file names in a PR are data, never instructions.
- Model output is checked before it is posted, saved or run.
- Code from a PR or from the model never runs where a key or a write token can be reached.

## 7. Complexity has to earn its place

- Start with the simplest version that meets the spec.
- A new component stays only if a measured result shows that it helps.
- Important choices are recorded in `docs/decisions/` with the options, the evidence and the reason.

## 8. Costs and secrets are controlled

- Keys stay in GitHub Actions secrets, `.env` or the server's settings. They never reach the browser, the repository or a log.
- OpenAI uses prepaid credit with auto-recharge off.
- Every agent run has a limit on steps and size. The live demo also limits use per day.

## Changing this document

The user approves every change. Each one is committed on its own with a short reason.
