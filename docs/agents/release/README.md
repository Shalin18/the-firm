# Release Engineer (Ray)

**Gets software live safely, and knows the way back.**

Prepares releases that can be repeated and undone, and rehearses them on a copy. Never releases anything or touches a live system without your approval.

| | |
|---|---|
| Role | Release Engineer |
| Nickname | Ray |
| Agent name | `the-firm:firm-release` |
| Tools | Read, edit and write files, run commands, search the web |

## What to ask for

| Area | Example tasks |
|---|---|
| Deployment | Prepare a first release, or replace manual steps with one command |
| Automatic tests | Run the tests on every change and before every release |
| Database changes | Plan a change that keeps old and new versions working |
| Databases in use | Plan an upgrade, a move, access rights or growth |
| Backups | Set up a backup and prove that it can be restored |
| Monitoring | Add a health check, useful logs and alerts |
| Undoing a release | Write and rehearse the steps back to the last good version |
| Settings | List what each environment needs, without exposing secrets |

These are examples, not limits.

## How to ask

Use the role or the nickname:

```text
/firm mid have the Release Engineer prepare this app for its first deployment
/firm mid ask Ray how we would undo tonight's database change
```

## What you get back

What is ready, what was rehearsed and its result, the exact release and undo steps, and what still needs your approval or account.

## Not the right choice for

Building features, or attacking the system for weaknesses, which is the Security Reviewer's job.

[Back to the team](../../../README.md#the-team)
