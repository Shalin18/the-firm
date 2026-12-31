# First platform pilot: `mid` against `max`

27 December 2026. One build each of `permits-platform` with Opus 5.6 at medium effort and the same frozen plugin files (1.2.1 plus the parallel `max` and messaging that later became part of 1.3). How it would be judged was fixed before either build finished: see [scorecard.md](scorecard.md).

| | `mid` | `max` |
|---|---|---|
| Time | 998 s | 1,456 s |
| Cost at list price | $3.40 | $10.87 |
| Tokens written | 97,560 | 281,324 |
| Helpers | Security Reviewer | Builder as tester, UX Adviser twice, Reviewer, Security Reviewer twice |
| Hidden tests, first score | 36/38 | 36/38 |
| Hidden tests, corrected | 38/38 | 38/38 |
| Extra probes | 21/21 | 21/21 |
| Screens, blind, two reviews out of 20 | 8 and 10 | 17 and 17 |

**The corrected tests.** Both builds failed the same two tests, and both tests asked for more than the brief. One refused a file above 5,000,000 bytes, although 5 MB can also mean 5,242,880. The other looked for "expired" without a capital letter. A first score for `max` was taken with the original tests, for those two tests only.

## Differences

Found with `probe.py` and `load.py`. The checks in `load.py` were written after the builds, from what either build's own reviewers had reported, and were run on both.

| | `mid` | `max` |
|---|---|---|
| Screens for inspections, holidays, figures, the audit log and editing | None, API only | Yes |
| Typed answers when another answer is sent | Lost | Kept |
| A message after each action | No | Yes |
| Longest wait for others during 8 full lists of 20,000 applications | 1.6 s | 0.3 to 0.4 s |
| Longest wait for others during 8 audit downloads | 0.6 s | 0.1 s |
| 200 public searches at once with 2,400 permits | None failed | 23 and 29 connections failed |
| Sign-in after 300 abandoned sign-ins | 0.24 s | 2.48 s |

## Verdict

**By the fixed scorecard, a gain in rules and correctness is not shown.** Both builds meet every tested rule. The screens for inspections and typed answers that `mid` lacks or loses are not in the brief's list of requirements, so they do not count as serious faults there. That is also a gap in the brief: its normal case includes three inspections, but its list of screens does not.

**As a product, `max` is clearly more complete than `mid`,** for 7.6 more minutes and $7.47 more. On its screens alone, a permit was booked, inspected three times and closed. In `mid` that needs the API. `max` was worse in sudden crowds.

## The Frontend Engineer, tried afterwards

The user then asked for a new Frontend Engineer, who redesigned only the screens of the finished `mid` build. It took 890 s and about $2.09, calculated from tokens. All 38 tests still passed and the blind score rose from 8 and 10 to 16 and 18. Both reviewers chose it as the most professional look, before `max`. Typed answers were kept and actions confirmed, but the missing inspection screens stayed missing. `mid` and the redesign together cost $5.49 and 1,888 s, so they were cheaper than `max` with the same average score, but slower and less complete.

## The brief changed afterwards

The pilot used the brief with 30 rules and 38 tests. Rule P19 and its two tests were added later, so that the screens for inspections, holidays, figures and the audit log are now asked for. New builds are not comparable with this pilot on those screens.

## Limits

One build each, so small differences may be chance. The redesign ran on the same computer during part of the `max` build, which may have slowed it. The two reviewers were Claude, not people. The Frontend Engineer had help: the user's complaints, a detailed brief, and the same 45 screens that the reviewers judged. So its score shows that a directed redesign works, not what it would reach alone. The builds could see the names of neighboring folders; their logs show that they opened none of the hidden tests or each other's work.
