import json
import traceback
from contextlib import asynccontextmanager

import uvicorn
from brotli_asgi import BrotliMiddleware
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, FileResponse, Response
from starlette.staticfiles import StaticFiles

import config
from models.Category import Category
from models.Content import Content
from models.Device import Device
from models.Filters import Filters
from models.KinoPub import KinoPub
from models.Playable import Playable
from models.SubtitleTrack import SubtitleTrack
from util import msx, proxy
from util.db import close_db, get_db
from util.http import http


@asynccontextmanager
async def lifespan(app: FastAPI):
    # fail on a broken database url at boot instead of on the first request
    await get_db()
    if not config.BUNDLED_PLAYER:
        print(f'No player in ./{config.PLAYER_DIR}, playback falls back to {config.PLAYER}')
    yield
    await close_db()
    await http.close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(BrotliMiddleware, minimum_size=1000)

ENDPOINT = '/msx'
# only the device endpoints below ENDPOINT go through the auth middleware, so the static
# pages and the player need no entry here
UNAUTHORIZED = [
    ENDPOINT + '/start.json',
    ENDPOINT + '/proxy'
]


def msx_json(content):
    result = JSONResponse(content)
    result.headers['Access-Control-Allow-Credentials'] = 'true'
    result.headers['Access-Control-Allow-Origin'] = '*'
    return result


def is_server_action(request):
    # MSX sends execute: actions as POST and loads every content, menu and panel with GET
    return request.method == 'POST'


def msx_version(request):
    """The MSX app version from the `v` parameter, as a comparable tuple, or None."""
    try:
        return tuple(int(part) for part in request.query_params.get('v', '').split('.'))
    except ValueError:
        return None


def extract_real_ip(request):
    real_ip = request.headers.get("cf-connecting-ip")
    if real_ip is None:
        real_ip = request.headers.get("x-forwarded-for")
    if real_ip is None:
        real_ip = request.headers.get("x-real-ip")
    return real_ip


@app.middleware('http')
async def auth(request: Request, call_next):
    if request.method == 'OPTIONS':
        return await call_next(request)

    if request.url.path.startswith(ENDPOINT + '/'):
        device_id = request.query_params.get('id')

        if device_id is None and str(request.url.path) not in UNAUTHORIZED:
            return msx_json(msx.error_response(400, 'ID не может быть пустым'))

        if device_id == '{ID}' and str(request.url.path) not in UNAUTHORIZED:
            # a server action expects a response object, a content screen would be an error there
            if is_server_action(request):
                return msx_json(msx.error_response(400, msx.UNSUPPORTED_VERSION_MESSAGE))
            return msx_json(msx.unsupported_version())

        request.state.device = await Device.by_id(device_id)
        if request.state.device is None and device_id is not None:
            request.state.device = await Device.create(device_id)
        if request.state.device is not None and request.state.device.user_agent is None and (ua := request.headers.get('user-agent')) is not None:
            await request.state.device.update_user_agent(ua)
        if request.state.device is not None:
            request.state.device.settings.client_version = msx_version(request)

        try:
            real_ip = extract_real_ip(request)
            if real_ip is not None and request.state.device is not None:
                request.state.device.set_real_ip(real_ip)
        except Exception as ex:
            pass

    try:
        result = await call_next(request)
    except Exception as e:
        traceback.print_exc()
        if is_server_action(request):
            return msx_json(msx.error_response(500, msx.LOAD_ERROR_MESSAGE))
        return msx_json(msx.handle_exception())
    return result

# Static files

@app.get('/')
async def index(request: Request):
    return FileResponse('pages/index.html')

@app.get('/subtitleShifter')
async def subtitle_shifter(request: Request):
    return FileResponse('pages/subtitle_shifter.html')

@app.get('/paging.html')
async def paging_html(request: Request):
    return FileResponse('pages/paging.html')

@app.get('/paging.js')
async def paging_js(request: Request):
    return FileResponse('pages/paging.js')

@app.get(ENDPOINT + '/start.json')
async def start(request: Request):
    return msx.start()

# General endpoints

