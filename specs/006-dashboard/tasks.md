# 006-dashboard: tasks

**Status:** Approved 2027-01-02
**Plan:** `plan.md`

Build in order. Stop after each task. Nothing here calls OpenAI or costs money. T7 changes settings on GitHub, and the user approves it first.

- [x] **T1. The data (riskiest)**
  - **Do:** write `scripts/dashboard/build.py`.
  - **Covers:** R1, R4, R5, R6, R11
  - **Test:** the numbers are the same as in the summaries of 003 and 004 and the score of 005. There are 120 reviews, 50 fixes and 8 reviews on GitHub. The lists of failures have every case that the saved files have. An unknown cost stays empty. A missing, broken or unknown file stops the script, and so does a number that differs from its summary. No user folder and no key is in the data, and a made-up one is found. Making the data twice gives the same files.

- [x] **T2. The look and the overview**
  - **Do:** set up `frontend/`, with the colors, the shared parts, the addresses and the overview page with its chart.
  - **Covers:** R1, R2, R3, R7, R8, R9, R15
  - **Test:** the page shows the saved numbers, each with its count. A changed number in the data changes the page. The limits are there. An unknown address gives a clear message. No color is used that isn't in the list. The size of the first page is measured. The user looks at it in light and dark, on a computer and at the width of a phone, and says whether the look is right.

- [x] **T3. The evaluation page**
  - **Do:** the comparison of 003 and 004, the results of 005, every case in every run, and the failures.
  - **Covers:** R1, R2, R3, R4, R5, R8
  - **Test:** the numbers on the page are the saved ones. Every failure is in its list and links to its details. A list without failures says so. Each result has a word, and not only a color. No percentage is without its count.

- [ ] **T4. Reviews and their details**
  - **Do:** the list with filters, and the details with the diff, the findings, the grades, the planted bug and the trace.
  - **Covers:** R5, R7, R8, R10
  - **Test:** all 128 reviews are in the list, and each opens from its address. Findings are on the right lines. The trace has every saved step, and its cost is the saved cost. A failed review doesn't look clean. Made-up findings with a script, an image tag and a `javascript:` link show only text. The GitHub reviews are labeled as tuning cases.

- [ ] **T5. Fix details**
  - **Do:** the page of a fix, with every try, its patch, its test and its result.
  - **Covers:** R5, R7, R8, R10
  - **Test:** all 50 fixes open from their address and from their review. Failed tries are shown with their reason. "Tested", "verified" and "no hidden test" can't be confused. The output of a test shows only text.

- [ ] **T6. Checks by hand, and the workflow**
  - **Do:** write `dashboard.yml`. Check R8 and R12 by hand on the built website, and write `checks.md`. Nothing is published yet.
  - **Covers:** R8, R9, R11, R12, R13, R15
  - **Test:** the workflow has only the permissions it needs, no secret, and every action is fixed to a commit. The built files have no private data and no address of another server to load from. The first page is below the limit. The user looks at every kind of page.

- [ ] **T7. Publish (changes GitHub)**
  - **Do:** after the user agrees, turn on GitHub Pages for `sentinel-pr`, and publish. Add the link to the README.
  - **Covers:** R12, R13, R14
  - **Test:** the live website shows the commit that it was made from. Each kind of page opens from its address. All requests go to the same server. The user opens it on a phone.
