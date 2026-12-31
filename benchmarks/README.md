# Benchmark: real-world projects

Does The Firm produce better work than Claude Code alone, or than another subagent plugin? These projects are small versions of systems people rely on around the world.

| Project | What it is | What can go wrong | Hidden tests |
|---|---|---|---|
| [permits](tasks/permits/brief/spec.md) | Building-permit approvals registry for a city | Lost deadlines, two permits from one decision, quietly changed records | 22 |
| [papertrade](tasks/papertrade/brief/spec.md) | Paper-trading desk with live updates and pretend money | Overspending, wrong profit, missed updates | 25 |
| [coldchain](tasks/coldchain/brief/spec.md) | Physics simulation that plans deliveries to waste less food | Wrong heat or spoilage maths, a plan that is not the best | 15 |
| [microgrid](tasks/microgrid/brief/spec.md) | Solar, battery and diesel schedule for a village | Impossible schedules, wasted fuel | 16 |
| [reconcile](tasks/reconcile/brief/spec.md) | Matching bank payments to an exporter's invoices | Misread amounts, money applied to the wrong invoice | 17 |
| [queue](tasks/queue/brief/spec.md) | Job queue shared by several workers | The same job done twice, lost work after a crash | 18 |
| [lending](tasks/lending/brief/spec.md) | Can a company carry its debt? Linked statements, covenants and value | A loan that should be refused, a balance that does not balance | 26 |
| [pumps](tasks/pumps/brief/spec.md) | Which pump works for a village, also on the worst day? | A pump that destroys itself in the hottest week, a missing value that makes things look better | 22 |
| [release](tasks/release/brief/spec.md) | Releases of a shop that takes orders all day, with failures and sudden kills | Lost orders, a broken version that stays, a backup that does not open | 28 |
| [launch](tasks/launch/brief/spec.md) | A finished launch campaign from a fact sheet with traps | A claim without proof, a review without permission, money on the wrong channel | 16 |
| [film](tasks/film/brief/spec.md) | A finished short film in two shapes, drawn from data | A chart that lies, words that cannot be read in time, an invented cause | 17 |
| [demand](tasks/demand/brief/spec.md) | Sales forecast for shops, with ranges and an honest backtest | Empty shelves read as low demand, a test that saw the answers | 15 |

The last six are new, and The Firm was never tuned on them. `mid` and plain Claude Code have built `pumps`, `launch`, `release` and `film` once each: [both passed everything, and the Lead called none of the four roles](results/roles-1.3.9/README.md). Nobody has built `lending` and `demand` yet. Each is work for one role that has not been measured: `lending` for the Financial Analyst, `demand` for the Data and AI Specialist, `pumps` for the Domain Engineer, `release` for the Release Engineer, `launch` for the Marketer and `film` for the Cinematographer. The Lead decides who works, so check with `compare.py` whether that person took part: if not, the result says nothing about the role.

**The same four as a customer would ask.** `pumps-open`, `release-open`, `launch-open` and `film-open` have a short brief that does not mention the traps. Their tests ask only for what a professional would do unasked, with wide limits where professionals differ. The contender `named` is `mid` with the specialist asked for by name, as in `pumps-open:named`, so that the role is really measured.

`launch` and `film` ask for finished work, not for a program. Their hidden tests check rules, lengths, sources, arithmetic and pictures. Whether the copy persuades or the film is beautiful is judged separately, blind, with the questions in `hidden/review.md`. A program cannot read the words in a film: it trusts the maker's list, and the reviewer compares.

### Complete platforms

The projects above are small. These four are complete products with several roles, sign-in, screens, an audit log and recovery after a crash. So far, `mid` and `max` have each built the first one once: see the [pilot](results/platform-pilot/README.md). Two versions of `max` have each built the third one, `reconcile-platform`: see the [comparison](results/max-1.3.1/README.md).

| Platform | What it is | Hidden tests |
|---|---|---|
| [permits-platform](tasks/permits-platform/brief/spec.md) | Building permits from application to inspection | 40 |
| [reconcile-platform](tasks/reconcile-platform/brief/spec.md) | Invoices, bank statements, write-offs and month closing | 32 |
| [queue-platform](tasks/queue-platform/brief/spec.md) | Background jobs for several teams, with schedules and webhooks | 33 |
| [papertrade-platform](tasks/papertrade-platform/brief/spec.md) | Classroom trading competitions with pretend money | 31 |

