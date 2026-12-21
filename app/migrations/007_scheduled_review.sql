-- Give earlier unanswered scheduled approvals the same seven-day lifetime.
UPDATE entries SET data=json_set(data,'$.askUntil',updated+604800000),version=version+1
WHERE kind='job' AND json_extract(data,'$.schedule')<>''
  AND json_extract(data,'$.wait')='approval'
  AND json_extract(data,'$.status')='waiting'
  AND json_extract(data,'$.askUntil') IS NULL;
CREATE INDEX next_decision_expiry ON entries(json_extract(data,'$.askUntil'))
  WHERE kind='job' AND json_extract(data,'$.status')='waiting';
