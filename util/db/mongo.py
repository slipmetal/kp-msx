from pymongo import MongoClient

from util.db.base import Database, DeviceRecord, DeviceRepository, DomainRepository


class MongoDeviceRepository(DeviceRepository):

    def __init__(self, collection):
        self._collection = collection

    def get(self, device_id):
        return self._to_record(self._collection.find_one({'id': device_id}))

    def create(self, device):
        self._collection.insert_one(self._to_document(device))
        return device

    def set_code(self, device_id, code):
        self._update(device_id, {'code': code})

    def set_tokens(self, device_id, token, refresh):
        self._update(device_id, {'token': token, 'refresh': refresh})

    def rotate_tokens(self, old_token, token, refresh):
        self._collection.update_one(
            {'token': old_token},
            {'$set': {'token': token, 'refresh': refresh}}
        )

    def set_user_agent(self, device_id, user_agent):
        self._update(device_id, {'user_agent': user_agent})

    def set_settings(self, device_id, settings):
        self._update(device_id, {'settings': settings})

    def delete(self, device_id):
        self._collection.delete_one({'id': device_id})

    def _update(self, device_id, fields):
        self._collection.update_one({'id': device_id}, {'$set': fields})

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

    def exists(self, domain):
        return self._collection.find_one({'domain': domain}) is not None

    def add(self, domain):
        self._collection.update_one(
            {'domain': domain},
            {'$setOnInsert': {'domain': domain}},
            upsert=True
        )


class MongoDatabase(Database):

    def __init__(self, url, database_name):
        self._client = MongoClient(url)
        database = self._client[database_name]
        self._devices = MongoDeviceRepository(database['devices'])
        self._domains = MongoDomainRepository(database['domains'])

    @property
    def devices(self):
        return self._devices

    @property
    def domains(self):
        return self._domains

    def close(self):
        self._client.close()
