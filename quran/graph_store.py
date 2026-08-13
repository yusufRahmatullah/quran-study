import json
import os
import sys
from typing import Any

_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _graph_path(name: str) -> str:
    return os.path.join(_ROOT, 'processed', 'graph', name)


def _load_json(path: str) -> Any:
    if not os.path.isfile(path):
        print(f'missing graph file: {path}', file=sys.stderr)
        print('run scripts/build_ayah_graph.py to build processed/graph/', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class GraphStore:
    def __init__(self) -> None:
        self._meta: dict | None = None
        self._neighbors: dict[str, list[dict]] | None = None
        self._labels_by_id: dict[int, dict] | None = None

    def available(self) -> bool:
        return (
            os.path.isfile(_graph_path('meta.json'))
            and os.path.isfile(_graph_path('neighbors.json'))
        )

    def _ensure(self) -> None:
        if self._neighbors is not None:
            return
        meta = _load_json(_graph_path('meta.json'))
        self._meta = meta
        self._labels_by_id = {item['id']: item for item in meta['labels']}
        self._neighbors = _load_json(_graph_path('neighbors.json'))

    def meta(self) -> dict:
        self._ensure()
        assert self._meta is not None
        return {
            'source': self._meta['source'],
            'weight_mode': self._meta['weight_mode'],
            'weight_formula': self._meta['weight_formula'],
            'n_ayahs': self._meta['n_ayahs'],
            'n_labels': self._meta['n_labels'],
            'n_edges': self._meta['n_edges'],
            'top_k': self._meta['top_k'],
            'stats': self._meta['stats'],
        }

    def neighbors_for(self, surah: int, ayah: int, *, limit: int = 30) -> dict:
        self._ensure()
        assert self._neighbors is not None
        assert self._labels_by_id is not None

        key = f'{surah}|{ayah}'
        rows = self._neighbors.get(key, [])
        capped = rows[:limit]
        labels = self._labels_by_id

        resolved = []
        for row in capped:
            shared = [
                {
                    'id': lid,
                    'group': labels[lid]['group'],
                    'topic': labels[lid]['topic'],
                    'sub_topic': labels[lid]['sub_topic'],
                }
                for lid in row.get('shared_ids', [])
                if lid in labels
            ]
            resolved.append({
                'ref': row['ref'],
                'surah': row['surah'],
                'ayah': row['ayah'],
                'ordinal': row['ordinal'],
                'weight': row['weight'],
                'shared': shared,
            })

        return {
            'center': {
                'surah': surah,
                'ayah': ayah,
                'ref': f'{surah}:{ayah}',
                'key': key,
            },
            'neighbors': resolved,
            'total': len(rows),
            'limit': limit,
            'weight_mode': self._meta['weight_mode'],
            'weight_formula': self._meta['weight_formula'],
        }
