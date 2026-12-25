# Raw Data
## Uthmani minimal version
file location: raw/uthmani.min.txt

features:
- without pause marks (waqaf)
- without sajdah signs
- without rub-el-hizb signs
- without tatweel below superscript alefs

notes:
- without sukun (U+0652, ord=1616)

## English phonetic transliteration
file: raw/translit_en.txt
source: https://github.com/maqsats/Quran-Transliteration-/blob/main/translit_en.txt

## Indonesian translation
file:
- id.indonesian.txt
- id.jalalayn.txt
- id.muntakhab.txt

## Word-by-word translation
directory: raw/wbw/
source: https://api.quran.com/api/v4/verses/by_chapter/:chapter?words=true

One JSON file per surah (`001.json` … `114.json`). Each file contains Uthmani Arabic, merged Indonesian and English word glosses, plus transliteration. Fetched by `scripts/fetch_wbw.py`.

notes:
- glosses are pedagogical fragments, not full ayah translations
- `char_type: end` tokens (verse number markers) are excluded from processed output

# Processed Data
## Ordinal to Ayah Mapping
file location:
- simple: processed/ayah.json
- key: processed/ayah_key.json

Ordinal start from 1 to 6236, 1 for Al-Fatihah (surah 1) ayah 1 and 6236 for An-Nas (surah 144) ayah 6. The JSON file contains 6236 keys for each ordinal. On the simple version, value of the key is array of integer (surah, ayah). The key version, value of the key is JSON object with `surah` and `ayah` as it's field.

## Uthmani
file location: processed/uthmani.txt

Extracted from uthmani.min.txt, first ayah only (without footer). Processed by `scripts/init.py`

## Buckwalter
- file: processed/uthmani_buckwalter.txt - Full Buckwalter transliteration. Processed by `scripts/buckwalter.py`
- file: processed/uthmani_buckwalter_huruf.txt - Buckwalter transliteration that remove several symbols. Processed by `scripts/buckwalter_huruf.py`
- file: processed/uthmani_my.txt - Custom Buckwalter transliteration. Processed by `scripts/my_transliteration.py`

## Indonesian translation
file: processed/indonesian.txt
Processed by `scripts/init.py`

## English transliteration
file: processed/translit_en.txt
Processed by `scripts/translit_en.py`

## Word-by-word translation
files:
- processed/wbw_ar.txt — `surah|ayah|position|uthmani arabic`
- processed/wbw_id.txt — `surah|ayah|position|indonesian gloss`
- processed/wbw_en.txt — `surah|ayah|position|english gloss`
- processed/wbw_translit.txt — `surah|ayah|position|transliteration`
- processed/wbw.json — lookup keyed by `surah|ayah`, value is array of word objects (`ar`, `id`, `en`, `translit`)

Processed by `scripts/wbw.py`

## Quran index (thematic)
files:
- `processed/index_quran.csv` — v1 source (Indeks Al-Quran Lengkap A–Z, keyword topics)
- `processed/index_quran_v2.csv` — v2 source (Tunas63 thematic spreadsheet, group + section)
- `processed/index.json` — built lookup: topics, sub-topics, ayah lists, reverse index by ayah

Processed by `scripts/index_build.py`

### v1 vs v2
| | v1 | v2 |
|---|---|---|
| Topics | 332 keyword topics (`Adam`, `Adil`, …) | 130 topics (`Group - Section`, e.g. `Ibadah - Shalat`) |
| Groups | none | 14 groups (`Ibadah`, `Iman`, `Muamalat`, …) |
| Sub-topics | ~2,376 | ~2,081 |
| Ayah coverage | ~3,202 unique ayahs | ~6,236 (full Quran) |
| Overlap | **Different schemes** — not the same topic list; only a few names overlap (e.g. group names) |

Default in the app is **v2**. Use v1 for the older A–Z keyword index.

## Ayah similarity graph (v2)
directory: `processed/graph/`
built by: `scripts/build_ayah_graph.py`

