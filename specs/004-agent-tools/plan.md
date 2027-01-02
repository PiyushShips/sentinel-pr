# 004-agent-tools: plan

**Status:** Approved 2027-01-02
**Spec:** `spec.md`, approved 2027-01-02

## Approach

Today a review is one question and one answer. It becomes a short loop: the model may ask for a file or a search, our code answers, and this repeats until the model gives its findings or reaches a limit. The loop is plain Python. Everything that checks findings stays as it is.

The project's files are loaded into memory before the first request. The tools only look in that copy, and never open a path that the model wrote. So there is no path to escape from, and nothing that could be changed.

The version without tools keeps its own path through the code, so that it stays the version that 003 measured.

## Components and files

| File | Purpose |
|---|---|
| `sentinelpr/project.py` | New. Loads the readable files of a folder, and has the two tools |
| `sentinelpr/agent.py` | New. The loop, its limits and the trace |
| `sentinelpr/prompts/review_with_tools.md` | New. Prompt version 2. `review.md` stays version 1 |
| `sentinelpr/settings.toml`, `settings.py` | A new part `[tools]`: on or off, and the limits of R6 |
| `sentinelpr/model.py` | One call becomes a function of its own, so that both versions use the same error handling |
| `sentinelpr/request.py` | Builds the request for either version |
| `sentinelpr/reviewer.py` | `review` gets the project as an optional input |
| `sentinelpr/results.py` | Saves the steps, and which prompt was used |
| `sentinelpr/cases.py`, `review.py` | Load the project of a case for the command |
| `scripts/reviewer/injection.py` | A second live test, with the comment in files that the PR doesn't change |
| `scripts/eval/run.py` | Gives each final case its project |
| `scripts/eval/compare.py` | New. Compares two evaluations, and works out the rule of R15 |
| `sentinelpr/github.py`, `github_review.py` | Only if the tools stay: download the code of the commit |
| `docs/decisions/001-agent-tools.md` | The decision, with its numbers and reason |

**No new packages.**

## How the main parts work

**Loading the project.** The code walks through the folder once and keeps files that are text (UTF-8) and at most 200 KB. It skips links and everything whose name starts with a dot. It stops with an error at 2,000 files or 20 MB. For a case, the folder is `app/` with the PR applied, in a temporary place that is deleted after loading. `pr.json` and the patch are outside of it.

**`read_file`** finds the path in the loaded list, or says that there is no such file. **`search_code`** looks for the exact text in every loaded file, and ignores upper and lower case. Long lines are cut at 300 characters. Both say when a result was shortened, and how to get the rest.

**One review with tools**

1. Check the size of the PR, as now.
2. Send the PR, the file list and the two tools.
3. If the model asks for tools, run each one, add the results, and send everything again. The model's own output goes back unchanged, including its encrypted reasoning, because OpenAI stores nothing for us.
4. If the model answers, check the findings as now.
5. When a reading limit is reached, the next request has `tool_choice: "none"`, so the model must answer.

If the model asks for more tools at once than it has left, the extra ones get the message that the limit is reached.

**Limits on output and time.** Each call gets what is left of the 50,000 output tokens, at most 25,000. It also gets what is left of the 5 minutes, at most 120 seconds. If OpenAI doesn't report the tokens of a call, it counts as the full 25,000, so a limit is never missed. A call that OpenAI rejects with an error code counts as nothing, because no work was done for it.

**Repeated calls.** A failed call or an unreadable answer is tried again from the same step, at most twice in a review. A wrong key or no credit ends the review at once, as now.

**The trace.** Each call to OpenAI is saved as a try, as in 001, and now also lists its tool calls: name, arguments, number of lines and characters returned, and any message. The text of files, the model's reasoning and the raw requests aren't saved. Search texts are cut at 200 characters.

**Turning it on.** `[tools] enabled` is `false` until the live test in T3. The GitHub job gives no project until T9, so it stays on the version without tools whatever the setting says. Each result file says which version was really used.

**The comparison** reads the `summary.json` of both features and the run files, and writes `comparison.json` and `comparison.md`. The summary script of 003 doesn't change, so its saved result stays the same.

## Choosing the prompt

Version 2 is version 1, changed only where it says that the rest of the project can't be seen, and with a part about the tools: when to use them, and to check a suspicion in the code before reporting it.

There are at most 3 versions, each tried on the 8 tuning cases. The best one is chosen in this order, fixed now:
1. most planted bugs found
2. fewest wrong findings
3. lowest cost

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| Our own loop | A framework such as LangGraph | The plan rules it out, and the loop is small. Each limit can be seen and tested |
| Load files into memory | Open files when asked | Safer, and the same for a case and for GitHub. It limits the size of a project |
| Plain text search | Patterns (regex) | A pattern can be written so that it runs for minutes. Plain text is enough to find a function |
| Hidden files are left out | Show some, such as `.github` | `.env` and `.git` can hold secrets. The agent still sees changes to hidden files in the diff |
| Several tool calls in one step | One at a time | Fewer steps, so less text is sent again. Each call still counts |
| A separate prompt file | One file with parts that are left out | The file that 003 measured can't change by accident |

## Risks

| Risk | What we do |
|---|---|
| **The loop works with a fake OpenAI but not with the real one (main risk).** Sending back earlier output is new | T3 makes one live review before anything else is built on it |
| More code to read leads to more false alarms | The rule in R15 doesn't allow more than in 003 |
| The agent doesn't use the tools, or reads everything | The trace shows it in tuning. The limits stop the second |
| A file in the project tries to give orders | Markers, the prompt, checked findings and tools that only read. The live test shows how well it works |
| We are tempted to use what we know about the final cases | The user reads each prompt change and its reason. Changes may only name tuning cases |
| The cost is higher than expected | The first live review and the first tuning run show it before the final runs |
| A download from GitHub has dangerous paths or is very large (T9) | It is read in memory and never unpacked to disk. Only normal files count, with the same size limits |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 Read and search | T1, T2 |
| R2 Stays in the folder | T1 |
| R3 Only reads | T1, T2 |
| R4 No answers or case IDs | T1 |
| R5 Wrong tool calls | T1, T2 |
| R6 Limits | T1, T2 |
| R7 File content is data | T2, T3 |
| R8 Same rules for findings | T2 |
| R9 Saved steps | T2 |
| R10 The old version is the same | T2 |
| R11 Only the tools change | T2, T4 |
| R12 Tuning | T4 |
| R13 Three final runs | T5, T6, T7 |
| R14 Comparison | T5, T8 |
| R15 The decision | T5, T8 |
| R16 GitHub | T9 |
