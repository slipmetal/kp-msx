import json

import asyncpg

from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository
from util.db.migrations import get_postgres_migrations

DEVICE_COLUMNS = 'id, code, refresh, token, settings, user_agent'

# Two machines booting at once would otherwise race on CREATE TABLE
MIGRATION_LOCK_ID = 8264051

# a handful of TVs has no use for asyncpg's default of ten open connections
POOL_MIN_SIZE = 1
POOL_MAX_SIZE = 5


class PostgresDeviceRepository(DeviceRepository):

    def __init__(self, pool):
        self._pool = pool

    async def get(self, device_id):
        row = await self._pool.fetchrow(
            f'SELECT {DEVICE_COLUMNS} FROM devices WHERE id = $1',
            device_id
        )
        return self._to_record(row)

    async def create(self, device):
        await self._pool.execute(
            f'INSERT INTO devices ({DEVICE_COLUMNS}) VALUES ($1, $2, $3, $4, $5, $6)'
            ' ON CONFLICT (id) DO NOTHING',
            device.id,
            device.code,
            device.refresh,
            device.token,
            device.settings,
            device.user_agent
        )
        return device

    async def set_code(self, device_id, code):
        await self._pool.execute('UPDATE devices SET code = $2 WHERE id = $1', device_id, code)

    async def set_tokens(self, device_id, token, refresh):
        await self._pool.execute(
            'UPDATE devices SET token = $2, refresh = $3 WHERE id = $1',
            device_id, token, refresh
        )

    async def rotate_tokens(self, old_token, token, refresh):
        await self._pool.execute(
            'UPDATE devices SET token = $2, refresh = $3 WHERE token = $1',
            old_token, token, refresh
        )

    async def set_user_agent(self, device_id, user_agent):
        await self._pool.execute(
            'UPDATE devices SET user_agent = $2 WHERE id = $1',
            device_id, user_agent
        )

    async def set_settings(self, device_id, settings):
        await self._pool.execute(
            'UPDATE devices SET settings = $2 WHERE id = $1',
            device_id, settings
        )

    async def delete(self, device_id):
        await self._pool.execute('DELETE FROM devices WHERE id = $1', device_id)

    @staticmethod
    def _to_record(row):
        if row is None:
            return None
        return DeviceRecord(
            id=row['id'],
            code=row['code'],
            refresh=row['refresh'],
            token=row['token'],
            settings=row['settings'],
            user_agent=row['user_agent']
        )


class PostgresDomainRepository(DomainRepository):

    def __init__(self, pool):
        self._pool = pool

    async def exists(self, domain):
        row = await self._pool.fetchrow('SELECT domain FROM domains WHERE domain = $1', domain)
        return row is not None

    async def add(self, domain):
        await self._pool.execute(
            'INSERT INTO domains (domain) VALUES ($1) ON CONFLICT DO NOTHING',
            domain
        )


class PostgresDatabase(Database):

    def __init__(self, url):
        self._url = url
        self._pool = None
        self._devices = None
        self._domains = None

    async def connect(self):
        self._pool = await asyncpg.create_pool(
            self._url,
            min_size=POOL_MIN_SIZE,
            max_size=POOL_MAX_SIZE,
            init=self._init_connection
        )
        await self._migrate()
        self._devices = PostgresDeviceRepository(self._pool)
        self._domains = PostgresDomainRepository(self._pool)

    @staticmethod
    async def _init_connection(connection):
        # without a codec asyncpg hands jsonb back as a raw string
        await connection.set_type_codec(
            'jsonb',
            encoder=json.dumps,
            decoder=json.loads,
            schema='pg_catalog'
        )

    async def _migrate(self):
        async with self._pool.acquire() as connection:
            async with connection.transaction():
                await connection.execute('SELECT pg_advisory_xact_lock($1)', MIGRATION_LOCK_ID)
                await connection.execute(
                    'CREATE TABLE IF NOT EXISTS migrations (id INT PRIMARY KEY, name TEXT)'
                )
                current_version = await connection.fetchval('SELECT MAX(id) FROM migrations') or 0

                migrations = get_postgres_migrations()
                for version in range(current_version, len(migrations)):
                    await connection.execute(migrations[version])
                    print(f'Postgres DB schema is updated to v{version + 1}')

    @property
    def devices(self):
        return self._devices

    @property
    def domains(self):
        return self._domains

    async def close(self):
        if self._pool is not None:
            await self._pool.close()