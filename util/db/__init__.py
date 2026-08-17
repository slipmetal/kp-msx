import config
from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository

__all__ = ['Database', 'DeviceRecord', 'DeviceRepository', 'DomainRepository', 'get_db', 'set_db']

_db = None


def get_db() -> Database:
    """The backend picked by config, opened on first use rather than on import."""
    global _db
    if _db is None:
        _db = _connect()
    return _db


def set_db(db) -> None:
    """Swap the backend, e.g. for a fake one in tests. Pass None to reset."""
    global _db
    _db = db


def _connect() -> Database:
    if config.IS_SQLITE:
        from util.db.sqlite import SqliteDatabase
        return SqliteDatabase(config.SQLITE_URL)

    from util.db.mongo import MongoDatabase
    return MongoDatabase(config.MONGODB_URL, config.MONGODB_COLLECTION)