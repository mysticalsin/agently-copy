-- Store IDs and small source weights only. Membership removal drops them.
CREATE TABLE attention_order (
    workspace TEXT NOT NULL,
    actor TEXT NOT NULL,
    version INTEGER NOT NULL,
    positions TEXT NOT NULL CHECK(json_valid(positions)),
    weights TEXT NOT NULL CHECK(json_valid(weights)),
    expires INTEGER NOT NULL,
    PRIMARY KEY(workspace,actor),
    FOREIGN KEY(workspace,actor) REFERENCES members(workspace,address) ON DELETE CASCADE
);
CREATE INDEX attention_expires ON attention_order(expires) WHERE expires > 0;
