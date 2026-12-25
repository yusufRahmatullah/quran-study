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

mcp = FastMCP(
    "quran",
    instructions=(
        "Quran and hadith study data, read from local files. To study one ayah start with study_ayah; "
        "to study a word start with find_thesaurus_words or get_root; for a theme use find_index_topics. "
        "Quote ayahs, tafsir and hadith unchanged and with their ref. Keep apart who says what: a tafsir, "
        "a paper (its author's opinion), a classical book, and this project's own notes (each tool says "
        "which fields those are). When nothing is found, say so instead of filling the gap."
    ),
)

SearchField = Literal["all", "ar", "my", "en", "wbw", "id", "wbw_id"]
IndexSource = Literal["v1", "v2"]
WordField = Literal["ar", "ar_norm", "id", "en"]
OathObject = Literal["", "allah", "time", "sky", "nature", "angel", "human", "quran", "place", "other"]
ClaimVerdict = Literal["", "supported", "partly", "not_supported", "too_few"]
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


@lru_cache(maxsize=1)
def _thesaurus_store():
    from quran.thesaurus_store import ThesaurusStore

    log.info("loading ThesaurusStore")
    return ThesaurusStore(_quran_store())


@lru_cache(maxsize=1)
def _graph_store():
    from quran.graph_store import GraphStore

    log.info("loading GraphStore")
    return GraphStore()


@lru_cache(maxsize=1)
def _page_store():
    from quran.page_store import PageStore

    return PageStore()


@lru_cache(maxsize=1)
def _stats_store():
    from quran.wbw_stats_store import WbwStatsStore

    return WbwStatsStore()


@lru_cache(maxsize=1)
def _treebank_store():
    from quran.treebank_store import TreebankStore

    log.info("loading TreebankStore")
    return TreebankStore()


@lru_cache(maxsize=1)
def _norm_words() -> dict[tuple[int, int], list[str]]:
    """Every ayah as a list of words without diacritics."""
    from quran.ar_norm import normalize_ar

    store = _quran_store()
    return {key: [normalize_ar(w["ar"]) for w in store.get_wbw(*key)] for key, _ in store.iter_arabic()}


# --- helpers ----------------------------------------------------------------
def _required(query: str) -> str:
    q = (query or "").strip()
    if not q:
        raise ValueError("query must not be empty")
    return q


def _paged(name: str, rows: list, limit: int, offset: int, **extra: Any) -> dict[str, Any]:
    limit, offset = _clamp_limit(limit), max(offset, 0)
    return {**extra, "total": len(rows), "offset": offset, "limit": limit, name: rows[offset : offset + limit]}


def _require_surah(surah: int) -> int:
    if not 1 <= surah <= 114:
        raise ValueError(f"surah must be 1-114: {surah}")
    return surah


def _surah_brief(surah: int) -> dict[str, Any]:
    from quran import surahs

    return {"surah": surah, "surah_name": surahs.name(surah), "ayah_count": _quran_store().ayah_count(surah)}


def _ayah_text(surah: int, ayah: int) -> dict[str, Any]:
    data = _quran_store().get_ayah(surah, ayah)
    return {"ref": f"{surah}:{ayah}", "ar": data.get("text", ""), "id": data.get("id", "")}


def _line_text(line: dict[str, Any]) -> dict[str, Any]:
    """One printed mushaf line: a surah header, the basmalah, or words with (n) after ayah n."""
    if line["type"] != "text":
        return {"line": line["line"], "type": line["type"], "surah": line["surah"]}
    words = []
    for token in line["tokens"]:
        surah, ayah, *position = map(int, token.split(":"))
        words.append(_quran_store().get_wbw(surah, ayah)[position[0] - 1]["ar"] if position else f"({ayah})")
    return {"line": line["line"], "type": "text", "ar": " ".join(words)}


def _excerpt_text(part: dict[str, Any]) -> dict[str, Any]:
    """An excerpt as plain text, with the word in question in [brackets]."""
    def join(key: str) -> str:
        words = " ".join(f"[{w[key]}]" if w["hit"] else w[key] for w in part["words"])
        return ("… " if part["cut_start"] else "") + words + (" …" if part["cut_end"] else "")

    return {"ref": part["ref"], "ar": join("ar"), "id": join("id")}


