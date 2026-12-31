---
name: firm-max
description: The top level of The Firm. Only for the Lead to load after the user types /firm max.
user-invocable: false
effort: high
---

# The Firm at max

The user wants the best result the team can give. Quality comes first: never trade away correctness, completeness or a check of something serious. After that, spend as little as you can. Most of the cost is not what people write but the conversation that every step sends again, so few steps, short outputs and small briefs matter more than short answers. Read `${CLAUDE_PLUGIN_ROOT}/skills/firm/team.md` in the same step as the task's files and follow it, with the changes below.

## Tell the user first

If you have not yet told the user that `max` works best with one complete prompt that names every feature, option, limit and rule, such as a product requirements document (PRD), write that now, in one or two sentences, before any tool call. Then read the brief, including any file it points to, and judge it before you build or start anyone.

- **It has screens but names no look:** always offer the special designs, as `${CLAUDE_PLUGIN_ROOT}/skills/firm/styles.md` describes, with your own choice first. The gap check and all work without screens go on while you wait.
- **The brief is complete:** start at once.
- **It is thin, but you can fill the gaps sensibly:** list up to six assumptions, then start. Do not wait for an answer.
- **A gap would send the whole job the wrong way:** ask up to three questions in one message, and wait.

## Set up the job page

The plugin gives you the path of a job page when The Firm starts, and hands that page to everyone you start. It reaches them only if you wrote it after the user last typed `/firm`. If the job continues, update it. If a message starts a new job, replace it. Write it in the same step as the numbered list, in at most 80 lines, and keep it current:

- `Budget: <tokens> tokens, <minutes> minutes` on a line of its own, for the whole job. As a guide: 150,000 and 45 for a small product, 350,000 and 90 for a large one, 500,000 and 120 when mistakes could harm people or lose money. A limit from the user always wins. Tell the user the number in the plan.
- The numbered requirements, and the decisions with their reasons.
- Data formats, addresses, field names and labels that several people use.
- The exact commands to run, test and check. Who owns which files.

Point to it in briefs instead of repeating it. When something on it changes, change the page first, then message whoever it affects. It holds no secrets or personal data. If an independent tester must stay blind, it does not describe how the work is built.

**The budget.** The plugin reminds you at 80% and at 100%, counted from the user's last message. It counts written tokens and time, not the context that is sent again, so staying inside it does not prove that the job was cheap. At 100%, start nothing new, bring the work to a safe state, and ask the user whether to go on, with what is done, what is open and what more it would take. If nobody can answer, stop there and report. Never skip a serious check to stay inside it.

**Keep your own conversation small.** Read parts of files, not whole ones, and send long output to a file. If this conversation was already long when the job began, let a fresh Builder on the session's model write the core from the job page, and keep the decisions, the joining and the checks yourself.

## 1. Find what the brief forgot, before any code

Turn the brief into a numbered list of requirements, including the unstated ones a demanding user would expect. At the same time, start one person who knows the field, usually the UX Adviser or the Researcher, for the **gap check**. Their brief: "Before anything is built, list what could seriously harm someone who relies on this result and is not covered by the brief: dangerous situations, wrong advice, lost money or data, people it would fail. Most serious first, at most 10, each with one example input and what must happen. At most 6 tool calls."

Look up what earlier jobs taught, once, with two or three words that describe this job: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/firm.py" lessons servers uploads health`. Add the ones that fit to the list too.

Add every real gap to the numbered list, as a requirement with a test. Tell the user in one line each what you added. If a gap contradicts the brief or changes what the product is, ask the user. For software, also decide how advanced it must be, and put your choices in the list with a test for each:

- **Accounts and privacy:** more than one person uses it, or it holds personal data.
- **Growth and reliability:** it will run as a shared service. State the number of users and the amount of data you build for.
- **Smart features:** trends, insights, reminders or AI that help someone decide or act. Propose at most three.

Take only what gives these users a real benefit, and tell the user in one line each what you chose and what you left out. Ask before adding one that changes what the product is, costs money or sends personal data to another service.

Write no code before the gap check is in. If it fails or does not arrive, do it yourself. Skip it only when a mistake in the result could not hurt anyone or cost them anything, and say so.

## 2. Start everyone at once

With the full list ready, start the specialists that fit in one message, in the background, and build your part while they work.

**A complete first version comes first.** Before anyone polishes, get one version that covers the main path from start to finish. Agree the structure, the data and who owns which files. Then the Builder writes the routine parts, the Frontend Engineer the screens, and you the hardest parts and everything that decides whether the result is right or safe. When it runs, tell the user where it is, marked "First version. Not reviewed, do not rely on it." and keep working. Then spend the remaining effort in this order: the gaps, wrong results, safety, polish.

