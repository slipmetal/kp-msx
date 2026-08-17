import asyncio

import config
from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository

__all__ = [
    'Database', 'DeviceRecord', 'DeviceRepository', 'DomainRepository',
    'get_db', 'set_db', 'close_db'
]

_db = None
_lock = None


async def get_db() -> Database:
    """The backend picked by config, opened on first use rather than on import."""
    global _db, _lock
    if _db is not None:
        return _db

    if _lock is None:
        # built here and not at import time: a lock binds to the loop that first
        # awaits it, and the loop does not exist yet while this module is imported
        _lock = asyncio.Lock()

    async with _lock:
        if _db is None:
            _db = await _connect()
    return _db


def set_db(db) -> None:
    """Swap the backend, e.g. for a fake one in tests. Pass None to reset."""
    global _db, _lock
    _db = db
    _lock = None


async def close_db() -> None:
    """Release connections on shutdown."""
    global _db
    if _db is not None:
        await _db.close()
    set_db(None)


async def _connect() -> Database:
    if config.DB_BACKEND == 'postgres':
        from util.db.postgres import PostgresDatabase
        db = PostgresDatabase(config.POSTGRES_URL)
    elif config.DB_BACKEND == 'mongo':
        from util.db.mongo import MongoDatabase
        db = MongoDatabase(config.MONGODB_URL, config.MONGODB_COLLECTION)
    elif config.DB_BACKEND == 'sqlite':
        from util.db.sqlite import SqliteDatabase
        db = SqliteDatabase(config.SQLITE_URL)
    else:
        raise ValueError(f'Unknown DB_BACKEND: {config.DB_BACKEND}')

    await db.connect()
    print(f'Connected to the {config.DB_BACKEND} database')
    return db
