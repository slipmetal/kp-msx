from datetime import datetime, timezone


def plural_days(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return 'день'
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return 'дня'
    return 'дней'


class User:
    """The Kinopub account behind a device: who it is and how long the subscription lasts."""

    # from this many days left the subscription is shown as running out
    EXPIRING_DAYS = 7

    def __init__(self, data):
        profile = data.get('profile') or {}
        # the profile name is optional, the username is always there
        self.name = profile.get('name') or data.get('username')

        subscription = data.get('subscription') or {}
        self.active = bool(subscription.get('active'))
        self.days = int(subscription.get('days') or 0)
        self.end_time = subscription.get('end_time')

    def end_date(self):
        if not self.end_time:
            return None
        return datetime.fromtimestamp(self.end_time, tz=timezone.utc).strftime('%d.%m.%Y')

    def subscription_text(self):
        if not self.active:
            return 'подписка закончилась'
        if self.days < 1:
            return 'подписка заканчивается сегодня'
        return f'{self.days} {plural_days(self.days)}'

    def subscription_color(self):
        if not self.active:
            return 'msx-red'
        if self.days <= self.EXPIRING_DAYS:
            return 'msx-yellow'
        return None

    def to_menu_extension(self):
        """The label MSX shows in the upper right corner of every content screen."""
        text = self.subscription_text()
        if (color := self.subscription_color()) is not None:
            text = f'{{txt:{color}:{text}}}'
        return f'{{ico:account-circle}} {self.name} · {text}'

    def to_settings_hint(self):
        if not self.active:
            return f'Аккаунт {self.name}. Подписка закончилась, продлить её можно на сайте Kinopub.'
        end = self.end_date()
        until = f' до {end}' if end else ''
        return f'Аккаунт {self.name}. Подписка активна{until}, осталось {self.subscription_text()}.'