@app.get(ENDPOINT + '/menu')
async def menu(request: Request):
    if not request.state.device.registered():
        return msx.unregistered_menu()

    categories = await request.state.device.kp.get_content_categories()
    if categories is None:
        await request.state.device.delete()
        return msx.unregistered_menu()
    categories += Category.static_categories()
    for category in categories:
        if category.id in request.state.device.settings.menu_blacklist:
            category.blacklisted = True
    user = await request.state.device.kp.get_user()
    return msx.registered_menu(categories, user=user)


@app.get(ENDPOINT + '/registration')
async def registration(request: Request):
    if request.state.device.registered():
        return msx.already_registered()
    else:
        user_code, device_code = await KinoPub.get_codes()
        await request.state.device.update_code(device_code)
        return msx.registration(user_code)


@app.post(ENDPOINT + '/check_registration')
async def check_registration(request: Request):
    silent = request.query_params.get('silent') == 'true'
    result = await KinoPub.check_registration(request.state.device.code)
    error = result.get('error')
    if error == KinoPub.AUTHORIZATION_PENDING:
        return msx.delay_registration_check() if silent else msx.code_not_entered()
    if error is not None:
        # an expired or rejected code never turns into tokens: reloading the registration
        # screen asks the api for a new one
        return msx.registration_expired(silent)
    await request.state.device.update_tokens(result['access_token'], result['refresh_token'])
    await request.state.device.notify()
    return msx.restart()


@app.get(ENDPOINT + '/category')
async def category(request: Request):
    page = int(request.query_params.get('page'))
    cat = request.query_params.get('category')
    # fresh, hot or popular: lists of their own that take no filters
    extra = request.query_params.get('extra')
    filters = Filters.from_query(request.query_params)
    kp = request.state.device.kp

    result = await kp.get_content(
        category=cat, page=page, extra=extra, genre=filters.get('genre'), sort=filters.get('sort'),
        country=filters.get('country'), year=filters.get('year')
    )

    headline = None
    # the paging plugin takes everything but the items from the first page only
    if page == 1 and filters.any():
        labels = await filter_labels(kp, cat, filters)
        headline = ' · '.join(labels[field] for field in Filters.FIELDS if field in labels)

    return msx.content(result, cat, page, extra=extra, device_settings=request.state.device.settings,
                       headline=headline, filters=filters)


async def filter_labels(kp: KinoPub, category, filters: Filters) -> dict:
    """The filters' values as the user reads them, looking up only the lists needed."""
    genres = await kp.get_genre_list(category) if filters.get('genre') else None
    countries = await kp.get_countries() if filters.get('country') else None
    return filters.labels(genres=genres, countries=countries)


@app.get(ENDPOINT + '/filters')
async def filters_panel(request: Request):
    category = request.query_params.get('category')
    if not category:
        return msx.nothing_found('Фильтры есть только у разделов каталога.')
    filters = Filters.from_query(request.query_params)
    labels = await filter_labels(request.state.device.kp, category, filters)
    return msx.filters_panel(category, filters, labels)


@app.get(ENDPOINT + '/filters/{field}')
async def filter_values_panel(request: Request, field: str):
    category = request.query_params.get('category')
    if not category or field not in Filters.FIELDS:
        return msx.nothing_found('Такого фильтра нет.')
    filters = Filters.from_query(request.query_params)
    kp = request.state.device.kp

    if field == 'sort':
        options = Filters.SORTS
    elif field == 'year':
        options = Filters.years()
    elif field == 'genre':
        options = [(str(g['id']), g['title']) for g in await kp.get_genre_list(category) or []]
    else:
        options = [(str(c['id']), c['title']) for c in Filters.ordered_countries(await kp.get_countries() or [])]

    return msx.filter_values_panel(category, filters, field, options)


@app.get(ENDPOINT + '/genres')
async def genres(request: Request):
    cat = request.query_params.get('category')
    result = await request.state.device.kp.get_genres(category=cat)
    result = msx.genre_folders(cat, result)
    return result


@app.get(ENDPOINT + '/bookmarks')
async def bookmarks(request: Request):
    result = await request.state.device.kp.get_bookmark_folders()

    if len(result) == 0:
        await request.state.device.kp.create_bookmark_folder()
        result = await request.state.device.kp.get_bookmark_folders()

    result = msx.bookmark_folders(result)
    return result


