# Roadmap

Feature ideas and their status. Add new ideas at the bottom of **Ideas**; move an item to **Done** when it ships.

Status: `idea` → `in progress` → `done`.

## Ideas

| # | Idea | Status | Notes |
|---|------|--------|-------|
| 3 | Memorization mode | idea | Hide some words / guess next word using WBW data. Optional simple spaced repetition, progress per ayah. |
| 4 | Compare ayahs side by side | idea | Two or more ayahs next to each other. "Compare with top neighbor" button can reuse `graph/neighbors.json`. |
| 6 | Tafsir | idea | Needs new data + license check. Not cheap. |

## Done

- **Cross-link Quran ↔ Hadith** — the Ayah view lists hadith that cite the ayah; the Hadith view lists the ayahs a hadith cites. Built by `scripts/build_hadith_xref.py` into `processed/hadith/xref.json` (1,105 explicit citations in 936 hadith, 634 ayahs). Only explicit citations such as `Qs. Al Baqarah: 187` are linked; a hadith that quotes an ayah without naming the surah is not. Same change adds the range URL `?s=5&a=44&ae=47` (and `5:44-47` in the ref box).

- **Bookmarks + personal notes per ayah** — `Save` button and `My note` box in the Ayah view, new **Saved** tab with Export/Import JSON. Browser `localStorage` only (key `quran-study:saved:v1`), no backend. Import merges; newer `updated` wins.
- **Arabic text search** — new `ar` field in `/api/find`, `quran-cli find --field ar`, the MCP `find_ayah` tool and the Search tab. Reuses `normalize_ar`, so `الرحمن` matches `الرَّحْمٰنِ`. Matching and highlighting share `ar_match_spans` (`quran/ar_norm.py`, mirrored in `app.js`).
