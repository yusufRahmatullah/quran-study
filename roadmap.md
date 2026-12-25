# Roadmap

Feature ideas and their status. Add new ideas at the bottom of **Ideas**; move an item to **Done** when it ships.

Status: `idea` → `in progress` → `done`.

## Ideas

| # | Idea | Status | Notes |
|---|------|--------|-------|
| 4 | Compare ayahs side by side | idea | Two or more ayahs next to each other. "Compare with top neighbor" button can reuse `graph/neighbors.json`. |
| 7 | Memorize: self-rating per ayah | idea | `Hafal` / `Belum` buttons per ayah, with last-practiced timestamp. Left out of Memorization mode v1. Store in `localStorage` (e.g. `quran-study:memorize:v1`). |
| 8 | Memorize: progress list | idea | List of ayahs marked `Hafal`, with Export/Import JSON like the Saved tab. Depends on #7. |
| 12 | Papers about hadith | idea | Same shape as `processed/papers/`, but claims point to hadith refs (`bukhari:1`) instead of ayahs. On hold: Quran first. |
| 14 | Thesaurus: more root notes | idea | 214 roots have a note from al-Raghib's *Mufradat*; about 1,200 more have an entry in the book. |

## Done

- **Words that keep a word company** — in the `Thesaurus` tab: which words share its ayahs far more than chance, and how it is used (described as, done by, …). Data: `processed/fields/`. Substitutes and opposites were tried by comparing companion lists and dropped: the result was mostly fixed formulas.
- **Paper claims counted** — 28 of the 160 claims can be tested by counting; each shows our result on the paper card. Data: `processed/papers/checks.json`.
- **MCP for all data** — 55 tools: thesaurus, papers, oaths, word switches, tafsir search, related and similar ayahs, mushaf pages, grammar, word stats, hadith links. See `quran_mcp/README.md`.
- **Word graph (Quran thesaurus)** — the `Thesaurus` tab, also opened with `≈` in the word-by-word panel: words of another root with the same Indonesian meaning, ayahs that use both, how they differ according to al-Askari's *al-Furuq al-Lughawiyya* (150 root pairs), what the root means according to al-Raghib's *Mufradat* (214 roots), and the other words of the root. Data: `processed/thesaurus/`, with branch counts per word in `counts.csv`.

- **Classical books in word switches** — the 13 switches the four tafsirs did not explain were looked up in four classical books on near-identical ayahs (al-Iskafi, al-Kirmani, Ibn Jama'ah, Zakariyya al-Ansari) and two papers. 12 now have a reason; `jalan-neraka` (4:137 / 4:168) is still open. The 22 `context` switches were not looked up.

- **Map of oaths** — an `Oaths` panel in the Ayah view (also range cards, Export, CLI `findings`, MCP `get_findings`): who swears, by what, and the statement the oath supports. Data: `processed/oaths/`, method from the paper `sumpah-2021`. The `Oaths` tab lists all of them, grouped by object, statement or speaker (`?view=oaths&by=topic`). Left out: oaths known only from the letter lam (3:186), and reports that someone swore (5:53, 9:42).

- **Study panels** — the Ayah view has three collapsible panels: `Tafsir` (Jalalayn, Al-Muntakhab, Al-Mukhtashar, As-Sa'di), `Word switches` and `Paper findings`. The last two are hidden when the ayah has no data. Panels stay open while moving between ayahs. New endpoint `/api/ayah/{s}/{a}/study`. Range cards have the same panels, Export includes the data, and the CLI (`tafsir`, `findings`) and MCP (`get_tafsir`, `get_findings`) read the same store.

- **Mushaf lines** — the Page and Memorize tabs lay a page out on its printed 15 lines (Madani mushaf), with the surah title and basmalah lines. Data: `processed/page_lines.json` from `scripts/fetch_page_lines.py` (quran.com `line_number`). The Page tab now shows WBW Uthmani text instead of Tanzil. Lines never wrap: the font shrinks with the box.

- **Memorization mode** — new `Memorize` tab. Page picker like the Page tab (mimics the printed mushaf), hide levels `Some`/`Most`/`All`, `Shuffle` plus a `Seed` input (same seed = same hidden words), `Reveal all`/`Hide all`. Click a blank once for a warning, click it again to reveal. Hover shows the WBW meaning as a hint (no transliteration, it would give the answer away). Text comes from WBW `ar` (Uthmani), so it can differ slightly from the Page tab. New endpoint `/api/pages/{page}/words`. URL: `?view=memorize&page=N`. Not done: guess next word, spaced repetition, audio, type-to-check (no RTL keyboard), see #7 and #8.

- **Cross-link Quran ↔ Hadith** — the Ayah view lists hadith that cite the ayah; the Hadith view lists the ayahs a hadith cites. Built by `scripts/build_hadith_xref.py` into `processed/hadith/xref.json` (1,105 explicit citations in 936 hadith, 634 ayahs). Only explicit citations such as `Qs. Al Baqarah: 187` are linked; a hadith that quotes an ayah without naming the surah is not. Same change adds the range URL `?s=5&a=44&ae=47` (and `5:44-47` in the ref box).

- **Bookmarks + personal notes per ayah** — `Save` button and `My note` box in the Ayah view, new **Saved** tab with Export/Import JSON. Browser `localStorage` only (key `quran-study:saved:v1`), no backend. Import merges; newer `updated` wins.
- **Arabic text search** — new `ar` field in `/api/find`, `quran-cli find --field ar`, the MCP `find_ayah` tool and the Search tab. Reuses `normalize_ar`, so `الرحمن` matches `الرَّحْمٰنِ`. Matching and highlighting share `ar_match_spans` (`quran/ar_norm.py`, mirrored in `app.js`).
