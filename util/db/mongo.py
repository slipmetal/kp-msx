from pymongo import AsyncMongoClient

from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository


class MongoDeviceRepository(DeviceRepository):

    def __init__(self, collection):
        self._collection = collection

    async def get(self, device_id):
        document = await self._collection.find_one({'id': device_id})
        return self._to_record(document)

    async def create(self, device):
        await self._collection.insert_one(self._to_document(device))
        return device

    async def set_code(self, device_id, code):
        await self._update(device_id, {'code': code})

    async def set_tokens(self, device_id, token, refresh):
        await self._update(device_id, {'token': token, 'refresh': refresh})

    async def rotate_tokens(self, old_token, token, refresh):
        await self._collection.update_one(
            {'token': old_token},
            {'$set': {'token': token, 'refresh': refresh}}
        )

    async def set_user_agent(self, device_id, user_agent):
        await self._update(device_id, {'user_agent': user_agent})

    async def set_settings(self, device_id, settings):
        await self._update(device_id, {'settings': settings})

    async def delete(self, device_id):
        await self._collection.delete_one({'id': device_id})

    async def _update(self, device_id, fields):
        await self._collection.update_one({'id': device_id}, {'$set': fields})

    @staticmethod
    def _to_document(device):
        return {
            'id': device.id,
            'code': device.code,
            'token': device.token,
            'refresh': device.refresh,
            'settings': device.settings,
            'user_agent': device.user_agent
        }

    @staticmethod
    def _to_record(document):
        if document is None:
            return None
        return DeviceRecord(
            id=document.get('id'),
            code=document.get('code'),
            token=document.get('token'),
            refresh=document.get('refresh'),
            settings=document.get('settings'),
            user_agent=document.get('user_agent')
        )


class MongoDomainRepository(DomainRepository):

    def __init__(self, collection):
        self._collection = collection

    async def exists(self, domain):
        document = await self._collection.find_one({'domain': domain})
        return document is not None

    async def add(self, domain):
        await self._collection.update_one(
            {'domain': domain},
            {'$setOnInsert': {'domain': domain}},
            upsert=True
        )


class MongoDatabase(Database):

    def __init__(self, url, database_name):
        self._url = url
        self._database_name = database_name
        self._client = None
        self._devices = None
        self._domains = None

    async def connect(self):
        # AsyncMongoClient binds to the running loop, so it is built here and not in __init__
        self._client = AsyncMongoClient(self._url)
        database = self._client[self._database_name]
        self._devices = MongoDeviceRepository(database['devices'])
        self._domains = MongoDomainRepository(database['domains'])

    @property
    def devices(self):
        return self._devices

    @property
    def domains(self):
        return self._domains

    async def close(self):
        if self._client is not None:
            await self._client.close()
