CREATE TABLE accounts (
    address TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    prefs TEXT NOT NULL DEFAULT '{}',
    revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE workspaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    options TEXT NOT NULL DEFAULT '{}',
    created INTEGER NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE members (
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    address TEXT NOT NULL REFERENCES accounts,
    role TEXT NOT NULL CHECK(role IN ('owner','admin','member')),
    manager TEXT,
    prefs TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY(workspace,address)
);
CREATE UNIQUE INDEX sole_owner ON members(workspace) WHERE role = 'owner';
CREATE TABLE invitations (
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    address TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin','member')),
    created INTEGER NOT NULL,
    inviter TEXT NOT NULL,
    PRIMARY KEY(workspace,address)
);

-- A document is one independently authorized aggregate. Its public envelope is
-- separate from the type-specific payload. IDs are references, never authority.
CREATE TABLE entries (
    id TEXT PRIMARY KEY,
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    kind TEXT NOT NULL,
    owner TEXT NOT NULL REFERENCES accounts,
    scope TEXT NOT NULL CHECK(scope IN ('private','workspace','room')),
    data TEXT NOT NULL CHECK(json_valid(data)),
    created INTEGER NOT NULL,
    updated INTEGER NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX by_workspace ON entries(workspace,kind,updated);
CREATE INDEX jobs ON entries(json_extract(data,'$.status'), created) WHERE kind='job';
CREATE INDEX due ON entries(json_extract(data,'$.next')) WHERE kind='schedule';
CREATE TABLE revisions (
    entry TEXT NOT NULL REFERENCES entries ON DELETE CASCADE,
    version INTEGER NOT NULL,
    saved INTEGER NOT NULL,
    actor TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY(entry,version)
);
CREATE TABLE binaries (
    entry TEXT PRIMARY KEY REFERENCES entries ON DELETE CASCADE,
    content BLOB NOT NULL
);
CREATE TABLE submissions (
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    actor TEXT NOT NULL,
    request_id TEXT NOT NULL,
    result TEXT NOT NULL,
    PRIMARY KEY(workspace,actor,request_id)
);
