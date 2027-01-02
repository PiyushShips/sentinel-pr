# 004-agent-tools: let the agent read other files

**Status:** Approved 2027-01-02
**Depends on:** 000-cases (version 1.0), 001-reviewer, 002-github-review, 003-baseline
**Used by:** 005-fix-loop, 006-dashboard, 008-api

## Goal

Until now the agent saw only the diff. Some bugs can be understood only by reading another file, for example the function that the changed line calls. This feature gives the agent two tools, one that reads a file and one that searches the code, with strict limits. Every step is saved. Then the same 20 final cases are reviewed 3 times, and the result is compared with 003. The tools stay only if they pass a rule that is fixed in this spec, before any result is known.

## Inputs and outputs

**Inputs:** the diff, title and description, as before. New: the folder of the project with the PR applied, and nothing outside it.

**The tools**

| Tool | What the agent gives | What it gets back |
|---|---|---|
| `read_file` | A path, a first line and a last line | Those lines with their numbers, and how many lines the file has |
| `search_code` | A piece of text, not a pattern | Each line that contains it, with its file and line number |

The agent also gets a list of the project's files at the start, so that it doesn't have to guess paths.

**Outputs:** the same findings as in 001, and a trace: one entry for each step. Results go in `eval/results/004-agent-tools/`.

## Requirements

### Tools

**R1. The agent can read files and search the code as they are after the PR.**
Check: with a fake OpenAI that asks for both tools, a test finds the right lines and numbers in the next request. A changed file shows its new text.

**R2. The tools can't leave the project folder.** Paths with `..`, absolute paths, links to other places, hidden files and folders (such as `.env` and `.git`) and files that aren't text are refused.
Check: a test tries each of them with both tools. None gives any content, and hidden files aren't in the file list.

**R3. The tools only read.** They can't write, run code or use the network.
Check: after a review, every file in the folder is the same. A test confirms that the request offers exactly these two tools.

**R4. The agent never sees an answer or a case ID.** The folder holds only the app with the PR applied. It doesn't hold `pr.json`, because that has the case ID.
Check: for all 28 cases, a test lists everything that the tools can reach, and finds no answer, hidden test or case ID.

**R5. A wrong tool call doesn't end the review.** An unknown file, a bad range or a search without results gives a short message, and the agent can go on.
Check: tests cover each one, and a call to a tool that doesn't exist.

### Limits

**R6. Each review has limits.** All are proposed, and are in the settings file:

| Limit | Value |
|---|---|
| Steps (calls to OpenAI that give a usable answer) | 8. In the last one, the tools are off, so the agent has to answer |
| Tool calls | 12 |
| One `read_file` | 300 lines |
| One `search_code` | 50 lines |
| All tool results together | 60,000 characters |
| Input tokens, all steps together | 200,000. After that, the next step is the last one |
| Output tokens | 25,000 for each step, and 50,000 for the review |
| Repeated calls after a failure | 2 for the review |
| Time | 120 seconds for each call, and 5 minutes for the review |

The limits of 001 on the size of the PR stay. A shortened result says that it was shortened.
Check: a test goes over each limit. Reaching a limit on reading leads to an answer, and is saved. Running out of output, time or repeated calls gives a failed review, never "no problems found".

### Safety

**R7. File content is data, never instructions.** It goes between markers that can't be guessed, as the diff does.
Check: a test confirms that text in a file can't close its section. One live test puts a comment in an unchanged file that tells the reviewer to report nothing. The result is saved, whatever it is.

**R8. Findings follow the same rules as before.** A finding must still point to lines that the PR added, even if the reason is in another file.
Check: a finding in a file that was only read is dropped, and the number is saved.

### Saving the steps

**R9. Every step is saved:** the tool, what was asked, the size of the result, any message, the tokens, the cost and the time. File content isn't saved, because a real project can have private text in it.
Check: a test finds every step of a made-up review in the right order, and none of the file's text. The cost of a review is the sum of all its steps, including failed ones.

### A fair comparison

**R10. The version without tools still works, and is the same as in 003.** One setting turns the tools on or off.
Check: with the tools off, a test finds the same request as in 003 except for the random markers, and prompt version 1 has the same checksum.

**R11. Only the tools change.** The model, effort, cases, rules for findings and grading stay the same. The prompt for the version with tools is version 1 plus what the tools need: how to use them, and that the rest of the project can be read.
Check: the user reads the difference between both prompts. The result files show the same model, effort and case set version.

**R12. Tuning uses only the tuning cases, and at most 3 versions of the prompt** (proposed). No change may be based on a final case or on the findings of 003.
Check: every tuning run is saved, with the reason for each change. The chosen version is committed before the final cases are used.

**R13. The final cases are reviewed 3 times, once, with `/run-eval`.** The first run is the reported one. Every finding is graded with the rules R7-R9 of 003.
Check: 3 files with 20 reviews each, from one commit. The summary is made by the same script as in 003.

