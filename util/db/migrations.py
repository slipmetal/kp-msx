def get_sqlite_migrations():
  return [
    '''
    CREATE TABLE IF NOT EXISTS devices (
        id TEXT PRIMARY KEY,
        code TEXT,
        refresh TEXT,
        token TEXT,
        settings JSONB NULL,
        user_agent TEXT NULL
    );

    CREATE TABLE IF NOT EXISTS domains (domain TEXT PRIMARY KEY);
    INSERT OR IGNORE INTO migrations VALUES (1, \'initial\');
    '''
  ]


def get_postgres_migrations():
  return [
    '''
    CREATE TABLE IF NOT EXISTS devices (
        id TEXT PRIMARY KEY,
        code TEXT,
        refresh TEXT,
        token TEXT,
        settings JSONB NULL,
        user_agent TEXT NULL
    );

    CREATE INDEX IF NOT EXISTS devices_token_idx ON devices (token);

    CREATE TABLE IF NOT EXISTS domains (domain TEXT PRIMARY KEY);
    INSERT INTO migrations VALUES (1, \'initial\') ON CONFLICT DO NOTHING;
    '''
  ]