Every numbered rule has at least one test. A reference solution passes all tests, and the tests notice when single rules are broken on purpose: `python3 benchmarks/tasks/_platform/check.py permits-platform --broken`. The tests need Google Chrome. Each build may take up to 2 hours and $60, the same for every contender. Screens also get a [separate score](tasks/_platform/screens.md).

## Results

[Do the specialists help?](results/roles-open-1.3.9/README.md) compares `mid` with and without four specialists asked for by name, on open briefs. No gain was found.

[Four projects for four roles](results/roles-1.3.9/README.md) compares `mid` in 1.3.9 with Claude Code alone.

[Screen rules against 1.3.8](results/screens-1.3.8/README.md) compares all three levels with and without new rules for screens.

[Levels in version 1.2](results/levels-1.2/README.md) compares `base`, `mid` and `max` with Claude Code alone on four projects.

[`max` with specialists side by side](results/max-parallel/README.md) measures the redesigned `max` on the same four.

[`max` 1.3.1 against 1.3.0](results/max-1.3.1/README.md) compares two versions on a complete platform and a small library.

In [run 1](results/run-1/README.md), all three contenders passed every hidden test. The Firm cost more than Claude Code alone on four of the five projects.

## Rules, fixed before the first run

1. Every contender gets the same brief, model, effort and instructions in an empty folder, without web access or the hidden tests.
2. **Quality comes first.** The score is the number of hidden tests passed. Each test checks something the brief states. Time and cost are reported but do not change the score.
3. The first finished attempt counts. Nobody gets a second try or a hint.
4. Every finished run is published, including ties and losses. A run cut off by a usage limit or a crash of the test machine is repeated and does not count.
5. If a hidden test turns out to contradict its brief, it is corrected for everyone, all runs are graded again, and the change is listed with the results.

## Run it yourself

You need Claude Code, Python 3.12 and, for grading `microgrid`, `scipy`. This spends real usage.

```bash
python3 benchmarks/run.py --out /tmp/firm-bench permits:plain permits:firm
```

By default the plugin in this copy of the repository is tested. `--plugin DIR` tests another one, and each result records its version and a fingerprint of its files.

Add `--plan` to see the builds with their time and cost limits before anything starts, and `--repeat 3` for three builds of each. To test a version fairly, give `--plugin` a copy that nobody edits meanwhile.

The levels are `permits:base`, `permits:mid` and `permits:max`. For Claude Code on Sonnet, add `--model claude-sonnet-5-6` and use `permits:plain`. To attack a finished server:

```bash
python3 benchmarks/attacks.py /tmp/firm-bench/permits-base-1/work permits benchmarks/tasks/permits/brief/seed.example.json
```

To check your own solution against one project:

```bash
TARGET=/path/to/your/solution python3 benchmarks/tasks/permits/hidden/test_hidden.py
```

## Tools that cost nothing

**Compare results.** Prints the average and range for each project, the tests that failed, who took part and a verdict:

```bash
python3 benchmarks/compare.py old=/tmp/bench-old new=/tmp/bench-new
```

It names no winner with fewer than 3 builds on each side of a project. Plan at least 3 builds of two projects, or 4 of one: with 3 of one project, chance can never be ruled out. "No clear difference" does not prove that two versions are equal.

**Look at the screens** of a complete platform, at 375 and 1280 pixels, as each kind of user:

```bash
python3 benchmarks/screens.py check permits-platform /tmp/bench-new/permits-platform-mid-1/work /tmp/shots-new
python3 benchmarks/screens.py blind permits-platform /tmp/shots-old /tmp/shots-new --to /tmp/review --key /tmp/key.json
```

The first counts faults such as cut-off or broken words, poor contrast and fields without a label, and takes pictures. The second mixes the pictures for a blind review. No faults does not mean good screens.

**Check the tests themselves.** The reference solution must pass, and a test must notice each fault that is planted in it:

```bash
python3 benchmarks/check_task.py lending demand pumps launch   # under a minute
python3 benchmarks/check_task.py release                       # about a minute
python3 benchmarks/check_task.py film                          # about 5 minutes: it records films, and needs Node 22 and Chrome
```