def _thesaurus_key(word: str) -> str:
    """The thesaurus spelling of a word typed with or without diacritics."""
    from quran.ar_norm import normalize_ar

    hits = _thesaurus_store().search(_required(word))
    same = [h for h in hits if h["word"] == word.strip()] or [h for h in hits if normalize_ar(h["word"]) == normalize_ar(word)]
    if len(same) == 1:
        return same[0]["word"]
    names = "; ".join(f"{h['word']} ({', '.join(h['meanings'])})" for h in same or hits)
    raise ValueError(f"no single word matches {word!r}. Candidates: {names or 'none'}")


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
    """Word-by-word breakdown for an ayah (\"1:1\"). Each word has Arabic, Indonesian gloss, translit, root and lemma."""
    from quran import surahs
    from quran.data import parse_ref

    surah, ayah = parse_ref(ref)
    store = _quran_store()
    words = store.get_wbw(surah, ayah)
    if not words:
        raise ValueError(f"wbw not found: {surah}:{ayah}")
    tokens = _corpus_store().tokens_for_ayah(surah, ayah)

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
                "root": tokens.get(str(w.get("position")), {}).get("root"),
                "lemma": tokens.get(str(w.get("position")), {}).get("lemma"),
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


# --- Reading ----------------------------------------------------------------
@mcp.tool()
def get_ayahs(ref: str) -> dict[str, Any]:
    """Several ayahs of one surah: a range ("2:255-257") or a whole surah ("112"). At most 50 per call; next_ref is the range to ask for next."""
    first, _, last = ref.strip().partition("-")
    if ":" in first:
        surah, start = _require_ayah(first)
        end = int(last) if last else start
    else:
        surah, start = _require_surah(int(first)), 1
        end = 286
    count = _quran_store().ayah_count(surah)
    end = min(end, count)
    if end < start:
        raise ValueError(f"range ends before it starts: {ref}")
    stop = min(end, start + 49)
    return {
        **_surah_brief(surah),
        "ref": f"{surah}:{start}-{stop}",
        "ayahs": [_ayah_text(surah, n) for n in range(start, stop + 1)],
        "next_ref": f"{surah}:{stop + 1}-{end}" if stop < end else None,
    }


@mcp.tool()
def random_ayah() -> dict[str, Any]:
    """One random ayah, every ayah equally likely."""
    import random

    return get_ayah("{0[0]}:{0[1]}".format(random.choice([key for key, _ in _quran_store().iter_arabic()])))


@mcp.tool()
def surah_info(surah: int) -> dict[str, Any]:
    """One surah: ayah and word counts, mushaf pages, juz, how many of its ayahs have oaths, word switches or paper claims, and its most used roots."""
    from collections import Counter

    _require_surah(surah)
    pages: list[int] = []
    juz: set[int] = set()
    noted: dict[str, list[str]] = {"oaths": [], "word_switches": [], "paper_claims": []}
    roots: Counter[str] = Counter()
    for ayah in range(1, _quran_store().ayah_count(surah) + 1):
        page = _page_store().page_for_ref(surah, ayah)
        if page not in pages:
            pages.append(page)
        juz.update(r["juz"] for r in _page_store().get_page(page)["ayahs"] if (r["surah"], r["ayah"]) == (surah, ayah))
        found = _study_store().findings(surah, ayah)
        for key, name in (("oaths", "oaths"), ("switches", "word_switches"), ("papers", "paper_claims")):
            if found[key]:
                noted[name].append(f"{surah}:{ayah}")
        roots.update(t["root"] for t in _corpus_store().tokens_for_ayah(surah, ayah).values() if t.get("root"))
    return {
        **_surah_brief(surah),
        "stats": _stats_store().surah_stats(surah),
        "pages": pages,
        "juz": sorted(juz),
        "ayahs_with": noted,
        "top_roots": [{"root": r, "count": n} for r, n in roots.most_common(15)],
    }


