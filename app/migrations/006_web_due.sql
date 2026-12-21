CREATE INDEX web_updates ON entries(json_extract(data,'$.webDue'))
  WHERE kind IN ('source','auditPlan') AND json_extract(data,'$.enabled')=1;
CREATE UNIQUE INDEX audit_plan_per_workspace ON entries(workspace) WHERE kind='auditPlan';
