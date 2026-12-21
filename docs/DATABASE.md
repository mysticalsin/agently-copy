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
| 008 | Per-account export queue, ZIP bytes and triggers that remove cached archives on data or access removal |
| 009 | Grouped reasons for missed schedules, individual wall-clock instants and an index for active scheduled jobs |
| 010 | Queue for changed workspaces, versioned note comparisons and a rolling per-member allowance |
| 011 | Per-lifetime local account IDs and indexes for scoped deletion |
| 012 | Personal Needs you positions, source preferences, expiry and membership cleanup |
| 013 | Current local servers and the last explicit sign-out per loopback port |
| 014 | Per-member dismissed approvals and one-time question reminder claims, removed on revision or membership deletion |

SQLite uses WAL and foreign keys. The sibling `.worker` lock elects one dispatcher even when multiple local windows have different identities. Keep all app processes on the same version and configuration. Do not delete active locks, WAL or shared memory files. A lock file left after a crash does not hold an operating-system lock.

## Personal downloads

Settings → Privacy → Export everything requests one local ZIP for the process identity. The dispatcher takes a consistent read snapshot, writes the ZIP to a temporary file and publishes it inside a transaction. It reads only the current versions of records owned by this account that are still visible to it. Each workspace index maps IDs to JSON, readable Markdown for knowledge, skills and jobs, original uploads, and authored file contents. Other members’ records, staged import lines, previous revisions, transient claim IDs and unsent composer text in the browser are outside the archive. Local workspaces under other database paths are separate.

The ZIP is unencrypted. It may contain personal information or untrusted files. The operator can remove it. Removing a record you own, losing room access or leaving a workspace invalidates the cached ZIP, including an unfinished build. This does not delete downloaded copies or promise physical erasure in SQLite, WAL or backups. The server rejects expired downloads immediately, checks for revocation between chunks and releases expired ZIP storage on dispatcher ticks. A client that has already received bytes may retain them. A queued or interrupted build restarts with a new read snapshot on the next startup. The archive limit is 512 MiB. Larger builds fail explicitly. Individual file downloads and the single-workspace JSON option remain available.

The public [data guide](https://agently.dev/help/app/data-and-deletion) describes hosted email verification and a download window of seven days. This implementation shows progress and ready status in the local app. No external notifications, identity verification or hosted service is connected. The ZIP is for reading and portability. Use the database backup procedure for recovery.

## Delete a local account

**Settings → Privacy → Delete account** opens a fresh impact review. It lists which workspaces will be deleted and which will remain. When you own a workspace with other people, **Manage people** takes you to that workspace so you can transfer ownership or review the separate workspace deletion control. No change takes place on opening or cancelling this review. Submit the exact local address to permanently delete your account. An intervening edit, new membership or transfer invalidates the review. A previously configured account with no workspace left can access deletion from the welcome screen.

This action operates only on the current SQLite database. The host selects the identity. Typing its address confirms intent without proving identity. There are no hosted credentials, billing checks, verification codes, email deliveries or remote account operations here. Never expose this server to untrusted users.

- The transaction removes workspaces in which you are the sole owner and only member, private work, private schedules, membership and reporting links, personal archives, pending invitations by or for you and account settings. This includes private objects in workspaces you left. Foreign keys remove stored bytes, old versions, staged imports and schedule history.
- Current shared contributions stay under **Deleted user**. The author label has no usable address or membership. The app removes the retiring account’s revision history and structured attribution. It preserves authored content that might mention a name, copies already obtained by other people and other people's records.
- Shared rooms with remaining members stay within the same audience. Their existing workspace owner takes over if already a participant, otherwise the first remaining participant takes over. Room runs stop and schedules pause. A room without remaining participants is deleted with its contents.
- Only the visible portion of a shared personal schedule passes to the workspace owner. It is paused on the new owner’s Linus with review required. Room schedules stay in the room, paused under its owner. This local policy preserves privacy where the hosted guide leaves room access unspecified.
- Deletion ends access from existing account processes and clears drafts in open tabs that receive the event. Restarting with the same address creates an empty account with a different record ID. Older browser drafts without this ID are discarded on upgrade. Stop stale servers, close old tabs and remove local browser data separately on devices that were offline.
- This operation cannot undo already submitted requests, erase downloaded files, original connected folders, external services or backups, or guarantee forensic erasure from disk. It has no undo. The [data guide](https://agently.dev/help/app/data-and-deletion) describes the hosted flow. The [synthetic example](examples/U-delete-review.png) illustrates this build.

## Sign out and local sessions

[Profile → Sign out](examples/U-sign-out.png) ends this server's access. It preserves workspace data, queued work and settings. The UI clears unsent chat drafts and the selected workspace in current tabs. Foreground tabs also poll for changes. Hidden or suspended tabs can take longer to notice. A browser that was offline discards drafts from the previous session when it reconnects. An operation already in progress may finish. Other servers using this database can keep processing work. Stop and restart a signed-out server to regain access as its configured user.

[Devices → Signed in on](examples/U-sessions.png) lists local HTTP listeners for this database and account. Each row represents a server process. Use Refresh to update the list. Last contact records a session or revision poll, throttled to once every 15 seconds. If a process crashed, its old record can remain until signed out or replaced on the same port. Normal shutdown removes it. A sign-out of all other sessions is bound to the exact set you reviewed. A change to that set requires another confirmation.

These identifiers are non-secret row numbers. The account comes from the trusted host, with no password, identity verification, cookies or account grants. Typing the account address confirms intent. This build has no authority over external accounts or remote devices. Any trusted local user able to launch another process against this file could access it again, so OS and filesystem isolation still matter. Keep the app on loopback.

## Recovery

Fix the failed step and start the same version again to resume. For rollback, stop the processes, preserve the failed database directory, and use the matching earlier build with a fresh private copy of the backup under a different `--db` path. Avoid running the backup in place. There are no down migrations. Confirm the workspace, people, running and waiting work, sources and downloads before returning to use. Changes made after the backup are absent from it.

```sh
python3 -m unittest -v tests.test_migrations
```

The tests initialize one file concurrently, upgrade a version 1 fixture twice, force a script to fail partway through, check integrity, and reject a newer schema.

## Measure storage

Settings → Devices → Storage on this computer shows the current member’s visible data in this workspace. Measure again reads a new SQLite snapshot. The change notice follows workspace revisions, so even a teammate’s edit may prompt a new measurement.

* Original uploads counts stored binary bytes. Pages, drafts and file details includes authored text and extracted text.
* Record sizes use the stored UTF-8 payload, including references and generated run details. Previous versions and pending import chunks are separate.
* A removed room member’s former contributions in that room are excluded. Shared records owned by other people are also excluded.
* Free space comes from the volume containing the local database. A missing reading says Unknown. These groups omit SQLite overhead, account data, personal ZIP exports and unrelated files on the device.

The local app does not manage installed runners, keep server log files or cache previews on disk. Both Clear controls remain unavailable. This screen has no file deletion endpoint.
