-- Non-secret records of trusted local app processes. An explicit sign-out
-- keeps a single boundary per port so an old tab cannot resume after restart.
CREATE TABLE local_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL REFERENCES accounts(address) ON DELETE CASCADE,
    port INTEGER NOT NULL,
    started INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 0,
    ended INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX local_listeners ON local_sessions(account, port, ended);