@app.get(ENDPOINT + '/bookmarks/create')
async def bookmarks_create(request: Request):
    # called by the input plugin, which runs an `action` answer
    title = ' '.join((request.query_params.get('title') or '').split())
    if not title:
        return {'action': 'warn:Введите название папки'}
    if len(title) > msx.FOLDER_TITLE_MAX:
        return {'action': f'warn:Название длиннее {msx.FOLDER_TITLE_MAX} символов'}
    try:
        await request.state.device.kp.create_bookmark_folder(title)
    except Exception:
        traceback.print_exc()
        return {'action': f'error:{msx.LOAD_ERROR_TITLE}'}
    return msx.folder_created(title)


@app.get(ENDPOINT + '/bookmarks/remove/confirm')
async def bookmarks_remove_confirm(request: Request):
    return msx.folder_remove_confirmation(request.query_params.get('folder'), request.query_params.get('title'))


@app.post(ENDPOINT + '/bookmarks/remove')
async def bookmarks_remove(request: Request):
    folder = request.query_params.get('folder')
    if not folder:
        return msx.error_response(400, 'Не указана папка.')
    await request.state.device.kp.remove_bookmark_folder(int(folder))
    return msx.folder_removed()


@app.post(ENDPOINT + '/content/bookmarks/clear')
async def content_bookmarks_clear(request: Request):
    await request.state.device.kp.remove_from_all_bookmarks(request.query_params.get('content_id'))
    return msx.removed_from_all_folders()


@app.get(ENDPOINT + '/tv')
async def tv(request: Request):
    result = await request.state.device.kp.get_tv()

    result = msx.tv_channels(
        result,
        device_settings=request.state.device.settings
    )
    return result


@app.get(ENDPOINT + '/folder')
async def folder(request: Request):
    page = int(request.query_params.get('page'))
    f = request.query_params.get('folder')
    result = await request.state.device.kp.get_bookmark_folder(f, page=page)
    result = msx.content(result, "folder", page, extra="wtf", device_settings=request.state.device.settings)
    return result


@app.get(ENDPOINT + '/content')
async def content(request: Request):
    result = await request.state.device.kp.get_single_content(request.query_params.get('content_id'))

    if result is None:
        return msx.does_not_exist()

    #return result.to_msx_panel(
    return result.to_msx_content(
        device_settings=request.state.device.settings
    )


@app.get(ENDPOINT + '/similar')
async def similar(request: Request):
    title = request.query_params.get('title')
    headline = f'Похожие на «{title}»' if title else 'Похожие'
    result = await request.state.device.kp.get_similar(request.query_params.get('content_id'))
    if not result:
        return msx.nothing_found('Для этого фильма Kinopub не знает похожих.', headline=headline)
    return msx.content(result, None, 1, device_settings=request.state.device.settings, headline=headline)


@app.get(ENDPOINT + '/multivideo')
async def content_multivideo(request: Request):
    result = await request.state.device.kp.get_single_content(request.query_params.get('content_id'))
    return result.to_multivideo_msx_panel(
        device_settings=request.state.device.settings
    )


@app.get(ENDPOINT + '/content/bookmarks')
async def content_bookmarks(request: Request):
    result = await request.state.device.kp.get_single_content(request.query_params.get('content_id'))

    content_folders = await request.state.device.kp.get_content_folders(request.query_params.get('content_id'))
    result.update_bookmarks(content_folders)

    folders = await request.state.device.kp.get_bookmark_folders()

    if len(folders) == 0:
        await request.state.device.kp.create_bookmark_folder()
        folders = await request.state.device.kp.get_bookmark_folders()

    return result.to_bookmarks_msx_panel(folders)


@app.get(ENDPOINT + '/seasons')
async def seasons(request: Request):
    result = await request.state.device.kp.get_single_content(request.query_params.get('content_id'))
    panel = result.to_seasons_msx_panel()
    return panel


@app.get(ENDPOINT + '/episodes')
async def episodes(request: Request):
    result = await request.state.device.kp.get_single_content(request.query_params.get('content_id'))
    return result.to_episodes_msx_panel(
        int(request.query_params.get('season')),
        device_settings=request.state.device.settings
    )


