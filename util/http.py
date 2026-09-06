import asyncio
from contextlib import asynccontextmanager

import aiohttp

import config


class Http:
    """
    Outgoing requests over one shared connection pool.

    fly's resolver drops the occasional lookup of the kinopub api host, and a session per
    request meant every single call paid for a fresh getaddrinfo with nothing cached to
    fall back on: one unlucky lookup became an error screen on the TV. The pool keeps the
    resolved addresses and the open connections around, and a connection that fails
    anyway is retried.
    """

    DNS_CACHE_TTL = 300

    # a handful of TVs, and the api is the only host reached through this pool
    CONNECTION_LIMIT = 20

    RETRIES = 2
    RETRY_DELAY = 0.2

    def __init__(self):
        self._connector = None
        self._lock = None

    async def connector(self) -> aiohttp.TCPConnector:
        """
        Built on first use and not in the constructor, because a connector binds to the
        loop that creates it and the loop does not exist yet while this module is
        imported.
        """
        if self._connector is not None and not self._connector.closed:
            return self._connector

        if self._lock is None:
            self._lock = asyncio.Lock()

        async with self._lock:
            if self._connector is None or self._connector.closed:
                self._connector = aiohttp.TCPConnector(
                    ttl_dns_cache=self.DNS_CACHE_TTL,
                    limit=self.CONNECTION_LIMIT
                )

        return self._connector

    async def close(self) -> None:
        """Release the pooled connections on shutdown."""
        if self._connector is not None:
            await self._connector.close()

        self._connector = None
        self._lock = None

    @asynccontextmanager
    async def session(self, headers=None):
        """
        A session over the shared pool. Sessions stay per call because the headers carry
        the device's token, but `connector_owner` keeps them from closing the pool on the
        way out.
        """
        connector = await self.connector()
        async with aiohttp.ClientSession(
            headers=headers,
            connector=connector,
            connector_owner=False,
            timeout=aiohttp.ClientTimeout(total=config.TIMEOUT)
        ) as session:
            yield session

    async def request(self, send, idempotent=True):
        """
        Runs `send`, a callable returning the request coroutine, retrying it when the
        connection could not be made at all. Timeouts are not retried: the caller is a TV
        waiting on a screen, and config.TIMEOUT has already passed by then.
        """
        for attempt in range(self.RETRIES + 1):
            try:
                return await send()
            except aiohttp.ClientConnectorError:
                # nothing was sent, so a retry cannot repeat a side effect even for a POST
                if attempt == self.RETRIES:
                    raise
            except aiohttp.ServerDisconnectedError:
                # this one can land after the request was sent, and half of the POSTs here
                # toggle something, so only reads get another go
                if not idempotent or attempt == self.RETRIES:
                    raise

            await asyncio.sleep(self.RETRY_DELAY * (attempt + 1))


http = Http()
