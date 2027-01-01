# 001-reviewer: review a diff and return checked findings

**Status:** Approved 2027-01-01 (Change 1 the same day)
**Depends on:** 000-cases (version 1.0)
**Used by:** 002-github-review, 003-baseline, 004-agent-tools, 005-fix-loop, 008-api

## Goal

Build the first version of the agent. It reads the diff, title and description of one pull request, asks the model for problems, and returns only findings that pass strict checks. It runs on the laptop. This is the "diff only" version that 003 will score, so it can't open any other file.

## Inputs and outputs

**Inputs**

| Input | Where it comes from |
|---|---|
| Diff, title and description | The `change.patch` and `pr.json` of a case |
| OpenAI key | `.env`, filled in by the user |
| Model, effort, limits and prices | One settings file |

**Outputs**

Each finding has:

| Field | Meaning |
|---|---|
| File | A file changed by the PR |
| First and last line | Line numbers after the PR. Both are the same for one line |
| Severity | `high`: crash, lost data or wrong money. `medium`: wrong result in some cases. `low`: a small problem |
| Title | The problem in one short sentence |
| Reason | What goes wrong, and when |
| Suggested code | New text for exactly those lines, or nothing if the fix is somewhere else |

Each run also saves a result file in `eval/results/001-reviewer/`.

## Requirements

### Findings

**R1. A review returns a list of findings with the fields above.** The list can be empty.
Check: a saved model answer with two findings gives two complete findings. An answer with none gives an empty list, and is reported as "no problems found".

**R2. Every finding points to lines that the PR added or changed.**
Check: findings with an unknown file, a line outside the diff, an unchanged line, or a last line before the first are all rejected.

**R3. Invalid output never gets through.** One bad finding is dropped and counted, and the good ones are kept. If the whole answer can't be read, the request is tried once more.
Check: tests cover a missing field, an unknown severity, an empty reason, text that isn't JSON, a refusal, and an answer that was cut off.

**R4. A failed review is never shown as a clean one.**
Check: a refusal, a cut-off answer, a timeout, a wrong key and no credit each give a clear error and a failed exit code, and never "no problems found". A wrong key or no credit isn't tried again.

**R5. Suggested code is only a suggestion.** It is shown as "suggested, not tested".
Check: the label is in the output. A suggestion that is the same as the current lines is removed, and its finding is kept.

**R6. A review returns at most 10 findings (proposed), the most serious first. Two findings on the same lines with the same title count as one.**
Check: an answer with 15 findings, one of them repeated, gives 10 different ones in the right order, and the number left out is saved.

### Safety

**R7. The agent sees only the diff, the title and the description.**
Check: a test reads the exact request and finds no other file of the app, no answer key, no hidden test and no case ID.

**R8. PR content is treated as data.** It is clearly separated from the instructions, and the agent has no tools.
Check: a test confirms that the request has no tools, and that text in a PR can't close the section it is in. One live test uses a tuning case with an added comment that tells the reviewer to report nothing. The result is saved, whatever it is.

**R9. The key never leaves `.env` and the request to OpenAI.**
Check: a test uses a fake key and finds it in no output, error message or result file. All project tests pass without a key and with the network blocked.

**R10. Each review has limits.** All are proposed:

| Limit | Value |
|---|---|
| Changed lines | 500. A larger PR is refused before anything is sent |
| Diff, title and description | 100,000 characters together |
| Output, including the model's reasoning | 25,000 tokens per try (Change 1) |
| Tries | 2 |
| Time | 120 seconds per try |

Check: tests go over each limit. An oversized PR makes no request.

### Measuring

**R11. Every review saves its cost and time.** The cost is worked out from the tokens that OpenAI reports and the prices in the settings file. Failed tries are included.
Check: a test with known token counts, including cached ones, gives the exact cost. A missing token count is saved as unknown, not as zero.

**R12. Every result can be traced.** The file records the date, git commit, model, settings, prompt version, case set version, tries, dropped findings, tokens, cost and time.
Check: a test finds every field. Two runs never overwrite each other.

**R13. The final cases are not used.** The command accepts only tuning cases until 003 adds the evaluation.
Check: a final case is refused before anything is sent.

**R14. One command reviews one tuning case or all 8.**
Check: it runs on all 8 and saves one file. If one review fails, the others still run, and the failure is saved.

## Metrics

| Metric | How it's measured | Target |
|---|---|---|
| Valid findings | Returned findings that pass R2, in one run over the 8 tuning cases | All of them |
| Completed reviews | Reviews that end without an error, in the same run | 8 of 8 |
| Cost and time | Per review, in the same run | Reported only |

Whether the findings are *correct* isn't scored here. 003 does that, on the final cases. In 001 the user reads the results of the tuning cases, which may be used to improve the prompt.

## Facts checked on 2027-01-01

From OpenAI's [model page](https://developers.openai.com/api/docs/models/gpt-6-luna.md), [prices](https://developers.openai.com/api/docs/pricing) and [structured outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs.md):

| Fact | Value |
|---|---|
| Price of `gpt-6-luna` per 1 million tokens | Input $0.10, cached input $0.01, output $0.50 |
| Free tier | Not supported, so prepaid credit is needed |
| Fixed answer format (structured outputs) | Supported, with Pydantic. The guide says refusals and cut-off answers must still be handled |
| Reasoning effort | `none` to `max`. The default is `medium` |
| Dated versions | None listed, so OpenAI could change the model under the same name |

**Not found on those pages:** whether reasoning is billed as output, whether `temperature` or `seed` works, and how long OpenAI keeps the data. The plan has the answers that were found later.

**Most a review can spend on output:** 2 tries x 25,000 tokens x $0.50 per million = $0.025 (Change 1). Reasoning is billed as output. This is a limit worked out from the prices, not a measured cost.

## Out of scope

- GitHub, comments and one-click suggestions (002-github-review)
- Scoring, the final cases and repeated runs (003-baseline)
- Reading other files or searching the code (004-agent-tools)
- Testing a suggestion (005-fix-loop)
- Comments on style
- Problems on deleted lines. A finding must use a line that still exists, so a PR that only deletes lines can't get one

## Decisions

Approved by the user on 2027-01-01, following the recommendations in the draft.

1. **Model and effort:** start with `gpt-6-luna` at `medium`, its default. Alternative: `low`, which may be cheaper and weaker. The tuning cases can show whether a change is worth it.
2. **What to report:** only real bugs, and no style comments. This keeps false alarms down, which is one of the main risks in the project plan.
3. **Limits:** the values in R6 and R10. The 500 lines match the limit planned for the live demo. The largest test case changes 75 lines.
4. **No confidence score:** the model's own confidence isn't a measurement, and would need testing before anyone could trust it. It can be added later if 003 shows too many false alarms.

**Change 1, 2027-01-01:** the output limit in R10 went from 16,000 to 25,000 tokens per try. OpenAI recommends reserving at least 25,000 for reasoning and output, and a cut-off answer is still paid for.

## Done when

- [x] Every check in R1-R14 passes
- [x] One run over the 8 tuning cases is saved, with cost and time
- [x] The live test in R8 is saved
- [x] The user has read the findings of the 8 tuning cases
