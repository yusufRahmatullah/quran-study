"""Every tab's view must sit inside the page layout. One unbalanced tag pushes
the views after it out of the layout, and those tabs then show up empty.

Usage:
    python -m unittest discover tests
"""

import unittest
from html.parser import HTMLParser
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / 'quran/web/templates/index.html'
VOID = {'meta', 'link', 'input', 'br', 'img', 'hr'}


class Outline(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []
        self.errors: list[str] = []
        self.tabs: set[str] = set()
        self.views: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list) -> None:
        attrs = dict(attrs)
        if 'data-view' in attrs:
            self.tabs.add(attrs['data-view'])
        if tag == 'section' and (attrs.get('id') or '').startswith('view-'):
            self.views.add(attrs['id'].removeprefix('view-'))
        if tag not in VOID:
            self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if self.open and self.open[-1] == tag:
            self.open.pop()
        else:
            self.errors.append(f'line {self.getpos()[0]}: unexpected </{tag}>')


class TemplateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.outline = Outline()
        self.outline.feed(TEMPLATE.read_text(encoding='utf-8'))

    def test_tags_are_balanced(self) -> None:
        self.assertEqual(self.outline.errors, [])
        self.assertEqual(self.outline.open, [])

    def test_every_tab_has_a_view(self) -> None:
        self.assertEqual(self.outline.tabs, self.outline.views)


if __name__ == '__main__':
    unittest.main()
