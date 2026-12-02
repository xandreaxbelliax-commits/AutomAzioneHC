import unittest
from unittest.mock import patch

from document_tabs import DocumentTabs


class FakeNotebook:
    def __init__(self):
        self.labels = {}

    def tab(self, key, option=None, **options):
        if options:
            self.labels[key] = options['text']
        if option == 'text':
            return self.labels.get(key, '')
        return self.labels.get(key, '')


class FakeRoot:
    def title(self, value):
        self.window_title = value


class DocumentTabRefreshTests(unittest.TestCase):
    def test_refresh_uses_cached_dirty_flags_without_rebuilding_document_signatures(self):
        tabs = DocumentTabs.__new__(DocumentTabs)
        tabs.records = {
            f'tab-{index}': {
                'name': f'Document {index}',
                'state': {'signature': index},
                'saved': index,
                'dirty': index == 2,
            }
            for index in range(100)
        }
        tabs.active = 'tab-0'
        tabs.bar = FakeNotebook()
        tabs.app = type('FakeApp', (), {'root': FakeRoot()})()

        with patch('document_tabs.content_key', side_effect=AssertionError('signature recomputed')):
            tabs.refresh()

        self.assertEqual(tabs.bar.labels['tab-2'], 'Document 2 *  ×')
        self.assertEqual(tabs.bar.labels['tab-3'], 'Document 3  ×')
        self.assertEqual(tabs.app.root.window_title, 'Document 0 — AutomAzioneHC')


if __name__ == '__main__':
    unittest.main()
