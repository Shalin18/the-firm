# Four projects for four roles, version 1.3.9

31 December 2026. Opus 5.6 at medium effort, one build each, one at a time on one 8 GB Mac. "Plain" is Claude Code alone.

**Result: the four roles are still not measured. The Lead at `mid` called none of them. Plain Claude Code passed as many tests, for less.**

| Project | Meant for | Hidden tests, plain and `mid` | Cost | Time | Who the Lead called |
|---|---|---|---|---|---|
| `pumps` | Domain Engineer | 22 and 22 of 22 | $0.91 and $2.06 | 289 s and 796 s | Security Reviewer |
| `launch` | Marketer | 16 and 16 of 16 | $0.53 and $0.69 | 137 s and 219 s | Reviewer |
| `release` | Release Engineer | 26 and 26 of 26 | $2.15 and $3.59 | 1,660 s and 1,678 s | Security Reviewer |
| `film` | Cinematographer | 17 and 17 of 17 | $1.98 and $2.69 | 896 s and 1,047 s | Reviewer |
| **Total** | | 81 and 81 of 81 | $5.57 and $9.03 | 2,982 s and 3,740 s | |

**Blind review,** one reading by Claude instead of the two that the guide asks for, out of 20: campaign 15 for plain and 17 for `mid`, film 18 for plain and 17 for `mid`. The film was judged from stills. These differences are too small to mean anything.

**Why nobody was called.** `team.md` tells the Lead to do the work itself by default. Its table of who usually fits names the right person for each of these projects, but only as a starting point, and the Lead decided that each job was one piece of work.

**What the reviews at `mid` found.** Two faults with hostile input in `pumps`, seven faults in the first version of `release`, one overstated line in the campaign, and two shots of the film that were too short to read. Plain Claude Code passed the hidden tests without a review, and also the two tests that were added afterwards for the most serious of the seven. Whether it has any of the others was not checked.

## What to know about these numbers

- One build each, so nothing here names a winner.
- **The projects are too easy to tell the setups apart.** Every build passed everything. The briefs spell out most of the traps, which a real customer would not do.
- **One test was corrected.** Both films first scored 14 of 17. For the year without a count, they listed an entry with empty edges, where the test wanted no entry. The brief allows both. Both films were graded again. The first grading is in their files.
- **Two tests were added** to `release` after the builds, for a version that is slow to start or to answer. The reference and both builds pass them. They are not counted above.
- **Both film builds looked for typefaces outside their folder,** also in other projects on the computer, and `mid` copied one with an open license from there. A clean user account would prevent that.