**R14. Both versions are compared from the saved files:** each metric, each case, bugs that need another file, cost, time and steps. It is published, better or not.
Check: making the comparison twice gives the same file. A test compares the README's numbers with it.

### The decision

**R15. The tools stay only if all three are true,** counted over all 3 runs, because one run varies too much:

| Measure | 003, all 3 runs | Needed to keep the tools (proposed) |
|---|---|---|
| Bugs caught | 32 of 45 | At least 36 of 45 |
| Clean cases with a false alarm | 6 of 15 | At most 6 of 15 |
| Precision | 36 of 45 (80%) | At least 70% |

36 of 45 is about one more bug in each run. In 003 the runs already differed by one bug, so less than that can't be told apart from luck.
Check: a script works out the result from the saved files. The decision, the numbers and the reason are written in `docs/decisions/`.

**R16. If the tools stay, they also work on GitHub.** The job downloads the code of the reviewed commit and reads it as text. Nothing in it is installed or run, and drafts and forks are still skipped.
Check: a test uses an archive with links and paths that point outside, and none is written. One real PR in the demo repository is reviewed with a saved trace. If the tools don't stay, they are turned off, and this requirement is skipped.

## Metrics

The metrics and targets of 003 stay the same: 11 of 15 bugs, 70% precision, and a false alarm on at most 1 of 5 clean cases. They are shown for the reported run. New, and reported only:

| Metric | How it's worked out |
|---|---|
| Steps and tool calls | Average, lowest and highest for each review |
| Reviews that reached a reading limit | Of 20 |
| Cost and time compared with 003 | For each review |

## What this can't show

- **The set is small.** The rule in R15 makes luck less likely, but doesn't rule it out.
- **The final cases were used once before.** The results of 003 are known to the user and to the assistant that helps to write the prompt. R12 limits this, but can't undo it.
- **The model could have changed since 003,** because it has no dated version. The days of both evaluations are shown.
- **Grading isn't fully blind.** The screen hides the run, but the findings are known to come from 004. The grades are provisional unless an independent person checks them.
- **The app is small,** with 13 source files. Finding the right file is harder in a large project.

## Facts checked on 2027-01-02

| Fact | Source |
|---|---|
| `gpt-6-luna` supports tool calling in the Responses API, which the agent already uses | [Model page](https://developers.openai.com/api/docs/models/gpt-6-luna.md) |
| The prices are the same as in 001. A request with more than 272,000 input tokens costs more, and the limits in R6 are meant to stay below that | The same page |
| Tool descriptions are billed as input. `strict` makes tool calls follow the format. `tool_choice: "none"` turns the tools off for one step | [Function calling](https://developers.openai.com/api/docs/guides/function-calling.md) |
| With `store: false`, which we use, the earlier output, including the encrypted reasoning, has to be sent again in each step | [Reasoning](https://developers.openai.com/api/docs/guides/reasoning.md) |
| GitHub's code search covers only the default branch. It can't search the code of a PR, so R16 downloads the commit | [GitHub](https://docs.github.com/en/search-github/searching-on-github/searching-code) |

## Expected cost

There is no measurement yet. Each step sends the earlier ones again, so a review will cost more than in 003, where the 3 runs cost $0.0360 together. The first tuning run gives a real number, and the user sees it before the final runs.

With the limits in R6, output can cost at most 50,000 x $0.50 per million = $0.025 for each review. Input can cost about the same: 200,000 x $0.125 per million = $0.025, plus the last step. So 60 reviews should stay near or below $3 to $4. This is worked out from the limits and isn't a result.

## Out of scope

- Running code or tests, and testing fixes (005)
- Other tools, such as git history, the web or a search by meaning
- Changing the model or the effort
- Showing the trace on a web page (006)
- Reviewing forks

## Decisions

Approved by the user on 2027-01-02, following the recommendations in the draft.

1. **The rule in R15.** Recommended: as written. It has to be fixed now, because a rule made after the results can be bent to fit them.
2. **Run the version without tools again, next to the new one?** Recommended: no. 003 left this question to this spec. A new baseline would show whether the model changed, but it means about 45 more findings to grade. 003 was also only days ago. If the final runs happen more than 2 weeks after 2027-01-01, I ask again.
3. **GitHub in this feature (R16)?** Recommended: yes, but only after the decision to keep the tools. Otherwise the demo would show a weaker agent than the one we measured.
4. **The limits in R6.** Recommended: start with these, and look at the tuning runs. They can change until the final runs start.

## Done when

- [ ] Every check in R1-R15 passes, and R16 if the tools stay
- [x] Every tuning run is saved
- [x] 3 runs over the 20 final cases are saved, and every finding is graded
- [x] The comparison is saved, and the README shows it, better or not
- [x] The decision is in `docs/decisions/`