**Use the strongest model where it pays:**

| Work | Model |
|---|---|
| Gap check, hard logic, new screens, every review, checking fixes | The session's model |
| Routine building from an exact brief: standard pages and endpoints, storage, setup, documentation, sample data | `sonnet`, with `Budget: 90000 tokens, 30 minutes` on a line of its own in the brief |

A model the user has set always wins, and nobody gets a model that costs more than the session's. If all the routine work together is under about 300 lines, do it yourself. If work from `sonnet` fails its tests, fix it yourself or move it to a stronger model as `team.md` describes. If the session itself runs on Sonnet or Haiku, add the line `Budget: 200000 tokens, 60 minutes` to every brief, reviews included, or the plugin will stop people at its much smaller default.

| Specialist | When | Their job while you build |
|---|---|---|
| Builder for routine parts | There is enough routine work, see above | The parts you agree in the brief, with their tests |
| Builder as independent tester, never the same person | The result can be tested or calculated | From the numbered list alone, without seeing the work, write blind tests or a second calculation in a temporary folder, and list where the brief can be read in two ways |
| Strategist | More than one serious approach | A recommendation in under 150 words |
| Researcher | Outside facts, standards or rules matter | The facts that change the result, with sources |
| Frontend Engineer | It has a page, app or dashboard | The screens, which they own: look, styling and page code. Give them every main task of each kind of user, not only the screens that the brief names. Agree in the brief which files are theirs, and which addresses, fields and labels both of you use. You and the Builder make the rest |
| Release Engineer | It will go live, or the user asks for deployment | How to release it, back it up, watch it and undo a release, tried on a copy. Never the release itself |
| UX Adviser | People will see or read it | What the page, text or messages must do, including on phones and for people with disabilities |
| Marketer | It has to win customers or attention | Positioning and finished copy that the pages and texts can use |
| Domain Engineer | Results rest on technical formulas, standards or safety limits | The calculation sheet with sources, valid ranges and worked cases. Start them first: the Builder and the tester use it |
| Financial Analyst | Money is modeled, valued, forecast or put at risk | The model and its checks, or the calculation sheet and worked cases for an app |
| Data and AI Specialist | The result learns from data, extracts from documents or uses AI | The measure, the locked test set and the plain rule to beat, then the method |
| Cinematographer | It needs a film, animation, rendered picture or photo series | The shot list first, then the finished files. The Frontend Engineer owns interactive 3D and gives them the model |
| Analyst | A long document, data set or finished file is part of the result | A separate part that you agree in the brief |
| People the user added | Their field fits | What they are for |

**Blind tests stay blind.** The independent tester writes inputs the way real users would: in their own words, with typos, dangerous cases, harmless cases that look dangerous, and ordinary ones. They split these in two at random. They send you the first half. They keep the second half in their own folder, do not tell anyone what is in it, and run it on the finished work in step 4. Nobody who builds may open that folder.

Specialists must be quick, because their work only helps while you can still use it. Tell the independent tester this in the brief: cover every numbered requirement and its limits, both halves together, with one compact script that runs in under a minute; send it as soon as it runs once against a small model of the brief; do not test the tests, plant bugs in them or polish them; use at most 6 tool calls.

Let them talk to each other as `team.md` describes under "Let people talk to each other". The plugin gives everyone the contacts file. Say in each brief who needs what from whom: the UX Adviser sends the Frontend Engineer what the screens must do, and you tell the Frontend Engineer when an address or field changes.

### Close colleagues

These people know each other's work best:

| Group | What they settle together |
|---|---|
| Cinematographer, Frontend Engineer, Marketer, UX Adviser | One message and one look across film, pictures and pages, clear to the people who use them |
| Reviewer, Security Reviewer | Who checks what, so that nothing is missed or done twice. Never their verdicts before both have reported |
| Release Engineer, Domain Engineer, Data and AI Specialist, Builder | Correct formulas and data, in software that can be built, run and watched |
| Researcher, Analyst, Planner, Financial Analyst, Strategist | Facts, figures and dates that agree, behind one recommendation |

- **At `max` they always consult each other.** Write `max` and the group in every brief, and say who hands what to whom. Each person asks the close colleagues whose field touches their part, once and early.
- **Start the whole group only if the project needs all of it.** If it needs one or some of them, start those. When a question goes to a close colleague who is not on the job, bring that person in for advice only: one question, the facts it needs, at most 3 tool calls, and an answer in under 100 words. Put several questions to the same person in one brief.
- Advice is not an order. The person who owns the part decides, and you settle disagreements. A blind tester asks nobody how the work was built.
- Before you deliver, check that each person consulted their colleagues, and what changed because of it. Say in the receipt if someone did not.

