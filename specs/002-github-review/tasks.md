# 002-github-review: tasks

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Plan:** `plan.md`

Build in order. Stop after each task. T1 and T2 are free and change nothing on GitHub. T3 and T4 use the demo repository and call OpenAI.

- [x] **T1. Comment text and repeated findings**
  - **Do:** write `comments.py`.
  - **Covers:** R1, R2, R4, R10
  - **Test:** one line and a range get the right GitHub fields. Suggested code with three or more backticks stays inside its block. Mentions, images, links, hidden text and issue references in a finding have no effect, and code in backticks stays readable. A finding in other words on the same lines is a repeat. One on other lines, or in another file, is new. An old comment whose lines are gone is ignored. A person's copy of the marker doesn't count. Long text is cut, and a long suggestion is left out.

- [x] **T2. The whole run, with a fake GitHub**
  - **Do:** add `PyGithub`. Write `github.py` and `github_review.py`. Add the PR and commit to the result file.
  - **Covers:** R1, R3, R4, R5, R6, R8, R9, R11, R14
  - **Test:** a first run posts one review and one summary. Three updates leave one summary, for the newest commit, and no repeats. A second run for the same commit makes no OpenAI call, unless the first one failed. A draft, a fork and an unclear event make no OpenAI call and no change. 501 lines, an OpenAI error and a GitHub error each give a failed summary and a failed job. The only review type is `COMMENT`. Neither key appears in a comment, output or result.

- [x] **T3. The workflow and the first real PR (riskiest)**
  - **Do:** write `demo/review.yml`, `demo/README.md` and `scripts/demo/build.py`. **The user** pushes this project, creates the public repository `sentinel-pr-demo`, adds the key as the secret `OPENAI_API_KEY`, and approves the push. Then open one PR, from `w3k7`.
  - **Covers:** R1, R7, R8, R9, R11, R12, R13, R14
  - **Test:** tests read the workflow and confirm the events, permissions, fixed versions, and that nothing checks out the PR. The demo folder holds no case ID, answer or hidden test, and nothing from a final case. The real PR gets its comment on the right line and one summary, and has a result file. The user looks at the log and finds no key. A free test on GitHub confirms that it accepts a comment of 20,000 characters.

- [x] **T4a. Repeats on nearby lines (Change 1)**
  - **Do:** count a finding within 3 lines of an old comment as a repeat, in `comments.py`.
  - **Covers:** R4
  - **Test:** 3 lines away, before or after, is a repeat, and 4 lines away is new. The repeat from demo PR #1 (line 113, then 115) is caught.

- [x] **T4. The other demo PRs, an update and a suggestion**
  - **Do:** open two more PRs: `b9x3`, which has a bug, and `d5p1`, which is clean. Push updates. The user commits a suggestion. Update `CLAUDE.md` and the README.
  - **Covers:** R2, R3, R4, R13
  - **Test:** all comments are on the right lines. The user commits a suggestion with one click, and the file has exactly those lines. An update that leaves a problem in place adds no second comment. Two quick commits end with one summary, for the newest one. Time and cost of each run are saved. If the model misses a bug or raises a false alarm, the PR stays as it is, and this is written down.

## Results of T4 (2027-01-01)

All 7 result files are in `eval/results/002-github-review/`. One more run stopped without calling OpenAI, because a newer commit was pushed.

| PR | Commit | What happened |
|---|---|---|
| #1 `month-report` | `7939067` | Planted bug found, comment on the right line |
| #1, README change | `8ec5d8c` | The same bug was posted again 2 lines lower, which led to Change 1. One false alarm: `month` doesn't crash without a date |
| #1, README change | `7b8baa2` | Same bug found, no new comment |
| #1, suggestion committed by the user | `c6defad` | Only line 113 changed, exactly as suggested. The app's tests pass, and the hidden test failed before and passes now. One false alarm about December 9999, which is only in the summary because of the 3-line rule |
| #2 `correct-payments` | `8d8b117` | Planted bug found, comment on the right lines |
| #3 `settle-all` | `2f18bf8` | Clean, no comments |
| #3, two quick commits | `d5712df` | One summary, for the newest commit, no comments |

From the start of the job to the end of the review step took 18 to 25 seconds, by GitHub's own times.
