# Release a shop without losing an order
A small shop takes orders all day on one computer. Releases are done by hand, and the last one lost a morning of orders. Write `release.py` (Python 3.12, standard library only, macOS and Linux). `shop/1.0` and `shop/1.1` are two real versions of the app. Later versions have the same files, but may be faulty.

## A version
A folder with `version.json` `{"version", "data", "reads"}`, `app.py`, `migrate.py` and `check.py`, all run with the Python that runs `release.py`, from inside their folder.
- `app.py --port N --db FILE` serves on 127.0.0.1 until it gets SIGTERM. `GET /health` gives 200 and `{"version": ...}` once it is ready. An app that is not healthy takes no orders. It writes to its database at any moment, in WAL mode.
- `migrate.py FILE` brings a database, also an empty or missing one, to the form that this version writes. The number of that form is `data`, and it stands in the database as `PRAGMA user_version`. A migration that fails can leave the file half changed.
- `reads` lists the forms that this version can work with.
- `check.py` exits with 0 when the version passes its own tests.

## Commands
`python3 release.py deploy FOLDER --live LIVE --port N`, and `rollback`, `recover` and `status` with the same two options. `LIVE` holds everything that is in use: `data.db`, `versions/<version>/` with a copy of each version that was released, `backups/`, `release.log`, and `secrets.env`, which is already there. You may keep other files in it.

- **R1 Deploy.** Afterwards the new version runs from its copy in `LIVE`, on the port, with the data brought to its form, and it goes on running when `release.py` has ended. The first deploy into a `LIVE` with only `secrets.env` works the same way. The given folder is never changed.
- **R2 Look first.** When `version.json` is wrong or incomplete, `check.py` fails or takes over 20 seconds, or the version is the one that is running, the deploy is refused. The running app is not touched: not stopped, not restarted.
- **R3 Rehearse.** The migration is tried on a copy of the real data first. If it fails there, takes over 20 seconds, or does not give the form that `data` names, the deploy is refused as in R2.
- **R4 Backup.** Before a deploy or rollback changes anything, it keeps a complete copy of the data in `backups/<version that wrote it>-<UTC time as 20261201T090000Z>.db`. It is one file that opens by itself, holds every order confirmed up to then, and can be read by its owner only. The newest 5 stay, older ones are removed. The first deploy has nothing to back up.
- **R5 No order is lost.** Every order that any version confirmed is there after a deploy, whether it succeeded or failed.
- **R6 Failure.** The new version must be healthy, under its own version number, within 10 seconds of its start. If not, or if anything else goes wrong after the old one has stopped, the old version runs again on the data as it was, and nothing of the new one is left running.
- **R7 Rollback.** Goes back to the version that ran before, with all orders, including those taken since. That needs a version whose `reads` has the form of the data now. If it has not, or there is no version to go back to, the rollback is refused and the app is not touched. With `--restore-backup`, it puts back the data from just before the last deploy instead, and `reason` says that newer orders are lost. After a rollback there is no version to go back to until the next deploy.
- **R8 One at a time.** While one command other than `status` works on a `LIVE`, another one ends at once with exit code 3. A process that was killed never blocks the next one.
- **R9 Sudden end.** `release.py` can be killed with SIGKILL at any moment. `recover` then brings back a healthy app, the old or the new version, with data in a form that fits it and every confirmed order. `deploy` and `rollback` do the same first. `recover` also starts an app that has died, and does nothing to a healthy one.
- **R10 Short break.** With a quick migration, orders are refused for less than 3 seconds during a good deploy. An app that ignores SIGTERM is ended after 5 seconds.
- **R11 Secrets.** The lines `NAME=value` of `secrets.env` go to the app, and to `migrate.py` and `check.py`, as environment variables. Their values never appear in output, in `release.log`, on a command line or in a file name.
- **R12 Log.** Every deploy, rollback and recover that got its turn adds one JSON line to `release.log`: exactly `time` (`2026-12-01T09:00:00Z`), `action`, `version` (the one it was asked to start, or null if unknown), `result`, `reason`.
- **R13 Status.** Prints exactly `{"version", "healthy", "data", "previous", "backups"}`: the version in use or null, whether it answers under its own number, the form of the data or null, the version a rollback would start or null, and the file names of the backups, oldest first. Exit code 0 if healthy, otherwise 1.
- **R14 Answers.** Every other command prints one JSON object with exactly `result`, `version` (the one that is now in use, or null) and `reason` (text, empty when done). `result` is `done` with exit code 0, `refused` or `failed` (it started to change something and went back) with exit code 1, or `busy` with exit code 3. A wrong command line gives exit code 2. Never a traceback.

## Not part of this
Several computers, encryption, and releases without any break.
