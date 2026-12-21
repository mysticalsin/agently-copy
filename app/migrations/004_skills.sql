-- Custom skills predating switches were always available. Keep that behavior for
-- the first 25 per workspace. Later ones require an explicit activation.
INSERT INTO entries(id,workspace,kind,owner,scope,data,created,updated,version)
SELECT lower(hex(randomblob(16))),workspace,'activation',owner,scope,
       json_object('key',id,'enabled',json('true')),created,updated,1
FROM (SELECT *,row_number() OVER(PARTITION BY workspace ORDER BY rowid) AS position
      FROM entries WHERE kind='skill') AS skills
WHERE position<=25;
