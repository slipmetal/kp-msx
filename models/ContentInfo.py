"""The facts about an item shown above its plot: what it is, how it is rated, how it sounds."""


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def format_duration(seconds) -> str | None:
    if not seconds:
        return None
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    if hours and minutes:
        return f'{hours} ч {minutes} мин'
    if hours:
        return f'{hours} ч'
    return f'{minutes} мин'


def format_views(views) -> str | None:
    if not views:
        return None
    if views >= 1_000_000:
        number = f'{views / 1_000_000:.1f}'.rstrip('0').rstrip('.').replace('.', ',') + ' млн'
    elif views >= 1_000:
        number = f'{round(views / 1_000)} тыс.'
    else:
        number = str(views)
    word = plural(views, 'просмотр', 'просмотра', 'просмотров') if views < 1_000 else 'просмотров'
    return f'{number} {word}'


# languages the user is most likely to want named in full; the rest keep their code
LANGUAGES = {'rus': 'русские', 'eng': 'английские', 'ukr': 'украинские'}

AUDIO_SHOWN = 5
SUBTITLES_SHOWN = 3


def audio_line(audios: list[dict]) -> str | None:
    """The voiceovers of a video, as the user picks between them, with 5.1 when there is any."""
    names = []
    surround = False
    for audio in audios or []:
        audio_type = (audio.get('type') or {}).get('title') if isinstance(audio.get('type'), dict) else audio.get('type')
        author = (audio.get('author') or {}).get('title') if isinstance(audio.get('author'), dict) else audio.get('author')
        name = author or audio_type
        if not name:
            continue
        lang = audio.get('lang')
        if lang and lang != 'rus':
            name = f'{name} ({lang.upper()})'
        if name not in names:
            names.append(name)
        surround = surround or (audio.get('channels') or 0) >= 6
    if not names:
        return None

    shown = ', '.join(names[:AUDIO_SHOWN])
    if len(names) > AUDIO_SHOWN:
        shown += f' и ещё {len(names) - AUDIO_SHOWN}'
    return f'Озвучка: {shown}' + (' · 5.1' if surround else '')


def subtitles_line(subtitles: list[dict]) -> str | None:
    langs = list(dict.fromkeys(s.get('lang') for s in subtitles or [] if s.get('lang')))
    if not langs:
        return None
    # the ones in LANGUAGES first and in its order, they are why anyone looks
    priority = list(LANGUAGES)
    langs.sort(key=lambda lang: priority.index(lang) if lang in priority else len(priority))
    named = [LANGUAGES.get(lang, lang.upper()) for lang in langs]
    shown = ', '.join(named[:SUBTITLES_SHOWN])
    if len(named) > SUBTITLES_SHOWN:
        shown += f' и ещё {len(named) - SUBTITLES_SHOWN}'
    return f'Субтитры: {shown}'


class ContentInfo:

    def __init__(self, data: dict):
        self.type = data.get('type')
        self.genres = [g.get('title') for g in data.get('genres') or [] if g.get('title')]
        self.countries = [c.get('title') for c in data.get('countries') or [] if c.get('title')]
        duration = data.get('duration') or {}
        self.average_duration = duration.get('average') if isinstance(duration, dict) else None
        self.imdb_rating = data.get('imdb_rating')
        self.kinopoisk_rating = data.get('kinopoisk_rating')
        self.rating_percentage = data.get('rating_percentage')
        self.rating_votes = data.get('rating_votes')
        self.views = data.get('views')
        self.finished = data.get('finished')
        self.seasons = len(data.get('seasons') or [])
        # for anything but a concert the api fills the tracklist with the voiceovers
        self.tracklist = [t.get('title') for t in data.get('tracklist') or [] if t.get('title')] \
            if self.type == 'concert' else []

        first = (data.get('videos') or [None])[0]
        if first is None:
            seasons = data.get('seasons') or []
            episodes = seasons[0].get('episodes') if seasons else None
            first = episodes[0] if episodes else None
        first = first or {}
        self.audios = first.get('audios') or []
        self.subtitles = first.get('subtitles') or []

    def is_serial(self):
        return self.seasons > 0

    def about_line(self) -> str | None:
        parts = []
        if self.genres:
            parts.append(', '.join(self.genres))
        if self.countries:
            parts.append(', '.join(self.countries))
        if self.is_serial():
            parts.append(f'{self.seasons} {plural(self.seasons, "сезон", "сезона", "сезонов")}')
            if self.finished is not None:
                parts.append('завершён' if self.finished else 'выходит')
            if (episode := format_duration(self.average_duration)) is not None:
                parts.append(f'серия ~{episode}')
        elif (length := format_duration(self.average_duration)) is not None:
            parts.append(length)
        return ' · '.join(parts) or None

    def rating_line(self) -> str | None:
        parts = []
        if self.imdb_rating:
            parts.append(f'IMDb {self.imdb_rating}')
        if self.kinopoisk_rating:
            parts.append(f'КиноПоиск {self.kinopoisk_rating}')
        if self.rating_percentage is not None and self.rating_votes:
            parts.append(f'{{ico:thumb-up}} {self.rating_percentage}%')
        if (views := format_views(self.views)) is not None:
            parts.append(views)
        return ' · '.join(parts) or None

    def sound_line(self) -> str | None:
        parts = [line for line in (audio_line(self.audios), subtitles_line(self.subtitles)) if line]
        return ' · '.join(parts) or None

    def lines(self) -> list[str]:
        return [line for line in (self.about_line(), self.rating_line(), self.sound_line()) if line]