@app.get(ENDPOINT + '/search')
async def search(request: Request):
    kp = request.state.device.kp
    query = (request.query_params.get('q') or '').strip()
    try:
        result = await kp.search(query) if query else []
        # sectioned=1 is documented to group by type, but the live api ignores it
        types = await kp.get_type_list()
    except Exception:
        traceback.print_exc()
        return msx.input_error()
    return msx.search_results(result, types, device_settings=request.state.device.settings)


@app.get(ENDPOINT + '/search/content')
async def search_content(request: Request):
    page = int(request.query_params.get('page'))
    result = await request.state.device.kp.search(request.query_params.get('q'), page=page, field=request.query_params.get('field'))
    result = msx.content(result, "search", page, extra=False, device_settings=request.state.device.settings)
    return result


@app.get(ENDPOINT + '/history')
async def history(request: Request):
    page = int(request.query_params.get('page'))
    result = await request.state.device.kp.get_history(page=page)
    result = msx.content(result, "history", page, extra="wtf", device_settings=request.state.device.settings)
    return result


@app.post(ENDPOINT + '/history/remove')
async def history_remove(request: Request):
    params = request.query_params
    scope = params.get('scope')
    kp = request.state.device.kp

    if scope == 'media':
        target = params.get('media_id')
    elif scope == 'item':
        target = params.get('content_id')
    elif scope == 'season':
        # the history knows the season's number, the api wants its id
        content = await kp.get_single_content(params.get('content_id'), nolinks=True)
        number = params.get('season')
        season = next((s for s in (content.seasons or []) if str(s.n) == number), None) if content else None
        target = season.id if season is not None else None
    else:
        target = None

    if target is None:
        return msx.error_response(400, 'Не удалось понять, что убрать из истории.')

    await kp.clear_history(scope, target)
    return msx.history_removed()


@app.get(ENDPOINT + '/watching')
async def watching(request: Request):
    kind = request.query_params.get('kind')
    if kind not in msx.WATCHING_KINDS:
        kind = 'subscribed'

    kp = request.state.device.kp
    if kind == 'movies':
        result = await kp.get_watching_movies()
    else:
        result = await kp.get_watching(subscribed=1 if kind == 'subscribed' else 0)
    return msx.watching(result or [], kind, device_settings=request.state.device.settings)


@app.get(ENDPOINT + '/collections')
async def collections(request: Request):
    page = int(request.query_params.get('page'))
    sort = request.query_params.get('sort')
    result = await request.state.device.kp.get_collections(page=page, sort=sort)
    result = msx.collections(result, page=page, sort=sort, device_settings=request.state.device.settings)
    return result


@app.get(ENDPOINT + '/collections/search')
async def collections_search(request: Request):
    title = (request.query_params.get('title') or '').strip()
    try:
        result = await request.state.device.kp.get_collections(page=1, title=title) if title else []
    except Exception:
        traceback.print_exc()
        return msx.input_error()
    return msx.collection_search_results(result or [], device_settings=request.state.device.settings)


@app.get(ENDPOINT + '/collection')
async def single_collection(request: Request):
    collection_id = request.query_params.get('collection_id')
    result = await request.state.device.kp.get_single_collection(collection_id)
    result = msx.content(result, "collection", 0, extra='wtf', device_settings=request.state.device.settings)
    return result


@app.post(ENDPOINT + '/play')
async def play(request: Request):
    content_id = request.query_params.get('content_id')
    season = request.query_params.get('season')
    episode = request.query_params.get('episode')
    video = request.query_params.get('video')
    # only the watched state is needed, not the links
    result = await request.state.device.kp.get_single_content(content_id, nolinks=True)
    if result is None:
        return msx.empty_response()

    # actions rendered before videos carried their number have none, find_playable only
    # takes that for the first video when there is no other
    playable = result.find_playable(video=video, season=season, episode=episode)

    # /watching/toggle flips the state, so it is only called for something not yet watched
    if playable is not None and not playable.watched:
        if season is not None and episode is not None:
            await request.state.device.kp.toggle_watched(content_id, season=season, video=playable.n)
        else:
            await request.state.device.kp.toggle_watched(content_id, video=playable.n)

    return msx.empty_response()


