# TODO

Находки сверки сервера с форматом MSX (репозиторий msx-knowledge-base) и с Kinopub API 1.3
(https://kinoapi.com/). Всё найдено чтением кода и документации, на живом API не проверялось:
пункты с пометкой «проверить» сначала стоит подтвердить реальным ответом.

## Баги: Kinopub API

- [x] После refresh токена POST повторяется как GET: `models/KinoPub.py:45` вызывает
      `self.api(path, params=params)` без `method`. Ломаются `bookmarks/toggle-item`, `bookmarks/create`,
      `device/notify` и настройки устройства, если на них придёт 401. Повтор не ограничен:
      если после refresh снова 401, будет бесконечный цикл.
- [x] Refresh идёт на `/oauth2/device` (`KinoPub.py:235`), а по документации нужен
      `POST /oauth2/token?grant_type=refresh_token`.
- [x] Отметка «просмотрено» у фильмов, вероятно, переключается туда-обратно: `Content.watched` читается
      из `watched` самого item (`models/Content.py:39`), а по документации `watched` (-1/0/1) есть
      только у `videos[]`. Тогда `api.py:345` вызывает `/watching/toggle` при каждом запуске
      (на живом API не проверено, исправлено по документации).
- [x] `check_registration` считает любую ошибку «код ещё не введён» (`KinoPub.py:222`). Некритична только
      `authorization_pending`, остальные (например, протухший код) должны вести к запросу нового кода.

## Риски: Kinopub API

- [x] Ссылки на видео берутся из `/items/{id}`. По документации `nolinks` станет `1` по умолчанию,
      а потом ссылки будут только в `/items/media-links?mid=`. Перевести `Playable` на media-links.
      Проверено на живом API 2026-12-11: `media-links?mid=<videos[].id>` уже работает и отдаёт файлы в том же
      виде, что и item (поле `url`, а не `urls`, как в документации); с `nolinks=1` ссылок в item нет.
      Сделано: кнопки воспроизведения используют `video:resolve:` → `/msx/resolve`, который берёт свежую ссылку
      из media-links в момент нажатия.
- [x] `models/Playable.py:26` сортирует по `quality_id`, которого по документации в item-файлах нет.
      Проверено на живом API 2026-12-11: `quality_id` есть у всех файлов, проблемы нет.
- [x] `Playable.py:29` берёт `url[PROTOCOL]` (по умолчанию `hls4`). Проверено на живом API 2026-12-11:
      в `url` есть `http`, `hls`, `hls2`, `hls4`, проблемы нет.
- [x] `/items/fresh|hot|popular`: по документации `page=0` по умолчанию. Проверено на живом API 2026-12-11:
      `page=0` и `page=1` отдают одну и ту же первую страницу, нумерация фактически с 1, страницы не теряются.
- [x] У файлов в `/items/{id}` есть недокументированное поле `expires_at`: ссылки на видео со временем истекают.
      Страница фильма с кнопкой «Смотреть» может кэшироваться на телевизоре (`reuse`/`cache` по умолчанию
      `true`) и запускать уже протухшую ссылку. Проверено на живом API 2026-12-11: ссылка живёт 24 часа
      (и в item, и в media-links). Риск есть, только если приложение открыто дольше суток; решение —
      получать ссылку при нажатии (например, `video:resolve:`, MSX 0.1.107) или отключить кэш страницы.
      Сделано через resolve вместе с пунктом про media-links.
- [x] По документации токен передаётся GET-параметром `access_token`, а параметры POST — в query или форме.
      Мы шлём `Authorization: Bearer` и JSON-тело. Проверено на живом API 2026-12-11: заголовок принимается,
      оставляем как есть.
- [x] `get_genres(None)` передаёт в aiohttp `{'type': None}`, а это вызывает TypeError.

## Формат MSX

- [x] `refocus: 1` в меню (`util/msx.py:81`) игнорируется без `flag` на Menu Root, а у пунктов меню нет `id`.
- [x] `restore: False` на пункте `settings_screen` (`msx.py:485`): у Content Item такого свойства нет.
- [x] `position: "context:context1"` на элементах (`msx.py:500`, `:546`): у Content Item такого свойства нет,
      это свойство страниц-вставок (`inserts`). Работает случайно, потому что элемент стоит последним.
- [x] Исключение в любом эндпоинте возвращает гибрид меню и контента (`api.py:104`). Для `execute:`-эндпоинтов
      (POST) нужна обёртка `{"response": {"status": 500, "message": "..."}}` с HTTP 200.
- [x] Ответ на пустой `id` (`api.py:72`) в формате `execute` уходит и на GET-запросы контента.
- [x] Проверка версии опирается на `{ID}` (MSX 0.1.142+), а клиент использует внутренние действия
      (`delay:`, `back`, `settings`, `player:*`, `panel:request:player:options`), которые по KB гарантированы
      только с 0.1.167+. Плюс `progress:display` требует 0.1.161, а `stamp` — 0.1.146.
      Проверять параметр `v=0.1.xxx`, который MSX добавляет к запросам.
      Решено 2026-12-11 оставить как есть: на 0.1.142–0.1.166 основное работает, блокировка отрезала бы
      телевизоры, которые не могут обновиться.
- [x] Поиск через стандартный `input.html`: по KB он подставляет только `{INPUT}`, не `{ID}`. Проверено 2026-12-11:
      `input.js` подставляет и `{ID}`. Для `execute:` подтверждено тем, что телевизор прошёл регистрацию
      через `execute:…?id={ID}`.
- [x] `launcher.color: "none"` не является валидным цветом.
- [x] `"headline": "Template"` в `already_registered` (`msx.py:147`) остался от заготовки.
- [x] Повторяющиеся имена функций в `api.py` (`category`, `subtitle_editor`, `toggle_menu_entry`).

## Новые возможности из API

### Главное
- [x] Синхронизация позиции с Kinopub:
  - [x] отправка: `/watching/marktime?id=&video=&time=[&season=]` на паузе, остановке и четвертях видео
        через `execute:service:video:silent:` → `/msx/marktime` (только для MSX 0.1.167+, по параметру `v`);
  - [x] загрузка: `watching.time` видео в `resume:position` на странице и свежая в ответе resolve
        (только для 0.1.167+; у старых клиентов остаётся локальная позиция);
  - [x] полоски `progress` (MSX 0.1.70) в «Истории», в списках серий и видео многосерийного фильма;
  - [x] «просмотрено» ставится на 90% (`trigger:90%`), а не по `trigger:ready`.
- [ ] «Похожие» на странице фильма: `/items/similar?id=`.
- [ ] «Я смотрю»: добавить `/watching/movies` и `/watching/serials?subscribed=0`, показать «N из M»
      по `total`/`watched`/`new`.
- [ ] Подписка и профиль: `/user` (`subscription.days`/`end_time`, `profile.name`) в настройках
      или в `extension` меню.
- [ ] Кнопка «Выйти»: `POST /device/unlink` и удаление записи из базы. Управление устройствами через
      `GET /device` и `POST /device/{id}/remove`.

### Каталог и фильтры
- [ ] Фильтры `/items`: `country` (`/countries`), `year` (диапазон), `finished`, `quality`
      (`/references/video-quality`), `letter`, `actor`/`director`, сортировки `rating-`/`views-`/`year-`/
      `watchers-`. Удобно повесить на `options` (MSX 0.1.120).
- [ ] Поиск: `sectioned=1` (результаты по типам) и фильтр `type`.
- [ ] Поиск подборок по названию: `/collections?title=`.

### Страница фильма
- [ ] Показать `countries`, `genres`, `duration`, оба рейтинга (IMDb и КиноПоиск), `views`, озвучки
      (`audios[].type`/`author`, `langs`, `ac3`), количество субтитров, `finished`, `tracklist` у концертов.
- [ ] Лайк/дизлайк: `/items/vote?id=&like=1|0`, обновление через `update:content:{ID}`.
- [ ] Комментарии: `/items/comments?id=` в панели.
- [ ] Выбор качества и звука перед запуском через `/items/media-links?mid=`.

### Управление
- [ ] «Убрать из истории»: `/history/clear-for-item|season|media` на `options` элемента.
- [ ] Закладки: свои папки (`bookmarks/create` с вводом названия через `input.html`),
      `remove-folder`, `remove-item` (удалить из всех папок).
- [ ] Настройки устройства: `streamingType` (`/references/streaming-type`) вместо env `PROTOCOL`,
      `supportSsl`, а текущие значения читать из `GET /device/{id}/settings`, а не из нашей базы.
