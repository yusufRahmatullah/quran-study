# Quran app architecture

Local study tool: **web UI** (default) + **CLI** (terminal). Both read the same `processed/` JSON; only the web server is described here.

## Run

```bash
./bin/quran              # → http://127.0.0.1:7421
./bin/quran-cli          # terminal REPL / one-shot (no HTTP)
```

Entry: `quran.py` → `uvicorn` → `quran.web.app:app`

## High level

```mermaid
flowchart LR
  browser[Browser]
  app[web/app.py FastAPI]
  static[web/static + templates]
  stores[Python stores]
  data[(processed/*.json)]

  browser -->|HTML /static| static
  browser -->|/api/*| app
  app --> stores
  stores --> data
```

The server is thin: load JSON, filter/paginate, return JSON. Almost all logic lives in prebuilt indexes or in the browser (`app.js`).

## Web files

| Path | Role |
|------|------|
| `quran/web/app.py` | All `/api/*` routes |
| `quran/web/templates/index.html` | Single-page shell |
| `quran/web/static/app.js` | UI, `fetch()` calls, URL state |
| `quran/web/static/style.css` | Styles |

External CDN: **vis-network** (Related graph tab only).

## Python stores → data files

Stores are constructed once at import in `app.py`. Paths are under `processed/` at the repo root.

### `QuranStore` (`quran/data.py`) — always loaded

| File | Used for |
|------|----------|
| `quran.json` | Ayah Arabic, Indonesian, English |
| `wbw.json` | Word-by-word per ayah |
| `uthmani_my.txt` | Custom transliteration (search + display) |
| `translit_en.txt` | English transliteration (search) |

### `IndexStore` (`quran/index_store.py`) — Index tab

| File | Used for |
|------|----------|
| `index.json` | Thematic index v1 + v2 (topics, sub-topics, ayah lists) |

Build: `scripts/index_build.py`

### `GraphStore` (`quran/graph_store.py`) — Related tab + ayah panel

| File | Used for |
|------|----------|
| `graph/meta.json` | Labels, build stats |
| `graph/neighbors.json` | Top-N similar ayahs per ref (~25 MB) |

Build: `scripts/build_ayah_graph.py`  
Not loaded: `graph/edges.npz` (offline analysis only)

### `WbwStatsStore` (`quran/wbw_stats_store.py`) — Words + Stats tabs

| File | Used for |
|------|----------|
| `wbw/stats.json` | Global + per-surah counts, top words |
| `wbw/catalog.json` | Word catalog browse/search |
| `wbw/index_{ar,ar_norm,id,en}.json` | Inverted index → occurrences |

Build: `scripts/build_wbw_stats.py`

### `CorpusStore` (`quran/corpus_store.py`) — Roots tab, WBW morph, cross-links

Required for basic corpus features: `corpus/stats.json`, `catalog_roots.json`, `tokens.json`.

Loaded lazily when needed:

| File | Used for |
|------|----------|
| `corpus/catalog_lemmas.json` | Lemma browse |
| `corpus/index_root.json` | Root concordance |
| `corpus/index_lemma.json` | Lemma concordance |
| `corpus/roots_by_letter.json` | Arabic letter bar (or derived from catalog) |
| `corpus/pos_labels.json` | POS tag glossary |
| `corpus/catalog_meanings.json` | Indonesian meaning browse |
| `corpus/meanings_by_letter.json` | Meaning letter index |
| `corpus/index_meaning.json` | Meaning → roots detail |

Build: `scripts/fetch_corpus.py` then `scripts/build_corpus.py`  
Helpers: `quran/gloss_group.py` (Indonesian gloss grouping), `quran/ar_norm.py` (Arabic normalize)

### `TreebankStore` (`quran/treebank_store.py`) — Ayah syntax panel

| File | Used for |
|------|----------|
| `treebank/ayahs.json` | Morphology segment trees per ayah (~32 MB) |
| `treebank/meta.json` | Attribution |

Build: `scripts/build_treebank.py`

## API routes → store

| Route | Store | UI tab / feature |
|-------|-------|------------------|
| `GET /` | template | Shell |
| `GET /api/meta` | `QuranStore` | Surah sidebar |
| `GET /api/ayah/{s}/{a}` | `QuranStore` + optional `GraphStore`, `CorpusStore` | Ayah view |
| `GET /api/wbw/{s}/{a}` | `QuranStore` + `CorpusStore` tokens | WBW panel |
| `GET /api/find` | `QuranStore` via `search.py` | Search |
| `GET /api/index/*` | `IndexStore` | Index |
| `GET /api/graph/*` | `GraphStore` + `CorpusStore` shared roots | Related |
| `GET /api/wbw/stats*` | `WbwStatsStore` | Stats |
| `GET /api/wbw/words*` | `WbwStatsStore` | Words sidebar |
| `GET /api/wbw/word/{field}/{key}` | `WbwStatsStore` + `CorpusStore` enrich | Words detail |
| `GET /api/corpus/*` | `CorpusStore` | Roots / Meanings |
| `GET /api/treebank/{s}/{a}` | `TreebankStore` | Ayah syntax tree |

## Optional data (503 if missing)

| Feature | Minimum build |
|---------|----------------|
| Index tab | `index.json` |
| Words / Stats | `wbw/stats.json`, `wbw/catalog.json`, indexes |
| Roots / Meanings | `corpus/*` (see above) |
| Related graph | `graph/meta.json`, `graph/neighbors.json` |
| Syntax tree panel | `treebank/ayahs.json` |

Core ayah + WBW work with only `quran.json`, `wbw.json`, and translit files.

## Build pipeline (summary)

```
raw/                    scripts/                      processed/
─────────────────────────────────────────────────────────────────
uthmani, id, wbw JSON  → init, wbw, translit_*     → quran.json, wbw.json, *.txt
index CSVs             → index_build.py              → index.json
wbw.json + index     → build_ayah_graph.py         → graph/
wbw.json             → build_wbw_stats.py          → wbw/
corpus morphology    → fetch + build_corpus.py     → corpus/
corpus + wbw         → build_treebank.py           → treebank/
```

Details: `info.md` (data catalog), `HUMAN.md` (usage).

## CLI (same package, no server)

| Module | Role |
|--------|------|
| `quran/cli.py` | argparse entry |
| `quran/repl.py` | interactive loop |
| `quran/commands.py` | ayah, wbw, find, corpus, roots, lemma, treebank |
| `quran/format.py` | terminal output |

Uses the same stores as the web app; does not import `quran.web`.

## Size note (~180 MB `processed/`)

Largest server loads: `graph/neighbors.json`, `treebank/ayahs.json`, `wbw/index_*.json`, `corpus/index_*.json`. All are read into memory on first use (whole file). For a static/GitHub Pages version later, these would become lazy `fetch()` targets instead.
