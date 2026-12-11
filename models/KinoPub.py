import time
import traceback

import config
from models.Category import Category
from models.Channel import Channel
from models.Collection import Collection
from models.Content import Content
from models.Folder import Folder
from models.Genre import Genre
from models.Media import Media
from models.Reference import Reference
from models.User import User
from util.db import get_db
from util.http import http
from util.msx import LENNY


class KinoPub:

    def __init__(self, token, refresh, user_agent=None):
        self.token = token
        self.refresh = refresh
        self.real_ip = None
        self.user_agent = user_agent

    async def api(self, path, params=None, method='GET', reauthorize=True):
        headers = {'Authorization': 'Bearer ' + self.token, 'Accept-Encoding': 'br'}

        if self.real_ip is not None:
            headers['X-Real-Ip'] = self.real_ip
        if self.user_agent is not None:
            headers['User-Agent'] = 'kp-msx/' + self.user_agent

        url = f'{config.KP_API_DOMAIN}/v1{path}'

        async with http.session(headers) as s:
            if method == 'GET':
                response = await http.request(lambda: s.get(url, params=params))
            else:
                response = await http.request(
                    lambda: s.request(method, url, json=params),
                    idempotent=False
                )

            if response.status == 404:
                return None

            if response.status != 401:
                return await response.json()

        # one refresh per call: a token the api still turns down after a successful refresh
        # would otherwise refresh and retry forever
        if reauthorize and await self.refresh_tokens():
            return await self.api(path, params=params, method=method, reauthorize=False)
        return None

    async def get_content_categories(self):
        result = await self.api('/types')
        if result is None:
            return None
        return [Category(i) for i in result.get('items') or []]

    # genres and countries are the same for every account and change about never, while
    # the filters need them for every filtered list and panel
    REFERENCE_TTL = 24 * 60 * 60
    _references = {}

    async def _reference(self, path, params=None):
        key = (path, tuple(sorted((params or {}).items())))
        cached = KinoPub._references.get(key)
        if cached is not None and time.monotonic() - cached[0] < self.REFERENCE_TTL:
            return cached[1]
        result = await self.api(path, params=params)
        if result is None or not isinstance(result.get('items'), list):
            return None
        KinoPub._references[key] = (time.monotonic(), result['items'])
        return result['items']

    async def get_type_list(self):
        """Content types as {id, title}, in the api's order."""
        return await self._reference('/types')

    async def get_genre_list(self, category=None):
        """Genres as {id, title}, for the type when given."""
        return await self._reference('/genres', {'type': category} if category is not None else None)

    async def get_countries(self):
        """Countries as {id, title}, alphabetically."""
        return await self._reference('/countries')

    async def get_genres(self, category=None):
        # aiohttp refuses None as a query value
        params = {'type': category} if category is not None else None
        result = await self.api('/genres', params=params)
        if result is None:
            return None
        return [Genre(i) for i in result.get('items') or []]

    async def get_content(self, category=None, page=1, extra=None, genre=None, sort=None, country=None, year=None):
        path = '/items'
        if extra is not None:
            path += f'/{extra}'
        params = {'page': page}
        if category is not None:
            params['type'] = category
        if genre is not None:
            params['genre'] = genre
        if sort is not None:
            params['sort'] = sort
        if country is not None:
            params['country'] = country
        if year is not None:
            params['year'] = year
        result = await self.api(path, params=params)
        if result is None:
            return []
        results = [Content(i) for i in result.get('items') or []]
        return results

    async def search(self, query, page=1, field=None):
        params = {'q': query, 'page': page}
        if field is not None:
            params['field'] = field

        result = await self.api('/items/search', params=params)
        if result is None:
            return []
        results = [Content(i) for i in result.get('items') or []]
        return results

    async def get_single_content(self, id, nolinks=False):
        params = {'nolinks': 1} if nolinks else None
        result = await self.api(f'/items/{id}', params=params)
        if result is None:
            return None
        return Content(result['item'])

    async def get_user(self):
        """
        The account, or None when it cannot be had: it only decorates the menu and the
        settings, which must open without it.
        """
        try:
            result = await self.api('/user')
        except Exception:
            traceback.print_exc()
            return None
        if not result or not isinstance(result.get('user'), dict):
            return None
        return User(result['user'])

    async def get_similar(self, content_id):
        """Items like the given one, movies and serials mixed; one unpaginated list."""
        result = await self.api('/items/similar', params={'id': content_id})
        if result is None:
            return []
        return [Content(i) for i in result.get('items') or []]

    async def get_media_links(self, media_id):
        """Fresh file links and subtitles of one video or episode, by its media id."""
        return await self.api('/items/media-links', params={'mid': media_id})

    async def get_bookmark_folders(self):
        result = await self.api(f'/bookmarks')
        if result is None:
            return None
        return [Folder(i) for i in result.get('items') or []]

    async def create_bookmark_folder(self, name: str = 'Мои закладки'):
        req = {'title': name}
        return await self.api(f'/bookmarks/create', req, method='POST')

    async def remove_bookmark_folder(self, folder_id):
        """Deletes a folder and the bookmarks in it."""
        await self.api('/bookmarks/remove-folder', {'folder': folder_id}, method='POST')

    async def remove_from_all_bookmarks(self, content_id):
        """Takes an item out of every folder: remove-item without a folder."""
        await self.api('/bookmarks/remove-item', {'item': content_id}, method='POST')

    async def get_content_folders(self, content_id):
        req = {'item': content_id}
        result = await self.api(f'/bookmarks/get-item-folders', req)
        if result is None:
            return None
        return [Folder(i) for i in result.get('folders') or []]

    async def get_bookmark_folder(self, folder_id, page=1):
        result = await self.api(f'/bookmarks/{folder_id}', {'page': page})
        if result is None:
            return None
        try:
            current_page = result['pagination']['current']
            if page > current_page:
                return []
        except:
            pass
        return [Content(i) for i in result.get('items') or []]

    async def get_history(self, page=1):
        result = await self.api(f'/history', {'page': page})
        if result is None:
            return None
        return [Content(i['item'], Media(i['media'], time=i.get('time'))) for i in result.get('history') or []]

    # what /history/clear-for-* takes the id of
    HISTORY_SCOPES = ('media', 'season', 'item')

    async def clear_history(self, scope, id):
        """Takes a video or episode (media), a season or a whole item out of the history."""
        if scope not in self.HISTORY_SCOPES:
            raise ValueError(scope)
        # the id goes in the query string, as the docs show it, not in the body
        await self.api(f'/history/clear-for-{scope}?id={int(id)}', method='POST')

    async def get_watching(self, subscribed=0):
        """Serials with unwatched episodes; subscribed=1 keeps only the ones on the watchlist."""
        result = await self.api(f'/watching/serials', {'subscribed': subscribed})
        if result is None:
            return None
        return [Content(i) for i in result.get('items') or []]

    async def get_watching_movies(self):
        """Movies started but not finished."""
        result = await self.api('/watching/movies')
        if result is None:
            return None
        return [Content(i) for i in result.get('items') or []]

    async def get_tv(self):
        result = await self.api(f'/tv')
        if result is None:
            return None
        return [Channel(i) for i in result.get('channels') or []]

    async def get_collections(self, page, sort=None, title=None):
        params = {'page': page}
        if sort is not None:
            params['sort'] = sort
        if title is not None:
            # a LIKE search on the title, from 3 characters
            params['title'] = title
        result = await self.api('/collections', params=params)
        if result is None:
            return None
        return [Collection(i) for i in result.get('items') or []]

    async def get_single_collection(self, collection_id):
        result = await self.api('/collections/view', params={'id': collection_id})
        if result is None:
            return None
        return [Content(i) for i in result.get('items') or []]

    async def notify(self, device_id):
        await self.api(f'/device/notify', {'title': "KP-MSX", 'hardware': LENNY, 'software': device_id}, method='POST')

    async def toggle_watched(self, content_id, season=None, video=None):
        params = {'id': content_id}
        if season is not None:
            params['season'] = season
        if video is not None:
            params['video'] = video
        await self.api(f'/watching/toggle', params)

    async def mark_time(self, content_id, time, video, season=None):
        """Where playback of a video stopped, in seconds; `video` is the episode number for a serial."""
        params = {'id': content_id, 'video': video, 'time': time}
        if season is not None:
            params['season'] = season
        await self.api('/watching/marktime', params)

    async def toggle_subscription(self, content_id):
        await self.api('/watching/togglewatchlist', {'id': content_id})

    async def toggle_bookmark(self, content_id, folder_id):
        await self.api('/bookmarks/toggle-item', {'item': content_id, 'folder': folder_id}, method='POST')

    async def unlink(self):
        """Detaches the device behind this token from the account; the tokens stop working."""
        await self.api('/device/unlink', method='POST')

    async def get_current_device_id(self):
        data = await self.api('/device/info')
        return data.get('device', {}).get('id')

    FOURK_SETTING = 'support4k'
    HEVC_SETTING = 'supportHevc'
    HDR_SETTING = 'supportHdr'
    MIXED_PLAYLIST_SETTING = 'mixedPlaylist'
    SERVER_LOCATION_SETTING = 'serverLocation'

    async def update_device_setting(self, device_id: int, name: str, value: 'bool | int'):
        await self.api(f'/device/{device_id}/settings', {name: value}, 'POST')

    @staticmethod
    async def get_codes():
        params = {
            'grant_type': 'device_code',
            'client_id': config.KP_CLIENT_ID,
            'client_secret': config.KP_CLIENT_SECRET
        }
        async with http.session() as s:
            response = await http.request(
                lambda: s.post(f'{config.KP_API_DOMAIN}/oauth2/device', params=params),
                idempotent=False
            )
            result = await response.json()
            return result['user_code'], result['code']

    # the only device flow error that means "keep polling"; every other one is final
    AUTHORIZATION_PENDING = 'authorization_pending'

    @staticmethod
    async def check_registration(code):
        """
        Returns the token response, or the error response with its `error` field: the
        caller tells a code still waiting for the user from one that can never succeed.
        """
        params = {
            'grant_type': 'device_token',
            'client_id': config.KP_CLIENT_ID,
            'client_secret': config.KP_CLIENT_SECRET,
            'code': code
        }
        async with http.session() as s:
            response = await http.request(
                lambda: s.post(f'{config.KP_API_DOMAIN}/oauth2/device', params=params),
                idempotent=False
            )
            return await response.json()

    async def refresh_tokens(self):
        params = {
            'grant_type': 'refresh_token',
            'client_id': config.KP_CLIENT_ID,
            'client_secret': config.KP_CLIENT_SECRET,
            'refresh_token': self.refresh
        }
        async with http.session() as s:
            response = await http.request(
                lambda: s.post(f'{config.KP_API_DOMAIN}/oauth2/token', params=params),
                idempotent=False
            )
            result = await response.json()
            if result.get('error') is not None:
                return False

            db = await get_db()
            await db.devices.rotate_tokens(self.token, result['access_token'], result['refresh_token'])
            self.token = result['access_token']
            self.refresh = result['refresh_token']

            return True

    async def get_available_servers(self):
        result = await self.api('/references/server-location')
        return [Reference(i) for i in result.get('items', [])]

