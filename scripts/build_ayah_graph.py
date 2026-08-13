"""Build ayah similarity graph from v2 thematic index.

Uses IDF-weighted sub-topic co-occurrence:
  idf(label) = log(N / ayahs_in_label)
  weight(A, B) = sum(idf) over shared sub-topics

Outputs under processed/graph/:
  meta.json       — ordinals, label vocab, build stats
  neighbors.json  — top-K neighbors per ayah with shared labels
  edges.npz       — sparse COO (row, col, data, shape) for analysis
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections import defaultdict
from itertools import combinations

_dir = os.path.dirname(os.path.realpath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)

from base import ensure_file_exists, processed_path

TOP_K = 50
SOURCE = 'v2'


def _graph_dir() -> str:
    path = processed_path('graph')
    os.makedirs(path, exist_ok=True)
    return path


def _load_index_v2() -> dict:
    path = processed_path('index.json')
    ensure_file_exists(path)
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    return data[SOURCE]


def _load_ordinal_map() -> tuple[list[dict], dict[str, int]]:
    path = processed_path('ayah_key.json')
    ensure_file_exists(path)
    with open(path, encoding='utf-8') as f:
        raw = json.load(f)

    ord_to_ref: list[dict] = []
    ref_to_ord: dict[str, int] = {}
    for key in sorted(raw.keys(), key=int):
        item = raw[key]
        surah, ayah = int(item['surah']), int(item['ayah'])
        ref_key = f'{surah}|{ayah}'
        ord_to_ref.append({
            'ordinal': len(ord_to_ref),
            'surah': surah,
            'ayah': ayah,
            'ref': f'{surah}:{ayah}',
            'key': ref_key,
        })
        ref_to_ord[ref_key] = len(ord_to_ref) - 1
    return ord_to_ref, ref_to_ord


def _build_labels(
    v2: dict,
    ref_to_ord: dict[str, int],
) -> tuple[list[dict], dict[int, list[int]]]:
    """Return label metadata list and label_id -> ayah ordinals."""
    labels: list[dict] = []
    label_ayahs: dict[int, list[int]] = {}

    for topic, topic_data in v2['topics'].items():
        group = topic_data.get('group') or ''
        section = topic_data.get('section') or topic
        for sub_topic, refs in topic_data['sub_topics'].items():
            lid = len(labels)
            ords: list[int] = []
            seen: set[int] = set()
            for surah, ayah in refs:
                ref_key = f'{surah}|{ayah}'
                if ref_key not in ref_to_ord:
                    continue
                o = ref_to_ord[ref_key]
                if o not in seen:
                    seen.add(o)
                    ords.append(o)

            labels.append({
                'id': lid,
                'group': group,
                'topic': topic,
                'section': section,
                'sub_topic': sub_topic,
                'ayah_count': len(ords),
            })
            label_ayahs[lid] = ords

    return labels, label_ayahs


def _accumulate_edges(
    n_ayahs: int,
    labels: list[dict],
    label_ayahs: dict[int, list[int]],
) -> tuple[dict[tuple[int, int], float], dict[tuple[int, int], list[dict]]]:
    pair_weight: dict[tuple[int, int], float] = defaultdict(float)
    pair_shared: dict[tuple[int, int], list[dict]] = defaultdict(list)

    for lid, ords in label_ayahs.items():
        if len(ords) < 2:
            continue
        meta = labels[lid]
        idf = math.log(n_ayahs / meta['ayah_count'])
        share = {'id': lid}
        for i, j in combinations(ords, 2):
            if i > j:
                i, j = j, i
            key = (i, j)
            pair_weight[key] += idf
            pair_shared[key].append(share)

    return pair_weight, pair_shared


def _build_neighbors(
    n_ayahs: int,
    ord_to_ref: list[dict],
    pair_weight: dict[tuple[int, int], float],
    pair_shared: dict[tuple[int, int], list[dict]],
    top_k: int,
) -> dict[str, list[dict]]:
    adj: dict[int, list[tuple[int, float, list[int]]]] = defaultdict(list)

    for (i, j), weight in pair_weight.items():
        shared_ids = [item['id'] for item in pair_shared[(i, j)]]
        adj[i].append((j, weight, shared_ids))
        adj[j].append((i, weight, shared_ids))

    neighbors: dict[str, list[dict]] = {}
    for ord_i in range(n_ayahs):
        items = adj.get(ord_i, [])
        items.sort(key=lambda x: (-x[1], x[0]))
        ref_key = ord_to_ref[ord_i]['key']
        neighbors[ref_key] = [
            {
                'ref': ord_to_ref[ord_j]['ref'],
                'surah': ord_to_ref[ord_j]['surah'],
                'ayah': ord_to_ref[ord_j]['ayah'],
                'ordinal': ord_j,
                'weight': round(weight, 4),
                'shared_ids': shared_ids,
            }
            for ord_j, weight, shared_ids in items[:top_k]
        ]

    return neighbors


def _save_edges_npz(
    out_path: str,
    pair_weight: dict[tuple[int, int], float],
    n_ayahs: int,
) -> int:
    try:
        import numpy as np
    except ImportError as exc:
        print('numpy not installed — skipping edges.npz', file=sys.stderr)
        raise SystemExit(1) from exc

    rows: list[int] = []
    cols: list[int] = []
    data: list[float] = []
    for (i, j), weight in pair_weight.items():
        rows.extend([i, j])
        cols.extend([j, i])
        data.extend([weight, weight])

    np.savez_compressed(
        out_path,
        row=np.array(rows, dtype=np.int32),
        col=np.array(cols, dtype=np.int32),
        data=np.array(data, dtype=np.float32),
        shape=np.array([n_ayahs, n_ayahs], dtype=np.int32),
    )
    return len(pair_weight)


def main() -> None:
    v2 = _load_index_v2()
    ord_to_ref, ref_to_ord = _load_ordinal_map()
    n_ayahs = len(ord_to_ref)

    labels, label_ayahs = _build_labels(v2, ref_to_ord)
    pair_weight, pair_shared = _accumulate_edges(n_ayahs, labels, label_ayahs)
    neighbors = _build_neighbors(
        n_ayahs, ord_to_ref, pair_weight, pair_shared, TOP_K,
    )

    out_dir = _graph_dir()
    meta_path = os.path.join(out_dir, 'meta.json')
    neighbors_path = os.path.join(out_dir, 'neighbors.json')
    edges_path = os.path.join(out_dir, 'edges.npz')

    weights = list(pair_weight.values())
    degrees = defaultdict(int)
    for i, j in pair_weight:
        degrees[i] += 1
        degrees[j] += 1
    degree_vals = [degrees[i] for i in range(n_ayahs)]

    meta = {
        'source': SOURCE,
        'weight_mode': 'idf_sub_topic',
        'weight_formula': 'sum(log(N / ayahs_in_label)) per shared sub-topic',
        'n_ayahs': n_ayahs,
        'n_labels': len(labels),
        'n_edges': len(pair_weight),
        'top_k': TOP_K,
        'stats': {
            'weight_max': round(max(weights), 4) if weights else 0,
            'weight_median': round(sorted(weights)[len(weights) // 2], 4) if weights else 0,
            'degree_median': sorted(degree_vals)[len(degree_vals) // 2],
            'degree_max': max(degree_vals) if degree_vals else 0,
            'ayahs_with_neighbors': sum(1 for d in degree_vals if d > 0),
        },
        'ordinals': ord_to_ref,
        'labels': labels,
    }

    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, separators=(',', ':'))

    with open(neighbors_path, 'w', encoding='utf-8') as f:
        json.dump(neighbors, f, ensure_ascii=False, separators=(',', ':'))

    n_edges = _save_edges_npz(edges_path, pair_weight, n_ayahs)

    print(f'wrote {meta_path}')
    print(f'wrote {neighbors_path}')
    print(f'wrote {edges_path}')
    print(f'  ayahs: {n_ayahs}')
    print(f'  labels (sub-topics): {len(labels)}')
    print(f'  edges: {n_edges:,}')
    print(f'  top-{TOP_K} neighbors per ayah')


if __name__ == '__main__':
    main()
