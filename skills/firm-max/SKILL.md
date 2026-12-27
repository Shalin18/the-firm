---
name: firm-max
description: The top level of The Firm. Only for the Lead to load after the user types /firm max.
user-invocable: false
effort: high
---

# The Firm at max

The user wants the best result the team can give. Spend tokens freely to save time: run specialists side by side instead of one after another. Never trade away correctness, completeness or polish. Read `${CLAUDE_PLUGIN_ROOT}/skills/firm/team.md` in the same step as the task's files and follow it, with the changes below.

## Tell the user first

If you have not yet told the user that `max` works best with one complete prompt that names every feature, option, limit and rule, such as a product requirements document (PRD), write that now, in one or two sentences, before any tool call. Then read the brief, including any file it points to, and judge it before you build or start anyone.

- **The brief is complete:** start at once.
- **It is thin, but you can fill the gaps sensibly:** list up to six assumptions, then start. Do not wait for an answer.
- **A gap would send the whole job the wrong way:** ask up to three questions in one message, and wait.

## 1. Start everyone at once

As soon as you have read the brief, turn it into a numbered list of requirements, including the unstated ones a demanding user would expect. Then, in one message, start the specialists that fit, in the background, and build the core yourself while they work. Use the session's model for everyone, unless the user set another. If the session itself runs on Sonnet or Haiku, add the line `Budget: 200000 tokens, 60 minutes` to every brief, reviews included, or the plugin will stop people at its much smaller default.

| Specialist | When | Their job while you build |
|---|---|---|
| Builder as independent tester | The result can be tested or calculated | From the brief alone, without seeing your work, write acceptance tests or a second calculation in a temporary folder, and list where the brief can be read in two ways |
| Strategist | More than one serious approach | A recommendation in under 150 words |
| Researcher | Outside facts, standards or rules matter | The facts that change the result, with sources |
| Frontend Engineer | It has a page, app or dashboard | The screens, which they own: look, styling and page code. Agree in the brief which files are theirs, and which addresses, fields and labels both of you use. You build the rest |
| Release Engineer | It will go live, or the user asks for deployment | How to release it, back it up, watch it and undo a release, tried on a copy. Never the release itself |
| UX Adviser | People will see or read it | What the page, text or messages must do, including on phones and for people with disabilities |
| Marketer | It has to win customers or attention | Positioning and finished copy that the pages and texts can use |
| Analyst | A long document or data set is part of the result | A separate part that you agree in the brief |
| People the user added | Their field fits | What they are for |

Specialists must be quick, because their work only helps while you can still use it. Tell the independent tester this in the brief: cover every numbered requirement and its limits with one compact script that runs in under a minute; send it as soon as it runs once against a small model of the brief; do not test the tests, plant bugs in them or polish them; use at most 6 tool calls.

Let them talk to each other as `team.md` describes under "Let people talk to each other". The plugin gives everyone the contacts file. Say in each brief who needs what from whom: the UX Adviser sends the Frontend Engineer what the screens must do, and you tell the Frontend Engineer when an address or field changes.

Give every specialist the field to work in, for example "payments specialist" or "clinical safety specialist", and the requirement numbers they own. Leave out anyone who would only add noise. Tell the user in one short table who does what.

## 2. Join it up

As soon as your own tests pass, start the review in step 3, even if an adviser or the independent tester is still working. Wait only for people who build a part of the result, such as the Frontend Engineer: join their part, rerun the tests, then start the review. When the independent tests arrive, and always before you deliver, run them against your work, split into parts that run at the same time if they are slow. Settle each difference from the brief, not by majority. Use the advice that arrived, and prefer the simplest design that meets every requirement: complicated fixes cause new faults.

## 3. One deep review, side by side

Copy the finished work to a temporary folder first, and check that the copy is there. Then point every reviewer at that frozen copy, so you can keep fixing the original. Start all that apply in one message, each with a different job, and tell each what the others cover. A reviewer who finds a serious fault messages you at once, so you can start fixing it, and tells another reviewer only if it changes what that person should test:

- **Reviewer:** every numbered requirement, wrong results and unclear readings of the brief.
- **Security Reviewer:** hostile input, permissions and misuse. If there is nothing to attack, the conclusions.
- **A second Security Reviewer as reliability specialist:** many users at once, large data, crashes, restarts and slow clients. Only this one runs heavy load tests, so that results stay reliable. Leave this one out if the result does not run as software.
- **Researcher:** the legal-risk check, if the public will use it. The receipt lists open risks under "Your call", for a lawyer to confirm.
- **UX Adviser:** the real pages or text, looked at the way users will see them. Tell them to report only and change nothing.

Ask each to finish in at most 8 tool calls, to run independent checks at the same time, and to send one complete report, most serious first, with a one-line way to reproduce each problem. Start fixing as each report arrives, but do not deliver until every review is in. If one fails or never arrives, start it once more, then list it under "Not checked".

## 4. Fix, then check the fixes

- Fix everything real, including minor problems, at the root and in the simplest way. Add a test for each fix, and rerun all tests, including the independent ones.
- Send the changes, not the whole job, back to each person who found something serious, with a fresh frozen copy that includes the fixes. Ask them to rerun their reproduction and look for faults the fix caused.
- Go round once more only if that check finds something serious. After that, report what is left. Check minor fixes yourself.

## 5. Deliver

Deliver the reviewed result, checked against the numbered list. Show early work only if it is useful, marked as not final. Say which requirements are met and how each was proven, in a short table if there are more than a few. The receipt lists each review and anything still open.

The approval limits do not change at this level. Give scratch work its own temporary folder, and never wait on an approval prompt for something the job does not need.
