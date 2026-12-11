from urllib.parse import urlencode
import config
from config import ALTERNATIVE_PLAYER
from util.proxy import make_proxy_url

# Models import this module to render themselves, so nothing from models may be
# imported here at module level: annotations stay quoted and the few models this
# module needs are imported inside the functions that use them.

LENNY =  "¯\\_(ツ)_/¯"
SAD_LENNY = "(◡︵◡)"


def format_action(path: str, params: dict = None, interaction: str = None, options: str = None, module: str = None):
    if params is None:
        params = {}
    params.update({'id': '{ID}'})

    if path.startswith('/'):
        data = f'{config.MSX_HOST}{path}'
    else:
        data = path

    data = data + '?' + urlencode(params, safe='{}')

    if interaction:

        if interaction.startswith('/'):
            interaction = f'{config.MSX_HOST}{interaction}'

        data = 'request:interaction:' + data
        if options:
            data = data + '|' + options
        data = data + '@' + interaction

    if module:
        data = module + ':' + data

    return data


def start():
    return {
        'name': 'kino.watch',
        'version': '6.6.6',
        'parameter': format_action('/msx/menu', module='menu'),
        'welcome': 'none',
        'launcher': {
            "parameter": format_action('/msx/menu', module='menu'),
            "icon": "movie-filter",
            # no color: "none" is not one, and without it the tile takes the documented
            # default, msx-black-soft
            "image": "none"
        }
    }


def unregistered_menu():
    return {
        "reuse": False,
        "cache": False,
        "restore": False,
        "headline": "kino.watch",
        "menu": [
            {
                "icon": "vpn-key",
                "label": "Регистрация",
                "data": format_action('/msx/registration')
            }
        ],
    }


def registered_menu(categories: 'List[Category]', user: 'User' = None):
    menu = [category.to_msx() for category in categories or [] if not category.blacklisted]
    if len(menu) == 0:
        menu = [sad_screen()]
    entry = {
        "reuse": False,
        "cache": False,
        "restore": False,
        # refocus caches the focused item under the flag and is ignored without one; with
        # menu item ids (Category.to_msx) it finds the item again even if the menu changed
        "flag": "main_menu",
        "refocus": 1,
        "headline": "kino.watch",
        "options": settings_screen(),
        "menu": menu,
    }
    if user is not None:
        # shown on every content screen that has no extension of its own (MSX 0.1.82)
        entry['extension'] = user.to_menu_extension()
    return entry


def sad_screen():
    return {
        "type": "default",
        "label": SAD_LENNY,
        "data": {
            "type": "pages",
            "headline": SAD_LENNY,
            "pages": [
                {
                    "items": [
                        {
                            "type": "space",
                            "layout": "0,0,6,2",
                            "title": 'Вот так вот',
                            "titleFooter": 'Вы выключили все разделы меню, поэтому теперь здесь ничего нет.'
                        },
                        {
                            "type": "button",
                            "layout": "0,2,6,1",
                            "label": "Вернуть назад",
                            "action": format_action('/msx/settings/reset_menu', module='execute')
                        }
                    ],
                }
            ]
        }
    }


def does_not_exist():
    return nothing_found(
        'Этот контент сейчас недоступен. Возможно, он когда-то снова появится и будет доступен, но никто не знает, когда.'
    )


def nothing_found(text, headline=SAD_LENNY):
    # a page needs a selectable item to be shown at all, hence the back button
    return {
        "type": "pages",
        "headline": headline,
        "pages": [
            {
                "items": [
                    {
                        "type": "space",
                        "layout": "0,0,6,2",
                        "title": 'Ничего не нашлось',
                        "titleFooter": text
                    },
                    {
                        "type": "button",
                        "layout": "0,2,6,1",
                        "label": "Вернуться назад",
                        "action": 'back'
                    }
                ],
            }
        ]
    }



def already_registered():
    return {
        "type": "list",
        "headline": "Регистрация",
        "template": {
            "type": "separate",
            "layout": "0,0,2,4",
            "color": "msx-glass",
            "title": "Title",
        },
        "items": [{
            "title": "Уже зарегистрирован"
        }]
    }


REGISTRATION_CHECK_PERIOD = 30


