# `max` in 1.3.1 against `max` in 1.3.0

27 and 28 December 2026. Opus 5.6 at medium effort, one build of each project per version, both versions side by side on the same computer. The [scorecard](scorecard.md) was fixed before the first build.

**Result: 1.3.1 does the same work for 16% less. It is not better, and its screens scored lower.**

| | `max` 1.3.0 | `max` 1.3.1 |
|---|---|---|
| Hidden tests, `reconcile-platform` | 32 of 32 | 32 of 32 |
| Hidden tests, `queue` | 18 of 18 | 18 of 18 |
| Extra checks of the platform's rules | 8 of 8 | 8 of 8 |
| Screens, two blind reviews out of 20 | 15 and 15 | **12 and 12** |
| Cost, platform and queue | $12.41 + $4.05 = $16.46 | $10.38 + $3.52 = **$13.90** (16% less) |
| Time, platform and queue | 1,416 s + 1,213 s = 2,629 s | 1,681 s + 1,251 s = 2,932 s (12% more) |
| Tokens written | 438,851 | 353,362 |

By the scorecard, 1.3.1 is *cheaper*: more than 15% over both projects without a loss in tests or probes. The difference in time is below 15% and counts as no difference, although the platform alone took 19% longer. Quality is the same, not better.

Both platforms imported a large file in under half a second and answered all of 200 requests sent at once ([probe.py](probe.py)).

**Why the screens of 1.3.1 scored lower:** an error appears in a banner far from its field, the user's role is cut off on a phone, and one button has no clear place. The rules for screens in 1.3.1 did not prevent this.

## What to know about these numbers

- One build per version and project. A single build can be lucky or unlucky.
- **One hidden test was corrected.** Both platforms first scored 31 of 32. The test wanted an invoice number to vanish from the whole page after an approval, which the brief does not ask. It now checks that no Approve or Reject button is left. Both were graded again. The JSON files show the first grading.
- **The queue builds were started twice.** A usage limit cut off both first tries, so they do not count.
- **The screen reviews used pictures only.** `screens.md` asks for the running site. Both reviewers were Claude and did not know which version was which.
- The result files name the new version 1.3.0, because its number was raised after the builds. Its skills, agents and hooks are the ones released as 1.3.1.
- Lessons that carry over between jobs, the Release Engineer, the Marketer and the legal-risk check were not tested by these two projects.
