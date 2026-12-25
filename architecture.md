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

### `PageStore` (`quran/page_store.py`) — Page + Memorize tabs

| File | Used for |
|------|----------|
| `pages.json` | Page → ayahs, juz, page search |
| `page_lines.json` | 15-line layout; `/api/pages/{page}` and `/api/pages/{page}/words` return it as `lines`, with tokens resolved to WBW words |

Build: `scripts/fetch_pages.py`, then `scripts/fetch_page_lines.py`

### `HadithStore` (`quran/hadith_store.py`) — Hadith tab + Quran ↔ Hadith links

| File | Used for |
|------|----------|
| `hadith/meta.json`, `hadith/books/*.json` | Hadith text (Arabic + Indonesian) |
| `hadith/xref.json` | Ayah ↔ hadith links: `by_ayah` (`"2:187"` → `[book, number]`), `by_hadith` (`"bukhari:1"` → `[{s, a, ae?}]`) |

Build: `scripts/fetch_hadith.py`, then `scripts/build_hadith_xref.py` for `xref.json`.

The xref covers **explicit citations only** (`Qs. Al Baqarah: 187`, `surat Al-Baqarah ayat 255`). A hadith that quotes an ayah without naming the surah is not linked. The script resolves the surah **name**; a numeric prefix is only used to flag conflicts. Spelling variants live in `ALIASES`, and `OVERRIDES` fixes citations that are wrong in the source (each checked against the quoted ayah text). Re-run the script after editing either table; it prints unresolved names, invalid ayahs and prefix conflicts.

### `StudyStore` (`quran/study_store.py`) — Tafsir, Word switches, Oaths and Paper findings panels

| File | Used for |
|------|----------|
| `tafsir/{jalalayn,muntakhab,mukhtashar,saadi}.json` | Tafsir text, read through `by_ayah` (~18 MB) |
| `papers/papers.json`, `papers/by_ayah.json`, `papers/checks.json` | Paper claims, our notes and comparisons, and our counts of the claims |
| `switches/switches.json`, `switches/by_ayah.json` | Ayahs that share a phrase but differ in a word, with reasons from tafsirs, classical books and papers |
| `oaths/oaths.json`, `oaths/by_ayah.json` | Every oath: what is sworn by, and the statement it supports |

All files load on the first request. Build: `scripts/fetch_tafsir.py`, `scripts/build_papers.py`, `scripts/build_switches.py`, `scripts/build_oaths.py`. Text that is ours (`review_notes`, `comparisons`, `reading`, `patterns`) is always labelled "Our …" in the UI, apart from what a tafsir or paper says. Tafsir text is shown unchanged, with source and version (QuranEnc terms, see `NOTICE`).

### `ThesaurusStore` (`quran/thesaurus_store.py`) — Thesaurus tab

| File | Used for |
|------|----------|
| `thesaurus/words.json` | `words`: meanings and example positions per lemma; `links`: near-synonym pairs |
| `thesaurus/differences.json` | How two roots differ, from a classical book; attached to every linked pair of those roots |
| `thesaurus/roots.json` | What one root means at its origin, from a classical book |
| `fields/words.json` | Words that share a word's ayahs more than chance, and its neighbours by pattern |

Build: `scripts/build_thesaurus.py`, `scripts/build_fields.py`. Root families are not stored: the store groups lemmas by root on load.

## Ayah URL: single ayah and range

`/?s=5&a=44` shows one ayah. Add `ae` (ayah end) for a range: `/?s=5&a=44&ae=47` stacks ayahs 44–47 of that surah, each with Save and a note. The ref box accepts `5:44-47` too. The server caps a range at 50 ayahs and at the end of the surah. Cross-surah ranges are not supported. Every code path that calls `setRef()` without `end` gets a single ayah.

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
| `GET /api/range/{s}/{start}/{end}` | `QuranStore` | Ayah range view (`ae`) |
| `GET /api/ayah/{s}/{a}/hadith?end=` | `HadithStore` xref | "Hadith citing this ayah" |
| `GET /api/thesaurus?q=`, `GET /api/thesaurus/{word}` | `ThesaurusStore` | Word search, and one word with its near-synonyms and root family (Thesaurus tab) |
| `GET /api/oaths` | `StudyStore` | Every oath, and our notes across them (Oaths tab) |
| `GET /api/ayah/{s}/{a}/study` | `StudyStore` | Tafsir, word switches, oaths, paper findings (ayah view, range cards, Export) |
| `GET /api/hadith/{book}/{n}` | `HadithStore` + xref | Hadith view, incl. `ayahs` it cites |

## Optional data (503 if missing)

| Feature | Minimum build |
|---------|----------------|
| Index tab | `index.json` |
| Words / Stats | `wbw/stats.json`, `wbw/catalog.json`, indexes |
| Roots / Meanings | `corpus/*` (see above) |
| Related graph | `graph/meta.json`, `graph/neighbors.json` |
| Thesaurus tab | `thesaurus/words.json`, `thesaurus/differences.json`, `thesaurus/roots.json`, `fields/words.json` |
| Syntax tree panel | `treebank/ayahs.json` |
| Hadith ↔ ayah links | `hadith/xref.json` (the panels stay hidden if missing) |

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
corpus + wbw         → build_thesaurus.py         → thesaurus/
corpus + wbw         → build_treebank.py           → treebank/
treebank             → build_fields.py             → fields/
papers + treebank …  → check_claims.py             → papers/checks.json
hadith books         → build_hadith_xref.py        → hadith/xref.json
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