def registration(user_code):
    return {
        "type": "pages",
        "headline": "Регистрация",
        'ready': {'action': f'delay:btn:{REGISTRATION_CHECK_PERIOD}:{format_action("/msx/check_registration", params={"silent": "true"}, module="execute")}'},
        "pages": [
            {
                "items": [
                    {
                        "type": "space",
                        "layout": "0,0,7,2",
                        "title": 'Что это',
                        "titleFooter": 'Это неофициальный киновотч для Media Station X. Не обращайтесь в поддержку по вопросам, связанным с этим приложением. При возникновении проблем с запуском видео или постерами откройте настройки приложения (кнопка "меню" или синяя цветная на пульте) и ознакомьтесь с пунктами.'
                    },
                    {
                        "type": "space",
                        "layout": "0,2,7,2",
                        "title": user_code,
                        "titleFooter": 'Используйте этот код для добавления устройства на kino.watch или зеркале, после ввода кода нажмите кнопку "Я ввел код".'
                    }, {
                        "type": "button",
                        "layout": "0,4,7,1",
                        "label": "Я ввёл код",
                        "action": format_action('/msx/check_registration', module='execute')
                    }
                ]
            }
        ]
    }


def code_not_entered():
    return {
        'response': {
            'status': 200,
            'data': {'action': 'warn:Код не введён. Если прошло больше 5 минут, перезапустите приложение для получения нового кода.'}
        }
    }

def registration_expired(silent=False):
    action = 'reload:content'
    if not silent:
        action = '[reload:content|warn:Код больше не действует. На экране новый код, введите его.]'
    return {
        'response': {
            'status': 200,
            'data': {'action': action}
        }
    }


def history_removed():
    # cleanup closes the options panel, reload:content shows the history without the entry
    return {
        'response': {
            'status': 200,
            'data': {'action': '[cleanup|reload:content|success:Убрано из истории]'}
        }
    }


def delay_registration_check():
    return {
        'response': {
            'status': 200,
            'data': {'action': f'delay:btn:{REGISTRATION_CHECK_PERIOD}:{format_action("/msx/check_registration", params={"silent": "true"}, module="execute")}'}
        }
    }


def restart():
    return {
        'response': {
            'status': 200,
            'data': {'action': 'reload'}
        }
    }


def category_list_action(category, filters: 'Filters' = None):
    """Opens a category list, paged by our paging plugin, with the given filters."""
    params = {'category': category, 'page': '{PAGE}'}
    if filters is not None:
        params.update(filters.params())
    return format_action('/msx/category', params=params, interaction='/paging.html', module='content')


def filters_button(category, filters: 'Filters' = None):
    count = len(filters.values) if filters is not None else 0
    return {
        'type': 'button',
        'layout': '9,0,3,1',
        'label': f'Фильтры · {count}' if count else 'Фильтры',
        'action': filters_action(category, filters),
    }


def filters_action(category, filters: 'Filters' = None, field: str = None):
    """The filters panel, or with a field the panel choosing its value."""
    params = {'category': category}
    if filters is not None:
        params.update(filters.params())
    path = '/msx/filters' if field is None else f'/msx/filters/{field}'
    return format_action(path, params=params, module='panel')


def filters_panel(category, filters: 'Filters', labels: dict):
    from models.Filters import Filters
    items = [{
        'label': Filters.TITLES[field],
        'extensionLabel': labels.get(field) or Filters.ANY[field],
        'action': filters_action(category, filters, field),
    } for field in Filters.FIELDS]

    if filters.any():
        items.append({
            'label': 'Сбросить фильтры',
            'icon': 'clear',
            'action': category_list_action(category),
        })

    return {
        'headline': 'Фильтры',
        'template': {
            'enumerate': False,
            'type': 'control',
            'layout': '0,0,8,1',
        },
        'items': items,
    }


def filter_values_panel(category, filters: 'Filters', field: str, options: list[tuple[str, str]]):
    """
    Every value of one filter; choosing one opens the list with it at once. The sort has
    a default order instead of an "any".
    """
    from models.Filters import Filters
    current = filters.get(field)

    choices = [] if field == 'sort' else [(None, Filters.ANY[field])]
    choices += options

    items = []
    for value, label in choices:
        item = {
            'label': label,
            'action': category_list_action(category, filters.with_value(field, value)),
        }
        chosen = str(value) == str(current) if value is not None else current is None
        if field == 'sort' and current is None:
            chosen = value == Filters.SORTS[0][0]
        item.update(stamp(chosen))
        if chosen:
            item['focus'] = True
        items.append(item)

    return {
        'type': 'list',
        'headline': Filters.TITLES[field],
        'template': {
            'enumerate': False,
            'type': 'control',
            'layout': '0,0,4,1',
        },
        'items': items,
    }


