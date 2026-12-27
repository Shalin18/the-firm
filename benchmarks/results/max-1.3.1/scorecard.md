# Scorecard, fixed before the first build

**Question:** is `max` on this branch (planned as 1.3.1) more effective than `max` in 1.3.0?

**Builds:** one each of `reconcile-platform` (a complete product where mistakes cost money) and `queue` (small), with Opus 5.6 at medium effort. Old and new run side by side on the same computer. The `max` rules were not tuned on `reconcile-platform`, and no `max` had built it before.

**Order of importance**

1. Hidden tests passed. If a test contradicts the brief, it is corrected for both and the change is listed.
2. `reconcile-platform`: the same probes for both, on load and hostile input, and whether every task in the brief can be done on the screens.
3. Screens, scored blind out of 20 with `tasks/_platform/screens.md`.
4. Cost at list price, then time.

**Reading the result**

- *Better:* more hidden tests passed, or equal with fewer serious faults in step 2, at no more than 1.25 times the cost.
- *Cheaper* or *faster:* at least 15% less over both projects, with no loss in steps 1 and 2.
- Smaller differences count as no difference: with one build each, they can be chance.
- *Worse:* fewer hidden tests passed or a new serious fault. Then 1.3.1 is not released before the user decides.
