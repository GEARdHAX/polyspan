CREATE TABLE data_sources(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  provider_type TEXT NOT NULL,
  configuration_reference TEXT,
  connection_status TEXT NOT NULL DEFAULT 'unknown',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE data_source_resources(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  datasource_id INTEGER NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
  external_resource_id TEXT NOT NULL,
  resource_name TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  UNIQUE(datasource_id, external_resource_id)
);
CREATE TABLE templates(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  description TEXT,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  content_format TEXT NOT NULL DEFAULT 'text' CHECK(content_format IN ('text','html')),
  signature TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE template_variables(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  template_id INTEGER NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
  variable_name TEXT NOT NULL,
  required INTEGER NOT NULL DEFAULT 1 CHECK(required IN (0,1)),
  default_value TEXT,
  UNIQUE(template_id, variable_name)
);
CREATE TABLE campaigns(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  description TEXT,
  datasource_id INTEGER REFERENCES data_sources(id) ON DELETE RESTRICT,
  resource_id INTEGER REFERENCES data_source_resources(id) ON DELETE RESTRICT,
  template_id INTEGER NOT NULL REFERENCES templates(id) ON DELETE RESTRICT,
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','ready','running','paused','cancelled','completed')),
  configuration TEXT NOT NULL DEFAULT '{}',
  legacy_key_format TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE column_mappings(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
  variable_name TEXT NOT NULL,
  source_column TEXT NOT NULL,
  fallback_value TEXT,
  UNIQUE(campaign_id, variable_name)
);
CREATE TABLE campaign_steps(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
  step_order INTEGER NOT NULL CHECK(step_order >= 1),
  template_id INTEGER NOT NULL REFERENCES templates(id) ON DELETE RESTRICT,
  delay_configuration TEXT NOT NULL DEFAULT '{}',
  condition_configuration TEXT NOT NULL DEFAULT '{}',
  enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
  UNIQUE(campaign_id, step_order)
);
CREATE TABLE contacts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  normalized_email TEXT NOT NULL UNIQUE,
  contact_data TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE TABLE campaign_recipients(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE RESTRICT,
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK(status IN ('pending','sending','sent','failed','skipped','uncertain','replied','bounced','suppressed')),
  current_step INTEGER NOT NULL DEFAULT 1 CHECK(current_step >= 1),
  last_attempt_at TEXT,
  UNIQUE(campaign_id, contact_id)
);
CREATE TABLE send_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
  recipient_id INTEGER NOT NULL REFERENCES campaign_recipients(id) ON DELETE RESTRICT,
  step_id INTEGER REFERENCES campaign_steps(id) ON DELETE RESTRICT,
  status TEXT NOT NULL CHECK(status IN ('dry_run','sent','failed','skipped','uncertain')),
  provider_message_id TEXT,
  error_code TEXT,
  error_message TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX campaign_recipients_by_status ON campaign_recipients(campaign_id, status);
CREATE INDEX send_log_by_campaign ON send_log(campaign_id, created_at);
CREATE INDEX send_log_by_recipient ON send_log(recipient_id);
ALTER TABLE messages ADD COLUMN campaign_id INTEGER REFERENCES campaigns(id) ON DELETE RESTRICT;
ALTER TABLE messages ADD COLUMN step_id INTEGER REFERENCES campaign_steps(id) ON DELETE RESTRICT;
CREATE INDEX messages_by_campaign ON messages(campaign_id) WHERE campaign_id IS NOT NULL;