def content(entries, category, page, extra=None, decompress=None, device_settings: 'DeviceSettings' = None,
            headline=None, filters: 'Filters' = None):
    resp = {
        "type": "list",
        "template": {
            "type": "separate",
            "layout": "0,0,2,4",
            "color": "msx-glass",
            "title": "Title"
        },
        "items": []
    }

    if decompress is not None:
        resp['template']['decompress'] = decompress

    if headline is not None:
        resp['headline'] = headline

    if page == 1 and category is not None and extra is None:
        from models.CategoryExtra import CategoryExtra
        resp['header'] = {
            "items": [i.to_msx(category) for i in CategoryExtra.static_extras()] + [filters_button(category, filters)]
        }
    for entry in entries:
        resp['items'].append(entry.to_msx(device_settings=device_settings))

    return resp


def search_results(entries: list['Content'], types: list[dict] = None, device_settings: 'DeviceSettings' = None) -> dict:
    """
    Search results for the input plugin, grouped by type, each group opening with a
    page headed by the type's name. The plugin shows them on its compressed 16x8 grid
    and takes over `hint` and `inserts`, but no header. Inserts and break need MSX
    0.1.156; older clients ignore both and still get the results grouped.
    """
    order = [t['id'] for t in types or []]
    titles = {t['id']: t['title'] for t in types or []}
    # a stable sort keeps the api's relevance order within each type
    entries = sorted(entries, key=lambda e: order.index(e.type) if e.type in order else len(order))

    resp = content(entries, None, 1, decompress=False, device_settings=device_settings)
    resp['hint'] = f'Найдено: {len(entries)}' if entries else 'Ничего не нашлось'

    present = list(dict.fromkeys(e.type for e in entries))
    if len(present) < 2:
        return resp

    first_of_type = {}
    for i, entry in enumerate(entries):
        first_of_type.setdefault(entry.type, i)
    for entry_type, i in first_of_type.items():
        resp['items'][i]['break'] = f'context:{entry_type}'

    resp['inserts'] = [{
        'position': f'context:{entry_type}',
        # the rest of the page takes the first row of the group's posters
        'area': '0,1,16,7',
        'items': [{
            'type': 'space',
            'layout': '0,0,16,1',
            'title': titles.get(entry_type) or entry_type,
            'centration': 'title',
            'color': 'transparent',
        }],
    } for entry_type in present]
    return resp


def input_error():
    """
    A failure answered to the input plugin. It reads results as template and items,
    and anything else, the error screen included, makes it report invalid result data.
    """
    return {
        'template': {'type': 'separate', 'layout': '0,0,2,4', 'color': 'msx-glass', 'decompress': False},
        'items': [],
        'hint': LOAD_ERROR_TITLE,
    }


def collection_search_results(entries: list['Collection'], device_settings: 'DeviceSettings' = None) -> dict:
    """Collections found by title, for the input plugin."""
    resp = collections(entries, page=1, device_settings=device_settings)
    # the input plugin shows no header, and the sorts make no sense for search results
    resp.pop('header', None)
    resp['template']['decompress'] = False
    resp['hint'] = f'Найдено: {len(entries)}' if entries else 'Подборок не нашлось'
    return resp


WATCHING_KINDS = {
    # kind: (button label, what an empty list says)
    'subscribed': ('Подписки', 'Нет сериалов с подпиской и новыми сериями.'),
    'serials': ('Все сериалы', 'Нет сериалов с непросмотренными сериями.'),
    'movies': ('Фильмы', 'Нет начатых и недосмотренных фильмов.'),
}


def watching(entries, kind, device_settings: 'DeviceSettings' = None) -> dict:
    """The «Я смотрю» list, with a header switching between its kinds."""
    resp = content(entries, None, 1, device_settings=device_settings)

    header = []
    for i, (key, (label, _)) in enumerate(WATCHING_KINDS.items()):
        button = {
            'type': 'button',
            'layout': f'{i * 4},0,4,1',
            'label': label,
            'action': format_action('/msx/watching', params={'kind': key}, module='content'),
        }
        if key == kind:
            button.update(stamp(True))
        header.append(button)
    resp['header'] = {'items': header}

    if not resp['items']:
        # an empty templated list would leave nothing to say why it is empty
        resp['items'].append({
            'title': WATCHING_KINDS[kind][1],
            'truncation': 'title',
            'action': '[]',
        })
    return resp


