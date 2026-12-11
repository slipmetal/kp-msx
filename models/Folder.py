from util import msx


class Folder:

    def __init__(self, data):
        self.id = data.get('id')
        self.title = data.get('title')
        # only the folder list counts the items, the folders of an item do not
        self.count = data.get('count')

    def to_msx(self):
        entry = {
            "type": "default",
            "label": self.title,
            "action": msx.format_action('/msx/folder', params={'folder': self.id, 'page': '{PAGE}'}, interaction='/paging.html', module='content'),
            # the menu button on a folder offers to delete it (MSX 0.1.120)
            "options": self.options(),
        }
        if self.count is not None:
            # extensionLabel is for control items only, a stamp sits in the corner of any
            entry['stamp'] = str(self.count)
        return entry

    def options(self):
        return {
            'headline': 'Папка',
            'items': [
                {
                    'type': 'space',
                    'layout': '0,0,8,1',
                    'title': self.title,
                    'truncation': 'title',
                },
                {
                    'type': 'control',
                    'layout': '0,1,8,1',
                    'icon': 'delete-outline',
                    'label': 'Удалить папку',
                    'action': msx.format_action('/msx/bookmarks/remove/confirm',
                                                params={'folder': self.id, 'title': self.title}, module='panel'),
                },
            ],
        }
