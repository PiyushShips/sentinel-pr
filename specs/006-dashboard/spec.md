# 006-dashboard: show what the agent did, and how well, on a web page

**Status:** Approved 2027-01-02, with a smaller set of test tools (decision 2) and the look in R15
**Depends on:** 003-baseline, 004-agent-tools, 005-fix-loop (their saved results)
**Used by:** 007-fix-command (the live link), 009-live-demo (the same frontend)

## Goal

The results are good evidence, but they are in JSON files that few people will open. In this feature they become a public website. A visitor can understand in one minute what the agent does and how well it works, and can then open any single review or fix and see every step, including the ones that went wrong.

The website only shows saved files. It has no server, asks OpenAI nothing and costs nothing to run.

## Who it is for

| Visitor | Needs |
|---|---|
| A recruiter with one minute | What it is, the main results, and a link to the code |
| An engineer with ten minutes | How it was measured, what failed, and what the agent did step by step |

## Inputs and outputs

**Inputs:** the saved files in `eval/results/` and the frozen cases in `cases/`. Nothing else.

| Shown | Files |
|---|---|
| 120 reviews of the final cases | 3 runs of 003 and 3 runs of 004, with their grades and summaries |
| 50 fixes | 3 final runs of 005, with `score.json` |
| 8 reviews on GitHub | `002-github-review/`, and `004-agent-tools/github/` |
| The pull request and the known answer of each final case | `cases/final/`, `cases/answers/` |

**Outputs:** a website on GitHub Pages, at `https://piyushships.github.io/sentinel-pr/`.

## Pages

| Page | What is on it |
|---|---|
| Overview | What the agent does, the main results of the reported runs, one comparison of the three versions, the main limits, and links to the code and the demo pull requests |
| Evaluation | The full comparison of 003 and 004, the fix results of 005, every final case in every run, and a list of everything that failed |
| Reviews | All saved reviews, with filters. One opens the review details |
| Review details | The diff with the findings on their lines, the grade of each finding, the planted bug, cost and time, the agent trace, and its fixes |
| Fix details | The finding, every try with its patch, its test and what failed, whether the hidden test passed, and the agent trace |

The **agent trace** is the list of steps in order: each call to OpenAI, each tool call with its arguments and the size of its result, each try of a patch, and the tokens, cost and time.

## Requirements

### The numbers

**R1. Every number comes from a saved file.** A Python script reads the files and makes the data of the website. The frontend shows that data, and has no result typed into its code.
Check: a test makes the data again and compares it with the summaries of 003, 004 and 005. Another test opens the pages and finds the saved numbers on them. A changed number in a saved file changes the page.

**R2. Every rate is shown with its count,** such as "14 of 15 (93%)". The reported run is named, and the lowest and highest of the 3 runs are shown too. Targets are labeled as targets.
Check: a test looks for a percentage without its count, and finds none.

**R3. What the numbers can't show is next to them,** not on another page:
- the cases are small and synthetic
- the grades are provisional, because no independent person checked them
- "tested" isn't "verified", and the agent never declined a finding
- the GitHub reviews come from tuning cases, so they aren't a score

Check: a test finds each one on the page that shows the number.

**R4. Failures are easy to find.** The evaluation page lists every missed bug, every finding graded "wrong", every clean case with a false alarm, every bug without a verified fix, and every "tested" fix that isn't verified. Each one links to its details.
Check: a test compares the lists with the saved files. None is missing, and a run without failures says so.

**R5. A missing value is shown as missing,** never as 0. This includes an unknown cost and a failed review. A failed review never looks like a clean one.
Check: made-up data with each of these.

**R6. A broken or missing file stops the build.** The website is never published with a part left out.
Check: a test removes a file, and breaks one. Both stop the script with a clear message.

### The pages

**R7. Each review and fix has its own address,** which can be shared and reloaded.
Check: each kind of page opens directly from its address. An address that doesn't exist gives a clear message with a link back.

**R8. It works on a phone and with a keyboard.** There is no sideways scrolling of the page at a width of 360 pixels. Long code scrolls inside its own box. Colors are never the only sign of a result. Text has enough contrast (WCAG AA), in light and dark mode.
Check: by hand, before publishing. Every kind of page is opened at 360 and 1280 pixels in both modes, and used with the keyboard only. The contrast of each pair of colors is worked out. What was checked and found is written in `checks.md`. A test checks that every result has a word, and not only a color.

**R9. It loads quickly.** The first page loads at most 300 KB, compressed (proposed). The details of a run are loaded only when they are opened.
Check: a test measures the built files.

