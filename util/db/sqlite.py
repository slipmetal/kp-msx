import json

import aiosqlite

from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository
from util.db.migrations import get_sqlite_migrations

DEVICE_COLUMNS = 'id, code, refresh, token, settings, user_agent'


class SqliteDeviceRepository(DeviceRepository):

    def __init__(self, connection):
        self._connection = connection

    async def get(self, device_id):
        async with self._connection.execute(
            f'SELECT {DEVICE_COLUMNS} FROM devices WHERE id = ?',
            [device_id]
        ) as cursor:
            row = await cursor.fetchone()
        return self._to_record(row)

    async def create(self, device):
        await self._connection.execute(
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

    async def set_code(self, device_id, code):
        await self._connection.execute(
            'UPDATE devices SET code = ? WHERE id = ?',
            [code, device_id]
        )

    async def set_tokens(self, device_id, token, refresh):
        await self._connection.execute(
            'UPDATE devices SET token = ?, refresh = ? WHERE id = ?',
            [token, refresh, device_id]
        )

    async def rotate_tokens(self, old_token, token, refresh):
        await self._connection.execute(
            'UPDATE devices SET token = ?, refresh = ? WHERE token = ?',
            [token, refresh, old_token]
        )

    async def set_user_agent(self, device_id, user_agent):
        await self._connection.execute(
            'UPDATE devices SET user_agent = ? WHERE id = ?',
            [user_agent, device_id]
        )

    async def set_settings(self, device_id, settings):
        await self._connection.execute(
            'UPDATE devices SET settings = ? WHERE id = ?',
            [self._dump_settings(settings), device_id]
        )

    async def delete(self, device_id):
        await self._connection.execute('DELETE FROM devices WHERE id = ?', [device_id])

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

    def __init__(self, connection):
        self._connection = connection

    async def exists(self, domain):
        async with self._connection.execute(
            'SELECT domain FROM domains WHERE domain = ?',
            [domain]
        ) as cursor:
            return await cursor.fetchone() is not None

    async def add(self, domain):
        await self._connection.execute(
            'INSERT OR IGNORE INTO domains (domain) VALUES (?)',
            [domain]
        )


class SqliteDatabase(Database):

    def __init__(self, url):
        self._url = url
        self._connection = None
        self._devices = None
        self._domains = None

    async def connect(self):
        # isolation_level=None is autocommit, every statement lands on its own
        self._connection = await aiosqlite.connect(self._url, isolation_level=None)
        await self._migrate()
        self._devices = SqliteDeviceRepository(self._connection)
        self._domains = SqliteDomainRepository(self._connection)

    async def _migrate(self):
        await self._connection.execute(
            'CREATE TABLE IF NOT EXISTS migrations (id INT PRIMARY KEY, name TEXT)'
        )
        async with self._connection.execute('SELECT MAX(id) FROM migrations') as cursor:
            current_version = (await cursor.fetchone())[0] or 0

        migrations = get_sqlite_migrations()
        for version in range(current_version, len(migrations)):
            await self._connection.executescript(migrations[version])
            print(f'SQLite DB schema is updated to v{version + 1}')

    @property
    def devices(self):
        return self._devices

    @property
    def domains(self):
        return self._domains

    async def close(self):
        if self._connection is not None:
            await self._connection.close()