def collections(entries, page=1, sort=None, device_settings: 'DeviceSettings' = None) -> dict:
    resp = {
        "type": "list",
        "template": {
            "type": "separate",
            "layout": "0,0,3,6",
            "color": "msx-glass",
            "title": "Title"
        },
        "items": []
    }

    if page == 1 and sort is None:
        from models.CategoryExtra import CategoryExtra
        resp['header'] = {
            "items": [i.to_msx(None) for i in CategoryExtra.static__collection_extras()]
        }

    for entry in entries:
        resp['items'].append(entry.to_msx(device_settings=device_settings))

    return resp


def bookmark_folders(result):
    return {
        "type": "list",
        "headline": "Закладки",
        # built anew whenever it shows, so that coming back from creating a folder
        # or from a folder's changed contents shows the current state
        "reuse": False,
        "cache": False,
        "header": {
            "items": [{
                "type": "button",
                "layout": "0,0,4,1",
                "label": "{ico:create-new-folder} Новая папка",
                "action": format_action('/msx/bookmarks/create', params={'title': '{INPUT}'},
                                        interaction='http://msx.benzac.de/interaction/input.html',
                                        options='default|ru|Название новой папки', module='content'),
            }]
        },
        "template": {
            "type": "separate",
            "layout": "0,0,4,1",
            "color": "msx-glass",
        },
        "items": [i.to_msx() for i in result]
    }


FOLDER_TITLE_MAX = 50


def plain_text(text: str) -> str:
    """
    Typed text made safe inside an action: in a [...|...] multi-action a | needs the
    {pipe} keyword, and braces would open inline expressions.
    """
    return text.replace('{', '(').replace('}', ')').replace('|', '{pipe}')


def folder_created(title):
    # the input plugin runs an `action` answer; back leaves it for the folder list
    return {'action': f'[back|success:Папка «{plain_text(title)}» создана]'}


def folder_remove_confirmation(folder_id, title):
    return {
        "headline": "Удаление папки",
        "pages": [{
            "items": [
                {
                    "type": "space",
                    "layout": "0,0,8,3",
                    "title": f'Удалить папку «{title}»?' if title else 'Удалить папку?',
                    "titleFooter": 'Закладки в ней пропадут. Фильмы из других папок останутся на месте.'
                },
                {
                    "type": "button",
                    "layout": "0,3,4,1",
                    "label": "Отмена",
                    "focus": True,
                    "action": "back"
                },
                {
                    "type": "button",
                    "layout": "4,3,4,1",
                    "label": "{ico:msx-red:delete-outline} Удалить",
                    "action": format_action('/msx/bookmarks/remove', params={'folder': folder_id}, module='execute')
                }
            ]
        }]
    }


def folder_removed():
    return {
        'response': {
            'status': 200,
            'data': {'action': '[cleanup|reload:content|success:Папка удалена]'}
        }
    }


def removed_from_all_folders():
    # the panel lists the folders with their marks, reloading it clears them all
    return {
        'response': {
            'status': 200,
            'data': {'action': '[reload:panel|success:Убрано из всех папок]'}
        }
    }


def genre_folders(category, result):
    return {
        "type": "list",
        "headline": "Жанры",
        "template": {
            "type": "separate",
            "layout": "0,0,4,1",
            "color": "msx-glass",
        },
        "items": [i.to_msx(category) for i in result]
    }


def update_panel(content_id, value):
    return {
        'response': {
            'status': 200,
            'data': {
                'action': f'update:panel:{content_id}',
                'data': value
            }
        }
    }


def update_content(content_id, value):
    return {
        'response': {
            'status': 200,
            'data': {
                'action': f'update:content:{content_id}',
                'data': value
            }
        }
    }


def empty_response():
    return {
        'response': {
            'status': 200,
            'data': {'action': '[]'}
        }
    }


