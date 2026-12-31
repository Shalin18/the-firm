# The Firm

A skill for [Claude Code](https://claude.com/claude-code) that runs your task through a small team of subagents. The Lead brings in a specialist only when it helps, and is the only one who reports to you. Three levels let you choose between speed and thorough review.

It works for coding, research, writing, analysis and planning.

## Install

You need Claude Code 2.1.275 or later, and Python 3.8 or later as `python3`. In Claude Code, run:

```text
/plugin install the-firm --marketplace Shalin18/the-firm
```

Start a new session, then type `/firm` and your task. If another skill uses that name, type `/the-firm:firm`.

To update, run `claude plugin marketplace update the-firm`, then `claude plugin update the-firm@the-firm` in your terminal. Then run `/reload-plugins` in each Claude Code session that is already open, or start a new one: an open session keeps the version it started with. If `/firm` does not suggest `[base|mid|max]`, that session is still on an old version. To uninstall, run `claude plugin uninstall the-firm@the-firm`. Your saved settings stay in `~/.claude/the-firm/`, and agents you added stay in `~/.claude/agents/the-firm/`, until you delete those folders.

## Use

```text
/firm build a CSV import with tests
/firm base summarise the notes in docs/
/firm mid add a login page
/firm max review our payment code before release
/firm ask Harvey which pricing option to choose
```

| Level | What happens | Use it for |
|---|---|---|
| `/firm base` | The Builder (Benjamin) does the job on Sonnet, and the Lead runs its tests once and reports, without small talk. No separate review, not even for security | Everyday work |
| `/firm mid`, or just `/firm` | The Lead does most of the work and brings in the people and reviews that the risk calls for. The Security Reviewer (Samantha) checks all security work | Logins, payments, uploads, and anything others rely on |
| `/firm max` | Someone first looks for dangers the brief forgot. Specialists then work side by side: a complete first version comes early, while an independent tester writes blind tests. Several reviewers check different things at once, and someone other than the fixer checks every fix | Work where a mistake would be very expensive, or a complete product in one go |

**`max` works best with one complete prompt** that names every feature, option, limit and rule, such as a product requirements document (PRD). For a rough idea or a series of small changes, use `base` or `mid`. In our tests so far, `max` passed no more hidden tests than `mid`, at two to three times the cost. What it added was a more complete product in one test, and more checks.

Each level sets the Lead's [effort](https://code.claude.com/docs/en/model-config#adjust-effort-level) for that turn, whatever your session uses.

The Firm stays on for later tasks in the session. You can also set limits in plain words, such as "use one subagent at most" or "skip the review".

### Turn it on and off

| To | Do this |
|---|---|
| Turn it on for this session | Type `/firm` and your task |
| Turn it off for this session | Send `firm off` as its own message. Its approval prompts and receipts stop too |
| Disable the whole plugin | Run `claude plugin disable the-firm@the-firm` in your terminal, then start a new session |
| Enable it again | Run `claude plugin enable the-firm@the-firm` in your terminal, then start a new session |

Every new session starts with The Firm off. Disabling the plugin keeps your saved settings and the agents you added.

## The team

Each role has a nickname, and you can use either one. Each guide lists example tasks, from software to business, science and everyday life.

| Role (nickname) | What they do | Guide |
|---|---|---|
| Lead (Jessica) | Runs the job, does most of the work and reports to you | [Guide](docs/agents/lead/README.md) |
| Builder (Benjamin) | Backend code, databases, integrations, data and AI features, independent tests, debugging and automation | [Guide](docs/agents/builder/README.md) |
| Researcher (Mike) | Wide research, technology choices, outside rules and unfamiliar codebases | [Guide](docs/agents/researcher/README.md) |
| Analyst (Rachel) | Long analysis, specifications, documentation and drafting | [Guide](docs/agents/analyst/README.md) |
| Strategist (Harvey) | Strategy, software architecture and hard choices | [Guide](docs/agents/strategist/README.md) |
| UX Adviser (Donna) | Product requirements, user needs, UX and messaging | [Guide](docs/agents/ux/README.md) |
| Planner (Katrina) | Project plans, operations and well-defined execution | [Guide](docs/agents/planner/README.md) |
| Frontend Engineer (Alex) | Designs and builds pages, apps and dashboards that look professional | [Guide](docs/agents/frontend/README.md) |
| Release Engineer (Ray) | Gets software live safely: deployment, backups, monitoring and undoing a release | [Guide](docs/agents/release/README.md) |
| Marketer (Robert) | Positioning, campaigns, copy, search, email and social media | [Guide](docs/agents/marketing/README.md) |
| Financial Analyst (Stu) | Financial statements, ratios, DCF, LBO, risk models, regression, Monte Carlo and forecasts | [Guide](docs/agents/finance/README.md) |
| Domain Engineer (Sheila) | Formulas, standards, units and proof for technical calculations | [Guide](docs/agents/domain/README.md) |
| Data and AI Specialist (Lola) | Data quality, machine learning, document extraction and measured accuracy | [Guide](docs/agents/data/README.md) |
| Cinematographer (Gordon) | 3D renders, film, video editing, photography and retouching | [Guide](docs/agents/film/README.md) |
| Reviewer (Louis) | Reviews and tests finished work | [Guide](docs/agents/reviewer/README.md) |
| Security Reviewer (Samantha) | Attacks work that must not fail, and tests speed and reliability | [Guide](docs/agents/security/README.md) |

## How it works

- **Few people by default.** Every extra person costs tokens and time, so work is split only when there is a clear gain. `max` checks more, but it too starts only the people whom the risk calls for.
- **Review follows risk**, except at `base`, which has no separate review. The Lead checks low-risk work, the Reviewer checks medium and high-risk work, and the Security Reviewer checks anything security-related.
- **People can talk to each other** at `mid` and `max`. Specialists in the background message the Lead or each other when something changes a colleague's work, such as a serious fault or a blocking question. The Lead makes every decision. The plugin gives each person a contacts list as they start and keeps it up to date. Each person can send 4 messages per job, and only to people on that job. It uses Claude Code's own messaging, so there is nothing to install. At `base` it is off.
- **Close colleagues.** Four groups know each other's work best: Cinematographer, Frontend Engineer, Marketer and UX Adviser; Reviewer and Security Reviewer; Builder, Release Engineer, Domain Engineer, and Data and AI Specialist; Researcher, Analyst, Planner, Financial Analyst and Strategist. At `max` they always consult each other. At `mid` they do so only when they need extra help.
- **One page for everyone.** At `mid` and `max`, the Lead keeps a short job page with the requirements, decisions, commands and file owners, and the plugin gives it to each person who starts. Nobody works out the same thing twice.
- **Scripts first, then people.** A built-in script runs your project's own tests and checks, looks for secrets and basic page faults, and tries many requests at once. Reviewers then judge what a script cannot. It installs nothing.
- **Reviews grow with the risk.** Even `max` starts with the reviewers that the work needs, and adds others for shared services, public products or after a serious finding.
- **A budget for the whole job.** `max` sets one at the start. The plugin reminds the Lead at 80% and 100%, and the Lead then asks you before going on. It counts time and written tokens, not the context that is read again, so it is a reminder and not a cap on cost.
- **Lessons.** A serious fault can become a check for later jobs. Lessons are kept only on your computer, in `~/.claude/the-firm/lessons.json`. Ask The Firm to show, add or forget one.
- **Result first.** You see the result as soon as it is built and tested, marked as not final while the review runs. An update follows. At `max`, you hear when a first version runs, marked as not reviewed, and get the final result after the reviews are in.
- **Research with sources that exist.** Tools for papers, long PDFs, datasets, US grants and eleven life-science databases, a check that finds invented, mismatched and retracted citations, and a record of how each analysis was made. Ten people on the team know how to use them.
- **A legal-risk check before the public uses it.** At `mid` and `max`, the Researcher looks for common legal risks, such as missing privacy terms, tracking without consent or copied material. It points out what a lawyer should confirm and is not legal advice.
- **A model for each job.** Routine work goes to a cheaper model. Difficult or risky work stays on your session's model.
- **A plan for difficult work.** Before building, the Lead shows a plan of at most six lines: who does each part, on which model, and the check that proves it.
- **A stronger model when needed.** Anyone on Haiku or Sonnet has a token and time budget. If they go well over it, the plugin stops them, and the Lead restarts the same person on Opus from the saved files. A running agent cannot change model, so a switch costs some extra tokens. A model you chose yourself is never switched.

## Approvals

While The Firm is on, Claude Code stops and asks you before common risky actions, by the Lead or anyone on the team, **even in bypass-permissions mode**:

- pushing, publishing, deploying or changing a live service
- deleting files outside temporary folders, discarding uncommitted work or deleting database records
- sending email, messages or data to another service, or a message to another of your Claude sessions
- actions through connectors, such as sending mail, buying or placing an order

In a run where nobody can answer, such as `claude -p`, these actions are refused. The Lead then finishes everything else in the same turn and waits for everyone, because Claude Code cuts off whoever still works after it. Sessions where you have not used The Firm are not affected.

**This is a safety net, not a sandbox.** It recognises commands and connector names, so an unusual command or a script that does something risky inside can get past it. Keep backups, and use Claude Code's own permission rules for anything critical.

## Receipts

Each finished job ends with a receipt. The Lead says who did what, what was checked, what was not, and what you need to decide. The plugin adds the figures it measured from the session log: the people and models used, time, tokens and approval prompts. Tokens are approximate, because the log can miss the last few lines. For cost, use Claude Code's `/usage`.

## Settings

You can change each person's nickname and model. Ask in plain words:

```text
/firm call Harvey Max
/firm always use Sonnet for the Builder
/firm show the team settings
/firm reset the team settings
```

- **Models:** `haiku`, `sonnet` or `opus` always uses that model, and `session` uses the same one as your session. With `auto`, the default, the Lead picks one for each job. The Lead always uses your session's model.
- **They survive updates.** Settings are saved in `~/.claude/the-firm/settings.json`, outside the plugin.
- A cheaper model for the Reviewer or Security Reviewer may miss serious problems.

## Add your own people

You can add up to 12 specialists of your own. Describe what you need:

```text
/firm add a Tax Adviser called Nina who answers VAT questions
/firm ask Nina which VAT rate applies to this invoice
/firm remove Nina
```

- The Lead suggests the details if you leave any out, and adds the person when you agree. They can only read files unless you ask for `edit` access.
- The Lead decides when they are worth using, or you can ask for them by name. The same approval rules apply to them.
- They are saved in `~/.claude/the-firm/team.json` and `~/.claude/agents/the-firm/`, so they survive updates. A removed person's file is kept in `~/.claude/the-firm/removed/`.
- **Add one only for something the team lacks**, such as your company's rules or a special method. In our tests, seven general specialists (trading, hedge funds, medicine, contracts, compliance, negotiation and hiring) gave no clear gain over the Lead alone, and separate agents took about twice the time and cost.

## Benchmark

Measured on version 1.2 in December 2026, at list price. Each level and Claude Code alone built the same four projects: a permit registry, a paper-trading desk, payment reconciliation and a job queue. Together they have 82 hidden tests.

| All four projects | Claude Code, Opus | Claude Code, Sonnet | `/firm base` | `/firm mid` |
|---|---|---|---|---|
| Time | 1,075 s | 1,034 s | **538 s** | 2,074 s |
| Cost | $3.96 | $1.77 | **$1.50** | $6.58 |
| Hidden tests passed | all | 81 of 82 | 163 of 164 | all (164 of 164) |
| Attacks withstood | 12 of 20 | 6 of 10 | 20 of 20 | 20 of 20 |
| Builds per project | 2 or 3 | 1 | 2 | 2 |

`/firm max` was measured after its redesign, with one build per project, before version 1.3 and before the gap check, blind tests and mixed models were added: 4,148 s and $20.19 for all four, with all 82 hidden tests passed and 10 of 10 attacks withstood. That is twice the time and three times the cost of `mid`, which also passed every test, so these projects do not show a gain in quality. See the [`max` results](benchmarks/results/max-parallel/README.md).

**A complete platform.** `mid` and `max` then each built one larger product once, a building-permit office. Both passed all 38 hidden tests after two over-strict tests were corrected. `mid` took 998 s and $3.40, `max` 1,456 s and $10.87. `max` was the more complete product and scored 17 of 20 for its screens in a blind review by Claude, against 9 for `mid`. See the [pilot](benchmarks/results/platform-pilot/README.md).

**Version 1.3.1 against 1.3.0.** Each `max` built a complete platform and a small library once. Both passed all 50 hidden tests, after one over-strict test was corrected. 1.3.1 cost 16% less ($13.90 against $16.46) and took 12% longer, which is within chance for single builds. Its screens scored lower in two blind reviews by Claude: 12 of 20 against 15. So the new rules saved money but did not make the result better. See the [comparison](benchmarks/results/max-1.3.1/README.md).

**Screen rules.** An early form of the rules for screens was tested against 1.3.8, one build per level. Blind scores for the screens rose from 10.5 to 16 out of 20 at `base` and from 13 to 18.5 at `max`, but both failed one more hidden test, because they added fields to a fixed answer. `mid` hardly changed. The rules now forbid that. With them, one build each of `base` and `mid` passed that test again; `max` has not been built again. See the [comparison](benchmarks/results/screens-1.3.8/README.md).

**Specialists.** The Domain Engineer, Marketer, Release Engineer and Cinematographer were each tested once against `mid` without them. Both sides passed every test, and asking for the specialists cost 24% more, so no gain was found. Left to choose, the Lead called none of the four. In [four other builds](benchmarks/results/roles-1.3.9/README.md), `mid` cost 62% more than Claude Code alone and passed as many tests. See the [comparison](benchmarks/results/roles-open-1.3.9/README.md).

**Not measured yet:** the look of screens under the current rules, the Financial Analyst and the Data and AI Specialist (each has a [project](benchmarks/README.md) ready), 3D models, simulations, research tools, legal-risk check, lessons that carry over between jobs, and the changes to `base` and `mid` since version 1.2.

- **`base` took 50% less time and cost 62% less than Claude Code on Opus.** Most of the cost saving comes from building on Sonnet. Against Claude Code on Sonnet, it cost 15% less and took 48% less time, but that rests on one Sonnet build per project, and one of those was unusually slow.
- **`base` missed one hidden test in eight builds**: it refused an edit that contained extra fields.
- **`mid` costs more than Claude Code alone, and did not pass more tests.** Claude Code on Opus had no misses in nine builds either. What you pay for is an independent review: `mid` withstood 20 of 20 attacks, Claude Code 12 of 20.
- **The attack score favours The Firm.** Its instructions cover some of the five attacks.

See the [full results, limits and rejected designs](benchmarks/results/levels-1.2/README.md), and the [earlier benchmark of version 1.0](benchmarks/results/run-1/README.md), where scored quality was a tie and The Firm cost more than Claude Code alone.

## Tests

```bash
python3 -m unittest discover -s tests
python3 tests/science_live.py   # asks each public research service once
```

## Privacy

The plugin runs on your computer and sends nothing anywhere by itself. When a job needs papers, datasets, grants or database facts, its research tools send the search words to public services such as Crossref, arXiv, Zenodo, Grants.gov and UniProt, without your name, account or a key. It reads the session log to add up the receipt, and keeps a small file for each session with the job's start time and the number of approval prompts. Those files are removed after 30 days.

## Licence

Free to use, for personal or work purposes, under the [Firm Skill Licence](LICENSE). This is not an open-source licence:

- **You may** change the models and nicknames, and add your own agents.
- **You may not** change anything else, or republish or sell the skill, without written permission. Share a link to this repository instead.
- **Your work is yours.** The licence makes no claim over what you create with the skill.

## Note

This is an independent project. It is not affiliated with or endorsed by Anthropic.
