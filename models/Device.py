from models.DeviceSettings import DeviceSettings
from models.KinoPub import KinoPub
from util.db import DeviceRecord, get_db


class Device:

    def __init__(self, record: DeviceRecord):
        self.id = record.id
        self.code = record.code
        self.token = record.token
        self.refresh = record.refresh
        self.settings = DeviceSettings(record.settings)
        self.user_agent = record.user_agent
        self.kp = KinoPub(self.token, self.refresh, self.user_agent)

    def registered(self):
        if self.token is not None:
            return True
        return False

    @classmethod
    async def by_id(cls, device_id):
        db = await get_db()
        record = await db.devices.get(device_id)
        if record is None:
            return None
        return cls(record)

    @classmethod
    async def create(cls, device_id):
        db = await get_db()
        record = await db.devices.create(DeviceRecord(id=device_id))
        return cls(record)

    async def update_code(self, code):
        db = await get_db()
        await db.devices.set_code(self.id, code)
        self.code = code

    async def update_tokens(self, token, refresh):
        db = await get_db()
        await db.devices.set_tokens(self.id, token, refresh)
        self.token = token
        self.refresh = refresh
        self.kp = KinoPub(token, refresh, self.user_agent)

    async def update_settings(self):
        db = await get_db()
        await db.devices.set_settings(self.id, self.settings.to_dict())

    async def notify(self):
        await self.kp.notify(self.id)

    async def delete(self):
        db = await get_db()
        await db.devices.delete(self.id)

    async def toggle_4k(self):
        self.settings.fourk = not self.settings.fourk
        kp_device_id = await self.kp.get_current_device_id()
        await self.kp.update_device_setting(kp_device_id, KinoPub.FOURK_SETTING, self.settings.fourk)
        await self.update_settings()

    async def toggle_hdr(self):
        self.settings.hdr = not self.settings.hdr
        kp_device_id = await self.kp.get_current_device_id()
        await self.kp.update_device_setting(kp_device_id, KinoPub.HDR_SETTING, self.settings.hdr)
        await self.update_settings()

    async def toggle_hevc(self):
        self.settings.hevc = not self.settings.hevc
        kp_device_id = await self.kp.get_current_device_id()
        await self.kp.update_device_setting(kp_device_id, KinoPub.HEVC_SETTING, self.settings.hevc)
        await self.update_settings()

    async def toggle_mixed_playlist(self):
        self.settings.mixed_playlist = not self.settings.mixed_playlist
        kp_device_id = await self.kp.get_current_device_id()
        await self.kp.update_device_setting(kp_device_id, KinoPub.MIXED_PLAYLIST_SETTING, self.settings.mixed_playlist)
        await self.update_settings()

    async def toggle_proxy(self):
        self.settings.proxy = not self.settings.proxy
        await self.update_settings()

    async def toggle_alternative_player(self):
        self.settings.alternative_player = not self.settings.alternative_player
        await self.update_settings()

    async def toggle_server(self) -> str:
        kp_device_id = await self.kp.get_current_device_id()
        available_servers = await self.kp.get_available_servers()

        new_server = available_servers[0]
        for i, server in enumerate(available_servers):
            if server.name == self.settings.server and i+1 != len(available_servers):
                new_server = available_servers[i+1]
                break

        await self.kp.update_device_setting(kp_device_id, KinoPub.SERVER_LOCATION_SETTING, new_server.id)
        self.settings.server = new_server.name
        await self.update_settings()

        return f'Сервер: {new_server.name}'

    async def toggle_menu_entry(self, menu_entry):
        if menu_entry in self.settings.menu_blacklist:
            self.settings.menu_blacklist.remove(menu_entry)
        else:
            self.settings.menu_blacklist.append(menu_entry)
        await self.update_settings()
        return not menu_entry in self.settings.menu_blacklist

    async def set_poster_settings(self, poster_size, poster_proxy):
        self.settings.poster_size = poster_size
        self.settings.poster_proxy = poster_proxy
        await self.update_settings()

    async def reset_menu(self):
        self.settings.menu_blacklist = []
        await self.update_settings()

    async def update_user_agent(self, user_agent):
        db = await get_db()
        await db.devices.set_user_agent(self.id, user_agent)
        self.user_agent = user_agent

    def set_real_ip(self, real_ip):
        self.kp.real_ip = real_ip