def tv_channels(channels, device_settings: 'DeviceSettings' = None):
    resp = {
        "type": "list",
        'header': {
            'items': [
                {
                    'type': 'default',
                    'layout': '0,0,12,1',
                    "color": "msx-glass",
                    'headline': 'Спортивные каналы предоставляются в качестве бонуса и работают «как есть»',
                    'titleFooter': 'Для просмотра полноценного онлайн-ТВ с архивом рекомендуется использовать другие сервисы',
                    'action': '[]'
                }
            ]
        },
        "template": {
            "type": "separate",
            "layout": "0,0,2,3",
            "color": "msx-glass",
            "title": "Title",
            "properties": {
                'control:type': 'extended',
                "button:content:enable": "false",
                'button:restart:icon': 'settings',
                'button:restart:action': player_action_btn(),
                'progress:display': 'false'
            }
        },
        "items": [channel.to_msx(device_settings=device_settings) for channel in channels]
    }

    return resp


LOAD_ERROR_TITLE = 'Произошла ошибка загрузки'
LOAD_ERROR_HINT = 'Скорее всего, киновотч сейчас недоступен. Проверьте статус на kinopub.online и ожидайте ремонта.'
LOAD_ERROR_MESSAGE = f'{LOAD_ERROR_TITLE}. {LOAD_ERROR_HINT}'

UNSUPPORTED_VERSION_TITLE = 'Старая версия MSX'
UNSUPPORTED_VERSION_MESSAGE = f'{UNSUPPORTED_VERSION_TITLE}. Обновите Media Station X и настройте киновотч снова.'


def error_response(status, message):
    """
    The response object MSX expects for a failure, from a server action as well as
    from a content load: HTTP 200, the error status inside, and a message it shows.
    """
    return {
        'response': {
            'status': status,
            'message': message,
            'data': None
        }
    }


def handle_exception(error_page=False):
    msg = {
        "type": "space",
        "layout": "0,0,6,2",
        "title": LOAD_ERROR_TITLE,
        "titleFooter": LOAD_ERROR_HINT
    }
    restart_app_btn = {
        "type": "button",
        "layout": "0,2,6,1",
        "label": "Перезапустить приложение",
        "action": f"reload"
    }
    reload_content_btn = {
        "type": "button",
        "layout": "0,3,6,1",
        "label": "Перезагрузить раздел",
        "action": f"reload:content"
    }
    reload_panel_btn = {
        "type": "button",
        "layout": "0,4,6,1",
        "label": "Перезагрузить окно",
        "action": f"reload:panel"
    }

    if error_page:
        items = [msg, restart_app_btn]
    else:
        items = [msg, restart_app_btn, reload_content_btn, reload_panel_btn]

    return {
        "menu": [{
            "label": LENNY,
            "data": format_action('/msx/error')
        }],
        "type": "pages",
        "headline": "Ошибка",
        "pages": [
            {
                "items": items
            }
        ]
    }


def unsupported_version():
    return {
        "menu": [{
            "label": LENNY,
            "data": format_action('/msx/too_old')
        }],
        "type": "pages",
        "headline": "Ошибка",
        "pages": [
            {
                "items": [
                    {
                        "type": "space",
                        "layout": "0,0,6,2",
                        "title": UNSUPPORTED_VERSION_TITLE,
                        "titleFooter": 'Используемая версия MSX слишком старая. Выберите один из параметров ниже для обновления. При выборе версии web.msx.benzac.de используйте вариант HTTPS. После обновления настройте киновотч снова.'
                    }, {
                        "type": "button",
                        "layout": "0,2,6,1",
                        "label": "Параметр id:web",
                        "action": f"start",
                        "data": {
                            "name": "id:web",
                            "version": "2.0.3",
                            "parameter": "content:https://msx.benzac.de/services/web.php"
                        }
                    }, {
                        "type": "button",
                        "layout": "0,3,6,1",
                        "label": "Параметр web.msx.benzac.de",
                        "action": f"start",
                        "data": {
                            'name': 'web.msx.benzac.de',
                            'version': '1.0.2',
                            'parameter': "content:http://web.msx.benzac.de/msx/start.json",
                        }
                    }
                ]
            }
        ]
    }


def player_action_btn():
    if config.TIZEN:
        return 'content:request:interaction:init@https://msx.benzac.de/interaction/tizen.html'
    else:
        return 'panel:request:player:options'


DEFAULT_PLAY_BUTTON_PROPS = {
    'control:type': 'extended',
    'button:content:icon': 'list-alt',
    'button:content:action': f'player:content',
    'button:restart:icon': 'settings',
    'button:restart:action': player_action_btn(),
    'button:speed:icon': 'replay',
    'button:speed:action': 'player:restart',
    'trigger:background': 'player:button:eject:execute'
}


