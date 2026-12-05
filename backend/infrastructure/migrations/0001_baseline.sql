CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  send_key TEXT NOT NULL UNIQUE,
  state TEXT NOT NULL CHECK(state IN ('sending','sent','uncertain')),
  tracking_id TEXT NOT NULL UNIQUE,
  campaign TEXT, tab TEXT, row_no INTEGER, recipient TEXT NOT NULL, subject TEXT,
  gmail_message_id TEXT, gmail_thread_id TEXT,
  tracking_enabled INTEGER NOT NULL DEFAULT 0,
  legacy INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, sent_at TEXT,
  sheet_status TEXT, sheet_synced_at TEXT, sync_note TEXT
);
CREATE INDEX IF NOT EXISTS messages_recipient ON messages(recipient);
CREATE TABLE IF NOT EXISTS links(
  link_id TEXT PRIMARY KEY,
  message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  url TEXT NOT NULL,
  UNIQUE(message_id, url)
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  type TEXT NOT NULL CHECK(type IN ('open','click','reply','bounce','bounce_temp')),
  occurred_at TEXT NOT NULL,
  link_id TEXT, source_ref TEXT, actor_hash TEXT, ua TEXT,
  suspect INTEGER NOT NULL DEFAULT 0,
  detail TEXT,
  dedupe_key TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS events_msg_type ON events(message_id, type);