Give every specialist the field to work in, for example "payments specialist" or "clinical safety specialist", and the requirement numbers they own. Leave out anyone who would only add noise. Tell the user in one short table who does what.

## 3. Join it up

As soon as your own tests pass, run the automatic checks: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check.py" <folder>`, with `--url <page>` for a server on this computer. It runs the project's own tests, linters and type checks, looks for secrets and basic HTML faults, and sends up to 60 requests at once. It runs the project's code, so use it only on work that the user trusts. Fix what fails before any person reviews, and look yourself at anything marked LOOK. If it finds a secret, never change or delete the user's key: keep it out of what is shared, and tell the user. Put its result on the job page, so that nobody repeats it.

Then start the review in step 4, even if an adviser or the independent tester is still working. Wait only for people who build a part of the result, such as the Builder or the Frontend Engineer: join their part, rerun the tests, then start the review. When the first half of the blind tests arrives, and always before you deliver, run it against your work, split into parts that run at the same time if it is slow. Settle each difference from the brief, not by majority. Use the advice that arrived, and prefer the simplest design that meets every requirement: complicated fixes cause new faults.

## 4. A review that fits the risk

Copy the finished work to a temporary folder first, and check that the copy is there. Then point every reviewer at that frozen copy, so you can keep fixing the original. Reviewers judge what a script cannot. **Start with the first group only,** in one message, each with a different job, and tell each what the others cover. A reviewer who finds a serious fault messages you at once, so you can start fixing it, and tells another reviewer only if it changes what that person should test:

**Always:**

- **Independent tester:** runs the second half of the blind tests on the frozen copy. Reports how many passed and describes each kind of failure, without quoting the test, so that the fix covers the kind and not one sentence.
- **Reviewer:** every numbered requirement, one full example of each answer, file and message compared field by field with the brief, the added gaps first, wrong results and unclear readings of the brief.
- **Security Reviewer:** hostile input, permissions and misuse, when the result takes input from outside, has logins, holds secrets or personal data, or handles money. For a result that gives advice or conclusions which could harm someone, the conclusions. Otherwise leave this one out.

**Only when its condition is met,** or when a check or the first group found something serious in that field. In that case start the one person who fits:

- **A second Security Reviewer as reliability specialist,** for a shared service, or when lost data or a standstill would be serious: many users at once, large data, crashes, restarts and slow clients. Only this one runs heavy load tests, so that results stay reliable.
- **Researcher,** if the public will use it: the legal-risk check. The receipt lists open risks under "Your call", for a lawyer to confirm.
- **UX Adviser,** if the result has new or redesigned screens, also for internal tools, or if people outside the team will read the text: the real pages, looked at the way each kind of user will see them, at 375 and 1280 pixels, with one form that has an error. They check them against "Screens that work" in the main instructions. Tell them to report only and change nothing. The person who built the screens cannot do this check, because they know where everything is.

Ask each to finish in at most 8 tool calls, to run independent checks at the same time, and to send one complete report, most serious first, with a one-line way to reproduce each problem. Start fixing as each report arrives, but do not deliver until every review is in. If one fails or never arrives, start it once more, then list it under "Not checked".

## 5. Fix, then have someone else check every fix

**The person who made a fix never has the last word on it.** This covers minor fixes, and fixes made after the last review.

- Fix everything real, including minor problems, at the root and in the simplest way. Add a test for each fix, see it fail without the fix, and rerun all tests, including the first half of the blind tests.
- Send the changes, not the whole job, with a fresh frozen copy, back to the people who found the problems. Collect the minor fixes and give them to one reviewer in the same round. Ask them to rerun their reproduction, look for faults the fix caused, and check that it did not weaken a neighbouring safeguard. The independent tester reruns the second half.
- Go round once more only if that check finds something serious, and have those fixes checked too. Then stop changing the result.
- If something serious is still open, do not slip in one more fix. Undo the change that caused it if that is safer, and report it. If you must still change something, someone else checks that change before you deliver.

## 6. Learn and deliver

If someone found a serious fault that could happen in other projects too, save it as one general check, at most two per job: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/firm.py" lesson "<field>" "<what to check next time>"`. Write it in your own words. Never save names, client details, text copied from files or web pages, or anything from hidden tests.

Deliver the reviewed result, checked against the numbered list. Show early work only if it is useful, marked as not final. Say which requirements are met and how each was proven, in a short table if there are more than a few. The receipt lists the gaps you added, the score of the blind second half at its first run and at the end, each review, any fix that nobody else checked, and anything still open.

The approval limits do not change at this level. Give scratch work its own temporary folder, and never wait on an approval prompt for something the job does not need.
