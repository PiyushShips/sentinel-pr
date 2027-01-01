# 001-reviewer: plan

**Status:** Draft, waiting for the user's approval
**Spec:** `spec.md`, approved 2027-01-01

## Approach

One review is a straight line: read the PR, check its size, build the request, call the model, check the answer, save the result. There is no framework and no agent loop yet. Everything except the call to OpenAI is plain code that can be tested for free, with a fake model in its place. The live runs come last, when the checks and the saved results already work.

## One change to the spec, for the user to decide

**Change 1 (proposed): raise the output limit in R10 from 16,000 to 25,000 tokens per try.** OpenAI's [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning.md) recommends reserving at least 25,000 tokens for reasoning and output. With a lower limit, an answer is more likely to be cut off, and a cut-off try is still paid for. The most a review can spend on output becomes 2 x 25,000 x $0.50 per million = $0.025, instead of $0.016. This is a limit, not a measured cost.

Approving this plan approves the change. It is then written in the spec first, before any code.

## Components and files

| File | Purpose |
|---|---|
| `sentinelpr/settings.toml` | Model, effort, limits, and prices with the date they were checked |
| `sentinelpr/settings.py` | Loads and checks the settings |
| `sentinelpr/diff.py` | Reads a diff, and shows it with line numbers. `read_diff` moves here from `cases.py` |
| `sentinelpr/findings.py` | The shape of a finding, and every check in R2, R3, R5 and R6 |
| `sentinelpr/prompts/review.md` | The instructions for the model |
| `sentinelpr/request.py` | Builds the request from the diff, title and description only |
| `sentinelpr/model.py` | Calls OpenAI, counts tries, and turns every failure into a clear error |
| `sentinelpr/reviewer.py` | Joins the steps. 002, 003 and 008 call this |
| `sentinelpr/results.py` | Works out the cost and saves the result file |
| `sentinelpr/review.py` | The command |
| `scripts/reviewer/injection.py` | The live test in R8 |
| `tests/reviewer/` | Tests, all with a fake model |

**New packages:** `openai` (3.77.0 is the newest today) and `pydantic` (2.14.4). Both are in the locked stack. `uv.lock` fixes the exact versions.

## How the main parts work

**Line numbers.** Models are poor at counting lines, so the diff is shown with the number of every line that exists after the PR:

```text
file: splitapp/reports.py
   112     _, days = monthrange(start.year, start.month)
   113 +   next_month = start + timedelta(days=days)
       -   an old line that was removed
```

**Which lines are allowed.** The first and last line of a finding must both be lines the PR added, in the same block of the diff. Unchanged lines between them are allowed, because a problem can go around one.

**The answer format.** The request uses structured outputs, so OpenAI holds the model to our format. We still check every finding ourselves, one by one, so that a bad one can be dropped and the rest kept.

**Separating PR content.** The instructions go in one message. The PR goes in another, between two markers with a random code that is new for each request. Text in a PR can't guess the code, so it can't pretend that its section has ended.

**Failures and tries**

| What happens | What we do |
|---|---|
| Cut-off answer, unreadable answer, refusal, timeout, lost connection, server error, too many requests | Try once more, then fail |
| Wrong key, no credit, bad request | Fail at once |
| PR over a limit, final case, no key | Fail before sending anything |

The OpenAI package repeats failed requests by itself, twice by default. That is turned off, so that our count of tries and cost is right.

**The key.** `uv run --env-file .env` passes it to the command, so no code or extra package reads the file.

**Cost.** Each try is priced from the input, cached input, cache write and output tokens that OpenAI reports. If a try has no token count, such as after a timeout, the cost of the review is saved as unknown, next to the part that is known.

**The result file** is `eval/results/001-reviewer/<UTC time>-<random>.json`. It is saved after each review, so a crash doesn't lose the ones already paid for.

## Facts checked on 2027-01-01

These answer the three open questions in the spec.

| Question | Answer |
|---|---|
| Is reasoning billed as output? | Yes, and the output limit includes it ([reasoning guide](https://developers.openai.com/api/docs/guides/reasoning.md)) |
| Do `temperature` and `seed` work with this model? | Not stated. The guide warns that sampling settings can fail with another reasoning model, so we don't send any. Results will vary between runs, which is why 003 runs 3 times |
| How long is the data kept? | API data isn't used for training by default. Logs for abuse checks are kept up to 30 days ([data page](https://developers.openai.com/api/docs/guides/your-data.md)). The page isn't clear about other storage, so we also send `store=false` |
| How is "no credit" told apart from "too many requests"? | Both are error 429. The code inside the error tells them apart ([error codes](https://developers.openai.com/api/docs/guides/error-codes.md)) |

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| Check findings one by one | Let the OpenAI package check the whole answer | One bad finding would lose the good ones |
| Strict rule for lines | Move a wrong line to the nearest changed one | Guessing would hide mistakes. Dropped findings are counted, so we see how often it happens |
| `uv --env-file` | `python-dotenv` | One package less |
| A fake model in tests | Recorded live answers | Free, and every failure can be tested |

## Risks

| Risk | How we find out early |
|---|---|
| **The model gives wrong line numbers, so good findings are dropped (main risk).** | The first live review in T3 is one case. Dropped findings and the reason are saved |
| The prompt fits the 8 tuning cases too closely | At most 3 prompt versions in T4. It can't mention the sample app or a specific case. 003 scores on cases that were never used |
| The model changes under the same name | Each result saves the date and the model name that OpenAI returns |
| Costs grow by mistake | Limits per review, one command per run, prepaid credit, auto-recharge off |
| A PR persuades the model to stay silent | The live test in R8. Its result is saved even if the model obeys the PR |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 List of findings | T1, T3 |
| R2 Changed lines only | T1 |
| R3 Invalid output | T1, T2 |
| R4 Failures aren't clean reviews | T2, T3 |
| R5 Suggestions | T1, T3 |
| R6 At most 10 findings | T1 |
| R7 Only the diff, title and description | T2 |
| R8 PR content is data | T2, T4 |
| R9 The key stays secret | T2, T3 |
| R10 Limits | T2 |
| R11 Cost and time | T3, T4 |
| R12 Traceable results | T3 |
| R13 No final cases | T3 |
| R14 One case or all 8 | T3, T4 |
