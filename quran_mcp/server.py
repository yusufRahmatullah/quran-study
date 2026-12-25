# Quran + Hadith MCP server (stdio)
#
# Reads processed/ via the quran package in this repo.
# No network required.
#
# Transport is stdio: stdout is reserved for the MCP protocol, so all logging
# goes to stderr only.

from __future__ import annotations

import logging
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

# --- paths ------------------------------------------------------------------
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent

if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

# --- logging: stderr ONLY ---------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("quran-mcp")

mcp = FastMCP("quran")

SearchField = Literal["all", "ar", "my", "en", "wbw", "id", "wbw_id"]
IndexSource = Literal["v1", "v2"]
TafsirSource = Literal["all", "jalalayn", "muntakhab", "mukhtashar", "saadi"]


# --- lazy stores ------------------------------------------------------------
@lru_cache(maxsize=1)
def _quran_store():
    from quran.data import QuranStore

    log.info("loading QuranStore from %s", _ROOT / "processed")
    return QuranStore()


@lru_cache(maxsize=1)
def _index_store():
    from quran.index_store import IndexStore

    log.info("loading IndexStore")
    return IndexStore()


@lru_cache(maxsize=1)
def _corpus_store():
    from quran.corpus_store import CorpusStore

    store = CorpusStore()
    if not store.available():
        raise RuntimeError(
            f"Corpus missing under {_ROOT / 'processed' / 'corpus'}. "
            "Run scripts/fetch_corpus.py && scripts/build_corpus.py."
        )
    return store


@lru_cache(maxsize=1)
def _hadith_store():
    from quran.hadith_store import HadithStore

    store = HadithStore()
    if not store.available():
        raise RuntimeError(
            f"Hadith data missing under {_ROOT / 'processed' / 'hadith'}. "
            "Run scripts/fetch_hadith.py first."
        )
    return store


@lru_cache(maxsize=1)
def _study_store():
    from quran.study_store import StudyStore

    log.info("loading StudyStore")
    return StudyStore(_quran_store())


def _clamp_limit(limit: int, *, default: int = 20, max_n: int = 50) -> int:
    if limit is None or limit <= 0:
        return default
    return min(int(limit), max_n)


# --- Quran tools ------------------------------------------------------------
@mcp.tool()
def list_surahs() -> list[dict[str, Any]]:
    """List all 114 surahs with number, transliterated name, and ayah count."""
    from quran import surahs

    store = _quran_store()
    return [
        {
            "number": n,
            "name": surahs.name(n),
            "ayah_count": store.ayah_count(n),
        }
        for n in range(1, 115)
    ]


@mcp.tool()
def get_ayah(ref: str) -> dict[str, Any]:
    """Get one ayah by reference like \"2:255\" or \"2 255\". Returns Arabic, Indonesian, and transliterations."""
    from quran import surahs
    from quran.data import parse_ref

    surah, ayah = parse_ref(ref)
    store = _quran_store()
    data = store.get_ayah(surah, ayah)
    if not data:
        raise ValueError(f"ayah not found: {surah}:{ayah}")

    return {
        "ref": f"{surah}:{ayah}",
        "surah": surah,
        "ayah": ayah,
        "surah_name": surahs.name(surah),
        "ar": data.get("text", ""),
        "id": data.get("id", ""),
        "translit_my": store.get_translit(surah, ayah),
        "translit_en": store.get_translit_en(surah, ayah) or data.get("en", ""),
    }


@mcp.tool()
def get_wbw(ref: str) -> dict[str, Any]:
    """Word-by-word breakdown for an ayah (\"1:1\"). Each word has Arabic, Indonesian gloss, and translit."""
    from quran import surahs
    from quran.data import parse_ref

    surah, ayah = parse_ref(ref)
    store = _quran_store()
    words = store.get_wbw(surah, ayah)
    if not words:
        raise ValueError(f"wbw not found: {surah}:{ayah}")

    return {
        "ref": f"{surah}:{ayah}",
        "surah": surah,
        "ayah": ayah,
        "surah_name": surahs.name(surah),
        "words": [
            {
                "position": w.get("position"),
                "ar": w.get("ar", ""),
                "id": w.get("id", ""),
                "translit": w.get("translit", ""),
            }
            for w in words
        ],
    }


