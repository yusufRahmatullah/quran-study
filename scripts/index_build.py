"""Build normalized Quran index from index_quran.csv and index_quran_v2.csv."""

import csv
import json
import os
import sys

_dir = os.path.dirname(os.path.realpath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)

from base import ensure_file_exists, processed_path


def _read_csv(path: str) -> list[dict[str, str]]:
    ensure_file_exists(path)
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _split_v2_topic(topic: str) -> tuple[str | None, str | None]:
    if ' - ' not in topic:
        return None, topic
    group, section = topic.split(' - ', 1)
    return group, section


def _add_ayah(
    by_ayah: dict[str, list[dict]],
    surah: int,
    ayah: int,
    tag: dict,
) -> None:
    key = f'{surah}|{ayah}'
    tags = by_ayah.setdefault(key, [])
    entry = dict(tag)
    if entry not in tags:
        tags.append(entry)


def _build_v1(rows: list[dict[str, str]]) -> dict:
    topics: dict[str, dict] = {}
    for row in rows:
        topic = row['topic']
        sub_topic = row['sub_topic']
        surah, ayah = int(row['surah']), int(row['ayah'])
        bucket = topics.setdefault(topic, {'sub_topics': {}})
        refs = bucket['sub_topics'].setdefault(sub_topic, [])
        ref = [surah, ayah]
        if ref not in refs:
            refs.append(ref)
    return {
        'label': 'Indeks Al-Quran Lengkap',
        'kind': 'alphabetical',
        'topics': topics,
    }


def _build_v2(rows: list[dict[str, str]]) -> dict:
    topics: dict[str, dict] = {}
    groups: set[str] = set()
    for row in rows:
        topic = row['topic']
        sub_topic = row['sub_topic']
        surah, ayah = int(row['surah']), int(row['ayah'])
        group, section = _split_v2_topic(topic)
        if group:
            groups.add(group)
        bucket = topics.setdefault(topic, {
            'group': group,
            'section': section,
            'sub_topics': {},
        })
        refs = bucket['sub_topics'].setdefault(sub_topic, [])
        ref = [surah, ayah]
        if ref not in refs:
            refs.append(ref)
    return {
        'label': 'Indeks Tematik (Tunas63)',
        'kind': 'thematic',
        'groups': sorted(groups),
        'topics': topics,
    }


def _build_by_ayah(v1: dict, v2: dict) -> dict[str, list[dict]]:
    by_ayah: dict[str, list[dict]] = {}

    for topic, data in v1['topics'].items():
        for sub_topic, refs in data['sub_topics'].items():
            for surah, ayah in refs:
                _add_ayah(by_ayah, surah, ayah, {
                    'source': 'v1',
                    'topic': topic,
                    'sub_topic': sub_topic,
                })

    for topic, data in v2['topics'].items():
        for sub_topic, refs in data['sub_topics'].items():
            for surah, ayah in refs:
                _add_ayah(by_ayah, surah, ayah, {
                    'source': 'v2',
                    'topic': topic,
                    'group': data.get('group'),
                    'section': data.get('section'),
                    'sub_topic': sub_topic,
                })

    for tags in by_ayah.values():
        tags.sort(key=lambda t: (t['source'], t.get('group') or '', t['topic'], t['sub_topic']))

    return by_ayah


def main() -> None:
    v1_rows = _read_csv(processed_path('index_quran.csv'))
    v2_rows = _read_csv(processed_path('index_quran_v2.csv'))

    v1 = _build_v1(v1_rows)
    v2 = _build_v2(v2_rows)
    payload = {
        'v1': v1,
        'v2': v2,
        'by_ayah': _build_by_ayah(v1, v2),
    }

    output_path = processed_path('index.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f'wrote {output_path}')
    print(f'  v1 topics: {len(v1["topics"])}')
    print(f'  v2 topics: {len(v2["topics"])} groups: {len(v2["groups"])}')
    print(f'  ayah tags: {len(payload["by_ayah"])}')


if __name__ == '__main__':
    main()
