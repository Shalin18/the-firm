# `max` with specialists side by side

Run on 26 and 27 December 2026 with Claude Opus 5.6 at medium effort on one 8 GB Mac, one build per project, up to two at a time. Costs are at list price.

| Project | `max` in version 1.2 | New `max` | Hidden tests, new |
|---|---|---|---|
| reconcile | 718 s, $3.46 | 627 s, $3.16 | 17 of 17 |
| permits | 1,659 s, $6.29 | 1,276 s, $6.28 | 22 of 22 |
| queue | 883 s, $2.77 | 1,018 s, $3.83 | 18 of 18 |
| papertrade | not finished | 1,227 s, $6.92 | 25 of 25 |
| **Total of the first three** | 3,260 s, $12.52 | 2,921 s, $13.27 | 57 of 57 |
| **Total of all four** | | 4,148 s, $20.19 | 82 of 82 |

The new `max` withstood all 10 attacks, five each on `permits` and `papertrade`.

## Limits

- The new `max` was about 10% faster and 6% dearer on the three shared projects. With one build each, that can be chance.
- `mid` and the old `max` also passed every hidden test they were given, so these projects cannot show that `max` builds better work.
- These builds were made before people could send each other messages.
- The first `papertrade` build was cut off by a usage limit and repeated, as the rules say.
- An earlier version of this design was tried on 25 December. It took 14% longer than the old `max` on the three shared projects and was corrected. Its raw files were lost.
- The level was changed after seeing results on these projects, so this is not independent evidence.
