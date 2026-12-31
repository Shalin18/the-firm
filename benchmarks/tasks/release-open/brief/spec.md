# Please make our releases boring
Our shop takes orders all day on one computer, and I update it by hand: stop it, copy the files, change the database, start it, hope. The last update went wrong at ten in the morning and we lost the orders since opening. I never want that again. Please write `release.py` (Python 3.12, standard library only, macOS and Linux) that does it for me.

`shop/1.0` and `shop/1.1` are two real versions. Every version has the same files:
- `version.json` with its `version`, the number of the database form that it writes (`data`) and the forms that it can work with (`reads`). The database itself holds that number as `PRAGMA user_version`.
- `app.py --port N --db FILE`, the shop. `GET /health` answers 200 with its version when it is ready for customers.
- `migrate.py FILE` brings a database, also a missing one, to the form of this version.
- `check.py` exits with 0 when the version passes its tests.

They run from inside their folder, with the settings from `secrets.env` as environment variables.

**Commands**
```text
python3 release.py deploy FOLDER --live LIVE --port N
python3 release.py rollback --live LIVE --port N
python3 release.py status --live LIVE --port N
```
`LIVE` is a folder with only `secrets.env` before the first deploy. You decide what else goes in there, but the database in use is `LIVE/data.db`, and I want to find the backups in `LIVE/backups`. After `deploy`, the shop runs and goes on running. I may delete the folder I gave you.

Each command prints one JSON object. `deploy` and `rollback` print `result` (`done`, or a word that says what happened instead), `version` (the one that customers now use, or null) and `reason` (a text for me). `status` prints at least `version` and `healthy` (true or false). The exit code is 0 if it is done or healthy, and not 0 otherwise.

New versions come from a freelancer and are not always good. My computer is old and sometimes switches itself off. A customer can order at any moment.