@mcp.tool()
def get_page(page: int = 0, ref: str = "", lines: bool = False) -> dict[str, Any]:
    """One page of the 604-page Madinah mushaf, by page number or by an ayah on it. lines=True adds the 15 printed lines, useful for memorizing."""
    store = _page_store()
    if ref:
        page = store.page_for_ref(*_require_ayah(ref))
    data = store.get_page(page)
    if not data:
        raise ValueError(f"page must be 1-604, or pass ref: {page}")
    out = {
        "page": page,
        "juz": data["juz"],
        "ayahs": [{**_ayah_text(r["surah"], r["ayah"]), "juz": r["juz"], "hizb_quarter": r["hizb_quarter"]} for r in data["ayahs"]],
    }
    if lines:
        out["lines"] = [_line_text(line) for line in store.lines(page)]
    return out


@mcp.tool()
def get_juz(juz: int) -> dict[str, Any]:
    """Where a juz (1-30) starts and ends, its pages, and the ayah range of each surah in it."""
    store = _page_store()
    rows = [(p, r) for p in range(1, store.page_count() + 1) for r in store.get_page(p)["ayahs"] if r["juz"] == juz]
    if not rows:
        raise ValueError(f"juz must be 1-30: {juz}")
    spans: dict[int, list[int]] = {}
    for _, r in rows:
        spans.setdefault(r["surah"], []).append(r["ayah"])
    return {
        "juz": juz,
        "from": rows[0][1]["ref"],
        "to": rows[-1][1]["ref"],
        "first_page": rows[0][0],
        "last_page": rows[-1][0],
        "ayah_count": len(rows),
        "surahs": [{**_surah_brief(s), "ref": f"{s}:{a[0]}-{a[-1]}"} for s, a in spans.items()],
    }


# --- Study ------------------------------------------------------------------
@mcp.tool()
def study_ayah(ref: str) -> dict[str, Any]:
    """Start here to study one ayah: its text, its words with root and lemma, topics, the closest related ayahs, and how much more there is (tafsir, papers, word switches, oaths, hadith) with the tool that returns it."""
    surah, ayah = _require_ayah(ref)
    ref = f"{surah}:{ayah}"
    found = _study_store().findings(surah, ayah)
    return {
        **_ayah_text(surah, ayah),
        "surah_name": _surah_brief(surah)["surah_name"],
        "page": _page_store().page_for_ref(surah, ayah),
        "words": get_wbw(ref)["words"],
        "topics": _index_store().tags_for_ayah(surah, ayah),
        "related": [n["ref"] for n in _graph_store().neighbors_for(surah, ayah, limit=5)["neighbors"]],
        "more": {
            "get_tafsir": [t["title"] for t in _study_store().tafsirs(surah, ayah)],
            "get_findings": {
                "papers": [p["title"] for p in found["papers"]],
                "word_switches": [s["observation"] for s in found["switches"]],
                "oaths": [o["answer"]["text"] for o in found["oaths"]],
            },
            "hadith_for_ayah": len(_hadith_store().hadith_citing(surah, ayah)),
        },
    }


