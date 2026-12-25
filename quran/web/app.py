from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from quran.data import QuranStore
from quran.graph_store import GraphStore
from quran.index_store import IndexStore
from quran.search import search
from quran.study_store import StudyStore
from quran.thesaurus_store import ThesaurusStore
from quran.surahs import name as surah_name
from quran.corpus_store import CorpusStore
from quran.treebank_store import TreebankStore
from quran.page_store import PageStore
from quran.wbw_stats_store import WbwStatsStore
from quran.hadith_store import HadithStore

APP_DIR = Path(__file__).resolve().parent
store = QuranStore()
index_store = IndexStore()
graph_store = GraphStore()
wbw_stats = WbwStatsStore()
corpus_store = CorpusStore()
treebank_store = TreebankStore()
page_store = PageStore()
hadith_store = HadithStore()
study_store = StudyStore(store)
thesaurus_store = ThesaurusStore(store)

app = FastAPI(title='Quran')
app.mount('/static', StaticFiles(directory=APP_DIR / 'static'), name='static')
templates = Jinja2Templates(directory=APP_DIR / 'templates')


def _enrich_related_neighbors(
    surah: int,
    ayah: int,
    neighbors: list[dict],
) -> None:
    if not corpus_store.available():
        return
    for item in neighbors:
        item['shared_roots'] = corpus_store.shared_roots(
            surah, ayah, item['surah'], item['ayah'],
        )


def _ayah_payload(surah: int, ayah: int, *, related_limit: int = 15) -> dict:
    data = store.get_ayah(surah, ayah)
    if not data:
        raise HTTPException(status_code=404, detail='ayah not found')
    payload = {
        'surah': surah,
        'ayah': ayah,
        'ref': f'{surah}:{ayah}',
        'surah_name': surah_name(surah),
        'text': data.get('text', ''),
        'id': data.get('id', ''),
        'en': data.get('en', '') or store.get_translit(surah, ayah),
        'translit_my': store.get_translit(surah, ayah),
        'ayah_count': store.ayah_count(surah),
        'index_tags': index_store.tags_for_ayah(surah, ayah),
        'graph_available': graph_store.available(),
        'wbw_stats_available': wbw_stats.available(),
        'corpus_available': corpus_store.available(),
        'treebank_available': treebank_store.available(),
        'pages_available': page_store.available(),
    }
    if page_store.available():
        payload['page'] = page_store.page_for_ref(surah, ayah)
    if corpus_store.available():
        payload['roots'] = corpus_store.roots_for_ayah(surah, ayah)
    if graph_store.available():
        related = graph_store.neighbors_for(surah, ayah, limit=related_limit)
        for item in related['neighbors']:
            neighbor = store.get_ayah(item['surah'], item['ayah']) or {}
            item['id'] = neighbor.get('id', '')
        _enrich_related_neighbors(surah, ayah, related['neighbors'])
        payload['related'] = related
    return payload


def _hadith_ayahs(book: str, number: int) -> list[dict]:
    """Ayahs a hadith cites, with surah name and a translation snippet."""
    out = []
    for c in hadith_store.ayahs_cited_by(book, number):
        start = int(c['a'])
        end = int(c.get('ae', start))
        first = store.get_ayah(c['s'], start) or {}
        text = first.get('id', '')
        out.append({
            'surah': c['s'],
            'ayah': start,
            'end': end,
            'ref': f"{c['s']}:{start}" + (f'-{end}' if end != start else ''),
            'surah_name': surah_name(c['s']),
            'id': text if len(text) <= 160 else text[:159] + '…',
        })
    return out


@app.get('/', response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, 'index.html', {})


@app.get('/api/meta')
async def meta() -> JSONResponse:
    surahs = []
    for n in range(1, 115):
        surahs.append({
            'number': n,
            'name': surah_name(n),
            'ayah_count': store.ayah_count(n),
        })
    return JSONResponse({
        'surahs': surahs,
        'hadith_available': hadith_store.available(),
    })


