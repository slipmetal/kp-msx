import asyncio
import traceback
from re import RegexFlag
from urllib.parse import urlparse, urlencode
import aiohttp
import config
from util.db import get_db
import re


class Allowlist:
    """
    In-memory view of the proxied domains. Rendering builds proxy urls from
    synchronous code and would otherwise write to the database once per poster
    and once per video url, so new domains are persisted in the background and
    the database is only read when a domain is missing from memory.
    """

    def __init__(self):
        self._domains = set()
        self._writes = set()

    async def contains(self, domain):
        if domain in self._domains:
            return True

        db = await get_db()
        if not await db.domains.exists(domain):
            return False

        self._domains.add(domain)
        return True

    def add(self, domain):
        if domain in self._domains:
            return
        self._domains.add(domain)
        self._persist(domain)

    def _persist(self, domain):
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return

        task = loop.create_task(self._write(domain))
        self._writes.add(task)
        task.add_done_callback(self._writes.discard)

    @staticmethod
    async def _write(domain):
        try:
            db = await get_db()
            await db.domains.add(domain)
        except Exception:
            traceback.print_exc()


allowlist = Allowlist()


def make_proxy_url(url):
    domain = urlparse(url).netloc
    remember_domain(domain)
    return f'{config.MSX_HOST}/msx/proxy?' + urlencode({'url': url})

async def domain_exists(domain):
    return await allowlist.contains(domain)

def remember_domain(domain):
    allowlist.add(domain)

async def check_url(url):
    domain = urlparse(url).netloc
    if not await domain_exists(domain):
        raise Exception('Unknown domain')
    return True

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36',
    'Accept-Encoding': 'br'
}

def rewrite_domain(url: str, content: str) -> str:
    domain_info = urlparse(url)
    prefix = domain_info.scheme + '://' + domain_info.netloc

    def _d(x: re.Match):
        a, b, c = x.groups()
        r = f'{config.MSX_HOST}/msx/proxy?' + urlencode({'url': prefix + '/' + b})
        return a + r + c

    content = re.sub('(^|URI=")/(.*?)($|")', lambda x: _d(x), content, flags=RegexFlag.MULTILINE)
    return content


async def get(url, real_ip=None):
    headers = HEADERS.copy()
    if real_ip is not None:
        headers['X-Real-Ip'] = real_ip

    async with aiohttp.ClientSession(headers=headers, timeout=aiohttp.ClientTimeout(total=config.TIMEOUT)) as s:
        response = await s.get(url)
        content = await response.read()
        if isinstance(content, bytes):
            text_content = content.decode('utf-8')
            text_content = rewrite_domain(url, text_content)
            content = text_content.encode('utf-8')
        return response.status, response.headers.get('content-type'), content