@mcp.tool()
def find_ayah(
    query: str,
    field: SearchField = "all",
    exact: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Search Quran text. Fields: all | ar (Arabic, diacritics ignored) | id (Indonesian) | my | en | wbw | wbw_id. Substring by default; exact=True for whole-token match."""
    from quran.search import search

    q = (query or "").strip()
    if not q:
        raise ValueError("query must not be empty")

    limit = _clamp_limit(limit)
    offset = max(int(offset or 0), 0)
    matches = search(_quran_store(), q, field=field, exact=exact)
    total = len(matches)
    page = matches[offset : offset + limit]
    return {
        "query": q,
        "field": field,
        "exact": exact,
        "total": total,
        "offset": offset,
        "limit": limit,
        "results": [
            {
                "ref": f"{m.surah}:{m.ayah}",
                "surah": m.surah,
                "ayah": m.ayah,
                "field": m.field,
                "snippet": m.snippet,
            }
            for m in page
        ],
    }


def _require_ayah(ref: str) -> tuple[int, int]:
    from quran.data import parse_ref

    surah, ayah = parse_ref(ref)
    if not _quran_store().get_ayah(surah, ayah):
        raise ValueError(f"ayah not found: {surah}:{ayah}")
    return surah, ayah


@mcp.tool()
def get_tafsir(ref: str, source: TafsirSource = "all") -> dict[str, Any]:
    """Indonesian tafsir of one ayah: Jalalayn, Al-Muntakhab, Al-Mukhtashar, As-Sa'di. An entry can cover a range (from/to). inferred=true: the tafsir does not name this ayah, the closest passage is returned. Quote unchanged, with source and version."""
    surah, ayah = _require_ayah(ref)
    tafsirs = _study_store().tafsirs(surah, ayah)
    return {
        "ref": f"{surah}:{ayah}",
        "tafsirs": [t for t in tafsirs if source in ("all", t["id"])],
    }


@mcp.tool()
def get_findings(ref: str) -> dict[str, Any]:
    """Paper findings, word switches (near-identical ayahs that differ in one word) and oaths (what is sworn by, and the statement it supports) for one ayah. Paper claims are the authors' opinions, not a consensus. books holds our summaries of classical books, each with its Arabic quote. review_notes, comparisons, reading, patterns and an oath's topic are this project's own notes: never present them as tafsir. Most ayahs have none."""
    surah, ayah = _require_ayah(ref)
    return {"ref": f"{surah}:{ayah}", **_study_store().findings(surah, ayah)}


# --- Thematic index ---------------------------------------------------------
@mcp.tool()
def list_index_sources() -> list[dict[str, Any]]:
    """List thematic index sources (v2 groups/topics default; v1 A–Z keyword index)."""
    return _index_store().sources()


@mcp.tool()
def find_index_topics(
    query: str = "",
    source: IndexSource = "v2",
    exact: bool = False,
    limit: int = 30,
    offset: int = 0,
) -> dict[str, Any]:
    """Search thematic index topics (and v2 group/section names). Empty query lists all topics."""
    limit = _clamp_limit(limit, default=30)
    offset = max(int(offset or 0), 0)
    topics = _index_store().list_topics(source, q=query or "", exact=exact)
    total = len(topics)
    return {
        "source": source,
        "query": query or None,
        "exact": exact,
        "total": total,
        "offset": offset,
        "limit": limit,
        "topics": topics[offset : offset + limit],
    }


@mcp.tool()
def list_index_subtopics(topic: str, source: IndexSource = "v2") -> dict[str, Any]:
    """List sub-topics under a thematic index topic (use exact topic name from find_index_topics)."""
    store = _index_store()
    if not store.has_topic(source, topic):
        raise ValueError(f"topic not found in {source}: {topic}")
    subs = store.list_sub_topics(source, topic)
    return {
        "source": source,
        "topic": topic,
        "total": len(subs),
        "sub_topics": subs,
    }


@mcp.tool()
def list_index_ayahs(
    topic: str,
    sub_topic: str,
    source: IndexSource = "v2",
) -> dict[str, Any]:
    """List ayah refs for a topic › sub_topic pair from the thematic index."""
    store = _index_store()
    if not store.has_sub_topic(source, topic, sub_topic):
        raise ValueError(f"not found in {source}: {topic} › {sub_topic}")
    ayahs = store.list_ayahs(source, topic, sub_topic)
    return {
        "source": source,
        "topic": topic,
        "sub_topic": sub_topic,
        "total": len(ayahs),
        "ayahs": ayahs,
    }


@mcp.tool()
def index_tags_for_ayah(ref: str) -> dict[str, Any]:
    """Return thematic index tags linked to an ayah (\"2:255\")."""
    from quran.data import parse_ref

    surah, ayah = parse_ref(ref)
    tags = _index_store().tags_for_ayah(surah, ayah)
    return {
        "ref": f"{surah}:{ayah}",
        "surah": surah,
        "ayah": ayah,
        "total": len(tags),
        "tags": tags,
    }


# --- Corpus / roots ---------------------------------------------------------
@mcp.tool()
def corpus_stats() -> dict[str, Any]:
    """Corpus morphology stats (root/lemma/token counts, letter index summary)."""
    return _corpus_store().stats()


@mcp.tool()
def corpus_search(query: str, limit: int = 20) -> dict[str, Any]:
    """Search corpus by Arabic root, lemma, or word form."""
    q = (query or "").strip()
    if not q:
        raise ValueError("query must not be empty")
    return _corpus_store().search(q, limit=_clamp_limit(limit))


@mcp.tool()
def list_roots(
    query: str = "",
    letter: str = "",
    limit: int = 30,
    offset: int = 0,
) -> dict[str, Any]:
    """Browse Arabic roots. Pass letter (e.g. ق) or query substring; empty lists letter summary."""
    corpus = _corpus_store()
    letter = (letter or "").strip()
    if letter:
        roots = corpus.roots_for_letter(letter)
        return {
            "letter": letter,
            "total": len(roots),
            "roots": roots,
        }

    query = (query or "").strip()
    if not query:
        return {
            "letters": corpus.letters(),
            "hint": "Pass letter=ق or query=رحم to list roots",
        }

    limit = _clamp_limit(limit, default=30, max_n=100)
    offset = max(int(offset or 0), 0)
    return corpus.list_roots(q=query, limit=limit, offset=offset)


@mcp.tool()
def get_root(
    key: str,
    lemma: str = "",
    gloss_group: str = "",
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Root detail with lemmas, gloss groups, and occurrence page. Key is Arabic root letters (e.g. رحم)."""
    key = (key or "").strip()
    if not key:
        raise ValueError("key must not be empty")
    limit = _clamp_limit(limit)
    offset = max(int(offset or 0), 0)
    try:
        return _corpus_store().root_detail(
            key,
            lemma=lemma or "",
            gloss_group=gloss_group or "",
            limit=limit,
            offset=offset,
        )
    except KeyError as exc:
        raise ValueError(f"root not found: {key}") from exc


@mcp.tool()
def get_lemma(
    key: str,
    gloss_group: str = "",
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Lemma detail with gloss groups and occurrence page."""
    key = (key or "").strip()
    if not key:
        raise ValueError("key must not be empty")
    limit = _clamp_limit(limit)
    offset = max(int(offset or 0), 0)
    try:
        return _corpus_store().lemma_detail(
            key,
            gloss_group=gloss_group or "",
            limit=limit,
            offset=offset,
        )
    except KeyError as exc:
        raise ValueError(f"lemma not found: {key}") from exc


@mcp.tool()
def roots_for_ayah(ref: str) -> dict[str, Any]:
    """List distinct Arabic roots present in an ayah (\"1:1\")."""
    from quran.data import parse_ref

    surah, ayah = parse_ref(ref)
    roots = _corpus_store().roots_for_ayah(surah, ayah)
    return {
        "ref": f"{surah}:{ayah}",
        "surah": surah,
        "ayah": ayah,
        "total": len(roots),
        "roots": roots,
    }


@mcp.tool()
def find_meanings(
    query: str = "",
    limit: int = 30,
    offset: int = 0,
) -> dict[str, Any]:
    """Search Indonesian gloss-group meanings that map to Arabic roots. Empty query returns a page of all."""
    limit = _clamp_limit(limit, default=30)
    offset = max(int(offset or 0), 0)
    return _corpus_store().list_meanings(q=query or "", limit=limit, offset=offset)


@mcp.tool()
def get_meaning(key: str) -> dict[str, Any]:
    """Meaning detail: Indonesian gloss group → related Arabic roots (key from find_meanings)."""
    key = (key or "").strip()
    if not key:
        raise ValueError("key must not be empty")
    try:
        return _corpus_store().meaning_detail(key)
    except KeyError as exc:
        raise ValueError(f"meaning not found: {key}") from exc


# --- Hadith tools -----------------------------------------------------------
@mcp.tool()
def list_hadith_books() -> list[dict[str, Any]]:
    """List available hadith books (slug, name, count)."""
    return _hadith_store().books()


@mcp.tool()
def get_hadith(ref: str) -> dict[str, Any]:
    """Get one hadith by ref like \"bukhari:1\" or \"muslim:55\". Returns Arabic + Indonesian."""
    store = _hadith_store()
    parsed = store.parse_ref(ref)
    if not parsed:
        books = ", ".join(b["slug"] for b in store.books())
        raise ValueError(
            f"invalid hadith ref: {ref!r}. Expected book:number "
            f"(books: {books})"
        )
    slug, number = parsed
    row = store.get(slug, number)
    if not row:
        raise ValueError(f"hadith not found: {slug}:{number}")
    return row


@mcp.tool()
def find_hadith(
    query: str,
    book: str = "",
    exact: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Search hadith Indonesian text. Optional book slug filter (e.g. bukhari)."""
    q = (query or "").strip()
    if not q:
        raise ValueError("query must not be empty")

    limit = _clamp_limit(limit)
    offset = max(int(offset or 0), 0)
    results, total = _hadith_store().search(
        q,
        book=book or "",
        exact=exact,
        limit=limit,
        offset=offset,
    )
    return {
        "query": q,
        "book": book or None,
        "exact": exact,
        "total": total,
        "offset": offset,
        "limit": limit,
        "results": results,
    }


def main() -> None:
    log.info("quran-mcp starting (data root: %s)", _ROOT)
    mcp.run()


if __name__ == "__main__":
    main()
