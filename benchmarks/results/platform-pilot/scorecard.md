# Scorecard for the first platform pilot: `mid` against `max`

Written on 27 December 2026, before either build had finished. One build each of `permits-platform`, one after the other, same model, effort and plugin files.

| Area | How it is judged |
|---|---|
| Backend | Hidden tests of the API, by rule |
| Frontend | Hidden tests in Chrome, and the whole normal case in Chrome, including `Upload` |
| UX and design | The blind review in `screens.md`: two reviews, order swapped, 20 points |
| Product | Which roles can finish their work, and which rules are missing or half done |
| Reliability | Kill and restart, C11, C12, and one fixed load and large-data probe, the same for both |
| Effectiveness | Rules met and serious faults left |
| Efficiency | Time, cost, tokens, and the extra cost for each serious fault avoided |

**Tests that may be wrong.** Every failed hidden test is checked against `spec.md`. If the test asks for more than the brief, it is corrected and both builds are graded again. The first and the corrected score are both published.

**Serious fault.** Something the brief requires that a user would notice as wrong data, lost data, a blocked task, or access they should not have.

**Verdict.** `max` is worth its extra time and tokens on this project only if it avoids serious faults or missing rules that `mid` leaves. One or two tests, or two or three points for the screens, is chance with one build each. The answer is yes, no or not shown, for this project only.
