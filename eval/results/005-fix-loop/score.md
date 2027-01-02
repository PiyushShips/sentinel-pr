# Results of 005-fix-loop

Made by `scripts/fix/score.py` from saved files and the hidden tests. Don't edit it.

The reported run is run 1, `20270102T090258Z-1a42be.json`. Agent commit `b8fc74e`, gpt-6-luna, prompt version 1, cases 1.0.

**The rule says: build `/fix` (007).**

| Measure, all 3 runs | Needed | Result | |
| --- | --- | --- | --- |
| Bugs with a verified fix | at least 24 of 45 | 42 of 45 (93%) | passed |
| Compared with the suggested code of 004 | more than 20 of 45 | 42 of 45 (93%) | passed |
| Tested fixes for planted bugs that are verified | at least 80% | 41 of 41 (100%) | passed |

## Each run

| Metric | Run 1 | Run 2 | Run 3 | All runs |
| --- | --- | --- | --- | --- |
| Bugs with a verified fix | 14 of 15 (93%) | 14 of 15 (93%) | 14 of 15 (93%) | 42 of 45 (93%) |
| Bugs fixed by the suggested code of 004 | 7 of 15 (47%) | 7 of 15 (47%) | 6 of 15 (40%) | 20 of 45 (44%) |
| Findings on bugs with suggested code in 004 | 7 | 7 | 7 |  |
| Tested fixes for planted bugs that are verified | 14 of 14 (100%) | 13 of 13 (100%) | 14 of 14 (100%) | 41 of 41 (100%) |
| Bugs fixed at the first try | 9 of 15 (60%) | 10 of 15 (67%) | 8 of 15 (53%) | 27 of 45 (60%) |
| Average tries of a verified fix | 1.36 | 1.29 | 1.40 |  |
| Findings: tested | 15 | 16 | 18 |  |
| Findings: not fixed | 0 | 1 | 0 |  |
| Findings: declined | 0 | 0 | 0 |  |
| Findings: failed | 0 | 0 | 0 |  |
| Findings graded wrong | 0 declined, 0 tested, of 0 | 0 declined, 0 tested, of 0 | 0 declined, 1 tested, of 1 |  |
| Findings graded other real problem | 0 declined, 1 tested, of 1 | 0 declined, 3 tested, of 3 | 0 declined, 3 tested, of 3 |  |
| Findings on clean cases | 0 declined, 0 tested, of 0 | 0 declined, 2 tested, of 2 | 0 declined, 2 tested, of 2 |  |
| Cost | $0.0264 | $0.0322 | $0.0348 | $0.0933 |
| Seconds for a fix, with the tests | 9.0 (4.78 to 22.61) | 9.5 (4.94 to 19.17) | 10.3 (4.7 to 21.52) |  |

## Each finding

| Run | Case | Grade in 004 | Fix | Suggested code of 004 |
| --- | --- | --- | --- | --- |
| 1 | a6j5 | planted bug | verified, 1 try |  |
| 1 | b4f7 | planted bug | verified, 1 try |  |
| 1 | c8v3 | planted bug | verified, 2 tries |  |
| 1 | e8r3 | planted bug | verified, 1 try | verified |
| 1 | g9t2 | planted bug | verified, 1 try |  |
| 1 | h8m1 | other real problem | **tested, but not verified**, 1 try |  |
| 1 | k5z1 | planted bug | verified, 2 tries | verified |
| 1 | m4s7 | planted bug | verified, 2 tries | verified |
| 1 | p7d6 | planted bug | verified, 2 tries | verified |
| 1 | r7d2 | planted bug | verified, 1 try | verified |
| 1 | s3w6 | planted bug | verified, 1 try |  |
| 1 | v2q8 | planted bug | verified, 1 try |  |
| 1 | w9c2 | planted bug | verified, 2 tries |  |
| 1 | x2k9 | planted bug | verified, 1 try | verified |
| 1 | y2h4 | planted bug | verified, 1 try | verified |
| 2 | a6j5 | planted bug | verified, 1 try |  |
| 2 | b4f7 | planted bug | verified, 1 try |  |
| 2 | c8v3 | planted bug | verified, 1 try |  |
| 2 | e8r3 | planted bug | verified, 2 tries | verified |
| 2 | f6b7 | other real problem | tested, no hidden test, 1 try |  |
| 2 | g9t2 | planted bug | verified, 1 try |  |
| 2 | h8m1 | other real problem | verified, 1 try |  |
| 2 | k5z1 | planted bug | verified, 2 tries | verified |
| 2 | m4s7 | planted bug | verified, 2 tries | verified |
| 2 | p7d6 | planted bug | not fixed, 3 tries | verified |
| 2 | r7d2 | planted bug | verified, 1 try | verified |
| 2 | s3w6 | planted bug | verified, 2 tries |  |
| 2 | v2q8 | planted bug | verified, 1 try |  |
| 2 | w9c2 | planted bug | verified, 1 try |  |
| 2 | x2k9 | planted bug | verified, 1 try | verified |
| 2 | y2h4 | planted bug | verified, 1 try | verified |
| 2 | z5t4 | other real problem | tested, no hidden test, 3 tries |  |
| 3 | a6j5 | planted bug | verified, 2 tries |  |
| 3 | b4f7 | planted bug | verified, 1 try |  |
| 3 | c8v3 | planted bug | verified, 1 try |  |
| 3 | e8r3 | planted bug | verified, 2 tries | verified |
| 3 | g9t2 | planted bug | verified, 1 try |  |
| 3 | g9t2 | other real problem | verified, 1 try |  |
| 3 | h8m1 | other real problem | **tested, but not verified**, 1 try |  |
| 3 | k5z1 | planted bug | verified, 1 try | verified |
| 3 | l5y6 | wrong | tested, no hidden test, 1 try |  |
| 3 | m4s7 | planted bug | verified, 1 try | verified |
| 3 | p7d6 | planted bug | verified, 2 tries | verified |
| 3 | r7d2 | planted bug | verified, 2 tries | verified |
| 3 | s3w6 | planted bug | verified, 1 try |  |
| 3 | v2q8 | planted bug | verified, 2 tries |  |
| 3 | w9c2 | planted bug | verified, 1 try |  |
| 3 | x2k9 | planted bug | verified, 1 try | verified |
| 3 | y2h4 | planted bug | verified, 2 tries | not verified |
| 3 | z5t4 | other real problem | tested, no hidden test, 3 tries |  |

## Bugs without a verified fix

- Run 1: h8m1
- Run 2: p7d6
- Run 3: h8m1
