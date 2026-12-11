from datetime import datetime, timezone


class Filters:
    """
    The catalog filters of a category list. They live only in the list's url: every
    choice opens the list again with one value changed, so there is no state to keep.
    """

    FIELDS = ('sort', 'genre', 'country', 'year')

    # /items takes a trailing - for descending; updated- is its default order
    SORTS = [
        ('updated-', 'Обновлённые'),
        ('created-', 'Новые на сайте'),
        ('year-', 'По году выхода'),
        ('rating-', 'По рейтингу'),
        ('views-', 'По просмотрам'),
        ('title', 'По алфавиту'),
    ]

    # listed first in the country panel, by title as /countries spells them
    POPULAR_COUNTRIES = ['Россия', 'СССР', 'США', 'Великобритания', 'Франция', 'Германия', 'Италия', 'Испания',
                         'Корея Южная', 'Япония', 'Китай', 'Индия', 'Турция', 'Канада', 'Австралия']

    TITLES = {
        'sort': 'Сортировка',
        'genre': 'Жанр',
        'country': 'Страна',
        'year': 'Год',
    }

    ANY = {
        'sort': 'Обновлённые',
        'genre': 'Любой',
        'country': 'Любая',
        'year': 'Любой',
    }

    def __init__(self, values: dict = None):
        values = values or {}
        self.values = {field: values.get(field) for field in self.FIELDS if values.get(field)}

    @classmethod
    def from_query(cls, query_params):
        return cls({field: query_params.get(field) for field in cls.FIELDS})

    def get(self, field):
        return self.values.get(field)

    def with_value(self, field, value) -> 'Filters':
        values = dict(self.values)
        if value:
            values[field] = value
        else:
            values.pop(field, None)
        return Filters(values)

    def any(self):
        return bool(self.values)

    def params(self) -> dict:
        return dict(self.values)

    @staticmethod
    def years():
        """This year, the last one and the decades before, as /items takes them in `year`."""
        now = datetime.now(timezone.utc).year
        options = [(str(now), str(now)), (str(now - 1), str(now - 1))]
        decade = now - now % 10
        for start in range(decade, 1970, -10):
            options.append((f'{start}-{start + 9}', f'{start}–{start + 9}'))
        options.append(('1900-1979', 'до 1980'))
        return options

    @classmethod
    def year_label(cls, value):
        for option, label in cls.years():
            if option == value:
                return label
        # a year chosen in an earlier year, or typed into the url by hand
        return value.replace('-', '–')

    @classmethod
    def sort_label(cls, value):
        return dict(cls.SORTS).get(value, value)

    @classmethod
    def ordered_countries(cls, countries: list[dict]) -> list[dict]:
        by_title = {c['title']: c for c in countries}
        popular = [by_title[t] for t in cls.POPULAR_COUNTRIES if t in by_title]
        rest = [c for c in countries if c['title'] not in cls.POPULAR_COUNTRIES]
        return popular + rest

    def labels(self, genres: list[dict] = None, countries: list[dict] = None) -> dict:
        """The value of each set filter as the user reads it."""
        genre_titles = {str(g['id']): g['title'] for g in genres or []}
        country_titles = {str(c['id']): c['title'] for c in countries or []}
        labels = {}
        for field, value in self.values.items():
            if field == 'sort':
                labels[field] = self.sort_label(value)
            elif field == 'year':
                labels[field] = self.year_label(value)
            elif field == 'genre':
                labels[field] = genre_titles.get(str(value), value)
            elif field == 'country':
                labels[field] = country_titles.get(str(value), value)
        return labels