files:
- `meta.json` — ayah ordinals (0–6235), sub-topic label vocab, build stats
- `neighbors.json` — per-ayah top-50 neighbors keyed by `surah|ayah`; each neighbor has `weight` and `shared_ids` (resolve via `meta.json` labels)
- `edges.npz` — full sparse COO matrix (`row`, `col`, `data`, `shape`) for offline analysis

### Weight model
Nodes = 6236 ayahs. Edges = shared v2 **sub-topics** (not full topic cliques).

```
idf(label) = log(N / ayahs_in_label)
weight(A, B) = Σ idf(label) for each shared sub-topic
```

Rare sub-topics score higher than broad ones. ~1.45M unique edges; median ~303 neighbors per ayah.

### Web API
- `GET /api/graph/meta` — build stats, weight formula
- `GET /api/graph/neighbors/{surah}/{ayah}?limit=30` — ego-network neighbors with resolved shared labels
- `GET /api/ayah/{surah}/{ayah}` — includes `related` (top 15 neighbors + ID snippet) when graph data exists

Web UI: **Related** tab (ego-network graph) + **Related ayahs** panel on Ayah view.

## WBW word index & statistics
directory: `processed/wbw/`
built by: `scripts/build_wbw_stats.py`

files:
- `stats.json` — global + per-surah stats, top word lists
- `catalog.json` — all unique words with token/ayah counts (by field)
- `index_{ar,ar_norm,id,en}.json` — inverted index: word key → occurrences

### Word fields
| Field | Key | Use |
|-------|-----|-----|
| `id` | lowercase ID gloss | Indonesian WBW meaning |
| `en` | lowercase EN gloss | English WBW meaning |
| `ar` | Uthmani form | exact Arabic spelling |
| `ar_norm` | diacritics stripped, alef normalized | group Arabic variants |

### Web API
- `GET /api/wbw/stats` — global, per-surah, top words
- `GET /api/wbw/words?field=id&q=...` — browse/search catalog
- `GET /api/wbw/word/{field}/{key}` — occurrences for one word

Web UI: **Words** tab (sidebar + ayah list) + **Stats** tab. WBW tiles link to Words.

## Arabic roots & lemmas (Corpus)
directory: `raw/corpus/quran-morphology.txt`
processed: `processed/corpus/`
built by: `scripts/fetch_corpus.py` then `scripts/build_corpus.py`