def settings_screen(screen: bool = False):
    entry = {
        "headline": "Настройки",
        "caption": "/{ico:msx-blue:stop}Настройки",
        "template": {
            "enumerate": False,
            "type": "control",
            "layout": "0,0,6,1" if screen else "0,0,8,1"
        },
        "items": [
            {
                "label": 'Настройки kino.watch',
                'action': format_action('/msx/settings', module='panel'),
                'icon': 'movie-filter'
            }, {
                "label": 'Настройки Media Station X',
                'action': 'settings',
                'icon': 'settings'
            }, {
                "label": 'Перезапустить приложение',
                'action': 'reload',
                'icon': 'restart-alt'
            }, {
                "label": 'Выйти из аккаунта',
                'action': format_action('/msx/logout/confirm', module='panel'),
                'icon': 'logout'
            }
        ]
    }

    if screen:
        # the hint is the last templated item, starting the row below the buttons (two to
        # a row on the 12 wide grid); its offset stretches it over the whole width
        entry['items'].append({
            'type': 'space',
            'id': 'info',
            'offset': '0,0,6,1',
            #'offset': '0,0,4,1',
            'headline': 'Настройки можно также открыть из главного меню (слева) нажатием синей цветной [{ico:msx-blue:stop}] кнопки или кнопки "меню" [{ico:menu}] на пульте. Подсказка находится справа снизу экрана.\nЭтот (и любой другой) пункт меню можно скрыть в разделе "Настройки kino.watch".',
            'action': '[]',
        })

    return entry


def logout_confirmation(user: 'User' = None):
    """The panel that stands between the logout button and the actual logout."""
    who = f' {user.name}' if user is not None else ''
    return {
        "headline": "Выход из аккаунта",
        "pages": [{
            "items": [
                {
                    "type": "space",
                    "layout": "0,0,8,3",
                    "title": f'Выйти из аккаунта{who}?',
                    "titleFooter": 'Телевизор отвяжется от Kinopub. Чтобы смотреть дальше, его придётся '
                                   'зарегистрировать заново по коду.'
                },
                {
                    "type": "button",
                    "layout": "0,3,4,1",
                    "label": "Отмена",
                    # back closes the panel; the focus starts here so that a stray press
                    # does nothing
                    "focus": True,
                    "action": "back"
                },
                {
                    "type": "button",
                    "layout": "4,3,4,1",
                    "label": "{ico:msx-red:logout} Выйти",
                    "action": format_action('/msx/logout', module='execute')
                }
            ]
        }]
    }


FOURK_ID = 'fourk'
HDR_ID = 'hdr'
HEVC_ID = 'hevc'
MIXED_PLAYLIST_ID = 'mixed_playlist'
SERVER_ID = 'server'
PROXY_ID = 'proxy'
ALTERNATIVE_PLAYER_ID = 'alternative_player'
POSTERS_ID = 'posters'
MENU_ID = 'menu'
HELP_ID = 'help'

def settings_menu(device_settings: 'DeviceSettings', user: 'User' = None):
    return {
        "headline": "Настройки kino.watch",
        #"caption": "/{ico:msx-blue:stop}Настройки",
        "reuse": False,
        "cache": False,
        "template": {
            "enumerate": False,
            "type": "control",
            "layout": "0,0,4,1"
        },
        "items": [
            device_settings.to_fourk_msx_button(),
            device_settings.to_hdr_msx_button(),
            device_settings.to_hevc_msx_button(),
            device_settings.to_mixed_playlist_msx_button(),
            device_settings.to_server_msx_button(),
            device_settings.to_proxy_msx_button(),
            device_settings.to_alternative_player_msx_button(),
            device_settings.to_posters_msx_button(),
            device_settings.to_menu_msx_button(),
            device_settings.to_help_msx_button(),
            # the hint the buttons' selection actions write into, last so it follows them;
            # until a button is selected it tells whose account this is. The panel has no
            # room for another row, so the account has no button of its own
            {
                'type': 'space',
                'id': 'info',
                #'offset': '-4,1,4,1',
                'offset': '0,0,4,1',
                # never None: update:panel:info only replaces a headline that was set
                'headline': user.to_settings_hint() if user is not None else '',
                'action': '[]',
            }
        ]
    }