@app.get('/api/ayah/{surah}/{ayah}')
async def api_ayah(surah: int, ayah: int) -> JSONResponse:
    return JSONResponse(_ayah_payload(surah, ayah))


MAX_RANGE = 50


@app.get('/api/range/{surah}/{start}/{end}')
async def api_range(surah: int, start: int, end: int) -> JSONResponse:
    """Consecutive ayahs of one surah, for the `?s=&a=&ae=` range view."""
    count = store.ayah_count(surah)
    if not count or start < 1 or start > count:
        raise HTTPException(status_code=404, detail='ayah not found')
    if end < start:
        raise HTTPException(status_code=400, detail='end must be >= start')
    end = min(end, count, start + MAX_RANGE - 1)
    ayahs = []
    for n in range(start, end + 1):
        data = store.get_ayah(surah, n) or {}
        ayahs.append({
            'surah': surah,
            'ayah': n,
            'ref': f'{surah}:{n}',
            'text': data.get('text', ''),
            'id': data.get('id', ''),
            'en': data.get('en', '') or store.get_translit(surah, n),
            'translit_my': store.get_translit(surah, n),
        })
    return JSONResponse({
        'surah': surah,
        'surah_name': surah_name(surah),
        'start': start,
        'end': end,
        'ayah_count': count,
        'max_range': MAX_RANGE,
        'ayahs': ayahs,
    })


@app.get('/api/ayah/{surah}/{ayah}/hadith')
async def api_ayah_hadith(
    surah: int,
    ayah: int,
    end: int = Query(0, ge=0),
) -> JSONResponse:
    """Hadith that explicitly cite this ayah (or any ayah up to `end`)."""
    count = store.ayah_count(surah)
    if not count or ayah < 1 or ayah > count:
        raise HTTPException(status_code=404, detail='ayah not found')
    last = min(max(end, ayah), count, ayah + MAX_RANGE - 1)
    if not hadith_store.available() or not hadith_store.xref_available():
        return JSONResponse({
            'available': False, 'surah': surah, 'ayah': ayah, 'end': last,
            'total': 0, 'hadith': [],
        })
    rows = hadith_store.hadith_citing(surah, ayah, last)
    return JSONResponse({
        'available': True,
        'surah': surah,
        'ayah': ayah,
        'end': last,
        'total': len(rows),
        'hadith': rows,
    })


@app.get('/api/ayah/{surah}/{ayah}/study')
async def api_ayah_study(surah: int, ayah: int) -> JSONResponse:
    """Tafsirs, paper findings, word switches and oaths for one ayah."""
    if not store.get_ayah(surah, ayah):
        raise HTTPException(status_code=404, detail='ayah not found')
    return JSONResponse({
        'tafsirs': study_store.tafsirs(surah, ayah),
        **study_store.findings(surah, ayah),
    })


@app.get('/api/oaths')
async def api_oaths() -> JSONResponse:
    """Every oath in the Quran, for the Oaths tab."""
    return JSONResponse(study_store.all_oaths())


@app.get('/api/thesaurus')
async def api_thesaurus_search(q: str = Query('')) -> JSONResponse:
    """Words by Arabic form, root, or Indonesian meaning."""
    return JSONResponse({'words': thesaurus_store.search(q)})


@app.get('/api/thesaurus/{word}')
async def api_thesaurus_word(word: str) -> JSONResponse:
    """Near-synonyms and root family of one word (lemma)."""
    try:
        return JSONResponse(thesaurus_store.word(word))
    except KeyError:
        raise HTTPException(status_code=404, detail='word not found') from None


@app.get('/api/wbw/{surah}/{ayah}')
async def api_wbw(surah: int, ayah: int) -> JSONResponse:
    words = store.get_wbw(surah, ayah)
    if not words:
        raise HTTPException(status_code=404, detail='word-by-word data not found')
    payload = _ayah_payload(surah, ayah)
    if corpus_store.available():
        morph = corpus_store.tokens_for_ayah(surah, ayah)
        for word in words:
            pos_key = str(word.get('position', ''))
            meta = morph.get(pos_key, {})
            word['root'] = meta.get('root')
            word['lemma'] = meta.get('lemma')
            word['pos'] = meta.get('pos')
            if word.get('pos'):
                word['pos_label'] = corpus_store.pos_label(word['pos'])
    return JSONResponse({'ayah': payload, 'words': words})


