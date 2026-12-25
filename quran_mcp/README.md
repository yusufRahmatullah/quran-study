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

55 tools. Lists take `limit` and `offset`, and report `total`.

**Where to start:** `study_ayah` for one ayah, `find_thesaurus_words` or
`get_root` for a word, `find_index_topics` for a theme.

### Read

| Tool | Args | Returns |
|------|------|---------|
| `list_surahs` | — | 114 surahs + ayah counts |
| `surah_info` | `surah` | Counts, pages, juz, top roots, which ayahs have oaths / word switches / paper claims |
| `get_ayah` | `ref` (`2:255`) | Arabic, Indonesian, translit |
| `get_ayahs` | `ref` (`2:255-257` or `112`) | A range or a whole surah, 50 ayahs per call |
| `random_ayah` | — | One random ayah |
| `get_page` | `page` or `ref`, optional `lines` | One mushaf page (1-604); `lines` adds the 15 printed lines |
| `get_juz` | `juz` | Start, end, pages, and the ayah range of each surah |
| `find_ayah` | `query`, optional `field` / `exact` | Search Arabic / Indonesian / translit / word by word |

`find_ayah` fields: `all` (default), `ar`, `id`, `my`, `en`, `wbw`, `wbw_id`.

### Study one ayah

| Tool | Args | Returns |
|------|------|---------|
| `study_ayah` | `ref` | Text, words with root, topics, related ayahs, and what else exists for it |
| `get_wbw` | `ref` | Word by word: gloss, translit, root, lemma |
| `get_grammar` | `ref` | Segments of every word: part of speech, gender, number, case, verb form |
| `get_tafsir` | `ref`, optional `source` | Four Indonesian tafsirs, with source and version |
| `get_findings` | `ref` | Paper claims + word switches + oaths |
| `index_tags_for_ayah` | `ref` | Topics of the ayah |
| `roots_for_ayah` | `ref` | Distinct roots |
| `hadith_for_ayah` | `ref` (range allowed) | Hadith that cite it |

### Compare ayahs

| Tool | Args | Returns |
|------|------|---------|
| `related_ayahs` | `ref` | Ayahs that share the most topics |
| `similar_ayahs` | `ref` | Ayahs with almost the same wording |
| `compare_ayahs` | `ref_a`, `ref_b` | Words that differ, shared roots, shared topics |
| `ayahs_with_roots` | `roots` (`["صبر", "صلو"]`) | Ayahs that contain all of them |
| `list_word_switches` | optional `query` / `status` | Near-identical ayahs that differ in a word |

### Words

| Tool | Args | Returns |
|------|------|---------|
| `find_thesaurus_words` | `query` (`takut`, `قلب`) | Words by meaning, form or root |
| `get_thesaurus_word` | `word`, optional `examples` | Meanings, near-synonyms, words of the same root |
| `get_word_field` | `word`, optional `examples` | Words that share its ayahs more than chance, and its neighbours by grammatical pattern |
| `compare_words` | `word_a`, `word_b` | How two words differ, and ayahs with both |
| `find_classical_notes` | optional `query` | al-Askari on pairs, al-Raghib on roots, with Arabic quote and page |
| `rank_thesaurus_words` | optional `by` | Words with the most near-synonyms, same-root words or branches |
| `list_roots` | optional `query` / `letter` | Browse roots |
| `get_root` | `key` (`رحم`), optional `lemma` / `gloss_group` | Root detail + occurrences |
| `get_lemma` | `key`, optional `gloss_group` | Lemma detail + occurrences |
| `corpus_search` | `query` | Search root / lemma / form |
| `find_meanings` | optional `query` | Indonesian gloss groups → roots |
| `get_meaning` | `key` | One gloss group |
| `find_words` | `query`, optional `field` | Catalog of word forms and glosses |
| `word_occurrences` | `key`, optional `field` | Every place a form or gloss occurs |
| `top_words` | optional `field` / `content_only` | Most frequent words |
| `quran_stats` | — | Whole-Quran counts |
| `corpus_stats` | — | Root / lemma / token counts |

`field` for the last word tools: `id` (default), `en`, `ar`, `ar_norm` (no diacritics;
default of `top_words`).

### Topics, papers, oaths

| Tool | Args | Returns |
|------|------|---------|
| `list_index_sources` | — | `v1` / `v2` index metadata |
| `find_index_topics` | optional `query` / `source` / `exact` | Topics (default `v2`) |
| `list_index_subtopics` | `topic`, optional `source` | Sub-topics |
| `list_index_ayahs` | `topic`, `sub_topic`, optional `source` | Ayah refs |
| `find_tafsir` | `query`, optional `source` | Search inside the tafsirs |
| `list_papers` | optional `query` / `root` | 20 papers |
| `get_paper` | `id` | All claims of one paper, with quotes and PDF pages |
| `find_paper_claims` | `query` | Search all claims |
| `list_claim_checks` | optional `verdict` | The 28 claims we tested by counting, with the result |
| `list_paper_comparisons` | — | Our notes that put papers side by side |
| `list_oaths` | optional `query` / `speaker` / `object_kind` / `topic` | All 58 oaths and what they support |

### Hadith and sources

| Tool | Args | Returns |
|------|------|---------|
| `list_hadith_books` | — | Bukhari, Muslim, … |
| `get_hadith` | `ref` (`bukhari:1`) | Arabic + Indonesian |
| `find_hadith` | `query`, optional `book` / `exact` | Search the Indonesian text |
| `ayahs_for_hadith` | `ref` | Ayahs the hadith cites |
| `random_hadith` | — | One random hadith |
| `list_sources` | — | Origin and licence of every dataset |

## Who says what

Answers mix four voices. The tool descriptions name them; keep them apart when you quote:

- the text itself: ayah, tafsir, hadith — quote unchanged, with ref and source
- a paper's claim — its author's opinion
- a classical book — the Arabic quote is verbatim, the Indonesian text is our summary
- this project's own notes — a claim's `check`, `review_notes`, `comparisons`, `patterns`, `reading`, an oath's `topic`

## Test

Starts the server and calls every tool over stdio:

```bash
.venv/bin/python -m unittest tests.test_mcp
```
