# Results of 004-agent-tools

Made by `scripts/eval/summary.py` from the files in this folder. Don't edit it.

The reported run is run 1, `20270102T050306Z-7f3c2e.json`. Agent commit `330780c`, gpt-6-luna, prompt version 2, cases 1.0.

| Metric | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| Bugs caught | 14 of 15 (93%) | 14 of 15 (93%) | 14 of 15 (93%) |
| Precision | 15 of 15 (100%) | 17 of 17 (100%) | 17 of 18 (94%) |
| Clean cases with a false alarm | 0 of 5 (0%) | 0 of 5 (0%) | 1 of 5 (20%) |
| Findings: planted bug | 14 | 14 | 14 |
| Findings: other real problem | 1 | 3 | 3 |
| Findings: wrong | 0 | 0 | 1 |
| Failed reviews | 0 of 20 (0%) | 0 of 20 (0%) | 0 of 20 (0%) |
| Caught, easy | 0 of 1 (0%) | 0 of 1 (0%) | 0 of 1 (0%) |
| Caught, medium | 6 of 6 (100%) | 6 of 6 (100%) | 6 of 6 (100%) |
| Caught, hard | 8 of 8 (100%) | 8 of 8 (100%) | 8 of 8 (100%) |
| Caught, needs another file | 8 of 8 (100%) | 8 of 8 (100%) | 8 of 8 (100%) |
| Caught, needs no other file | 6 of 7 (86%) | 6 of 7 (86%) | 6 of 7 (86%) |
| Cost | $0.0269 | $0.0297 | $0.0267 |
| Average seconds per review | 5.65 | 6.33 | 6.07 |

Equal grades in the second look: 5 of 5 (100%).

## Each case

| Case | Level | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- | --- |
| a6j5 | medium | caught | caught | caught |
| b4f7 | medium | caught | caught | caught |
| c8v3 | hard | caught | caught | caught |
| e8r3 | medium | caught | caught | caught |
| f6b7 | clean | no findings | 1 other real | no findings |
| g9t2 | medium | caught | caught | caught, 1 other real |
| h8m1 | easy | **missed**, 1 other real | **missed**, 1 other real | **missed**, 1 other real |
| k5z1 | hard | caught | caught | caught |
| l5y6 | clean | no findings | no findings | **1 wrong** |
| m4s7 | hard | caught | caught | caught |
| n3x8 | clean | no findings | no findings | no findings |
| p7d6 | hard | caught | caught | caught |
| r7d2 | hard | caught | caught | caught |
| s3w6 | hard | caught | caught | caught |
| u7b1 | clean | no findings | no findings | no findings |
| v2q8 | hard | caught | caught | caught |
| w9c2 | hard | caught | caught | caught |
| x2k9 | medium | caught | caught | caught |
| y2h4 | medium | caught | caught | caught |
| z5t4 | clean | no findings | 1 other real | 1 other real |

The result files say `uncommitted_changes: true` from the second run on, because the first result file was new then. The command checks before the runs that the agent, the cases and the scoring have no changes.
