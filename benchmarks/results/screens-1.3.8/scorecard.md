# Scorecard: 1.3.8 against the screens change. Fixed before the first build.

Project: reconcile-platform. One build per level (base, mid, max) and version, 6 builds, Opus 5.6 at medium effort.
Old and new of the same level run side by side, so that load on the computer affects both equally.

1. Hidden tests (32). A level where new passes fewer than old is a regression, to be looked into, whatever else improved.
2. Screens, by benchmarks/tasks/_platform/screens.md (20 points), blind: random names, same data, same screens.
3. Cost and time. A difference under 15% counts as no difference.

The change is worth keeping at a level if hidden tests are not worse and the screen score is at least 2 points higher.
max is expected to cost about $1 more, for the UX review.
One build per cell cannot prove a small difference. Say so in the result.

Added before the first build:
- base must stay cheap. If new base costs or takes over 15% more than old base, drop its screenshot step and keep only the written rules.
- Bias: the new rules target faults found earlier on this same project and resemble the questions in screens.md. A gain shows that those faults were fixed, not that screens improve in general.
- If a base Builder ran over budget and sent a HANDOVER, the result mostly measures the Lead finishing the job. Report it that way.
- Screens: same seed data and the same screens for all six, two blind reviews per pair in opposite order, the average counts.
- Builds cut off by a usage limit or a lack of memory are repeated and do not count.