def stamp(cond):
    return {
        'stampColor': 'msx-glass' if cond else 'transparent',
        'stamp': '{ico:check}' if cond else '{ico:blank}'
    }

def label(text):
    return {'label': text}

def settings_button(id, label, action, hint):
    return {
        'id': id,
        "label": label,
        'action': action,
        "selection": {
            "action": "update:panel:info",
            "data": {
                "headline": hint
            }
        }
    }


def menu_entries_settings_panel(categories: 'List[Category]'):
    return {
            "type": "list",
            "headline": 'Пункты меню',
            'template': {
                'enumerate': False,
                "type": "button",
                "layout": f"0,0,4,1",
                'stampColor': 'msx-glass',
            },
            "items": [i.to_msx_settings_button() for i in categories if not i.ignored]
        }

def poster_settings_panel(posters: list['Poster']):
    from models.Poster import Poster
    items = []
    i = 0

    for size in Poster.SIZES:
        for proxy in Poster.PROXIES:
            items.append({
                    'title': f"{size} / {proxy['title']}",
                    'image': posters[i].format(size, proxy['id']),
                    "action": format_action(f"/msx/settings/poster/set/{size}/{proxy['id']}", module='execute')
                })
            i += 1

    return {
            "type": "list",
            "headline": 'Выберите первый рабочий постер',
            'template': {
                'enumerate': False,
                "type": "separate",
                "layout": f"0,0,2,4",
                'stampColor': 'msx-glass',
            },
            "items": items
        }

def player_target(video_url, device_settings: 'DeviceSettings' = None, disable_proxy=False):
    """What follows `video:`: the url itself on Tizen, otherwise the player plugin playing it."""
    url = make_proxy_url(video_url) if device_settings is not None and device_settings.proxy and not disable_proxy else video_url
    player = config.ALTERNATIVE_PLAYER if device_settings is not None and device_settings.alternative_player else config.PLAYER

    if config.TIZEN:
        return url
    return f"plugin:{player}?" + urlencode({'url': url})


def play_action(video_url, device_settings: 'DeviceSettings' = None, disable_proxy=False):
    return 'video:' + player_target(video_url, device_settings=device_settings, disable_proxy=disable_proxy)


def resolve_action(params: dict):
    """
    Plays whatever /msx/resolve answers at the moment the item is pressed (MSX 0.1.107):
    file links expire after a day, so they are not baked into the page.
    """
    return 'video:resolve:' + format_action('/msx/resolve', params=params)


# where the player tells /msx/marktime how far playback got: pausing, stopping and each
# quartile, so that a TV switched off mid-film still left a recent position behind
POSITION_SYNC_TRIGGERS = ('pause', 'stop', 'first_quartile', 'midpoint', 'third_quartile')


def position_sync_properties(params: dict) -> dict:
    """
    Triggers sending the playback position to Kinopub. execute:service:video: attaches the
    position, service runs it beside any other server action and silent keeps a failed
    one from interrupting the film; all of it needs MSX 0.1.167.
    """
    action = 'execute:service:video:silent:' + format_action('/msx/marktime', params=params)
    return {f'trigger:{key}': action for key in POSITION_SYNC_TRIGGERS}


def subtitle_properties(subtitles: list['SubtitleTrack']) -> dict:
    """The subtitle tracks for the html5x player, which the alternative player is."""
    return {f'html5x:subtitle:{track.lang}:{track.lang.upper()}': track.url for track in subtitles if track.url}


def resolved_video(video_url, device_settings: 'DeviceSettings' = None, subtitles: list['SubtitleTrack'] = None,
                   resume_position: str = None):
    data = {'url': player_target(video_url, device_settings=device_settings)}

    # properties in a resolve response extend the item's own since MSX 0.1.145; the page
    # carries the same values, these are as fresh as the link: a page cached on the TV
    # still knows the position from when it was loaded
    properties = {}
    if subtitles and device_settings is not None and device_settings.alternative_player:
        properties.update(subtitle_properties(subtitles))
    if resume_position is not None and device_settings is not None and device_settings.syncs_position():
        properties['resume:position'] = resume_position
    if properties:
        data['properties'] = properties

    return {'response': {'status': 200, 'data': data}}


def resolve_error(message):
    # a failed resolve reports itself through `error` in the response data
    return {'response': {'status': 200, 'data': {'error': message}}}
