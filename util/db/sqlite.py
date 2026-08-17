import json
import sqlite3
from threading import Lock

from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository
from util.db.migrations import get_migrations

DEVICE_COLUMNS = 'id, code, refresh, token, settings, user_agent'


class LockedConnection:
    """A sqlite3 connection is not safe to share between threads by itself."""

    def __init__(self, url):
        # isolation_level=None is autocommit; the autocommit kwarg needs python 3.12
        self._connection = sqlite3.connect(url, isolation_level=None, check_same_thread=False)
        self._lock = Lock()

    def execute(self, statement, parameters=()):
        with self._lock:
            self._connection.execute(statement, parameters)

    def query_one(self, statement, parameters=()):
        with self._lock:
            return self._connection.execute(statement, parameters).fetchone()

    def execute_script(self, script):
        with self._lock:
            self._connection.executescript(script)

    def close(self):
        self._connection.close()


class SqliteDeviceRepository(DeviceRepository):

    def __init__(self, connection: LockedConnection):
        self._connection = connection

    def get(self, device_id):
        row = self._connection.query_one(
            f'SELECT {DEVICE_COLUMNS} FROM devices WHERE id = ?',
            [device_id]
        )
        return self._to_record(row)

    def create(self, device):
        self._connection.execute(
            f'INSERT INTO devices ({DEVICE_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)',
            [
                device.id,
                device.code,
                device.refresh,
                device.token,
                self._dump_settings(device.settings),
                device.user_agent
            ]
        )
        return device

    def set_code(self, device_id, code):
        self._connection.execute('UPDATE devices SET code = ? WHERE id = ?', [code, device_id])

    def set_tokens(self, device_id, token, refresh):
        self._connection.execute(
            'UPDATE devices SET token = ?, refresh = ? WHERE id = ?',
            [token, refresh, device_id]
        )

    def rotate_tokens(self, old_token, token, refresh):
        self._connection.execute(
            'UPDATE devices SET token = ?, refresh = ? WHERE token = ?',
            [token, refresh, old_token]
        )

    def set_user_agent(self, device_id, user_agent):
        self._connection.execute(
            'UPDATE devices SET user_agent = ? WHERE id = ?',
            [user_agent, device_id]
        )

    def set_settings(self, device_id, settings):
        self._connection.execute(
            'UPDATE devices SET settings = ? WHERE id = ?',
            [self._dump_settings(settings), device_id]
        )

    def delete(self, device_id):
        self._connection.execute('DELETE FROM devices WHERE id = ?', [device_id])

    @staticmethod
    def _dump_settings(settings):
        return None if settings is None else json.dumps(settings)

    @staticmethod
    def _to_record(row):
        if row is None:
            return None
        return DeviceRecord(
            id=row[0],
            code=row[1],
            refresh=row[2],
            token=row[3],
            settings=None if row[4] is None else json.loads(row[4]),
            user_agent=row[5]
        )


class SqliteDomainRepository(DomainRepository):

    def __init__(self, connection: LockedConnection):
        self._connection = connection

    def exists(self, domain):
        row = self._connection.query_one('SELECT domain FROM domains WHERE domain = ?', [domain])
        return row is not None

    def add(self, domain):
        self._connection.execute('INSERT OR IGNORE INTO domains (domain) VALUES (?)', [domain])


class SqliteDatabase(Database):

    def __init__(self, url):
        self._connection = LockedConnection(url)
        self._migrate()
        self._devices = SqliteDeviceRepository(self._connection)
        self._domains = SqliteDomainRepository(self._connection)

    def _migrate(self):
        self._connection.execute('CREATE TABLE IF NOT EXISTS migrations (id INT PRIMARY KEY, name TEXT)')
        current_version = self._connection.query_one('SELECT MAX(id) FROM migrations')[0] or 0

        migrations = get_migrations()
        for version in range(current_version, len(migrations)):
            self._connection.execute_script(migrations[version])
            print(f'SQLite DB schema is updated to v{version + 1}')

    @property
    def devices(self):
        return self._devices

    @property
    def domains(self):
        return self._domains

    def close(self):
        self._connection.close()