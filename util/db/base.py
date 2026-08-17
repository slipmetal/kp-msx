from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DeviceRecord:
    """A TV registered on this server: kino.pub token pair plus local settings."""

    id: str
    code: str = None
    token: str = None
    refresh: str = None
    settings: dict = None
    user_agent: str = None


class DeviceRepository(ABC):

    @abstractmethod
    async def get(self, device_id: str) -> 'DeviceRecord | None':
        """Device by its MSX id, None when it was never seen."""

    @abstractmethod
    async def create(self, device: DeviceRecord) -> DeviceRecord:
        """Store a new device and return it back."""

    @abstractmethod
    async def set_code(self, device_id: str, code: str) -> None:
        """Store the device code issued for the pending registration."""

    @abstractmethod
    async def set_tokens(self, device_id: str, token: str, refresh: str) -> None:
        """Store a token pair for the device with the given id."""

    @abstractmethod
    async def rotate_tokens(self, old_token: str, token: str, refresh: str) -> None:
        """Replace a token pair, looking the device up by its old access token."""

    @abstractmethod
    async def set_user_agent(self, device_id: str, user_agent: str) -> None:
        ...

    @abstractmethod
    async def set_settings(self, device_id: str, settings: dict) -> None:
        ...

    @abstractmethod
    async def delete(self, device_id: str) -> None:
        ...


class DomainRepository(ABC):
    """Allowlist of domains the /msx/proxy endpoint is willing to fetch."""

    @abstractmethod
    async def exists(self, domain: str) -> bool:
        ...

    @abstractmethod
    async def add(self, domain: str) -> None:
        """Idempotent: adding a known domain is not an error."""


class Database(ABC):
    """Storage entry point, one repository per entity."""

    @property
    @abstractmethod
    def devices(self) -> DeviceRepository:
        ...

    @property
    @abstractmethod
    def domains(self) -> DomainRepository:
        ...

    async def connect(self) -> None:
        """Open connections and bring the schema up to date."""

    async def close(self) -> None:
        ...