@mcp.tool()
def find_tafsir(query: str, source: TafsirSource = "all", limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Search inside the Indonesian tafsirs for a word or phrase. Returns a snippet per passage; read the whole passage with get_tafsir before quoting it."""
    return _paged("results", _study_store().search_tafsir(_required(query), source), limit, offset, query=query)


@mcp.tool()
def list_papers(query: str = "", root: str = "") -> list[dict[str, Any]]:
    """Papers about the Quran in this repo, with method, question and roots studied. Filter by text in the title or question, or by an Arabic root."""
    from quran.ar_norm import normalize_ar

    q = query.strip().casefold()
    keep = ("id", "title", "authors", "year", "journal", "url", "license", "roots", "method", "question")
    return [
        {**{k: p[k] for k in keep}, "claim_count": len(p["claims"])}
        for p in _study_store().all_papers()
        if q in f"{p['title']} {p['question']}".casefold()
        and (not root or normalize_ar(root) in map(normalize_ar, p["roots"]))
    ]


@mcp.tool()
def get_paper(id: str) -> dict[str, Any]:
    """One paper with every claim (text in our words, a verbatim quote, its PDF page, its ayahs). check (our own count of the claim), review_notes and comparisons are this project's remarks, not the paper's."""
    for paper in _study_store().all_papers():
        if paper["id"] == id:
            claims = {c["id"] for c in paper["claims"]}
            return {**paper, "comparisons": [c for c in _study_store().all_comparisons() if claims & set(c["claims"])]}
    raise ValueError(f"paper not found: {id} (ids come from list_papers)")


@mcp.tool()
def find_paper_claims(query: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Search the claims of all papers (our Indonesian wording and the verbatim quote). A claim is its author's opinion."""
    q = _required(query).casefold()
    hits = [
        {**c, "paper": {"id": p["id"], "title": p["title"], "year": p["year"], "url": p["url"]}}
        for p in _study_store().all_papers()
        for c in p["claims"]
        if q in f"{c['text']} {c['quote']}".casefold()
    ]
    return _paged("claims", hits, limit, offset, query=query)


@mcp.tool()
def list_claim_checks(verdict: ClaimVerdict = "", limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Paper claims that this project tested by counting in the whole Quran, with the result. The count tests the pattern, not the paper's explanation of it. Claims without a check cannot be settled by counting."""
    hits = [
        {"paper": p["id"], "year": p["year"], **{k: c[k] for k in ("id", "text", "check")}}
        for p in _study_store().all_papers()
        for c in p["claims"]
        if c["check"] and verdict in ("", c["check"]["verdict"])
    ]
    return _paged("checks", hits, limit, offset)


@mcp.tool()
def list_paper_comparisons() -> list[dict[str, Any]]:
    """This project's own notes that put claims of several papers side by side: where they agree, differ, or complete each other."""
    return _study_store().all_comparisons()


@mcp.tool()
def list_oaths(
    query: str = "", speaker: str = "", object_kind: OathObject = "", topic: str = "", limit: int = 20, offset: int = 0
) -> dict[str, Any]:
    """All oaths in the Quran: who swears (speaker: allah, prophet, or a name), by what, and the statement it supports. topic (what the statement is about): reckoning, human, quran, messenger, tawhid, other. patterns and topic are this project's own notes."""
    q = query.strip().casefold()
    data = _study_store().all_oaths()
    hits = [
        {k: v for k, v in o.items() if k != "patterns"}
        for o in data["oaths"]
        if speaker.casefold() in o["speaker"].casefold()
        and (not object_kind or any(x["kind"] == object_kind for x in o["objects"]))
        and (not topic or o["topic"] == topic)
        and q in " ".join([o["answer"]["text"] or "", *(x["label"] for x in o["objects"])]).casefold()
    ]
    return {"patterns": data["patterns"], **_paged("oaths", hits, limit, offset)}


@mcp.tool()
def list_word_switches(
    query: str = "", status: Literal["", "explained", "context", "open"] = "", limit: int = 20, offset: int = 0
) -> dict[str, Any]:
    """Pairs of near-identical ayahs that differ in a word. status: explained (a tafsir, classical book or paper gives the reason), context (only our reading of the context), open (no reason found). Full detail: get_findings on one of the refs."""
    q = query.strip().casefold()
    hits = [
        {
            "id": s["id"],
            "ayahs": [{"ref": a["ref"], "words": [w["text"] for w in a["words"]]} for a in s["ayahs"]],
            "observation": s["observation"],
            "status": s["status"],
            "our_reading": s["reading"],
        }
        for s in _study_store().all_switches()
        if status in ("", s["status"]) and q in f"{s['observation']} {s['reading']}".casefold()
    ]
    return _paged("switches", hits, limit, offset)


# --- Between ayahs ----------------------------------------------------------
@mcp.tool()
def related_ayahs(ref: str, limit: int = 10) -> dict[str, Any]:
    """Ayahs that share the most topics of the thematic index with this one, each with the shared topics."""
    surah, ayah = _require_ayah(ref)
    data = _graph_store().neighbors_for(surah, ayah, limit=_clamp_limit(limit, default=10, max_n=30))
    return {
        "ref": f"{surah}:{ayah}",
        "total": data["total"],
        "weight_formula": data["weight_formula"],
        "related": [
            {
                **_ayah_text(n["surah"], n["ayah"]),
                "weight": n["weight"],
                "shared": [" › ".join(filter(None, (s["topic"], s["sub_topic"]))) for s in n["shared"]],
            }
            for n in data["neighbors"]
        ],
    }


@mcp.tool()
def similar_ayahs(ref: str, limit: int = 10) -> dict[str, Any]:
    """Ayahs with almost the same wording (ayat mutasyabihat). score is the share of words in common, diacritics ignored: 1.0 means the same words. Use compare_ayahs to see what differs."""
    from collections import Counter

    surah, ayah = _require_ayah(ref)
    words = _norm_words()
    mine = Counter(words[(surah, ayah)])
    scored = []
    for key, other in words.items():
        score = 2 * sum((mine & Counter(other)).values()) / (mine.total() + len(other))
        if key != (surah, ayah) and score >= 0.4:
            scored.append((-score, key))
    top = sorted(scored)[: _clamp_limit(limit, default=10, max_n=30)]
    return {
        "ref": f"{surah}:{ayah}",
        "total": len(scored),
        "similar": [{**_ayah_text(*key), "score": round(-score, 2)} for score, key in top],
    }


@mcp.tool()
def compare_ayahs(ref_a: str, ref_b: str) -> dict[str, Any]:
    """Two ayahs side by side: the words that differ, the roots they share, and the topics they share."""
    from difflib import SequenceMatcher

    a, b = _require_ayah(ref_a), _require_ayah(ref_b)
    text = [[w["ar"] for w in _quran_store().get_wbw(*x)] for x in (a, b)]
    norm = _norm_words()
    ops = SequenceMatcher(None, norm[a], norm[b], autojunk=False).get_opcodes()
    tags = [{(t["topic"], t["sub_topic"]) for t in _index_store().tags_for_ayah(*x)} for x in (a, b)]
    return {
        "a": _ayah_text(*a),
        "b": _ayah_text(*b),
        "different_words": [
            {"a": " ".join(text[0][i:j]), "b": " ".join(text[1][k:m])} for op, i, j, k, m in ops if op != "equal"
        ],
        "shared_roots": [r["key"] for r in _corpus_store().shared_roots(*a, *b)],
        "shared_topics": [" › ".join(filter(None, t)) for t in sorted(tags[0] & tags[1], key=str)],
    }


@mcp.tool()
def ayahs_with_roots(roots: list[str], limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Ayahs that contain every one of the given Arabic roots, e.g. ["صبر", "صلو"]: where two ideas meet."""
    try:
        refs = _corpus_store().ayahs_with(roots, [])
    except KeyError as exc:
        raise ValueError(f"root not found: {exc.args[0]}") from exc
    page = _paged("ayahs", refs, limit, offset, roots=roots)
    return {**page, "ayahs": [_ayah_text(*r) for r in page["ayahs"]]}


# --- Words ------------------------------------------------------------------
@mcp.tool()
def get_grammar(ref: str) -> dict[str, Any]:
    """Morphology of every word in an ayah: its segments with pos (N noun, V verb, P particle or prefix), root, lemma and features (DET, gender, number, case, verb form), from the Quranic Arabic Corpus."""
    surah, ayah = _require_ayah(ref)
    data = _treebank_store().for_ayah(surah, ayah)
    return {
        "ref": data["ref"],
        "url": data["corpus_treebank_url"],
        "words": [
            {
                **{k: w[k] for k in ("position", "ar", "id", "en")},
                "segments": [
                    {**{k: s[k] for k in ("ar", "role", "pos", "root", "lemma")}, "features": s["features"].get("tags", "")}
                    for s in w["segments"]
                ],
            }
            for w in data["words"]
        ],
    }


@mcp.tool()
def quran_stats() -> dict[str, Any]:
    """Whole-Quran counts: ayahs, words, unique words, longest and shortest surah or ayah."""
    return _stats_store().stats()["global"]


@mcp.tool()
def top_words(field: WordField = "ar_norm", limit: int = 30, content_only: bool = False) -> list[dict[str, Any]]:
    """Most frequent words. field: ar_norm (Arabic without diacritics), id or en (word-by-word glosses). content_only drops function words, for id and en."""
    return _stats_store().top_words(field, limit=_clamp_limit(limit, default=30), content_only=content_only)


@mcp.tool()
def find_words(query: str, field: WordField = "id", limit: int = 30, offset: int = 0) -> dict[str, Any]:
    """Search the catalog of word forms and glosses, with how often each occurs. Pass a key it returns to word_occurrences."""
    from quran.ar_norm import normalize_ar

    q = normalize_ar(_required(query)) if field == "ar_norm" else _required(query)
    return _stats_store().list_words(field, q=q, limit=_clamp_limit(limit, default=30), offset=max(offset, 0))


@mcp.tool()
def word_occurrences(key: str, field: WordField = "id", limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Every place where a gloss or word form occurs, e.g. all words translated "hati". Counting by gloss also shows which Arabic words hide behind one translation."""
    try:
        return _stats_store().word_detail(field, key, limit=_clamp_limit(limit), offset=max(offset, 0))
    except KeyError as exc:
        raise ValueError(f"word not found in {field}: {key} (keys come from find_words)") from exc


# --- Thesaurus --------------------------------------------------------------
@mcp.tool()
def find_thesaurus_words(query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Find a Quranic word in the thesaurus by Indonesian meaning ("takut"), Arabic form or root."""
    return _thesaurus_store().search(_required(query), limit=_clamp_limit(limit))


@mcp.tool()
def get_thesaurus_word(word: str, examples: bool = False) -> dict[str, Any]:
    """One Quranic word with its meanings, near-synonyms from other roots, and other words of its root. difference (al-Askari) and root_note (al-Raghib) are our summaries of classical books, each with its Arabic quote and page. strong=true: the English gloss agrees too. Near-synonyms come from equal translations, so never call two words identical. Diacritics may be left out; when several words fit, the error lists them."""
    word = _thesaurus_key(word)
    data = _thesaurus_store().word(word)
    del data["field"]  # get_word_field
    for meaning in data["meanings"]:
        shown = meaning.pop("examples")
        if examples:
            meaning["examples"] = [_excerpt_text(e) for e in shown]
        for near in meaning["near"]:
            near["together"] = [e["ref"] for e in near["together"]]
            # one note per root: al-Raghib's text is long and repeats across meanings
            near["root_note"] = near["root_note"] and near["root_note"]["text"]
            near["difference"] = near["difference"] and near["difference"]["text"]
    return data


@mcp.tool()
def get_word_field(word: str, examples: bool = False) -> dict[str, Any]:
    """The semantic field of one Quranic word. companions: words that share its ayahs more than chance (together = ayahs with both, times_chance = how many times more than expected). phrases: neighbours by grammatical pattern (described_as, describes, of, has, and, does, undergoes, done_by, done_to), read from word order and case, so a few can be wrong. These are counts, a lead for study: they show what is mentioned together, not why. Rare words (under 4 ayahs) have no companions. meanings=null: not in the thesaurus, such as a name."""
    word = _thesaurus_key(word)
    field = _thesaurus_store().field(word)
    for row in field["companions"] if field else []:
        row["refs"] = [_excerpt_text(e) if examples else e["ref"] for e in row["refs"]]
    return {"word": word, "field": field}


@mcp.tool()
def compare_words(word_a: str, word_b: str) -> dict[str, Any]:
    """How two Quranic words differ: their meanings, what al-Askari says about the pair, what al-Raghib says about each root (with Arabic quote and page), and ayahs where both occur. difference is null when al-Askari does not cover the pair."""
    store = _thesaurus_store()
    a, b = _thesaurus_key(word_a), _thesaurus_key(word_b)
    words = [store.word(w) for w in (a, b)]
    refs = _corpus_store().ayahs_with([], [a, b])
    return {
        "words": [{**{k: w[k] for k in ("word", "root", "count", "root_note")}, "meanings": [{"id": m["id"], "count": m["count"]} for m in w["meanings"]]} for w in words],
        "difference": store.difference(words[0]["root"], words[1]["root"]),
        "shared_meanings": sorted({m["id"] for m in words[0]["meanings"]} & {m["id"] for m in words[1]["meanings"]}),
        "both_in_total": len(refs),
        "both_in": [_ayah_text(*r) for r in refs[:10]],
    }


@mcp.tool()
def find_classical_notes(query: str = "", limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Notes from two classical books on word meaning: al-Askari on how two near-synonyms differ, al-Raghib on what a root means at its origin. Search by Arabic root or by Indonesian text. The Arabic quote is verbatim, the Indonesian text is our summary."""
    found = _thesaurus_store().notes(query)
    hits = [{"kind": "difference", **n} for n in found["differences"]] + [{"kind": "root", **n} for n in found["root_notes"]]
    for hit in hits:
        hit["book"] = f"{hit['book']['author']}, {hit['book']['title']}"
    return _paged("notes", hits, limit, offset, query=query)


@mcp.tool()
def rank_thesaurus_words(
    by: Literal["near_synonyms", "same_root", "meanings", "count", "branch_1", "branch_2"] = "near_synonyms",
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Words with the most branches in the thesaurus. branch_1: shared meanings, plus 1 if other words have its root. branch_2: near-synonyms plus words of the same root."""
    import csv

    with open(_ROOT / "processed" / "thesaurus" / "counts.csv", encoding="utf-8") as f:
        rows = [{k: v if k in ("word", "root") else int(v) for k, v in row.items()} for row in csv.DictReader(f)]
    return _paged("words", sorted(rows, key=lambda r: -r[by]), limit, offset, by=by)


# --- Quran <-> hadith -------------------------------------------------------
@mcp.tool()
def hadith_for_ayah(ref: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """Hadith whose Indonesian text cites this ayah or range ("2:255", "2:255-257"). Only explicit citations: an empty list does not mean no hadith relates to the ayah."""
    first, _, last = ref.strip().partition("-")
    surah, ayah = _require_ayah(first)
    return _paged("hadith", _hadith_store().hadith_citing(surah, ayah, int(last) if last else None), limit, offset, ref=ref)


@mcp.tool()
def ayahs_for_hadith(ref: str) -> dict[str, Any]:
    """Ayahs that one hadith cites ("bukhari:1"), with their text."""
    row = get_hadith(ref)
    cites = _hadith_store().ayahs_cited_by(row["book"], row["number"])
    return {
        "ref": row["ref"],
        "ayahs": [_ayah_text(c["s"], n) for c in cites for n in range(c["a"], c.get("ae", c["a"]) + 1)],
    }


@mcp.tool()
def random_hadith() -> dict[str, Any]:
    """One random hadith from all books."""
    row = _hadith_store().random_ref()
    return get_hadith(f"{row['book']}:{row['number']}")


# --- About the data ---------------------------------------------------------
@mcp.tool()
def list_sources() -> dict[str, Any]:
    """Where every dataset comes from and its licence. Use it to cite, and before you reuse a text elsewhere."""
    notes = _thesaurus_store().notes()
    return {
        **_study_store().sources(),
        "word_books": [notes["differences"][0]["book"], notes["root_notes"][0]["book"]],
        "papers": [{k: p[k] for k in ("id", "title", "year", "url", "license")} for p in _study_store().all_papers()],
        "notice": (_ROOT / "NOTICE").read_text(encoding="utf-8"),
    }


def main() -> None:
    log.info("quran-mcp starting (data root: %s)", _ROOT)
    mcp.run()


if __name__ == "__main__":
    main()
