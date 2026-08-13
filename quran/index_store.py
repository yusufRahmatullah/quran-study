import json
import os
import re
import sys
from typing import Any

_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _processed(name: str) -> str:
    return os.path.join(_ROOT, 'processed', name)


def _load_json(path: str) -> Any:
    if not os.path.isfile(path):
        print(f'missing data file: {path}', file=sys.stderr)
        print('run scripts/index_build.py to build processed/index.json', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)


def _match_text(query: str, text: str, *, exact: bool, case_insensitive: bool = True) -> bool:
    if not text:
        return False
    if not exact:
        if case_insensitive:
            return query.casefold() in text.casefold()
        return query in text

    cmp_q = query.casefold() if case_insensitive else query
    for token in _TOKEN_RE.findall(text):
        cmp_t = token.casefold() if case_insensitive else token
        if cmp_t == cmp_q:
            return True
    if ' ' not in query and case_insensitive:
        for token in text.split():
            if token.casefold() == cmp_q:
                return True
    return False


class IndexStore:
    def __init__(self) -> None:
        data = _load_json(_processed('index.json'))
        self._v1 = data['v1']
        self._v2 = data['v2']
        self._by_ayah: dict[str, list[dict]] = data.get('by_ayah', {})

    def sources(self) -> list[dict]:
        return [
            {'id': 'v1', 'label': self._v1['label'], 'kind': self._v1['kind']},
            {'id': 'v2', 'label': self._v2['label'], 'kind': self._v2['kind']},
        ]

    def groups(self, source: str) -> list[str]:
        if source != 'v2':
            return []
        return list(self._v2.get('groups', []))

    def _source_data(self, source: str) -> dict:
        if source == 'v1':
            return self._v1
        if source == 'v2':
            return self._v2
        raise KeyError(f'unknown source: {source}')

    def list_topics(
        self,
        source: str,
        *,
        q: str = '',
        exact: bool = False,
    ) -> list[dict]:
        data = self._source_data(source)
        results: list[dict] = []
        query = q.strip()

        for topic, topic_data in sorted(data['topics'].items()):
            sub_topics = topic_data['sub_topics']
            ayah_count = sum(len(refs) for refs in sub_topics.values())
            group = topic_data.get('group')
            section = topic_data.get('section')
            haystacks = [topic]
            if group:
                haystacks.append(group)
            if section:
                haystacks.append(section)

            if query:
                if not any(_match_text(query, text, exact=exact) for text in haystacks):
                    continue

            results.append({
                'topic': topic,
                'group': group,
                'section': section,
                'sub_topic_count': len(sub_topics),
                'ayah_count': ayah_count,
            })

        return results

    def list_sub_topics(self, source: str, topic: str) -> list[dict]:
        data = self._source_data(source)
        topic_data = data['topics'].get(topic)
        if not topic_data:
            return []

        results = []
        for sub_topic, refs in sorted(topic_data['sub_topics'].items()):
            results.append({
                'sub_topic': sub_topic,
                'ayah_count': len(refs),
            })
        return results

    def list_ayahs(self, source: str, topic: str, sub_topic: str) -> list[dict]:
        data = self._source_data(source)
        topic_data = data['topics'].get(topic)
        if not topic_data:
            return []
        refs = topic_data['sub_topics'].get(sub_topic, [])
        return [
            {'surah': surah, 'ayah': ayah, 'ref': f'{surah}:{ayah}'}
            for surah, ayah in refs
        ]

    def tags_for_ayah(self, surah: int, ayah: int) -> list[dict]:
        return list(self._by_ayah.get(f'{surah}|{ayah}', []))

    def has_topic(self, source: str, topic: str) -> bool:
        return topic in self._source_data(source)['topics']

    def has_sub_topic(self, source: str, topic: str, sub_topic: str) -> bool:
        data = self._source_data(source)
        topic_data = data['topics'].get(topic)
        if not topic_data:
            return False
        return sub_topic in topic_data['sub_topics']