Morphology from [Quranic Arabic Corpus](https://corpus.quran.com) v0.4 (GNU GPL). Raw file is Arabic-script morphology derived from the official corpus.

files:
- `stats.json` — counts, top roots, attribution
- `catalog_roots.json` — roots with token/ayah/lemma counts
- `catalog_lemmas.json` — lemmas with root + POS
- `tokens.json` — per-ayah morphology keyed by WBW position
- `catalog_meanings.json`, `meanings_by_letter.json`, `index_meaning.json` — Indonesian gloss-group → roots reverse index (~12.5k groups)

### Web API
- `GET /api/corpus/stats`
- `GET /api/corpus/roots?q=...` — browse/search roots
- `GET /api/corpus/root/{key}?lemma=...` — root detail + occurrences
- `GET /api/corpus/lemma/{key}` — lemma detail
- `GET /api/corpus/meaning-letters`, `/api/corpus/meanings`, `/api/corpus/meaning/{key}` — Indonesian meaning browse

Web UI: **Roots** tab. WBW panel shows root badge (click → Roots). `/api/wbw/{s}/{a}` includes `root`, `lemma`, `pos` per word when corpus is built. **Meanings** sub-mode groups Indonesian gloss variants (same heuristic as gloss-group chips) and lists Arabic roots per meaning.

## Paper analyses
directory: `processed/papers/`

Findings from open-access papers about the meanings behind ayahs. Written by hand after reading each PDF; the PDFs are not stored.

files:
- `papers.json` — source of truth, edit this one
  - `papers[]` — metadata, `question`, `method`, `claims[]`, `review_notes[]`
  - `claims[]` — `text` (own-words summary, Indonesian), `quote` (verbatim fragment to search in the PDF), `pdf_page` (page of the PDF file, not the printed number), `ayahs`, optional `attributed_to` (the scholar the paper cites for it)
  - `review_notes[]` — our own remarks, not the paper's: weak evidence, wrong refs, counts checked against `processed/corpus/`
  - `comparisons[]` — our own reading of where papers agree or differ, linked by claim id
- `by_ayah.json` — `"surah:ayah"` → claim ids. Built by `scripts/build_papers.py`
- `checks.json` — claim id → our own count of that claim in the whole Quran: `verdict` (`supported`, `partly`, `not_supported`, `too_few`), `text` (Indonesian), `ayahs`. Built by `scripts/check_claims.py`. Only claims that can be counted have one; a count tests the pattern, not the paper's explanation

notes:
- a claim is what the paper says, not a verified fact or a consensus of tafsir

## Word switches
directory: `processed/switches/`

Ayahs that share a phrase but differ in one word (`يَعْقِلُونَ` / `يَعْلَمُونَ` in 2:170 / 5:104), or swap the order of two. Method from the paper `iltifat-2020`. Candidates came from a root comparison over the whole corpus, then were picked by hand, so the list is not complete.

files:
- `switches.json` — source of truth, edit this one
- `books[]` — classical books on near-identical ayahs (*mutasyabih lafzhi*): al-Iskafi, al-Kirmani, Ibn Jama'ah, Zakariyya al-Ansari
- `switches[]`:
  - `kind` — `word` (one word replaced) or `order` (two words swapped)
  - `ayahs[]` — `ref` and `words[]` (`pos` as in `wbw.json`, `text`, `root`)
  - `observation` — what the text shows, no reason given
  - `tafsir[]` — verbatim `quote` with tafsir `id` and `ayah`
  - `books[]` — what a classical book says: `text` (own-words summary, Indonesian), `quote` (verbatim Arabic), `page` of the edition named in `books[]`. Only switches the tafsirs left unexplained were looked up. The books are not stored, so `build_switches.py` cannot check these quotes
  - `papers` — claim ids from `processed/papers/`
  - `reading` — our own reading of the evidence, not a tafsir
  - `status` — `explained` (a tafsir or classical book gives a reason for the word), `context` (a tafsir shows what differs between the ayahs, not why the word changes), `open` (neither the tafsirs nor the books explain it)
- `by_ayah.json` — `"surah:ayah"` → switch ids. Built by `scripts/build_switches.py`

## Thesaurus
directory: `processed/thesaurus/`

Near-synonyms, one entry per lemma, derived from the word-by-word translation (`wbw.json`) and `corpus/tokens.json`.

files:
- `words.json` — built by `scripts/build_thesaurus.py`, do not edit
  - `words` — lemma → `root`, `pos`, `count`, `meanings[]` (`id` cleaned Indonesian meaning, `count`, up to 5 `refs` as `["s:a", position]`)
  - `links[]` — two lemmas of different roots that share a meaning: `words`, `meanings`, `share` (overlap of their meanings, higher is closer), `strong` (the English translation agrees too), `together` (up to 3 ayahs that use both, closest first, as `["s:a", position, position]`), `together_count`
- `differences.json` — written by hand: what al-Askari's *al-Furuq al-Lughawiyya* says about 150 pairs of roots
  - `book` — title, author, edition, link
  - `entries[]` — `roots` (one or more pairs), `page`, `quote` (Arabic, from the OpenITI text), `text` (our summary in Indonesian)
- `roots.json` — written by hand: what al-Raghib's *Mufradat* says about 214 roots. Same fields, with one `root` instead of `roots`
- `counts.csv` — built by `scripts/build_thesaurus.py`: branches per word in the graph, numbers only
  - `count` — occurrences in the Quran
  - `branch_1` = `meanings` + 1 if the word has a root family; `branch_2` = `near_synonyms` + `same_root`
  - `meanings` counts only meanings shared with a word of another root. The graph on screen shows at most 5 meanings with 5 words each; the CSV counts all

notes:
- a shared translation is a lead, not proof that two words mean the same
- cleaning drops grammar words and suffixes, and merges passive into active (`diciptakan` → `menciptakan`). "tidak" is kept, so `يَجْهَلُ` is "tidak mengetahui"
- links without English agreement are dropped when they rest on one occurrence or on a rare use

## Fields
directory: `processed/fields/`

The words around a word, per lemma, after the syntagmatic analysis of Izutsu used in several papers. Counted, not written by hand.

- `words.json` — built by `scripts/build_fields.py`, do not edit
  - `meta` — thresholds, `links` found, and `links_by_chance`: how many the same thresholds give when the words are shuffled
  - `words` — lemma → `root`, `ayahs`, `companions[]`, `companion_count`, `phrases`
    - `companions[]` — `word`, `together` (ayahs with both), `times_chance` (against what the length of the ayahs predicts), `score` (log-likelihood), up to 5 `refs` as `["s:a", position, position of the companion]`
    - `phrases` — relation → `word`, `count`, `refs`. Relations: `described_as`, `describes`, `of`, `has`, `and`, `does`, `undergoes`, `done_by`, `done_to`. Read from word order and case, not a full parse, so a few are wrong

notes:
- a companion shows what is mentioned together, not why. Opposites and near-synonyms are not told apart
- ayahs with the same text (the refrain of surah 55) count once

## Oaths
directory: `processed/oaths/`

Every oath in the Quran that has an oath letter (`و`, `ت`, `ب`), `أقسم` or `لعمرك`: what is sworn by, and the statement it supports. Method from the paper `sumpah-2021`. Not included: oaths known only from the letter lam (3:186), and reports that someone swore (5:53, 9:42).

files:
- `oaths.json` — source of truth, edit this one
  - `patterns[]` — our own notes that hold across several oaths (`text`, `oaths` = ids)
  - `oaths[]`:
    - `speaker` — `allah`, `prophet` (Allah tells the Prophet to swear), or a name in Indonesian
    - `objects[]` — `ref`, `pos` (as in `wbw.json`), `text`, `root`, `label`, `kind` (`allah`, `quran`, `angel`, `sky`, `time`, `place`, `nature`, `human`, `other`)
    - `answer` — the statement: `status` (`stated` or `unstated` in the text), `ayahs`, `text` (our summary)
    - `topic` — what the statement is about: `tawhid`, `messenger`, `quran`, `reckoning`, `human` (the five in `sumpah-2021#9`) or `other`. We assigned it. `null` for oaths by others, or when the tafsirs differ
    - `disputed` — `true` when only some of the four tafsirs read it as an oath
    - `tafsir[]`, `papers`, `reading` — as in Word switches
- `by_ayah.json` — `"surah:ayah"` → oath ids. Built by `scripts/build_oaths.py`

notes:
- tafsirs differ on what some objects are (77:1-5: angels, winds, or ayahs); `label` and `kind` follow one of them, and `tafsir[]` quotes the others

## Tafsir (Indonesian)
directory: `processed/tafsir/`
built by: `scripts/fetch_tafsir.py`

| file | tafsir | source | entries |
|---|---|---|---|
| `jalalayn.json` | Tafsir Jalalayn | Tanzil (`raw/id.jalalayn.txt`) | one per ayah |
| `muntakhab.json` | Tafsir Al-Muntakhab (tr. Quraish Shihab et al.) | Tanzil (`raw/id.muntakhab.txt`) | one per ayah |
| `mukhtashar.json` | Al-Mukhtashar | QuranEnc API | one per ayah |
| `saadi.json` | Tafsir As-Sa'di | QuranEnc web pages | one per ayah or ayah range |

fields:
- `entries[]` — `surah`, `from`, `to`, `text`, optional `note: true` (As-Sa'di: a linking sentence or a remark on the whole passage; range is the passage)
- `by_ayah` — `"surah:ayah"` → indexes into `entries`. Always read through this
- `inferred` — ayahs no entry names; `by_ayah` points to the closest entry (As-Sa'di: 19 ayahs)
- `surah_intro` — Al-Muntakhab only: intro per surah, split from the ayah text
- `passages[]` — As-Sa'di only: the translation printed above each passage
- `title`, `author`, `source`, `url`, `version`, `lang` — show source and version next to the text (see `NOTICE`)

notes:
- do not fix or trim the QuranEnc text, its terms forbid changes. As-Sa'di has print leftovers: split words (`ke-pada`) and a stray letter where a honorific was (`Allah q`)
- Al-Muntakhab repeats the same text on neighbouring ayahs when it explains them together (e.g. 112:3 and 112:4)
- Tafsir Kemenag is not included: no permission to re-publish was found

## Morphology treebank (local)
directory: `processed/treebank/`
built by: `scripts/build_treebank.py` (uses `raw/corpus/quran-morphology.txt` + `wbw.json`)

files:
- `meta.json` — source note + attribution
- `ayahs.json` — per-ayah word segment trees (prefix/stem/suffix morphology)

Full dependency syntax is not redistributed; each ayah links to `corpus.quran.com/treebank.jsp`.

### Web API
- `GET /api/treebank/{s}/{a}` — morphology segment tree for one ayah

Web UI: Ayah view → collapsible **Syntax tree** panel (lazy-loaded).

## Arabic normalization (`ar_norm`)
module: `quran/ar_norm.py` — shared by corpus search, WBW `ar_norm` index build, and web client `normalizeAr()`.

Improvements over v1: tatweel strip, extra alef/hamza carriers, lam-alif ligatures, whitespace collapse.

Rebuild `processed/wbw/` after changes: `python scripts/build_wbw_stats.py`

Navigation mimics [corpus.quran.com dictionary](https://corpus.quran.com/qurandictionary.jsp): Arabic letter bar → root dropdown (all roots for that letter) → detail. Sidebar hidden on Roots tab. `GET /api/corpus/search?q=...` finds Arabic surface forms, lemmas, and roots.

# Scripts
## init.py
Produce `ayah.json`, `ayah_key.json`, `uthmani.txt`, and `indonesian.txt`
Requires `raw/uthmani.min.txt` and `raw/id.indonesian.txt`

## buckwalter.py
Produce `uthmani_buckwalter.txt` - Buckwalter transliteration of uthmani
Requires `processed/uthmani.txt`

## buckwalter_huruf.py
Produce `uthmani_buckwalter_huruf.txt` - Buckwalter transliteration of uthmani by removing some symbols
Requires `processed/uthmani.txt`

## my_transliteration.py
Produce `uthmani_my.txt` - Custom Buckwalter transliteration of uthmani
Requires `processed/uthmani.txt`

## translit_en.py
Produce `translit_en.txt` - Change ordinal in `raw/translit_en.txt` to surah|ayah format
Requires `processed/uthmani.txt` and `raw/translit_en.txt`

## fetch_wbw.py
Fetch word-by-word data from Quran.com API v4 and save to `raw/wbw/{chapter}.json`
Optional args: chapter numbers to fetch (default: all 114)

## wbw.py
Produce `wbw_ar.txt`, `wbw_id.txt`, `wbw_en.txt`, `wbw_translit.txt`, and `wbw.json`
Requires `raw/wbw/*.json` from `fetch_wbw.py`

## index_build.py
Produce `index.json` from `index_quran.csv` and `index_quran_v2.csv`
Run after updating either CSV source file.

## build_ayah_graph.py
Produce `processed/graph/` from `index.json` (v2 only):
- `meta.json` — ordinals, label vocab, edge stats
- `neighbors.json` — top-50 IDF-weighted neighbors per ayah + shared sub-topics
- `edges.npz` — sparse COO matrix (numpy)

Requires `index.json` and `ayah_key.json`. Requires **numpy** (`pip install numpy`).

## build_wbw_stats.py
Produce `processed/wbw/` from `wbw.json` and `quran.json`:
- `stats.json`, `catalog.json`, `index_{ar,ar_norm,id,en}.json`

Run after updating `wbw.json`. No extra dependencies.

## fetch_corpus.py
Download `raw/corpus/quran-morphology.txt` from mustafa0x/quran-morphology (Arabic script, derived from corpus.quran.com v0.4).

## build_corpus.py
Produce `processed/corpus/` from morphology + `wbw.json`:
- root/lemma catalogs, per-token morphology, inverted indexes

Run after `fetch_corpus.py` and `wbw.json` are present.

## build_papers.py
Validate ayah refs and claim ids in `processed/papers/papers.json`, then produce `by_ayah.json`.
Run after editing `papers.json`. Requires `ayah.json`.

## build_switches.py
Check word positions, tafsir quotes, and paper claim and book ids in `processed/switches/switches.json`, then produce `by_ayah.json`.
Run after editing `switches.json`, or after `fetch_tafsir.py` or `build_papers.py` changes the data it quotes. Requires `corpus/tokens.json`, `processed/tafsir/` and `papers/papers.json`.

## build_thesaurus.py
Produce `processed/thesaurus/words.json` and `counts.csv`. Requires `wbw.json` and `corpus/tokens.json`.

## build_fields.py
Produce `processed/fields/words.json`. Requires `treebank/ayahs.json`.

## check_claims.py
Count the testable paper claims and produce `processed/papers/checks.json`. It stops when the data no longer fits a sentence it writes.
Run after `build_fields.py`, `build_oaths.py`, or a change of claim ids in `papers.json`. Requires `treebank/ayahs.json`, `tafsir/muntakhab.json` and those files.

## build_oaths.py
Check words, tafsir quotes and paper claim ids in `processed/oaths/oaths.json`, and that every oath letter in the corpus is listed, then produce `by_ayah.json`.
Run after editing `oaths.json`, or after `fetch_tafsir.py` or `build_papers.py` changes the data it quotes. Requires `raw/corpus/quran-morphology.txt`, `corpus/tokens.json`, `processed/tafsir/` and `papers/papers.json`.

## fetch_tafsir.py
Produce `processed/tafsir/*.json`. Downloads Al-Mukhtashar and As-Sa'di again on every run, so rerun it to pick up a new QuranEnc version (then update the version in the script and `NOTICE`).
Requires `ayah.json`, `raw/id.jalalayn.txt`, and `raw/id.muntakhab.txt`.

## Mushaf page lines
file: processed/page_lines.json
source: https://api.quran.com/api/v4/verses/by_page/:page?words=true&word_fields=line_number,page_number&mushaf=1

The 15-line layout of the 604-page Madani mushaf. Keyed by page; each page is a list of lines `{line, type, ...}`:
- `type: surah` / `type: basmalah` with `surah` — the title and basmalah lines before a surah starts (surah 1 and 9 have no basmalah line). They can straddle two pages: title on line 15, basmalah on line 1 of the next page.
- `type: text` with `tokens` — `"s:a:p"` is word `p` of ayah `s:a` (same position as `wbw.json`), `"s:a"` is the ayah-end marker. The marker can sit on the line after the ayah's last word.

Lines not listed are blank; only pages 1 and 2 (8 lines) have them. Processed by `scripts/fetch_page_lines.py`, which checks the result against `pages.json` and `wbw.json`.

notes:
- the script does not request `text_uthmani`: with it, the API returns the wrong `page_number` for some ayahs (e.g. 5:90 on page 122)
- text comes from `wbw.json`, so the Page tab shows the quran.com Uthmani text, which can differ slightly from Tanzil (`quran.json`)

