import os


MSX_HOST = os.environ.get('RENDER_EXTERNAL_URL') or os.environ.get('MSX_HOST')
MONGODB_URL = os.environ.get('MONGODB_URL')
MONGODB_COLLECTION = os.environ.get('MONGODB_COLLECTION') or 'kp'
POSTGRES_URL = os.environ.get('POSTGRES_URL') or os.environ.get('DATABASE_URL')
SQLITE_URL = os.environ.get('SQLITE_URL') or './kp-sqlite.db'


def _default_db_backend():
    if POSTGRES_URL:
        return 'postgres'
    if MONGODB_URL:
        return 'mongo'
    return 'sqlite'


# postgres, mongo or sqlite; by default whichever connection string is filled in
DB_BACKEND = os.environ.get('DB_BACKEND') or _default_db_backend()
PORT = int(os.environ.get('PORT', 10000))
# the player lives in the `player` git submodule and is served by this app, so that
# playback does not depend on github.io being reachable from the TV. A checkout without
# submodules leaves the directory empty, and then the hosted copy is used instead
PLAYER_DIR = 'player'
BUNDLED_PLAYER = os.path.isfile(os.path.join(PLAYER_DIR, 'hlsx.html'))
PLAYER = os.environ.get('PLAYER') or (
    f'{MSX_HOST}/player/hlsx.html' if BUNDLED_PLAYER else 'https://slonopot.github.io/msx-hlsx/hlsx.html'
)
ALTERNATIVE_PLAYER = os.environ.get('ALTERNATIVE_PLAYER') or 'http://msx.benzac.de/plugins/html5x.html'
KP_CLIENT_ID = os.environ.get('KP_CLIENT_ID') or 'xbmc'
KP_CLIENT_SECRET = os.environ.get('KP_CLIENT_SECRET') or 'cgg3gtifu46urtfp2zp1nqtba0k2ezxh'
KP_API_DOMAIN = os.environ.get('KP_API_DOMAIN') or 'https://api.service-kp.com'
QUALITY = os.environ.get('QUALITY')
PROTOCOL = os.environ.get('PROTOCOL') or 'hls4'
TIZEN = os.environ.get('TIZEN') == 'yes'
TIMEOUT = int(os.environ.get('TIMEOUT', 5))