@app.api_route(ENDPOINT + '/resolve', methods=['GET', 'POST'])
async def resolve(request: Request):
    # MSX reads `url` or `error` from a resolve response, the error screen the auth
    # middleware renders for a failed GET would mean nothing to it
    try:
        return await resolve_video(request)
    except Exception:
        traceback.print_exc()
        return msx.resolve_error(msx.LOAD_ERROR_MESSAGE)


async def resolve_video(request: Request):
    params = request.query_params
    kp = request.state.device.kp

    # the item only tells which media is meant, the links come from media-links
    result = await kp.get_single_content(params.get('content_id'), nolinks=True)
    if result is None:
        return msx.resolve_error('Этот контент сейчас недоступен')

    playable = result.find_playable(
        video=params.get('video'), season=params.get('season'), episode=params.get('episode')
    )
    if playable is None or playable.media_id is None:
        return msx.resolve_error('Почему-то нет видео')

    links = await kp.get_media_links(playable.media_id) or {}
    url = Playable.pick_file_url(links.get('files') or [])
    if url is None:
        return msx.resolve_error('Почему-то нет видео')

    subtitles = [SubtitleTrack(s) for s in links.get('subtitles') or []]
    return msx.resolved_video(url, device_settings=request.state.device.settings, subtitles=subtitles,
                              resume_position=playable.resume_position())


MIN_MARKED_POSITION = 10


@app.post(ENDPOINT + '/marktime')
async def marktime(request: Request):
    """
    Where playback stopped, sent by the position sync triggers. MSX posts JSON under a
    form content type, and execute:service:video: puts the position in video.data.
    """
    params = request.query_params
    try:
        body = json.loads(await request.body() or b'null')
    except ValueError:
        body = None

    position = None
    if isinstance(body, dict) and isinstance(video_info := body.get('video'), dict):
        position = playback_position(video_info)

    # a serial's episode is the api's video number within the season
    video = params.get('episode') or params.get('video')
    # leaving within the first seconds is not worth a position, and would overwrite a real
    # one from another device with next to zero
    if position is None or position < MIN_MARKED_POSITION or video is None:
        return msx.empty_response()

    await request.state.device.kp.mark_time(
        params.get('content_id'), time=int(position), video=video, season=params.get('season')
    )
    return msx.empty_response()


def playback_position(video_info: dict):
    """
    Seconds into the video from the info execute:service:video: attaches. By the time the
    stop trigger fires, which is how leaving the player ends, the player has already
    reset its data to position and duration 0; MSX's own resume record still holds the
    last position then, as a share of the duration.
    """
    data = video_info.get('data') or {}
    if data.get('position'):
        return data['position']

    resume = video_info.get('resume') or {}
    if resume.get('duration') and resume.get('progress') is not None and resume['progress'] >= 0:
        return resume['progress'] * resume['duration']
    return None


@app.post(ENDPOINT + '/toggle_subscription')
async def toggle_subscription(request: Request):
    content_id = request.query_params.get('content_id')
    await request.state.device.kp.toggle_subscription(content_id)
    result = await request.state.device.kp.get_single_content(content_id)
    return msx.update_content(Content.SUBSCRIPTION_BUTTON_ID, result.to_subscription_button())


@app.post(ENDPOINT + '/toggle_bookmark')
async def toggle_bookmark(request: Request):
    content_id = request.query_params.get('content_id')
    folder_id = int(request.query_params.get('folder_id'))
    await request.state.device.kp.toggle_bookmark(content_id, folder_id)
    result = await request.state.device.kp.get_single_content(content_id)

    content_folders = await request.state.device.kp.get_content_folders(request.query_params.get('content_id'))
    result.update_bookmarks(content_folders)

    upd = result.to_bookmark_stamp(folder_id)
    return msx.update_panel(str(folder_id), upd)

# Settings


@app.get(ENDPOINT + '/settings/screen')
async def settings_screen(request: Request):
    return msx.settings_screen(screen=True)


@app.get(ENDPOINT + '/settings')
async def settings(request: Request):
    user = await request.state.device.kp.get_user()
    return msx.settings_menu(request.state.device.settings, user=user)


@app.get(ENDPOINT + '/settings/menu_entries')
async def menu_entries(request: Request):
    categories = await request.state.device.kp.get_content_categories()
    categories += Category.static_categories()
    for category in categories:
        if category.id in request.state.device.settings.menu_blacklist:
            category.blacklisted = True

    entry = msx.menu_entries_settings_panel(categories)
    return entry

