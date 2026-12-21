-- One cancellable archive per local identity. The ID never grants access.
CREATE TABLE personal_exports (
    owner TEXT NOT NULL PRIMARY KEY REFERENCES accounts ON DELETE CASCADE,
    id TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL CHECK (state IN ('queued','preparing','ready','failed','expired')),
    requested INTEGER NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    expires INTEGER NOT NULL DEFAULT 0,
    records INTEGER NOT NULL DEFAULT 0,
    files INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    archive BLOB,
    CHECK ((state = 'ready') = (archive IS NOT NULL))
);

-- Revocation invalidates cached files immediately and cancels in-flight work,
-- including a request made before a member left and later rejoined.
CREATE TRIGGER export_membership AFTER DELETE ON members
BEGIN
    DELETE FROM personal_exports WHERE owner = OLD.address;
END;

CREATE TRIGGER export_room_access AFTER UPDATE OF data ON entries
WHEN OLD.kind = 'room' AND json_extract(OLD.data,'$.members') IS NOT json_extract(NEW.data,'$.members')
BEGIN
    DELETE FROM personal_exports WHERE owner IN (
        SELECT value FROM json_each(OLD.data,'$.members')
        EXCEPT SELECT value FROM json_each(NEW.data,'$.members')
    );
END;

CREATE TRIGGER export_removed AFTER DELETE ON entries
BEGIN
    DELETE FROM personal_exports WHERE owner = OLD.owner OR (
        OLD.kind = 'room' AND owner IN (SELECT value FROM json_each(OLD.data,'$.members'))
    );
END;