**R15. It is minimalist, in the style of Apple's website.** That means:
- one idea at a time, with a lot of empty space and a short, large headline
- the font of the visitor's system, which is San Francisco on Apple devices
- black, white and grays, with one accent color for links. Red, green and amber are only for results
- numbers are the pictures: large, with a few words below. A chart is used only where it shows more than a number
- thin lines and soft corners instead of boxes, shadows and decoration
- at most a short, quiet movement, and none if the visitor's system asks for less movement

It is inspired by that style and isn't a copy: no logo, image, icon, text or font file from Apple. Results and limits stay complete, also where less text would look nicer.
Check: the user looks at the first page before the others are built, and again at the end. A test finds no color in the components that isn't in the one list of colors.

### Safety

**R10. Text from a pull request or the model is shown as plain text,** never as HTML or as a link that can be clicked.
Check: made-up findings with a script, an image tag and a `javascript:` link show their text and do nothing.

**R11. Nothing private is published.** The path of the project on the user's computer, which includes the user name, is replaced in the data. The saved files stay as they are, because they are the evidence. The data has no key.
Check: a test searches all built files for a user folder and for the form of a key. It also shows that it would find them.

**R12. The website asks no other server for anything.** It has no tracking, no cookies and no fonts from elsewhere.
Check: by hand, before publishing. The list of requests in the browser is read on every kind of page, and written in `checks.md`. A test also searches the built files for addresses of other servers that the page would load from.

### Publishing

**R13. A push to `main` builds, tests and publishes the website.** If a test of the website fails, the old one stays. The workflow can publish pages and read the code, and nothing more. It has no OpenAI key.
Check: a test reads the permissions in the workflow. The live pages show the commit that they were made from.

**R14. The README links to the website.**
Check: the link opens the live page.

## What this can't show

- It isn't live. New results appear only after someone saves and pushes them.
- It shows what the agent did, and not why. The model's reasoning isn't saved, so the trace has only its steps and its explanations.
- The text of the files that the agent read isn't saved either. The trace shows which lines it read.

## Facts checked on 2027-01-02

| Fact | How |
|---|---|
| The 9 final run files have about 0.7 MB together, before compression | Their sizes in `eval/results/` |
| The 3 final files of 005 contain the full path of the project. No other result file does | A search in `eval/results/` |
| `sentinel-pr` is public, has no Pages site yet, and no Actions secrets | GitHub's API |
| Node 26 and npm 11 are installed on the user's laptop | `node --version`, `npm --version` |
| The locked stack had no tool for testing a frontend, until decision 2 | `projectstackandspecs.md` |

## Cost

Nothing. There are no calls to OpenAI. GitHub Pages and Actions are free for a public repository, as the plan says.

## Out of scope

- Reviewing a pull request from the website, and any server (008, 009)
- `/fix` on GitHub, and the demo video (007)
- Collecting new results from GitHub automatically. Today's 8 are saved by hand already
- Tuning runs. The website links to their folder, and says that they exist
- Changing a saved result, a grade, a case or the agent
- A login, comments or a search over the code

## Decisions

Approved by the user on 2027-01-02: 1, 3, 4 and 5 as recommended, and 2 with the smaller set.

1. **May the pages show the planted bugs and the known fixes?** Recommended: yes. Without them, a visitor can't judge whether a finding is right. They are already public in the repository, and the agent gets only the files of the pull request.
2. **Tests for the frontend need new tools.** Decided: Vitest with Testing Library and jsdom. They are used only for development, and nothing of them reaches the website. pytest can show that the data is right, but not that a page shows it correctly. Playwright and axe were in the draft too, and were left out to start simple, so R8 and R12 are checked by hand. The risk is that a later change breaks them unnoticed. They can be added later, if the user agrees.
3. **Is the data committed, or made during each build?** Recommended: made during each build. Then it can't be older than the results. The plan says that the user commits the data. That stays true for the results in `eval/results/`, and only the copy for the website isn't committed.
4. **Light, dark or both?** Recommended: both, following the visitor's system, without a switch.
5. **The limit of 300 KB in R9.** Recommended: start with it. Recharts is the largest part. If it doesn't fit, you see the measured size before anything changes.

## Done when

- [ ] Every check in R1-R15 passes
- [ ] The website is live on GitHub Pages
- [ ] Every number on it matches a saved file
- [ ] The user has looked at every kind of page, on a computer and on a phone
- [ ] The README links to it
