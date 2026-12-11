import config
from models.SubtitleTrack import SubtitleTrack
from util import msx


class Playable:
    """
    A video or an episode. Its play action does not carry a link: links to the files
    expire after a day and are going away from the item response, so the action asks
    /msx/resolve for a fresh one when it is pressed.
    """

    # how much of a video has to be seen before Kinopub is told it is watched
    WATCHED_PERCENT = 90

    # Kinopub's watching status of a video
    NOT_STARTED, STARTED, WATCHED = -1, 0, 1

    def __init__(self, data):
        self.title = data.get('title')
        # the media id that /items/media-links takes as `mid`
        self.media_id = data.get('id')
        # the files are listed even when the item comes without links (nolinks=1)
        self.has_files = bool(data.get('files'))
        self.subtitles = [SubtitleTrack(s) for s in data.get('subtitles') or []]

        self.duration = data.get('duration') or 0
        # the api keeps the watched state per video, not on the item itself
        self.watched = data.get('watched') == self.WATCHED
        watching = data.get('watching') or {}
        self.watching_status = watching.get('status')
        self.watching_time = watching.get('time') or 0

    @staticmethod
    def pick_file_url(files):
        """The url of the configured quality, or of the best one, in config.PROTOCOL."""
        picked = None
        if config.QUALITY is not None:
            matching = [i for i in files if i.get('quality') == config.QUALITY]
            picked = matching[0] if matching else None

        if picked is None and files:
            picked = sorted(files, key=lambda x: x.get('quality_id') or 0)[-1]

        if picked is None:
            return None
        return (picked.get('url') or {}).get(config.PROTOCOL)

    def playback_params(self) -> dict:
        """Identifies this video to the play, resolve and marktime endpoints."""
        raise NotImplementedError

    def mark_watched_action(self):
        return msx.format_action('/msx/play', params=self.playback_params(), module='execute')

    def resume_position(self):
        """
        Where Kinopub says playback stopped, for resume:position: from there while it is
        started, from the beginning once it is watched or not started at all.
        """
        if self.watching_status == self.STARTED and self.watching_time > 0:
            return str(self.watching_time)
        return 'none'

    def progress(self):
        """How much of a started video has been seen, for the item's progress bar."""
        if self.watching_status == self.STARTED and self.duration:
            return round(min(self.watching_time / self.duration, 1), 3)
        return None

    def msx_action(self, device_settings: 'DeviceSettings' = None):
        if not self.has_files or self.media_id is None:
            return "warn:Почему-то нет видео"

        return msx.resolve_action(self.playback_params())

    def msx_properties(self, device_settings: 'DeviceSettings' = None):
        props = {
            'resume:key': self.resume_key(),
            # watched once most of it has been seen, not as soon as it starts
            f'trigger:{self.WATCHED_PERCENT}%': self.mark_watched_action(),
        }

        props.update(msx.DEFAULT_PLAY_BUTTON_PROPS)

        if device_settings is not None and device_settings.syncs_position():
            props.update(msx.position_sync_properties(self.playback_params()))
            props['resume:position'] = self.resume_position()

        if device_settings is not None and device_settings.alternative_player:
            props.update(msx.subtitle_properties(self.subtitles))

        return props
