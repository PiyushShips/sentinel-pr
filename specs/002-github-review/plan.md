# 002-github-review: plan

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Spec:** `spec.md`, approved 2027-01-01

## Approach

The reviewer from 001 doesn't change. This feature puts a GitHub layer around it: get the diff of one commit, run the same review, and post the result. The layer is tested with a fake GitHub first, which is free. A workflow in the demo repository then runs a fixed commit of this project. The PR's own code is never checked out, so it can't run next to the key.

## Components and files

| File | Purpose |
|---|---|
| `sentinelpr/comments.py` | Turns findings into safe comment text, and decides which ones are new |
| `sentinelpr/github.py` | The few GitHub calls that are needed: read the PR, its diff and comments, post a review, write the summary |
| `sentinelpr/github_review.py` | The command that the workflow runs |
| `sentinelpr/results.py` | Gets a place for the PR and commit in the result file |
| `demo/review.yml` | The workflow, kept here so that it can be tested |
| `demo/README.md` | The front page of the demo repository |
| `scripts/demo/build.py` | Builds the demo repository and its PR branches in a local folder. It never pushes |
| `tests/github/` | Tests, with a fake GitHub and the fake OpenAI from 001 |

**New package:** `PyGithub` (2.11.0 is the newest today), from the locked stack.

## What happens in one run

1. Read the event. Stop without an error if the PR is a draft or comes from a fork. If it isn't clear where the PR comes from, treat it as a fork.
2. Find the agent's summary. If it says that this commit has a finished review, stop.
3. Get the diff between the base branch and **this exact commit**, so that a later push can't mix two versions.
4. Run the review from 001, and save the result file.
5. Leave out findings on lines that already have a comment from the agent.
6. Post the new ones in one GitHub review, so that people get one notification.
7. Create or edit the summary. This comes last, so a commit counts as reviewed only when everything was posted.

If a step fails, the summary says so, and the job fails.

**A detail about GitHub:** a review of the type `COMMENT` must have a text of its own. It gets one short line, such as "2 new comments for commit abc1234". The real summary is a separate comment, because that one can be edited after each update.

## How the main parts work

**Recognizing its own comments.** The agent adds a marker that isn't visible on the page. A comment counts only if it has the marker and was written by the account of the workflow. A person can copy the marker, but not the account.

**Repeated findings.** GitHub reports where each old comment is now. A new finding is skipped if it is within 3 lines of them (Change 1). If GitHub says that the lines of an old comment are gone, that comment is ignored.

**Safe text.** Outside of code, the characters that make mentions, links, images, hidden text and issue references are made harmless. Suggested code goes in a block with more backticks than the code contains.

**Long text.** A comment is cut at 20,000 characters. A suggestion is never cut, because half a suggestion would break the file: it is left out instead.

**The workflow**

| Part | Setting |
|---|---|
| Starts on | `pull_request`: opened, updated, reopened, ready for review |
| Skips | Drafts and forks, before any step runs. The command checks this again |
| Permissions | Read the code, write PR comments. Everything else is off |
| At the same time | One run for each PR. A newer commit stops the older run |
| Time limit | 10 minutes |
| The key | Given only to the step that runs the review, not to the step that installs packages |
| Versions | Full commits for the agent and every Action, and `uv.lock` for the packages |
| Test cases | Left out when the agent is downloaded, so no answer key is on the machine that runs it |
| Package cache | Off, so that no run can change what a later one installs |

## Facts checked on 2027-01-01

These answer the open questions in the spec.

| Question | Answer |
|---|---|
| Who can commit a suggestion? | Anyone with write access to the repository. It makes one commit on the PR's branch ([GitHub](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/incorporating-feedback-in-your-pull-request)) |
| How is a range given? | `line` is the last line and `start_line` the first, by their numbers in the file ([comments API](https://docs.github.com/en/rest/pulls/comments)) |
| How large can a diff be? | 20,000 lines, 1 MB or 300 files ([limits](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits)). Our own limits are far lower |
| Who can read the key? | **Anyone with write access to the repository can read its secrets** ([security guide](https://docs.github.com/en/actions/reference/security/secure-use)). Don't add people to the demo repository who shouldn't have it |
| How long can a comment be? | Not found. 20,000 characters is our own limit, and GitHub accepted a comment of that length in T3 |
| Which copy of the workflow runs? | Not stated clearly. We assume it is the PR's own copy. This adds no new risk, since changing it needs write access, which already gives access to the key |
| When does it not run? | If the PR has a merge conflict, GitHub starts no run until it is solved ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)). The PR then has no review, and the demo README says so |

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| Compare lines to find repeats | Compare the text | The model uses other words each time. The cost: a second, different problem within 3 lines isn't posted (Change 1), but the summary still lists it |
| A summary that is edited | A new summary for each update | One place to look. GitHub keeps the history of edits |
| Diff of an exact commit | The newest diff of the PR | A push during the review can't move the line numbers |
| The workflow file is kept here | Only in the demo repository | It can be tested before it runs with a real key |

## Risks

| Risk | How we find out early |
|---|---|
| **GitHub behaves differently from its documents (main risk).** | T3 uses one real PR before the others are made |
| The key leaks | It is in one step only. Tests use a fake key. The user reads the log of the first real run |
| The demo repository runs an old version of the agent | The summary names the version. Changing it takes one line |
| Each update costs a review | One run for each PR, the limits of 001, and prepaid credit |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 Exact lines | T1, T2, T3 |
| R2 One-click suggestions | T1, T4 |
| R3 One summary | T2, T4 |
| R4 No repeats | T1, T2, T4 |
| R5 A commit is reviewed once | T2 |
| R6 Visible failures | T2 |
| R7 PR code never runs | T3 |
| R8 Forks are skipped | T2, T3 |
| R9 Few permissions | T2, T3 |
| R10 Safe text | T1 |
| R11 The key stays secret | T2, T3 |
| R12 Fixed versions | T3 |
| R13 When it runs | T3, T4 |
| R14 Limits and results | T2, T3 |
