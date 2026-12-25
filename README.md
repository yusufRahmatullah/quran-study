# Quran Study

Local Quran + Hadith reader: web UI, terminal CLI, and an MCP server.
All runtime data lives under [`processed/`](processed/). No network is required
after clone.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./bin/quran          # http://127.0.0.1:7421
./bin/quran-cli      # REPL / one-shot
./bin/quran-cli ayah 2:255
```

Optional MCP (Cursor / Claude):

```bash
.venv/bin/pip install -r requirements-mcp.txt
./bin/quran-mcp
```

Point Cursor at this repo (use **your** clone path, not a username):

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

## Features

- Ayah view — Arabic (RTL), Indonesian, transliteration, word-by-word
- Study panels — four Indonesian tafsirs, paper findings (with our own count where a claim can be counted), ayahs that switch one word, oaths
- Search — Indonesian translation + transliterations (substring or exact)
- Index — thematic topics (v2 groups / v1 A–Z)
- Roots / corpus — Quranic Arabic Corpus morphology
- Thesaurus — Arabic words with the same Indonesian meaning, the words that keep a word company, and how one root spreads over several
- Hadith — Bukhari, Muslim, and other books (ID + AR)
- Mushaf pages, related-ayah graph, syntax tree panel

More detail: [HUMAN.md](HUMAN.md) (usage), [architecture.md](architecture.md),
[info.md](info.md) (data + rebuild).

## Rebuild data

Runtime only needs `processed/`. `raw/` is for rebuild scripts:

```bash
.venv/bin/pip install -r requirements-rebuild.txt
python scripts/fetch_wbw.py
python scripts/fetch_corpus.py && python scripts/build_corpus.py
python scripts/fetch_hadith.py && python scripts/build_hadith_xref.py
python scripts/fetch_pages.py && python scripts/fetch_page_lines.py
```

See [info.md](info.md) for the full pipeline.

## Layout

```
quran.py           web entry (FastAPI / uvicorn, port 7421)
quran/             app package (stores, CLI, web)
quran_mcp/         stdio MCP server
scripts/           fetch + rebuild
processed/         runtime JSON (~262 MB)
raw/               rebuild sources (~34 MB)
bin/               quran, quran-cli, quran-mcp
```

## License

- **Code:** [MIT](LICENSE.md)
- **Data:** upstream licenses — Tanzil Quran text CC-BY-3.0, Tanzil translations
  non-commercial, QuranEnc tafsirs (own terms), Corpus GPL, Hadith MIT.
  See [NOTICE](NOTICE).
