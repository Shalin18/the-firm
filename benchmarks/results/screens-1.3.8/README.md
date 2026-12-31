# Screen rules against 1.3.8

28 December 2026. Opus 5.6 at medium effort, `reconcile-platform`, one build for each level and version. "Old" is 1.3.8. "New" is 1.3.8 with the first form of the rules in "Screens that work". The [scorecard](scorecard.md) was fixed before the first build.

**Result: better screens at `base` and `max`, but each of them failed one more hidden test. By the scorecard, no level passed.**

| | Hidden tests, old and new | Screens out of 20, old and new | Cost, old and new | Time, old and new |
|---|---|---|---|---|
| `base` | 31 and **30** of 32 | 10.5 and **16** | $0.79 and $0.78 | 286 s and 289 s |
| `mid` | 32 and 32 | 15 and 16 | $5.44 and $5.72 | 1,077 s and 1,486 s |
| `max` | 32 and **31** | 13 and **18.5** | $12.69 and $14.56 | 2,204 s and 2,080 s |

**The lost test.** New `base` and new `max` both failed `test_R03_statement_file`: they put fields of their own into an answer whose fields the brief lists, because the better screens needed them. Both versions of `base` also failed `test_R11_closing`, with 404 where the brief leads to 400.

**What changed afterwards.** Two rules were added: send exactly the fields that the brief lists, and give every step of a main task a screen. The scores above belong to the version without them.

**Checked on 31 December 2026,** with version 1.3.9 and one build each of `base` and `mid`: `test_R03_statement_file` passes at both. `base` passed 31 of 32 for $0.93, and failed only `test_R11_closing`, as before. `mid` passed 32 of 32 for $6.08. [screens.py](../../screens.py) finds 2 faults in `base` and 4 in `mid`, one of them a page that scrolls sideways on a phone, where old `mid` had none. Nobody scored these screens blind, and `max` was not built again. Other tests ran on the computer during the `mid` build, so its time (1,225 s) says little.

**Counted by a program.** [screens.py](../../screens.py), written afterwards, finds 10 faults in old `base` and 2 in new `base`, all of them words broken in the middle, and none in the other four builds. So it confirms part of the gain at `base`. It cannot see what the reviewers liked better at `max`.

## Limits

- One build each, so small differences may be chance.
- The rules target faults that were found earlier on this same project, and they resemble the questions of the reviewers. The gain shows that those faults were fixed, not that screens improve everywhere.
- The reviewers were Claude and saw pictures only.
- `base` and `mid` were built side by side. The two `max` builds ran one after the other, so their times are less comparable.
- Two earlier pairs of `max` were cut off, by a usage limit and by a lack of memory. They do not count.
