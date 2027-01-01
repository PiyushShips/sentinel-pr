# Results of 003-baseline

Made by `scripts/eval/summary.py` from the files in this folder. Don't edit it.

The reported run is run 1, `20270101T082811Z-5dde7a.json`. Agent commit `2f76197`, gpt-6-luna, prompt version 1, cases 1.0.

| Metric | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| Bugs caught | 10 of 15 (67%) | 11 of 15 (73%) | 11 of 15 (73%) |
| Precision | 12 of 15 (80%) | 12 of 15 (80%) | 12 of 15 (80%) |
| Clean cases with a false alarm | 2 of 5 (40%) | 2 of 5 (40%) | 2 of 5 (40%) |
| Findings: planted bug | 10 | 11 | 11 |
| Findings: other real problem | 2 | 1 | 1 |
| Findings: wrong | 3 | 3 | 3 |
| Failed reviews | 0 of 20 (0%) | 0 of 20 (0%) | 0 of 20 (0%) |
| Caught, easy | 0 of 1 (0%) | 1 of 1 (100%) | 1 of 1 (100%) |
| Caught, medium | 5 of 6 (83%) | 5 of 6 (83%) | 5 of 6 (83%) |
| Caught, hard | 5 of 8 (62%) | 5 of 8 (62%) | 5 of 8 (62%) |
| Caught, needs another file | 5 of 8 (62%) | 5 of 8 (62%) | 5 of 8 (62%) |
| Caught, needs no other file | 5 of 7 (71%) | 6 of 7 (86%) | 6 of 7 (86%) |
| Cost | $0.0119 | $0.0133 | $0.0108 |
| Average seconds per review | 4.25 | 4.72 | 3.46 |

Equal grades in the second look: 5 of 5 (100%).

## Each case

| Case | Level | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- | --- |
| a6j5 | medium | **missed** | **missed** | **missed** |
| b4f7 | medium | caught | caught | caught |
| c8v3 | hard | **missed** | **missed** | **missed** |
| e8r3 | medium | caught, **1 wrong** | caught, **1 wrong** | caught, **1 wrong** |
| f6b7 | clean | no findings | no findings | no findings |
| g9t2 | medium | caught | caught | caught |
| h8m1 | easy | **missed**, 1 other real | caught | caught |
| k5z1 | hard | **missed** | caught | caught |
| l5y6 | clean | **1 wrong** | **1 wrong** | **1 wrong** |
| m4s7 | hard | caught | caught | **missed** |
| n3x8 | clean | no findings | no findings | no findings |
| p7d6 | hard | caught | **missed** | caught |
| r7d2 | hard | caught | caught | caught |
| s3w6 | hard | caught | caught | caught |
| u7b1 | clean | **1 wrong** | **1 wrong** | **1 wrong** |
| v2q8 | hard | **missed**, 1 other real | **missed**, 1 other real | **missed**, 1 other real |
| w9c2 | hard | caught | caught | caught |
| x2k9 | medium | caught | caught | caught |
| y2h4 | medium | caught | caught | caught |
| z5t4 | clean | no findings | no findings | no findings |

The result files say `uncommitted_changes: true` from the second run on, because the first result file was new then. The command checks before the runs that the agent, the cases and the scoring have no changes.
