# Quran + Hadith MCP

Stdio MCP server. Reads [`processed/`](../processed/) via the `quran` package
in this repo. No network; no copied data.

## Setup

From repo root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-mcp.txt
./bin/quran-mcp
```

Pin `mcp>=1.2.0,<2` — MCP 2.x dropped `FastMCP`.

## Cursor config

Use absolute paths to **your** clone:

```json
{
  "mcpServers": {
    "quran": {
      "command": "/ABS/PATH/TO/quran-study/.venv/bin/python",
      "args": ["/ABS/PATH/TO/quran-study/quran_mcp/server.py"]
    }
  }
}
```

Restart Cursor (or reload MCP) after editing.

## Tools

| Tool | Args | Notes |
|------|------|-------|
| `list_surahs` | — | 114 surahs + ayah counts |
| `get_ayah` | `ref` (`2:255`) | Arabic, Indonesian, translit |
| `get_wbw` | `ref` (`1:1`) | Word-by-word glosses |
| `find_ayah` | `query`, optional `field` / `exact` / `limit` / `offset` | Search ID / translit / WBW |
| `get_tafsir` | `ref`, optional `source` | Four Indonesian tafsirs, with source and version |
| `get_findings` | `ref` | Paper findings + ayahs that switch one word + oaths |
| `list_index_sources` | — | `v1` / `v2` index metadata |
| `find_index_topics` | optional `query` / `source` / `exact` | Thematic topics (default `v2`) |
| `list_index_subtopics` | `topic`, optional `source` | Sub-topics under a topic |
| `list_index_ayahs` | `topic`, `sub_topic`, optional `source` | Ayah refs for topic › sub-topic |
| `index_tags_for_ayah` | `ref` | Index tags on one ayah |
| `corpus_stats` | — | Morphology corpus summary |
| `corpus_search` | `query` | Search root / lemma / form |
| `list_roots` | optional `query` / `letter` | Browse roots by letter or substring |
| `get_root` | `key` (`رحم`) | Root detail + occurrences |
| `get_lemma` | `key` | Lemma detail + occurrences |
| `roots_for_ayah` | `ref` | Distinct roots in an ayah |
| `find_meanings` | optional `query` | Indonesian gloss groups → roots |
| `get_meaning` | `key` | Meaning detail |
| `list_hadith_books` | — | Bukhari, Muslim, … |
| `get_hadith` | `ref` (`bukhari:1`) | Arabic + Indonesian |
| `find_hadith` | `query`, optional `book` / `exact` / `limit` / `offset` | Search Indonesian hadith text |

`find_ayah` fields: `all` (default), `id`, `my`, `en`, `wbw`, `wbw_id`.

## Smoke test

```bash
.venv/bin/python -c "
from quran_mcp.server import get_ayah, find_hadith, find_index_topics, get_root, roots_for_ayah
print(get_ayah('1:1')['ar'][:40])
print(find_index_topics('ibadah', limit=3)['total'], 'index topics')
print(get_root('رحم', limit=2)['ayah_count'], 'رحم ayahs')
print(roots_for_ayah('1:1')['roots'])
print(find_hadith('niat', book='bukhari', limit=2)['total'], 'hadith hits')
"
```
