-- Repeated skips have one summary. Expanding it reads actual due instants.
CREATE TABLE schedule_gaps (
    id INTEGER PRIMARY KEY,
    schedule TEXT NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    preceding TEXT NOT NULL,
    reason TEXT NOT NULL,
    first INTEGER NOT NULL,
    last INTEGER NOT NULL,
    count INTEGER NOT NULL CHECK(count > 0)
);
CREATE INDEX latest_gaps ON schedule_gaps(schedule, id DESC);
CREATE TABLE skipped_times (
    gap INTEGER NOT NULL REFERENCES schedule_gaps(id) ON DELETE CASCADE,
    instant INTEGER NOT NULL,
    PRIMARY KEY(gap, instant)
) WITHOUT ROWID;
CREATE INDEX active_scheduled_jobs ON entries(workspace, json_extract(data, '$.schedule'))
    WHERE kind='job' AND json_extract(data, '$.status') IN ('queued','running','waiting');
