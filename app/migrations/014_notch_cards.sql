-- Local card state belongs to one member and exactly one version of a request.
CREATE TABLE notch_cards (
    workspace TEXT NOT NULL,
    actor TEXT NOT NULL,
    job TEXT NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('dismissed', 'reminded')),
    PRIMARY KEY(workspace, actor, job),
    FOREIGN KEY(workspace,actor) REFERENCES members(workspace,address) ON DELETE CASCADE
);
CREATE INDEX cards_by_job ON notch_cards(job);
CREATE TRIGGER reset_notch_card AFTER UPDATE OF version ON entries
WHEN OLD.kind='job' AND OLD.version<>NEW.version
BEGIN
    DELETE FROM notch_cards WHERE job=OLD.id;
END;
