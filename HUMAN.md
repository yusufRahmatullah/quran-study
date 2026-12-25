# Quran Study Tool

Local Quran reader with ayah lookup, word-by-word breakdown, and
transliteration search. All data lives under `processed/`.

## Web UI (default)

```bash
./bin/quran              # http://127.0.0.1:7421
```

First time — install deps (optional venv):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Features:
- Surah sidebar with filter
- Ayah view — Arabic (RTL), Indonesian, transliteration, collapsible **word-by-word** panel
- Transliteration search (my-translit / buckwalter)
- **Index** tab — sidebar lists groups & topics (v2) or A–Z topics (v1); main panel shows sub-topics and ayahs
- Ayah view — index tags + **related ayahs** panel + **roots in this ayah** chips
- Ayah view — collapsible **syntax tree** (morphology segments) + corpus treebank link
- Ayah view — collapsible **tafsir** (4 Indonesian tafsirs), **word switches**, **oaths** and **paper findings** panels; the last three show only when the ayah has data. A paper claim that can be counted shows our count ("We counted: …")
- **Words** tab — search WBW glosses / Arabic forms → list ayahs containing that word
- **Roots** tab — corpus-style dictionary: Arabic letter index → root dropdown → lemmas + occurrences; **Meanings** browse (Indonesian gloss groups → roots); search by Arabic word or Indonesian meaning
- **Thesaurus** tab — for one Arabic word: words of another root that Indonesian translates the same way, ayahs that use both, how they differ (al-Askari, when he covers the pair), what the root means (al-Raghib), which words keep it company far more than chance, how it is used (described as, done by, …), and the other words of its root; search by Arabic, root or Indonesian meaning
- **Stats** tab — ayah/word/char counts, top words, per-surah table
- **Page** tab — mushaf page on its printed 15 lines (Madani mushaf), with surah title and basmalah lines and verse markers; Indonesian translation below; `x:y` buttons open ayah detail; ayah view links back to page
- **Related** tab — interactive ego-network graph; click nodes to explore
- WBW panel — click word tile → Words; click root badge → Roots; click ≈ → Thesaurus
- Index ayah grid has ◎ graph shortcut
- Ayah view shows related index tags (clickable)
- **Oaths** tab — every oath in the Quran, grouped by what is sworn by, by statement, or by speaker
- **Save** button + **My note** box per ayah; **Saved** tab lists them, with Export/Import JSON (stored in browser `localStorage`, so clear-site-data deletes them)
- Prev/next navigation, shareable URLs (`?s=2&a=255`)

## CLI

```bash
./bin/quran-cli              # interactive REPL
./bin/quran-cli ayah 2:255   # one-shot
./bin/quran-cli wbw 1:1
```

### Commands

### Search

Default is **substring** match across these sources:

| Field | Source | Example query |
|-------|--------|---------------|
| `ar` | Arabic ayah text, diacritics and alef/hamza variants ignored | `الرحمن`, `الله الرحمن` |
| `id` | Indonesian ayah translation | `rahmat`, `beriman` |
| `wbw_id` | Indonesian word gloss (WBW) | `Maha Pengasih`, `Allah` |
| `my` | Custom buckwalter (ayah) | `R^hM`, `ALL^H` |
| `en` | English ayah transliteration | `Rahmaan`, `Bismillah` |
| `wbw` | Word-by-word translit | `raḥmāni`, `l-lahi` |
| `all` | All of the above (`ar` is only tried when the query has Arabic letters) | any of the above |

Use `--exact` / `-e` for **whole word/token** match only (space-separated tokens on ayah text; single word on WBW).

```bash
quran-cli find rahmat --field id       # Indonesian ayah translation
quran-cli find -e Allah --field id     # exact Indonesian word
quran-cli find "Maha Pengasih" --field wbw_id
quran-cli find الرحمن --field ar       # Arabic, matches الرَّحْمٰنِ
quran-cli find R^hM 5                  # substring, all fields
```

REPL aliases: `a` = ayah, `w` = wbw, `f` = find, `cs` = corpus-search, `n` = next, `p` = prev.

### Corpus (roots / lemmas)

Requires `processed/corpus/` (see rebuild pipeline below).

```bash
quran-cli corpus-stats
quran-cli corpus-search قَبْل
quran-cli roots --letter ق
quran-cli roots -q رحم
quran-cli root رحم --limit 10
quran-cli lemma قَبْل --gloss-group sebelum
quran-cli wbw 1:1 --morph
quran-cli treebank 1:1
```

Meanings reverse index (web only for now): Roots tab → **Meanings** → search or browse Indonesian gloss groups → see Arabic roots. URL: `?view=roots&meaning=sebelum`.

### Tafsir and findings

```bash
quran-cli tafsir 2:60                  # Jalalayn (default)
quran-cli tafsir 2:60 -s saadi         # muntakhab, mukhtashar, saadi
quran-cli findings 2:60                # paper findings, word switches, oaths
```

### Index

Browse the thematic Quran index from the terminal. Default source is **v2** (Tunas63 groups); use `--source v1` for the older A–Z keyword index.

```bash
quran-cli index -q ibadah              # search topics/groups (substring)
quran-cli index -q Shalat -e             # exact match
quran-cli index-subtopics "Ibadah - Shalat"
quran-cli index-ayahs "Ibadah - Shalat" "Waktu shalat"
```

`ayah` output also lists related index tags when available.

## Data

| File | Used for |
|------|----------|
| `quran.json` | ayah text, Indonesian, EN transliteration |
| `wbw.json` | word-by-word Arabic + glosses |
| `uthmani_my.txt` | transliteration search |
| `index.json` | thematic index (v1 + v2) |
| `graph/neighbors.json` | v2 ayah similarity graph (top-50 neighbors) |
| `wbw/stats.json` | Quran + WBW statistics |
| `wbw/catalog.json` | word frequency catalog |
| `corpus/` | Arabic roots & lemmas (Corpus morphology) |
| `thesaurus/words.json` | Near-synonyms and root families |
| `thesaurus/differences.json` | How near-synonyms differ, from a classical book |
| `thesaurus/roots.json` | What each root means at its origin, from a classical book |
| `fields/words.json` | Words that keep a word company, and its neighbours by grammatical pattern |
| `papers/checks.json` | Our counts of paper claims |
| `thesaurus/counts.csv` | Number of branches per word |
| `treebank/` | Per-ayah morphology segment trees |
| `pages.json` | Mushaf page → ayah mapping (604 pages) |
| `page_lines.json` | 15-line layout of each mushaf page (Page + Memorize tabs) |

Rebuild pipeline: `info.md`. After editing index CSVs, run `python scripts/index_build.py`. For ayah graph: `python scripts/build_ayah_graph.py`. For word index: `python scripts/build_wbw_stats.py`. For roots: `python scripts/fetch_corpus.py` then `python scripts/build_corpus.py`. For the thesaurus: `python scripts/build_thesaurus.py`. For treebank: `python scripts/build_treebank.py`. For mushaf pages: `python scripts/fetch_pages.py`, then `python scripts/fetch_page_lines.py` for the line layout.

## Notes

- Search matches Arabic text (`ar`), transliteration and Indonesian translation. Arabic matching is word-level: a multi-word query must match consecutive words, and a match highlights the whole word.
- Default mode is **substring**; add `--exact` for whole-word/token match.
- WBW Arabic (Quran.com) may differ slightly from ayah Arabic (Tanzil).