@app.get('/api/find')
async def api_find(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    exact: bool = Query(False),
    field: str = Query('all', pattern='^(all|ar|my|en|wbw|id|wbw_id)$'),
) -> JSONResponse:
    matches = search(store, q, field=field, exact=exact)
    page = matches[offset:offset + limit]
    results = []
    for match in page:
        ayah_data = store.get_ayah(match.surah, match.ayah) or {}
        results.append({
            'surah': match.surah,
            'ayah': match.ayah,
            'ref': f'{match.surah}:{match.ayah}',
            'field': match.field,
            'snippet': match.snippet,
            'id': ayah_data.get('id', ''),
        })
    return JSONResponse({
        'query': q,
        'exact': exact,
        'field': field,
        'total': len(matches),
        'offset': offset,
        'limit': limit,
        'results': results,
    })


@app.get('/api/index/meta')
async def api_index_meta() -> JSONResponse:
    return JSONResponse({
        'sources': index_store.sources(),
        'groups': {'v2': index_store.groups('v2')},
    })


@app.get('/api/index/topics')
async def api_index_topics(
    source: str = Query('v2', pattern='^(v1|v2)$'),
    q: str = Query(''),
    exact: bool = Query(False),
) -> JSONResponse:
    topics = index_store.list_topics(source, q=q, exact=exact)
    return JSONResponse({
        'source': source,
        'query': q,
        'exact': exact,
        'total': len(topics),
        'topics': topics,
    })


@app.get('/api/index/subtopics')
async def api_index_subtopics(
    source: str = Query(..., pattern='^(v1|v2)$'),
    topic: str = Query(..., min_length=1),
) -> JSONResponse:
    sub_topics = index_store.list_sub_topics(source, topic)
    if not sub_topics:
        raise HTTPException(status_code=404, detail='topic not found')
    return JSONResponse({
        'source': source,
        'topic': topic,
        'sub_topics': sub_topics,
    })


@app.get('/api/index/ayahs')
async def api_index_ayahs(
    source: str = Query(..., pattern='^(v1|v2)$'),
    topic: str = Query(..., min_length=1),
    sub_topic: str = Query(..., min_length=1),
) -> JSONResponse:
    ayahs = index_store.list_ayahs(source, topic, sub_topic)
    if not index_store.has_sub_topic(source, topic, sub_topic):
        raise HTTPException(status_code=404, detail='sub_topic not found')
    return JSONResponse({
        'source': source,
        'topic': topic,
        'sub_topic': sub_topic,
        'ayahs': ayahs,
    })


@app.get('/api/graph/meta')
async def api_graph_meta() -> JSONResponse:
    if not graph_store.available():
        raise HTTPException(
            status_code=503,
            detail='graph data not built — run scripts/build_ayah_graph.py',
        )
    return JSONResponse(graph_store.meta())


@app.get('/api/graph/neighbors/{surah}/{ayah}')
async def api_graph_neighbors(
    surah: int,
    ayah: int,
    limit: int = Query(30, ge=1, le=50),
) -> JSONResponse:
    if not graph_store.available():
        raise HTTPException(
            status_code=503,
            detail='graph data not built — run scripts/build_ayah_graph.py',
        )
    payload = graph_store.neighbors_for(surah, ayah, limit=limit)
    _enrich_related_neighbors(surah, ayah, payload['neighbors'])
    return JSONResponse(payload)


@app.get('/api/wbw/stats')
async def api_wbw_stats() -> JSONResponse:
    if not wbw_stats.available():
        raise HTTPException(
            status_code=503,
            detail='wbw stats not built — run scripts/build_wbw_stats.py',
        )
    return JSONResponse(wbw_stats.stats())


