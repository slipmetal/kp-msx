import config
from util import msx


class CategoryExtra:
    EXTRAS = [
        lambda: {'title': 'Свежие', 'layout': '0,0,3,1', 'path': '/msx/category', 'params': {'extra': 'fresh', 'page': '{PAGE}'}, 'interaction': f'{config.MSX_HOST}/paging.html'},
        lambda: {'title': 'Горячие', 'layout': '3,0,3,1', 'path': '/msx/category', 'params': {'extra': 'hot', 'page': '{PAGE}'}, 'interaction': f'{config.MSX_HOST}/paging.html'},
        lambda: {'title': 'Популярные', 'layout': '6,0,3,1', 'path': '/msx/category', 'params': {'extra': 'popular', 'page': '{PAGE}'}, 'interaction': f'{config.MSX_HOST}/paging.html'},
        # the fourth place, 9,0,3,1, is the filters button (msx.filters_button), which
        # took over from a genres list: the genre is one of the filters now
    ]

    COLLECTION_EXTRAS = [
        lambda: {'title': 'Популярные', 'layout': '0,0,4,1', 'path': '/msx/collections', 'params': {'sort': 'watchers-', 'page': '{PAGE}'}, 'interaction': f'{config.MSX_HOST}/paging.html'},
        lambda: {'title': 'Просматриваемые', 'layout': '4,0,4,1', 'path': '/msx/collections', 'params': {'sort': 'views-', 'page': '{PAGE}'}, 'interaction': f'{config.MSX_HOST}/paging.html'},
        # the api searches collection titles from 3 characters
        lambda: {'title': '{ico:search} Поиск', 'layout': '8,0,4,1', 'path': '/msx/collections/search', 'params': {'title': '{INPUT}'}, 'interaction': 'http://msx.benzac.de/interaction/input.html', 'options': 'search:3|ru|Поиск подборок'},
    ]

    def __init__(self, data):
        self.title = data.get('title')
        self.path = data.get('path')
        self.params = data.get('params', {})
        self.interaction = data.get('interaction')
        self.options = data.get('options')
        self.layout = data.get('layout')

    def to_msx(self, category):
        if category is not None:
            self.params.update({'category': category})

        return {
            'type': 'button',
            "layout": self.layout,
            'label': self.title,
            'action': msx.format_action(self.path, params=self.params, interaction=self.interaction, options=self.options, module='content')
            # 'action': f'content:request:interaction:{config.MSX_HOST}/msx/category?id={{ID}}&category={category}&extra=fresh&page={{PAGE}}@{config.MSX_HOST}/paging.html'
        }

    @classmethod
    def static_extras(cls):
        return [cls(i()) for i in CategoryExtra.EXTRAS]

    @classmethod
    def static__collection_extras(cls):
        return [cls(i()) for i in CategoryExtra.COLLECTION_EXTRAS]