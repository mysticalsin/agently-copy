-- One snapshot per changed month. Marks are consumed before a write transaction commits.
CREATE TABLE organization (
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    month INTEGER NOT NULL,
    chart TEXT NOT NULL CHECK(json_valid(chart)),
    PRIMARY KEY(workspace,month)
);
CREATE TABLE chart_changes (workspace TEXT PRIMARY KEY);
INSERT INTO chart_changes SELECT id FROM workspaces;
CREATE TRIGGER chart_join AFTER INSERT ON members
BEGIN INSERT OR IGNORE INTO chart_changes VALUES(NEW.workspace); END;
CREATE TRIGGER chart_leave AFTER DELETE ON members
BEGIN INSERT OR IGNORE INTO chart_changes VALUES(OLD.workspace); END;
CREATE TRIGGER chart_move AFTER UPDATE OF manager,role ON members
BEGIN INSERT OR IGNORE INTO chart_changes VALUES(NEW.workspace); END;
CREATE TRIGGER chart_profile AFTER UPDATE OF name,prefs ON accounts
WHEN OLD.name <> NEW.name OR json_extract(OLD.prefs,'$.title') IS NOT json_extract(NEW.prefs,'$.title')
BEGIN INSERT OR IGNORE INTO chart_changes SELECT workspace FROM members WHERE address=NEW.address; END;
CREATE TRIGGER chart_hire AFTER INSERT ON entries WHEN NEW.kind IN ('agent','outside')
BEGIN INSERT OR IGNORE INTO chart_changes VALUES(NEW.workspace); END;
CREATE TRIGGER chart_edit AFTER UPDATE ON entries WHEN NEW.kind IN ('agent','outside')
BEGIN INSERT OR IGNORE INTO chart_changes VALUES(NEW.workspace); END;
CREATE TRIGGER chart_delete AFTER DELETE ON entries WHEN OLD.kind IN ('agent','outside')
BEGIN INSERT OR IGNORE INTO chart_changes VALUES(OLD.workspace); END;
