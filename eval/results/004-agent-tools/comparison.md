# 004-agent-tools compared with 003-baseline

Made by `scripts/eval/compare.py` from saved files. Don't edit it.

**The rule says: keep the tools.**

| Measure, all 3 runs | Needed | Result | |
| --- | --- | --- | --- |
| Bugs caught | at least 36 of 45 | 42 of 45 (93%) | passed |
| Clean cases with a false alarm | at most 6 of 15 | 1 of 15 (7%) | passed |
| Precision | at least 70% | 49 of 50 (98%) | passed |

## Both versions

| | 003-baseline | 004-agent-tools |
| --- | --- | --- |
| Date | 2027-01-01 | 2027-01-02 |
| Agent commit | `2f76197` | `330780c` |
| Prompt version | 1 | 2 |
| Bugs caught, reported run | 10 of 15 (67%) | 14 of 15 (93%) |
| Precision, reported run | 12 of 15 (80%) | 15 of 15 (100%) |
| Clean cases with a false alarm, reported run | 2 of 5 (40%) | 0 of 5 (0%) |
| Bugs caught, all runs | 32 of 45 (71%) | 42 of 45 (93%) |
| Precision, all runs | 36 of 45 (80%) | 49 of 50 (98%) |
| Clean cases with a false alarm, all runs | 6 of 15 (40%) | 1 of 15 (7%) |
| Caught, easy, all runs | 2 of 3 (67%) | 0 of 3 (0%) |
| Caught, medium, all runs | 15 of 18 (83%) | 18 of 18 (100%) |
| Caught, hard, all runs | 15 of 24 (62%) | 24 of 24 (100%) |
| Caught, needs another file, all runs | 15 of 24 (62%) | 24 of 24 (100%) |
| Caught, needs no other file, all runs | 17 of 21 (81%) | 18 of 21 (86%) |
| Failed reviews | 0 of 60 (0%) | 0 of 60 (0%) |
| Cost of a review | $0.0006 | $0.0014 |
| Cost of all runs | $0.0360 | $0.0833 |
| Seconds for a review | 4.15 (1.65 to 12.28) | 6.02 (2.34 to 15.91) |
| Steps in a review | 1.0 (1 to 1) | 2.48 (1 to 4) |
| Tool calls in a review | 0.0 (0 to 0) | 5.2 (0 to 11) |
| Reviews that reached a reading limit | 0 of 60 (0%) | 0 of 60 (0%) |

## Each case, all 3 runs

| Case | Level | Needs another file | 003-baseline | 004-agent-tools |
| --- | --- | --- | --- | --- |
| a6j5 | medium |  | caught 0 of 3 | caught 3 of 3 |
| b4f7 | medium |  | caught 3 of 3 | caught 3 of 3 |
| c8v3 | hard | yes | caught 0 of 3 | caught 3 of 3 |
| e8r3 | medium |  | caught 3 of 3, 3 wrong | caught 3 of 3 |
| f6b7 | clean |  | no findings | 1 other real |
| g9t2 | medium |  | caught 3 of 3 | caught 3 of 3, 1 other real |
| h8m1 | easy |  | caught 2 of 3, 1 other real | caught 0 of 3, 3 other real |
| k5z1 | hard | yes | caught 2 of 3 | caught 3 of 3 |
| l5y6 | clean |  | 3 wrong | 1 wrong |
| m4s7 | hard | yes | caught 2 of 3 | caught 3 of 3 |
| n3x8 | clean |  | no findings | no findings |
| p7d6 | hard | yes | caught 2 of 3 | caught 3 of 3 |
| r7d2 | hard | yes | caught 3 of 3 | caught 3 of 3 |
| s3w6 | hard | yes | caught 3 of 3 | caught 3 of 3 |
| u7b1 | clean |  | 3 wrong | no findings |
| v2q8 | hard | yes | caught 0 of 3, 3 other real | caught 3 of 3 |
| w9c2 | hard | yes | caught 3 of 3 | caught 3 of 3 |
| x2k9 | medium |  | caught 3 of 3 | caught 3 of 3 |
| y2h4 | medium |  | caught 3 of 3 | caught 3 of 3 |
| z5t4 | clean |  | no findings | 2 other real |
