# 006-dashboard: plan

**Status:** Approved 2027-01-02
**Spec:** `spec.md`, approved 2027-01-02

## Approach

Python does all the thinking, and React only shows the result. A script reads the saved files, checks them, works out every number and every list, and writes small JSON files. It uses the same functions that made the published scores, so the website can't calculate something differently. The frontend never adds, divides or decides what a failure is.

The website is a folder of plain files. GitHub Pages serves them, and nothing runs on a server.

```text
eval/results/ + cases/  ->  scripts/dashboard/build.py  ->  frontend/public/data/  ->  vite build  ->  GitHub Pages
```

## Components and files

| File | Purpose |
|---|---|
| `scripts/dashboard/build.py` | New. Makes the data: numbers, lists of failures, and one file for each review and fix |
| `frontend/public/data/` | Made by the script, and ignored by git |
| `frontend/src/data.ts` | The types of the data, and loading it |
| `frontend/src/theme.css` | The only list of colors, sizes and distances, for light and dark |
| `frontend/src/parts/` | Small parts that pages share: a big number, a result label, a table, a diff, a trace |
| `frontend/src/pages/` | Overview, Evaluation, Reviews, Review details, Fix details |
| `frontend/tests/` | Tests of the pages, with the real data and with made-up data |
| `tests/dashboard/` | Tests of the script, the built files and the workflow, with pytest |
| `.github/workflows/dashboard.yml` | New. Builds, tests and publishes |
| `specs/006-dashboard/checks.md` | What was checked by hand, and what was found |

**New packages:** only those of the locked stack, plus what they need to work together: Vite's plugins for React and Tailwind, and the type files of React. There is no package for page addresses, icons, colored code or tables.

## How the main parts work

**The data.** One file, `site.json`, has everything for the overview, the evaluation and the list of reviews. Every review and fix has a file of its own, which is loaded when its page opens. The script stops if a file is missing, can't be read, or gives other numbers than the saved summaries. A value that isn't known stays empty in the data, and the page writes "not known".

**The user name.** The script replaces the project's folder in every text with `<project>`, and other user folders with `<home>`. At the end it searches everything it wrote for a user folder or a key, and stops if it finds one.

**Addresses.** A page has an address such as `#/reviews/004/1/h8m1`: version, run and case. The part after `#` never reaches the server, so a shared link or a reload works on GitHub Pages without tricks. About 30 lines of our own code read it.

**The diff.** Our Python code already reads diffs for the agent. The script uses it, so the page gets lines with their numbers. Each finding appears below its last line, with its grade. The planted bug is marked at its own lines.

**Untrusted text.** React shows text as text. The code never uses `dangerouslySetInnerHTML`, and never makes a link from saved text. Links are made only from fixed addresses and numbers.

**The look.** Headlines are large and tight, text is at most about 65 characters wide, and sections are far apart. The font list starts with the system font, so no font is downloaded. There is a thin bar at the top with four words: the name, Evaluation, Reviews and Code. Cards are avoided, and details open on their own page.

**The overview, from top to bottom**
1. One sentence on what the agent does, and one button to the results
2. Three big numbers of the reported runs: bugs caught, clean pull requests with a false alarm, and bugs fixed with a verified fix. Each has its count and its range
3. One chart: bugs caught with the diff only and with tools, and bugs fixed, in each of the 3 runs
4. One real example, from the finding to its tested fix
5. "What these numbers can't show", in the same size as the other sections
6. Links to the code and the demo pull requests

**Charts.** Recharts is used for that chart. Cost and time are in a table, because a chart of two values shows no more than the numbers (changed in T3). The chart is loaded after the text. Each chart has the same numbers in a table, for screen readers and for checking.

**Publishing.** The workflow has two jobs. The first reads the code, makes the data, runs the tests and builds. The second may only publish pages. Every action is fixed to one commit, as in the demo repository.

## Choices and tradeoffs

| Choice | Other option | Why |
|---|---|---|
| Python works out the numbers | The frontend works them out | The code exists and is tested. Two versions could disagree |
| Addresses with `#` | A router package, and a copy of the page for errors | Less code, and it works on GitHub Pages |
| Colored code only for added and removed lines | A package that colors code | It is large, and the look is meant to be quiet |
| The example on the overview is chosen by a fixed rule: the first bug of the reported runs that was found, and fixed at the first try | The best-looking one | An example chosen by hand could look better than the average. The page says how it was chosen |
| Only the website's tests run on GitHub | All tests | The box of 005 works only on a Mac. All other tests still run on the laptop before each commit |

## Risks

| Risk | What we do |
|---|---|
| **A page shows a wrong number (main risk).** | T1 compares the data with the saved summaries. Page tests then look for the same numbers in the text |
| A clean look hides the limits | R3 has a test. The limits have their own section, and not small print |
| The website is bigger than 300 KB because of Recharts | It is measured in T2, when there is only one chart. If it doesn't fit, the user decides before more is built |
| The look isn't what the user wants | The user sees the overview at the end of T2, before the other pages exist |
| R8 and R12 break later, because they are checked by hand | `checks.md` says how to repeat the checks. Playwright and axe can be added |
| A new saved file changes the website by surprise | The script knows which files it expects, and stops at one it doesn't know |

## Coverage

| Requirement | Tasks |
|---|---|
| R1 Saved numbers | T1, T2, T3 |
| R2 Counts | T2, T3 |
| R3 Limits next to numbers | T2, T3 |
| R4 Failures | T1, T3 |
| R5 Missing values | T1, T3, T4, T5 |
| R6 Broken files | T1 |
| R7 Addresses | T2, T4, T5 |
| R8 Phone and keyboard | T2 to T6 |
| R9 Size | T2, T6 |
| R10 Plain text | T4, T5 |
| R11 Nothing private | T1, T6 |
| R12 No other server | T6, T7 |
| R13 Publishing | T6, T7 |
| R14 README | T7 |
| R15 The look | T2, T6 |
