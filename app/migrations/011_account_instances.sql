-- An address can be reused after deletion. Give each lifetime its own record ID
-- so that a process still serving a previous lifetime loses access permanently.
ALTER TABLE accounts ADD COLUMN instance TEXT NOT NULL DEFAULT '';
UPDATE accounts SET instance = lower(hex(randomblob(16)));
CREATE TRIGGER account_instance AFTER INSERT ON accounts WHEN NEW.instance = ''
BEGIN
    UPDATE accounts SET instance = lower(hex(randomblob(16))) WHERE address=NEW.address;
END;
CREATE INDEX account_entries ON entries(owner,workspace,scope);
CREATE INDEX account_invitations ON invitations(address);
