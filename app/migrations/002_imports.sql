-- Progress records are private entries. Pending lines never enter workspace snapshots.
CREATE TABLE import_chunks (
    entry TEXT NOT NULL REFERENCES entries ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    lines TEXT NOT NULL CHECK(json_valid(lines)),
    PRIMARY KEY(entry, seq)
);
CREATE INDEX active_imports ON entries(created)
    WHERE kind='import' AND json_extract(data,'$.status')='queued';
