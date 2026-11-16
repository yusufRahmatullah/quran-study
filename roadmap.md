# Roadmap

Feature ideas and their status. Add new ideas at the bottom of **Ideas**; move an item to **Done** when it ships.

Status: `idea` → `in progress` → `done`.

## Ideas

| # | Idea | Status | Notes |
|---|------|--------|-------|
| 2 | Cross-link Quran ↔ Hadith | idea | Hadith that cite an ayah (pattern like `QS 2:255`, or surah name) shown in the ayah view. Uses existing hadith data. |
| 3 | Memorization mode | idea | Hide some words / guess next word using WBW data. Optional simple spaced repetition, progress per ayah. |
| 4 | Compare ayahs side by side | idea | Two or more ayahs next to each other. "Compare with top neighbor" button can reuse `graph/neighbors.json`. |
| 6 | Tafsir | idea | Needs new data + license check. Not cheap. |

## Done

- **Bookmarks + personal notes per ayah** — `Save` button and `My note` box in the Ayah view, new **Saved** tab with Export/Import JSON. Browser `localStorage` only (key `quran-study:saved:v1`), no backend. Import merges; newer `updated` wins.
- **Arabic text search** — new `ar` field in `/api/find`, `quran-cli find --field ar`, the MCP `find_ayah` tool and the Search tab. Reuses `normalize_ar`, so `الرحمن` matches `الرَّحْمٰنِ`. Matching and highlighting share `ar_match_spans` (`quran/ar_norm.py`, mirrored in `app.js`).