@app.get('/api/wbw/stats/surah/{surah}')
async def api_wbw_stats_surah(surah: int) -> JSONResponse:
    if not wbw_stats.available():
        raise HTTPException(status_code=503, detail='wbw stats not built')
    row = wbw_stats.surah_stats(surah)
    if not row:
        raise HTTPException(status_code=404, detail='surah not found')
    return JSONResponse(row)


@app.get('/api/wbw/words')
async def api_wbw_words(
    field: str = Query('id', pattern='^(ar|ar_norm|id|en)$'),
    q: str = Query(''),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    content_only: bool = Query(False),
) -> JSONResponse:
    if not wbw_stats.available():
        raise HTTPException(status_code=503, detail='wbw stats not built')
    return JSONResponse(wbw_stats.list_words(
        field, q=q, limit=limit, offset=offset, content_only=content_only,
    ))


@app.get('/api/wbw/words/top')
async def api_wbw_words_top(
    field: str = Query('id', pattern='^(ar_norm|id|en)$'),
    limit: int = Query(30, ge=1, le=100),
    content_only: bool = Query(True),
) -> JSONResponse:
    if not wbw_stats.available():
        raise HTTPException(status_code=503, detail='wbw stats not built')
    return JSONResponse({
        'field': field,
        'content_only': content_only,
        'words': wbw_stats.top_words(field, limit=limit, content_only=content_only),
    })