@app.get(ENDPOINT + '/settings/posters')
async def settings_posters(request: Request):
    results = await request.state.device.kp.get_content()
    entry = msx.poster_settings_panel([result.poster for result in results])
    return entry

@app.post(ENDPOINT + '/settings/toggle/{setting}')
async def settings_toggle_proxy(request: Request, setting: str):
    match setting:
        case msx.FOURK_ID:
            await request.state.device.toggle_4k()
            return msx.update_panel(msx.FOURK_ID, msx.stamp(request.state.device.settings.fourk))
        case msx.HDR_ID:
            await request.state.device.toggle_hdr()
            return msx.update_panel(msx.HDR_ID, msx.stamp(request.state.device.settings.hdr))
        case msx.HEVC_ID:
            await request.state.device.toggle_hevc()
            return msx.update_panel(msx.HEVC_ID, msx.stamp(request.state.device.settings.hevc))
        case msx.MIXED_PLAYLIST_ID:
            await request.state.device.toggle_mixed_playlist()
            return msx.update_panel(msx.MIXED_PLAYLIST_ID, msx.stamp(request.state.device.settings.mixed_playlist))
        case msx.SERVER_ID:
            new_label = await request.state.device.toggle_server()
            return msx.update_panel(msx.SERVER_ID, msx.label(new_label))
        case msx.PROXY_ID:
            await request.state.device.toggle_proxy()
            return msx.update_panel(msx.PROXY_ID, msx.stamp(request.state.device.settings.proxy))
        case msx.ALTERNATIVE_PLAYER_ID:
            await request.state.device.toggle_alternative_player()
            return msx.update_panel(msx.ALTERNATIVE_PLAYER_ID, msx.stamp(request.state.device.settings.alternative_player))
        case _:
            return msx.empty_response()


@app.post(ENDPOINT + '/settings/toggle_menu_entry/{menu_entry}')
async def toggle_menu_entry(request: Request, menu_entry :str):
    current_state = await request.state.device.toggle_menu_entry(menu_entry)
    update = msx.update_panel(menu_entry, msx.stamp(current_state))
    return update


@app.post(ENDPOINT + '/settings/poster/set/{poster_size}/{poster_proxy}')
async def set_poster_settings(request: Request, poster_size :str, poster_proxy: str):
    await request.state.device.set_poster_settings(poster_size, poster_proxy)
    update = msx.restart()
    return update


@app.post(ENDPOINT + '/settings/reset_menu')
async def reset_menu(request: Request):
    await request.state.device.reset_menu()
    return msx.restart()

# Logout


@app.get(ENDPOINT + '/logout/confirm')
async def logout_confirm(request: Request):
    user = await request.state.device.kp.get_user() if request.state.device.registered() else None
    return msx.logout_confirmation(user)


@app.post(ENDPOINT + '/logout')
async def logout(request: Request):
    device = request.state.device
    if device.registered():
        try:
            await device.kp.unlink()
        except Exception:
            # the tokens go anyway: a device left on the account only counts against its
            # device limit, while keeping them would leave the user unable to log out
            traceback.print_exc()
    await device.delete()
    # restarting loads the menu, which finds no tokens and offers registration
    return msx.restart()


# Errors

@app.get(ENDPOINT + '/error')
async def error_page(request: Request):
    return msx.handle_exception(error_page=True)

@app.get(ENDPOINT + '/too_old')
async def too_old(request: Request):
    return msx.unsupported_version()

# Proxy

@app.get(ENDPOINT + '/proxy')
async def proxy_req(request: Request):
    url = request.query_params.get('url')
    try:
        await proxy.check_url(url)
        real_ip = extract_real_ip(request)
        code, content_type, contents = await proxy.get(url, real_ip=real_ip)
    except:
        return Response(status_code=403)
    return Response(contents, code, media_type=content_type)


# Player

# a checkout without submodules has nothing to serve here, and StaticFiles would refuse
# to mount a missing directory; config then points PLAYER at the hosted copy instead
if config.BUNDLED_PLAYER:
    app.mount('/player', StaticFiles(directory=config.PLAYER_DIR), name='player')


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=int(config.PORT))
