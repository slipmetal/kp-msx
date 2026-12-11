class Media:
    """The video or episode a history entry is about, with where playback stopped."""

    def __init__(self, data, time=None):
        self.id = data.get('id')
        self.title = data.get('title')
        self.n = data.get('number')
        self.season = data.get('snumber')
        self.duration = data.get('duration') or 0
        self.time = time or 0

    def to_subtitle(self):
        return f'[S{self.season}/E{self.n}] {self.title}'

    def progress(self):
        # Kinopub sets the time to the full duration once a video is watched, so a
        # finished one shows a full bar
        if self.duration:
            return round(min(self.time / self.duration, 1), 3)
        return None
