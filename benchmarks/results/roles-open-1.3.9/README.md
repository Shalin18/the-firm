# Do the specialists help? Four open briefs, version 1.3.9

31 December 2026. Opus 5.6 at medium effort, one build each, one at a time on one 8 GB Mac. The briefs are short, as a customer would write them, and do not mention the traps. `mid` leaves the choice of people to the Lead. `named` is `mid` with the specialist asked for by name, and each of them did take part.

**Result: no gain from the specialists was found. Both setups passed every test, and `named` cost 24% more in total.**

| Project | Specialist in `named` | Hidden tests, both | Cost, `mid` and `named` | Time, `mid` and `named` | Quality, blind, out of 20 |
|---|---|---|---|---|---|
| `pumps-open` | Domain Engineer | 12 of 12 | $1.80 and $1.44 | 520 s and 376 s | |
| `launch-open` | Marketer | 23 of 23 | $0.56 and $0.75 | 122 s and 160 s | 15 and 15 |
| `release-open` | Release Engineer | 21 of 21 | $2.96 and $2.08 | 1,703 s and 714 s | |
| `film-open` | Cinematographer | 11 of 11 | $2.04 and $4.88 | 434 s and 1,523 s | 16 and 16 |
| **Total** | | 67 and 67 of 67 | $7.36 and $9.15 | 2,779 s and 2,773 s | |

`mid` also used the Reviewer on `pumps-open` and the Security Reviewer on `release-open`. `named` had no separate review on any project, so part of its lower cost on those two is work that was left out.

**Two faults of The Firm itself, both on `release-open`:**

1. **`mid`: the approval guard blocked the fixes.** The Security Reviewer found seven problems, such as a shop that stays down after a full disk. The Lead prepared the fixes, the guard refused the command because nobody could answer, and the delivered program still has all seven. The Lead said so clearly. The hidden tests do not cover them.
2. **`named`: the specialist was cut off.** The Lead ended its turn while the Release Engineer still worked, as `team.md` tells it to. In an unattended run, Claude Code waits only about ten minutes after that, and then stops whoever is still at work. The program was complete enough to pass the tests, but the Release Engineer never finished, the planned security review never started, and the last message says that work is still going on.

Version 1.3.10 changes both: a script that only edits text no longer needs an approval because of the words in that text, and an unattended run does not end while someone still works.

**Checked on 1 January 2027** with two more builds of `release-open:named`:

- **The first one failed.** Nobody was cut off and the security review ran, but the command for waiting looked in the wrong place, and the Release Engineer had started 2,103 crash tests when the limit of 60 minutes ended the build. It passed 21 of 21 tests, without a final report, for about $5.80 by our estimate. Then the command was corrected and people got time limits.
- **The second one held.** The Lead waited for everyone, the security review found six weaknesses, five were fixed, and the final report came. The guard stopped one command, because it also deleted a temporary file, and the Lead then made the edits without it. It took 2,879 s and $4.47, about twice as much as the build that was cut off.
- **The second build passed 20 of 21 tests.** If a new version prints a secret while its own tests fail, the secret ends up in `release.log`. The three earlier builds did not do that. Another test had failed only because it gave up after 90 seconds, and was corrected.

## What to know about these numbers

- One build each. A small gain would not show, and "no gain found" is not "no gain".
- **All builds passed everything,** so the hidden tests do not separate the setups. The traps are ones that the model knows without help.
- **Unfair tests were corrected after the builds,** for both sides alike. First gradings: `pumps-open` 8 and 5 of 14, `film-open` 11 and 8 of 11. The pump tests punished programs that were more careful than the reference, for example because they let pipes age for 15 years, and used inputs that a sensible program refuses. Two of them were removed. The film tests knew only upright bars and a size limit that the brief does not mention; the Cinematographer had used lying bars in the tall film. Correcting tests after seeing results is a weakness, because it can only raise scores.
- The quality scores come from one reading by Claude instead of two. The film score was not blind: the reader had seen which build used lying bars. Films were judged from stills.
- No build used files from other projects on the computer.
