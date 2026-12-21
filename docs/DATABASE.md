# Local workspace storage and upgrades

Use a private directory on a local filesystem with POSIX file locking. Start with `python3 -m app` to keep the database in `~/.agently-local/workspace.sqlite`. The CLI accepts `--db PATH`. The file can contain conversations, member addresses, uploaded bytes, revision history and source text in cleartext. The CLI uses a restrictive umask and opens the database with owner read and write permissions. The operator and other processes running as that user can still read it. Use synthetic information on shared machines. Keep this directory and any backups outside source control.

## Before upgrading

Stop every process using the database. Make a private backup using SQLite’s backup API. Copying only the main file of a running WAL database can miss committed changes. For example, the following uses the default location and refuses to overwrite an existing backup.

```sh
python3 - <<'PY'
import os
import sqlite3
from contextlib import closing
from pathlib import Path

os.umask(0o077)
source = Path.home() / ".agently-local" / "workspace.sqlite"
backup = source.with_name("before-upgrade.sqlite")
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as current:
    backup.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(backup)) as copy:
        current.backup(copy)
        assert copy.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert not copy.execute("PRAGMA foreign_key_check").fetchall()
        print("Backed up schema", copy.execute("PRAGMA user_version").fetchone()[0])
PY
```

## Startup

The [store](../app/store.py) locks a sibling `.migrate` file before it checks `PRAGMA user_version`. It applies missing [numbered scripts](../app/migrations) in order. Each script commits its changes and version in a single immediate transaction. A failing script rolls back, leaving earlier steps committed. A build that sees a newer database refuses to proceed. Migrations run on startup, including the first launch. Keep the script numbers contiguous and add a new file for a new schema.

| Version | Main change |
| --- | --- |
| 001 | Accounts, roles, workspace membership and invitations, scoped records, revision history, binary contents and submission IDs |
| 002 | Resumable private batch imports |
| 003 | Reporting structure and monthly snapshots |
| 004 | Activations for the first 25 existing skills per workspace |
| 005 | Index of completed turns by conversation |
| 006 | Refresh deadlines and a single audit plan per workspace |
| 007 | Seven-day deadline on outstanding scheduled approvals and an expiry index |

SQLite uses WAL and foreign keys. The sibling `.worker` lock elects one dispatcher even when multiple local windows have different identities. Keep all app processes on the same version and configuration. Do not delete active locks, WAL or shared memory files. A lock file left after a crash does not hold an operating-system lock.

## Recovery

Fix the failed step and start the same version again to resume. For rollback, stop the processes, preserve the failed database directory, and use the matching earlier build with a fresh private copy of the backup under a different `--db` path. Avoid running the backup in place. There are no down migrations. Confirm the workspace, people, running and waiting work, sources and downloads before returning to use. Changes made after the backup are absent from it.

```sh
python3 -m unittest -v tests.test_migrations
```

The tests initialize one file concurrently, upgrade a version 1 fixture twice, force a script to fail partway through, check integrity, and reject a newer schema.
