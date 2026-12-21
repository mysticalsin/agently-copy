# Private folders

Agently's [folder guide](https://agently.dev/guides/sync-folders-from-your-mac) describes personal one-way sync and runs after file changes. The [skip guide](https://agently.dev/guides/fix-sync-problems) describes retaining a good copy when a replacement cannot be read. The supplied recording shows the entry point. The live controls and error wording in this build are local implementations.

## Two ways to read a folder

- **Import a snapshot** opens the browser file picker. Check the files you want at that moment. This works without any startup configuration. The app has no later access through this selection.
- **Connect folder** is available only for a directory the trusted local operator has explicitly named at startup. This enables reading on this machine. Anyone who can use the trusted local server under this identity may list or import eligible files in that directory. Use only dedicated folders containing material you intend to import. Do not configure a home directory, a repository, a volume root or a location containing secrets. The filters cannot recognize every sensitive name or file.

For example, given a dedicated folder of synthetic inputs on a private computer, substitute its actual absolute path in the command below. Each additional directory needs a unique label. Keep these directories and the database outside Git, separate from each other.

```sh
python3 -m app --brain-folder 'Board=/path/to/dedicated-test-folder'
```

1. Go to Brain → Sources → Folders on this computer → [Connect folder](examples/U-folder-connect.png). Choosing an operator label reads names and sizes. It does not read file contents until you connect.
2. [Review the list](examples/U-folder-files.png). Find a file… filters the display. Select all and Deselect all apply to the full list. A checked folder includes new descendants. A checked file matches that path only. More specific choices override a parent. Connect folder queues the first pass.
3. Open [the sync status](examples/U-folder-sync.png). Each supported file has a private Artifact, a source and a knowledge record. New or replaced text goes to To review. Selecting Keep it makes the current version available in personal chats. Removing or disabling a source withdraws its knowledge from retrieval. Agents in rooms cannot retrieve synced notes.
4. Use [the folder menu](examples/U-folder-menu.png) to choose files, sync immediately, pause and resume or configure a private schedule. A [paused](examples/U-folder-paused.png) folder stays paused across restarts. The monitor runs once a minute while the local process is running with that label enabled.
5. **Choose files…** removes unchecked managed copies on the next successful pass. Deleting an original removes its managed copies. **Delete from Brain** on a file opts it out of sync and removes its knowledge and source, leaving the last Artifact. [Disconnect](examples/U-folder-disconnect.png) stops automatic reads and retains current copies. Nothing in these sync operations writes back to the directory.

## Recovery and data boundaries

- The browser cannot submit a path to the server. The process maps the configured name to a directory and checks its device and inode. The database holds the label, identity, relative names, selection, file metadata and private copies. A moved, missing or replaced root shows [Needs attention](examples/U-folder-unavailable.png) and keeps previous copies. Restore the original directory and select Sync now.
- Symlinks, hard links, hidden entries, special files, nested volumes, Pages packages, ZIPs, unsupported formats and common secret filenames are skipped. Reasons appear by file when safe to show. Hidden or possibly sensitive names are omitted from the report. A skipped replacement keeps its last copy. Disable it if the contents are out of date.
- Reading takes place outside the write transaction. Before updating a batch the server rechecks workspace membership, folder revision, root identity and record versions. An interrupted pass restarts from the last committed snapshot. A concurrent change can discard a pass. Membership removal pauses the folder and detaches its schedule.
- Editing a Brain copy does not update the original. Changes to original content require review again. Earlier versions of the text remain inspectable while the record exists. The synced binary is the latest version only. Restoring old metadata over new bytes is disabled. Renames can retain identity in a selected folder on the same volume. Moving across volumes or out of the selection can appear as a deletion and a new item.
- Local limits are 1,024 directory entries, 16 levels of nesting, 256 selected files and 100 MB total. A single image may be up to 3.75 MB and a document up to 50 MB. Larger inventories and passes fail visibly. This build does not support the 100,000-item scale described by the guide. It relies on POSIX directory descriptors and file identity.

## On file changes

Choose a private active schedule and [review its prompt](examples/U-folder-schedule.png) before enabling. The first pass and selection changes never start it. Later changes start at most one run per minute. Subsequent changes can be grouped into the next pass. The normal recurrence stays in place. If another run is active, the automatic trigger skips it. A changed prompt, paused schedule, loss of access or change in visibility can detach the trigger. Recheck the schedule before enabling it again.

The trigger carries no filenames, paths or attachments. Local folder-event jobs exclude folder knowledge and earlier conversation turns from model context. Other authorized sources and existing scheduling rules still apply. Approval, denial and receipts use the normal run controls. A schedule triggered by a folder cannot use the trigger as authority to write back.

## Verify on synthetic files

```sh
python3 -m unittest tests.test_folders tests.test_folders_ui tests.test_brain_ui
```

The tests use disposable folders. They include exact and subtree selection, name filtering, denied reads, changed files, explicit opt-outs, moved directories, interrupted authority, restart, rate limiting, an approval and disconnect.
