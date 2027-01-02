# Notes on the grading of 003-baseline

`summary.md` is made by a script. These notes say what the numbers can't.

- **The score is provisional.** The grades weren't checked by an independent person.
- **How it was graded:** each of the 45 findings was compared with the answer key, on a screen that doesn't show which run it came from.
- **Three grades were changed.** After the 45 were graded, the assistant pointed out that nearly equal findings had different grades on two pull requests, without naming a grade. Three of them were then changed (`v2q8`: two from "planted bug" to "other real problem"; `y2h4`: one from "wrong" to "planted bug"). The old grades are still in `grades.json`. With them, `v2q8` would have counted as caught in two runs.
- **The second look:** the same grade for 5 of 5. In one of them, "other real problem" was chosen first, and the screen refused it because no test shows the problem. So this number looks a little better than it is.
- **One claim can't be tested.** In all 3 runs, the agent said on `l5y6` that the folder isn't synced after a rename, so a power cut could undo a save. That may be true on some systems. By the rule in the spec, a claim that can't be shown is "wrong", and it is one of the two false alarms.
- **The other false alarm,** on `u7b1`, says that a failed delete loses data. A test shows that the saved file doesn't change.
- **Group IDs on `v2q8`:** the test that shows this problem removes a group from the data file by hand, because the app has no command for it.
