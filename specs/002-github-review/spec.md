# 002-github-review: review real pull requests on GitHub

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Depends on:** 001-reviewer
**Used by:** 006-dashboard, 007-fix-command

## Goal

Run the reviewer from 001 on real pull requests. When a PR is opened or updated in the demo repository, GitHub Actions runs the agent. It posts one summary and a comment on the exact lines of each finding. If a finding has suggested code, the author can commit it with one click. The agent never approves, merges or pushes.

## Inputs and outputs

**Inputs**

| Input | Where it comes from |
|---|---|
| Diff, title and description | GitHub, for the newest commit of the PR |
| OpenAI key | A GitHub Actions secret that the user adds |
| The agent | A fixed commit of `sentinel-pr` |

**Outputs**

| Output | Contents |
|---|---|
| One summary comment | What was found, the commit that was reviewed, the time and the cost. It is edited after each update, never posted again |
| Line comments | One for each finding: severity, title, reason, and suggested code labeled "suggested, not tested" |
| Result file | The same record as in 001, with the PR and commit, saved as an Actions artifact |

## Requirements

### Posting

**R1. Each finding appears on its exact lines, for the commit that was reviewed.**
Check: tests compare the posted file and lines with the finding, for one line and for a range. A real PR shows the comment in the right place.

**R2. A suggestion can be committed with one click.**
Check: on a real PR, the user commits a suggestion, and the file then has exactly the suggested lines. A test covers suggested code that contains backticks.

**R3. There is one summary for each PR.** It names the reviewed commit, and says "no problems found" only after a review that finished.
Check: after three updates a PR still has one summary, which names the newest commit.

**R4. An updated PR gets no repeated comments.** A finding isn't posted again if the agent already has a comment in the same file within 3 lines of it (Change 1). The model may use other words the second time, so the lines are compared, not the text.
Check: tests cover the same finding in other words, lines that moved, an old comment whose lines are gone, and a new finding in the same file. On a real PR, a second commit that leaves the problem in place adds no second comment.

**R5. A commit is reviewed once.** Running the job again for a commit that already has a finished review makes no OpenAI call. A failed review can be run again.
Check: a test counts the calls in both situations.

**R6. A failed review is visible.** The summary says that the review failed and why, and the job fails.
Check: tests cover a PR over the limits, an OpenAI error, and a GitHub error while posting. None of them says "no problems found".

### Safety

**R7. Code from the PR is never run or checked out.** The agent reads the diff through the GitHub API, and the job installs only the agent.
Check: a test reads the workflow and finds no step that checks out or runs the PR.

**R8. PRs from forks are skipped.** They get no review and no secret, and the job ends without an error.
Check: a test with a saved fork event makes no OpenAI call and no GitHub change. The workflow uses `pull_request`, and never `pull_request_target`.

**R9. The job has only the permissions it needs:** read the code and write PR comments. The agent has no function that approves, requests changes, merges, pushes or closes.
Check: a test reads the permissions in the workflow. Another finds only the review type `COMMENT` in the requests to GitHub.

**R10. Model output can't misuse a comment.** It can't notify people with `@name`, load an image, add hidden text or break out of the suggestion block. Only comments written by the agent's own account count as its earlier comments.
Check: tests cover each of these, and a person who copies the agent's hidden marker.

**R11. The OpenAI key is never shown.**
Check: a test with a fake key finds it in no comment, log or artifact. On a real run the user looks at the log.

**R12. The agent's version is fixed.** The demo repository names a full commit of `sentinel-pr`, and every other Action it uses is also fixed to a full commit.
Check: a test finds no branch or tag name in the workflow's `uses` and `ref` lines.

### Running

**R13. It runs when a PR is opened, updated, reopened or marked ready.** Draft PRs are skipped. A new commit stops a review that is still running.
Check: a test reads the workflow. On a real PR, two quick commits end with one summary, for the newest commit.

**R14. The limits of 001 apply,** and the result of every run is saved as an artifact, including failed ones.
Check: a PR of 501 changed lines makes no OpenAI call. A real run has a result file with the fields of 001, the PR and the commit.

## Metrics

| Metric | How it's measured | Target |
|---|---|---|
| Comments on the right lines | Comments in the right place, over all demo PRs | All of them |
| Repeated comments | After an update of a demo PR | 0 |
| Time | From the start of the job to the posted review | Reported only |
| Cost | Per review | Reported only |

Whether findings are correct is scored in 003, not here.

## Demo repository

`sentinel-pr-demo` holds a copy of the sample app and the workflow. It gets real PRs made from **tuning** cases: two with a bug and one clean. No final case is used. It holds no answer key or hidden test.

**What the user does:** creates the repository, adds the key as a secret, and approves each step that changes something on GitHub.

## Facts checked on 2027-01-01

| Fact | Source |
|---|---|
| Standard GitHub runners are free for public repositories | [Billing](https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions) |
| Apart from GitHub's own token, secrets aren't passed to a PR from a fork, and that token can only read | [Events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) |
| `pull_request_target` has a warning about running code that isn't trusted | The same page |
| By default a workflow runs when a PR is opened, updated or reopened. "Ready for review" must be added | The same page |
| A review can hold several line comments, and has the types `APPROVE`, `REQUEST_CHANGES` and `COMMENT` | [Reviews API](https://docs.github.com/en/rest/pulls/reviews) |
| Actions should be fixed to a full commit | [Security guide](https://docs.github.com/en/actions/security-guides/security-hardening-for-github-actions) |

**Not confirmed when this was written.** The plan has the answers, and checks the rest with a real PR:
- the exact rules for one-click suggestions
- the longest comment that GitHub accepts
- the size at which GitHub stops returning a diff
- which copy of the workflow file runs for a PR in the same repository

**Known risk:** if the PR's own copy of the workflow runs, someone with write access to the demo repository could change it and read the key. Only people the user adds have that access. 007 looks at this again.

## Out of scope

- Reading other files (004), and `/fix` (007)
- Reviewing PRs in repositories that the user doesn't own (008)
- Resolving or deleting old comments
- Showing these results on the dashboard (006)

## Decisions

Approved by the user on 2027-01-01, following the recommendations in the draft.

1. **Draft PRs:** skip them until they are marked ready. This saves money, and nobody gets comments on unfinished work.
2. **The whole PR is reviewed after each update,** not only the new commit. A new commit can break code from an earlier one. The cost is one more review for each update.
3. **Old comments stay** when a problem is fixed. GitHub marks them as outdated if their lines change, and the summary shows what is found now.
4. **Fork test:** use a saved fork event. A live test needs a second GitHub account or an organization, and can be added if the user has one.

**Change 1 (2027-01-01, approved by the user): nearby lines count as a repeat.** The first rule compared exact lines only. After an update of demo PR #1, the agent reported the same problem on line 115 instead of 113, and it was posted twice. Now 3 lines of distance are allowed. Two limits remain: a different problem that close gets no comment of its own, only a line in the summary, and a repeat further away is still posted.

## Done when

- [ ] Every check in R1-R14 passes
- [ ] Three demo PRs are reviewed: two with a bug and one clean
- [ ] The user has committed a suggestion with one click
- [ ] An updated PR has one summary and no repeated comments
- [ ] The results are saved as artifacts
