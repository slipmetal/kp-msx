import config
from models.SubtitleTrack import SubtitleTrack
from util import msx


class Playable:
    """
    A video or an episode. Its play action does not carry a link: links to the files
    expire after a day and are going away from the item response, so the action asks
    /msx/resolve for a fresh one when it is pressed.
    """

    def __init__(self, data):
        self.title = data.get('title')
        # the media id that /items/media-links takes as `mid`
        self.media_id = data.get('id')
        # the files are listed even when the item comes without links (nolinks=1)
        self.has_files = bool(data.get('files'))
        self.subtitles = [SubtitleTrack(s) for s in data.get('subtitles') or []]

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
        """Identifies this video to the play and resolve endpoints."""
        raise NotImplementedError

    def trigger_ready(self):
        return msx.format_action('/msx/play', params=self.playback_params(), module='execute')

    def msx_action(self, device_settings: 'DeviceSettings' = None):
        if not self.has_files or self.media_id is None:
            return "warn:Почему-то нет видео"

        return msx.resolve_action(self.playback_params())

    def msx_properties(self, device_settings: 'DeviceSettings' = None):
        props = {
            'resume:key': self.resume_key(),
            'trigger:ready': self.trigger_ready()
        }

        props.update(msx.DEFAULT_PLAY_BUTTON_PROPS)

        if device_settings is not None and device_settings.alternative_player:
            props.update(msx.subtitle_properties(self.subtitles))

        return props