@app.get('/api/wbw/word/{field}/{key:path}')
async def api_wbw_word(
    field: str,
    key: str,
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> JSONResponse:
    if field not in ('ar', 'ar_norm', 'id', 'en'):
        raise HTTPException(status_code=400, detail='invalid field')
    if not wbw_stats.available():
        raise HTTPException(status_code=503, detail='wbw stats not built')
    try:
        detail = wbw_stats.word_detail(field, key, limit=limit, offset=offset)
    except KeyError:
        raise HTTPException(status_code=404, detail='word not found') from None
    if corpus_store.available():
        detail['occurrences'] = corpus_store.enrich_occurrences(detail['occurrences'])
        roots_seen: dict[str, dict] = {}
        for occ in detail['occurrences']:
            root = occ.get('root')
            if root and root not in roots_seen:
                roots_seen[root] = {
                    'key': root,
                    'label': occ.get('root_label') or root,
                }
        detail['roots'] = sorted(roots_seen.values(), key=lambda x: x['label'])
    return JSONResponse(detail)


@app.get('/api/corpus/stats')
async def api_corpus_stats() -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(
            status_code=503,
            detail='corpus data not built — run scripts/fetch_corpus.py && scripts/build_corpus.py',
        )
    return JSONResponse(corpus_store.stats())


@app.get('/api/corpus/pos-labels')
async def api_corpus_pos_labels() -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    return JSONResponse(corpus_store.pos_labels())


@app.get('/api/corpus/meaning-letters')
async def api_corpus_meaning_letters() -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    return JSONResponse({'letters': corpus_store.meaning_letters()})


@app.get('/api/corpus/meanings')
async def api_corpus_meanings(
    q: str = Query(''),
    letter: str = Query(''),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    if letter.strip():
        meanings = corpus_store.meanings_for_letter(letter)
        return JSONResponse({
            'letter': letter,
            'total': len(meanings),
            'meanings': meanings,
        })
    return JSONResponse(corpus_store.list_meanings(q=q, limit=limit, offset=offset))


@app.get('/api/corpus/meaning/{key:path}')
async def api_corpus_meaning(key: str) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    try:
        return JSONResponse(corpus_store.meaning_detail(key))
    except KeyError:
        raise HTTPException(status_code=404, detail='meaning not found') from None


@app.get('/api/corpus/roots')
async def api_corpus_roots(
    q: str = Query(''),
    letter: str = Query(''),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    if letter.strip():
        roots = corpus_store.roots_for_letter(letter)
        return JSONResponse({
            'letter': letter,
            'total': len(roots),
            'roots': roots,
        })
    return JSONResponse(corpus_store.list_roots(q=q, limit=limit, offset=offset))


@app.get('/api/corpus/search')
async def api_corpus_search(
    q: str = Query(..., min_length=1),
    limit: int = Query(30, ge=1, le=50),
) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    return JSONResponse(corpus_store.search(q, limit=limit))


@app.get('/api/corpus/lemmas')
async def api_corpus_lemmas(
    letter: str = Query(''),
    limit: int = Query(500, ge=1, le=2000),
    offset: int = Query(0, ge=0),
) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    items = corpus_store.lemmas_for_letter(letter)
    page = items[offset:offset + limit]
    return JSONResponse({
        'letter': letter,
        'total': len(items),
        'offset': offset,
        'limit': limit,
        'lemmas': page,
    })


@app.get('/api/corpus/root/{key:path}')
async def api_corpus_root(
    key: str,
    lemma: str = Query(''),
    gloss_group: str = Query(''),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    try:
        return JSONResponse(corpus_store.root_detail(
            key,
            lemma=lemma,
            gloss_group=gloss_group,
            limit=limit,
            offset=offset,
        ))
    except KeyError:
        raise HTTPException(status_code=404, detail='root not found') from None


@app.get('/api/corpus/lemma/{key:path}')
async def api_corpus_lemma(
    key: str,
    gloss_group: str = Query(''),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> JSONResponse:
    if not corpus_store.available():
        raise HTTPException(status_code=503, detail='corpus data not built')
    try:
        return JSONResponse(corpus_store.lemma_detail(
            key,
            gloss_group=gloss_group,
            limit=limit,
            offset=offset,
        ))
    except KeyError:
        raise HTTPException(status_code=404, detail='lemma not found') from None


@app.get('/api/treebank/{surah}/{ayah}')
async def api_treebank(surah: int, ayah: int) -> JSONResponse:
    if not treebank_store.available():
        raise HTTPException(
            status_code=503,
            detail='treebank not built — run scripts/build_treebank.py',
        )
    data = treebank_store.for_ayah(surah, ayah)
    if not data:
        raise HTTPException(status_code=404, detail='treebank entry not found')
    return JSONResponse(data)



@app.get('/api/pages/meta')
async def api_pages_meta() -> JSONResponse:
    if not page_store.available():
        raise HTTPException(
            status_code=503,
            detail='pages data missing — see scripts/fetch_pages.py',
        )
    return JSONResponse({
        'page_count': page_store.page_count(),
    })


@app.get('/api/pages/search')
async def api_pages_search(
    q: str = Query('', min_length=1),
    limit: int = Query(40, ge=1, le=100),
) -> JSONResponse:
    if not page_store.available():
        raise HTTPException(status_code=503, detail='pages data missing')
    return JSONResponse({'results': page_store.search(q, limit=limit)})


@app.get('/api/pages/lookup/{surah}/{ayah}')
async def api_pages_lookup(surah: int, ayah: int) -> JSONResponse:
    if not page_store.available():
        raise HTTPException(status_code=503, detail='pages data missing')
    page = page_store.page_for_ref(surah, ayah)
    if page is None:
        raise HTTPException(status_code=404, detail='page not found for ayah')
    return JSONResponse({'page': page, 'ref': f'{surah}:{ayah}'})


def _page_lines(page: int) -> list[dict]:
    """The page's mushaf lines, with each token resolved to its WBW word or ayah-end marker."""
    out = []
    for line in page_store.lines(page):
        row = {'line': line['line'], 'type': line['type']}
        if line['type'] != 'text':
            row['surah'] = line['surah']
            row['surah_name'] = surah_name(line['surah'])
            out.append(row)
            continue
        items = []
        for tok in line['tokens']:
            parts = [int(x) for x in tok.split(':')]
            surah, ayah = parts[0], parts[1]
            item = {'surah': surah, 'ayah': ayah, 'ref': f'{surah}:{ayah}'}
            if len(parts) == 2:
                item['end'] = True
            else:
                w = store.get_wbw(surah, ayah)[parts[2] - 1]
                item.update(position=parts[2], ar=w.get('ar', ''), id=w.get('id', ''))
            items.append(item)
        row['items'] = items
        out.append(row)
    return out


@app.get('/api/pages/{page}')
async def api_pages_page(page: int) -> JSONResponse:
    if not page_store.available():
        raise HTTPException(status_code=503, detail='pages data missing')
    if page < 1 or page > page_store.page_count():
        raise HTTPException(status_code=404, detail='page out of range')
    data = page_store.get_page(page)
    if not data:
        raise HTTPException(status_code=404, detail='page not found')
    ayahs = []
    for row in data['ayahs']:
        ayah_data = store.get_ayah(row['surah'], row['ayah']) or {}
        ayahs.append({
            **row,
            'text': ayah_data.get('text', ''),
            'id': ayah_data.get('id', ''),
        })
    return JSONResponse({**data, 'ayahs': ayahs, 'lines': _page_lines(page)})


@app.get('/api/pages/{page}/words')
async def api_pages_words(page: int) -> JSONResponse:
    """Word-by-word text for every ayah on a mushaf page (Memorize tab)."""
    if not page_store.available():
        raise HTTPException(status_code=503, detail='pages data missing')
    if page < 1 or page > page_store.page_count():
        raise HTTPException(status_code=404, detail='page out of range')
    data = page_store.get_page(page)
    if not data:
        raise HTTPException(status_code=404, detail='page not found')
    ayahs = []
    for row in data['ayahs']:
        words = store.get_wbw(row['surah'], row['ayah']) or []
        ayahs.append({
            **row,
            'words': [
                {
                    'position': w.get('position'),
                    'ar': w.get('ar', ''),
                    'id': w.get('id', ''),
                    'translit': w.get('translit', ''),
                }
                for w in words
            ],
        })
    return JSONResponse({**data, 'ayahs': ayahs, 'lines': _page_lines(page)})


@app.get('/api/hadith/meta')
async def api_hadith_meta() -> JSONResponse:
    if not hadith_store.available():
        raise HTTPException(status_code=503, detail='hadith data missing')
    data = hadith_store.meta()
    return JSONResponse({
        'books': data.get('books', []),
        'total': data.get('total', 0),
        'source': data.get('source', {}),
    })


@app.get('/api/hadith/find')
async def api_hadith_find(
    q: str = Query(..., min_length=1),
    book: str = Query(''),
    limit: int = Query(30, ge=1, le=50),
    offset: int = Query(0, ge=0),
    exact: bool = Query(False),
) -> JSONResponse:
    if not hadith_store.available():
        raise HTTPException(status_code=503, detail='hadith data missing')
    if book and not hadith_store.book_meta(book):
        raise HTTPException(status_code=404, detail='book not found')
    results, total = hadith_store.search(
        q,
        book=book,
        exact=exact,
        limit=limit,
        offset=offset,
    )
    return JSONResponse({
        'query': q,
        'book': book,
        'exact': exact,
        'total': total,
        'offset': offset,
        'limit': limit,
        'results': results,
    })


@app.get('/api/hadith/random')
async def api_hadith_random() -> JSONResponse:
    if not hadith_store.available():
        raise HTTPException(status_code=503, detail='hadith data missing')
    payload = hadith_store.random_ref()
    if not payload:
        raise HTTPException(status_code=404, detail='hadith not found')
    return JSONResponse(payload)


@app.get('/api/hadith/{book}/{number}')
async def api_hadith_item(book: str, number: int) -> JSONResponse:
    if not hadith_store.available():
        raise HTTPException(status_code=503, detail='hadith data missing')
    if number < 1:
        raise HTTPException(status_code=404, detail='hadith not found')
    payload = hadith_store.get(book, number)
    if not payload:
        raise HTTPException(status_code=404, detail='hadith not found')
    payload['ayahs'] = _hadith_ayahs(book, number)
    return JSONResponse(payload)
