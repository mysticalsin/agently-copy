# Brain in the local workspace

Each saved entry has a knowledge record and a source. The source preserves the initial text, an upload, a job reference or a web address for provenance. Review and edits apply to the knowledge. Follow a citation to check the record before relying on an answer.

## What an agent can use

- **Personal** material belongs to the signed-in local identity. Agent-specific notes are limited to the named agent. A shared room cannot retrieve personal entries.
- **Workspace** records are visible to members. A member's new entry waits for owner or admin review. An owner or admin manages shared records, even when someone else supplied the text.
- **Room** material is restricted to the room. The author and the room owner can review it. Membership and the current agent still matter at retrieval time.
- **Imported, extracted and agent-created knowledge** starts pending. Inspect the text under To review. Accept, correct or reject it. Editing inferred text sends it back to review.
- **Disabled sources** do not supply answers even if a fact was previously accepted. A disabled webpage also stops refreshing. Removing the source removes its knowledge. Uploaded artifacts have their own lifecycle.
- **History** is a separate access decision. A restore creates another revision. Deleting a Brain entry does not erase an earlier conversation, downloaded data, an export or an artifact containing that information.

Local search ranks matching text passages. It does not guarantee a relevant result for synonyms. File extraction depends on the available parsers. A folder import reads selected files once, with no background access to the original directory. Public webpage retrieval is off until a specific origin is allowed when starting the server.

## Check an older note

The [public correction guide](https://agently.dev/guides/correct-what-the-brain-remembers) describes a discrepancy notice. The exact parser, wording and timing in the desktop product are unknown. The following exercise uses synthetic data and a local rule.

1. Save a personal note containing a line such as “Cedar Books gets 15% off.”
2. As a workspace manager, add a newer Customers → Accounts entry named “Cedar Books” for the workspace. Give it a line such as “Discount: 10%”. Approve both entries if needed.
3. Open Canvas → Needs you. Open the comparison, follow either source, and check the precise sentence and proposed text.
4. Discard keeps the text and suppresses the same pair of revisions for you. Update the note changes the single value and saves the previous version. Only the note creator with edit access can accept the suggestion. Another manager can open and edit a shared record directly.
5. Inspect history to compare the revisions or restore the earlier one. An inferred note still requires review after correction.

See [the Canvas flag](examples/U-note-flag.png), [the decision](examples/U-note-check.png) and [the earlier version](examples/U-note-history.png).

| Field | Example account line | Matching older line |
| --- | --- | --- |
| Discount | Discount: 10% | Cedar Books gets 15% off. |
| Renewal date | Renewal date: 2030-08-02 | Cedar Books renews on 2030-08-01. |
| Budget | Budget: £2,300 | Cedar Books budget is £1,500. |
| Deal value | Deal value: $2,900 | Cedar Books deal value is $3,200.10. |
| Deal stage | Deal stage: Closed won | Cedar Books deal stage is Qualified. |

The rule uses approved, enabled Memory or Imported entries outside People and rooms. It matches the full company title without regard to case against a unique, workspace-wide account. A statement must occupy its own line of at most 360 characters. Ambiguous matches, differing currencies, duplicate fields, multiple discrepancies, invalid dates and unsupported prose are skipped. Comparisons use record update times. A recent review can therefore change which entry counts as newer.

The worker checks changed workspaces and permits three new comparisons per viewer and workspace in a rolling seven-day window. It stores record IDs and versions, rechecks visibility and source state for display, and recalculates the comparison again before a decision. A stale or withdrawn suggestion cannot patch the record. The worker does not call a model or expose the suggestion as knowledge.

## Ask Linus to correct one note

The [public help article](https://agently.dev/help/app/fix-memory) mentions corrections by chat. The local command language and confirmation steps below are implementation choices. There is no recording of a successful native write.

- Use `/correct Venue | The fair moved to the east hall.` for a personal note titled “Venue”. Leave off the separator and replacement to answer a question first.
- After a response with exactly one citation, “That’s wrong, it’s the east hall.” proposes replacing the **entire note** with “the east hall.” Open Edit to include any context you want to retain. A citation from an earlier, unrelated turn cannot select a record.
- Use `/forget Venue` or “Forget Venue” and review the full contents. A separate Forget permanently decision is required. The note, its source and its version history are removed. Older conversations remain.
- Use the exact title of an approved private Memory available to Linus. Shared, People, file, disabled and pending entries require the corresponding Brain controls. A replacement or retry is pinned to the same note and source revisions. Corrections to inferred text go back to review.

The same request appears in the [floating chat](examples/U-note-float.png) and [full conversation](examples/U-note-proposal.png). A reply like “yes” cannot approve it. Read only prevents changes. Just do it still waits for explicit confirmation for these operations.

## Checks

Run from the project root with the prerequisites in [the README](../README.md).

```sh
python3 -m unittest tests.test_review tests.test_brain_ui tests.test_note_checks tests.test_note_checks_ui tests.test_note_requests tests.test_note_requests_ui
```
