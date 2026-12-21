-- Index pending comparisons by actual workspace changes. No duplicate note or
-- account text goes into this queue. A deletion preserves the weekly count only.
CREATE TABLE comparison_queue (
    workspace TEXT PRIMARY KEY REFERENCES workspaces ON DELETE CASCADE,
    deadline INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE note_checks (
    id TEXT PRIMARY KEY,
    workspace TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT REFERENCES entries ON DELETE SET NULL,
    note_version INTEGER NOT NULL,
    account TEXT REFERENCES entries ON DELETE SET NULL,
    account_version INTEGER NOT NULL,
    opened INTEGER NOT NULL,
    decision TEXT CHECK(decision IN ('updated','discarded')),
    FOREIGN KEY(workspace,actor) REFERENCES members(workspace,address) ON DELETE CASCADE,
    UNIQUE(workspace,actor,note,note_version,account,account_version)
);
CREATE INDEX count_checks ON note_checks(workspace,actor,opened);
CREATE INDEX check_note ON note_checks(note);
CREATE INDEX check_account ON note_checks(account);

INSERT INTO comparison_queue (workspace) SELECT id FROM workspaces;
CREATE TRIGGER compare_added AFTER INSERT ON entries
WHEN NEW.kind IN ('knowledge','source')
BEGIN
    INSERT INTO comparison_queue(workspace) VALUES(NEW.workspace)
        ON CONFLICT(workspace) DO UPDATE SET deadline=0;
END;
CREATE TRIGGER compare_updated AFTER UPDATE ON entries
WHEN NEW.kind IN ('knowledge','source')
BEGIN
    INSERT INTO comparison_queue(workspace) VALUES(NEW.workspace)
        ON CONFLICT(workspace) DO UPDATE SET deadline=0;
END;
CREATE TRIGGER compare_removed AFTER DELETE ON entries
WHEN OLD.kind IN ('knowledge','source')
BEGIN
    INSERT INTO comparison_queue(workspace)
        SELECT id FROM workspaces WHERE id=OLD.workspace
        ON CONFLICT(workspace) DO UPDATE SET deadline=0;
END;
CREATE TRIGGER compare_promoted AFTER UPDATE OF role ON members
BEGIN
    INSERT INTO comparison_queue(workspace) VALUES(NEW.workspace)
        ON CONFLICT(workspace) DO UPDATE SET deadline=0;
END;
CREATE TRIGGER compare_joined AFTER INSERT ON members
BEGIN
    INSERT INTO comparison_queue(workspace) VALUES(NEW.workspace)
        ON CONFLICT(workspace) DO UPDATE SET deadline=0;
END;
