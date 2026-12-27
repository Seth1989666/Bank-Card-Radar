-- No names/account IDs, no contact details, no plaintext device endpoints or preferences.
CREATE TABLE IF NOT EXISTS subscriptions (
  id TEXT PRIMARY KEY,
  endpoint_hash TEXT UNIQUE NOT NULL,
  envelope TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  seen TEXT NOT NULL DEFAULT '[]',
  last_attempt TEXT,
  last_test TEXT
);
