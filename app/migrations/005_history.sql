-- Recent, completed top-level turns for a particular main or side conversation.
CREATE INDEX thread_history ON entries(workspace,json_extract(data,'$.thread'))
  WHERE kind='job' AND json_extract(data,'$.status')='completed'
    AND json_extract(data,'$.parentJob') IS NULL;
