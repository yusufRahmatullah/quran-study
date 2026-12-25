from .highlight import field_case_insensitive, highlight_text
from .search import FindMatch


def ref_label(surah: int, ayah: int) -> str:
    return f'{surah}:{ayah}'


def format_ayah(
    surah: int,
    ayah: int,
    text: str,
    translation: str,
    translit: str,
) -> str:
    lines = [
        ref_label(surah, ayah),
        '',
        text,
        '',
        f'ID  {translation}',
    ]
    if translit:
        lines.append(f'EN  {translit}')
    return '\n'.join(lines)


def format_wbw(
    surah: int,
    ayah: int,
    ayah_text: str,
    words: list[dict],
    *,
    morphology: bool = False,
) -> str:
    lines = [ref_label(surah, ayah), '', ayah_text, '']
    if morphology:
        header = (
            f'{"#":>3}  {"Arabic":<14} {"Translit":<14} {"Indonesian":<18} '
            f'{"English":<16} {"Root":<8} {"Lemma":<10} POS'
        )
    else:
        header = f'{"#":>3}  {"Arabic":<16} {"Translit":<16} {"Indonesian":<20} English'
    lines.append(header)
    lines.append('-' * len(header))

    for word in words:
        pos_num = word.get('position', '')
        ar = word.get('ar', '')
        translit = word.get('translit', '')
        id_text = word.get('id', '')
        en_text = word.get('en', '')
        if morphology:
            root = word.get('root_label') or word.get('root') or ''
            lemma = word.get('lemma') or ''
            pos_tag = word.get('pos') or ''
            lines.append(
                f'{pos_num:>3}  {ar:<14} {translit:<14} {id_text:<18} '
                f'{en_text:<16} {root:<8} {lemma:<10} {pos_tag}'
            )
        else:
            lines.append(
                f'{pos_num:>3}  {ar:<16} {translit:<16} {id_text:<20} {en_text}'
            )

    return '\n'.join(lines)


def format_corpus_stats(stats: dict) -> str:
    g = stats.get('global', {})
    lines = [
        stats.get('source', 'Corpus'),
        '',
        f"Word tokens:     {g.get('word_tokens', 0):,}",
        f"With root:       {g.get('tokens_with_root', 0):,}",
        f"Unique roots:    {g.get('unique_roots', 0):,}",
        f"Unique lemmas:   {g.get('unique_lemmas', 0):,}",
    ]
    top = stats.get('top_roots') or []
    if top:
        lines.extend(['', 'Top roots:'])
        for item in top[:10]:
            lines.append(
                f"  {item['label']:<8} {item['token_count']:>5} tokens  "
                f"{item['lemma_count']} lemmas"
            )
    return '\n'.join(lines)


def format_corpus_search(data: dict) -> str:
    if not data.get('results'):
        return f"no matches for: {data.get('query', '')}"
    lines = [f"search: {data['query']} ({data['total']} hits)", '']
    for item in data['results']:
        kind = item.get('kind', '')
        label = item.get('label', '')
        root = item.get('root_label') or item.get('root') or ''
        extra = ''
        if kind == 'lemma':
            extra = f'root {root}'
        elif kind == 'form':
            extra = f'root {root}'
        elif kind == 'root':
            extra = f"{item.get('token_count', 0)} tokens"
        meta = f' [{kind}]' if kind else ''
        sub = f' · {extra}' if extra else ''
        lines.append(f'  {label}{meta}{sub}')
    return '\n'.join(lines)


def format_root_detail(data: dict, *, show_groups: bool = True) -> str:
    lines = [
        data.get('label', data.get('key', '')),
        (
            f"{data.get('token_count', 0)} tokens · "
            f"{data.get('ayah_count', 0)} ayahs · "
            f"{data.get('lemma_count', 0)} lemmas"
        ),
    ]
    if data.get('lemma_filter'):
        lines.append(f"lemma filter: {data['lemma_filter']}")
    if data.get('gloss_group_filter'):
        lines.append(f"meaning group: {data['gloss_group_filter']}")

    lemmas = data.get('lemmas') or []
    if lemmas:
        lines.append('')
        lines.append('Lemmas:')
        for item in lemmas[:12]:
            lines.append(f"  {item['lemma']} ({item['token_count']})")
        if len(lemmas) > 12:
            lines.append(f'  ... {len(lemmas) - 12} more')

    if show_groups:
        groups = data.get('gloss_groups') or []
        if len(groups) > 1:
            lines.append('')
            lines.append('Meaning groups:')
            for group in groups[:10]:
                lines.append(f"  {group['key']} ({group['token_count']})")

    occs = data.get('occurrences') or []
    if occs:
        lines.extend(['', 'Occurrences:'])
        for occ in occs:
            gloss = occ.get('id', '')
            lemma = occ.get('lemma') or ''
            suffix = f' · {lemma}' if lemma else ''
            lines.append(
                f"  {ref_label(occ['surah'], occ['ayah'])}  "
                f"{occ.get('ar', '')}{suffix}  — {gloss}"
            )
        total = data.get('total_occurrences', len(occs))
        if total > len(occs):
            lines.append(f'  ... showing {len(occs)} of {total}')
    return '\n'.join(lines)


def format_lemma_detail(data: dict) -> str:
    lines = [
        data.get('label', data.get('key', '')),
        (
            f"{data.get('token_count', 0)} tokens · "
            f"{data.get('ayah_count', 0)} ayahs"
        ),
    ]
    if data.get('pos_label') or data.get('pos'):
        lines.append(f"POS: {data.get('pos_label') or data.get('pos')}")
    if data.get('root_label'):
        lines.append(f"root: {data['root_label']}")
    if data.get('gloss_group_filter'):
        lines.append(f"meaning group: {data['gloss_group_filter']}")

    groups = data.get('gloss_groups') or []
    if len(groups) > 1:
        lines.append('')
        lines.append('Meaning groups:')
        for group in groups[:10]:
            lines.append(f"  {group['key']} ({group['token_count']})")

    occs = data.get('occurrences') or []
    if occs:
        lines.extend(['', 'Occurrences:'])
        for occ in occs:
            lines.append(
                f"  {ref_label(occ['surah'], occ['ayah'])}  "
                f"{occ.get('ar', '')}  — {occ.get('id', '')}"
            )
        total = data.get('total_occurrences', len(occs))
        if total > len(occs):
            lines.append(f'  ... showing {len(occs)} of {total}')
    return '\n'.join(lines)


def format_roots_for_letter(letter: str, roots: list[dict]) -> str:
    if not roots:
        return f'no roots for letter: {letter}'
    lines = [f'roots starting with {letter} ({len(roots)}):', '']
    for item in roots[:40]:
        lines.append(f"  {item['label']:<10} {item['token_count']:>5} tokens")
    if len(roots) > 40:
        lines.append(f'  ... {len(roots) - 40} more')
    return '\n'.join(lines)


def format_treebank(data: dict) -> str:
    lines = [
        data.get('ref', ''),
        data.get('corpus_treebank_url', ''),
        '',
    ]
    for word in data.get('words', []):
        lines.append(f"#{word['position']}  {word.get('ar', '')}  — {word.get('id', '')}")
        for seg in word.get('segments', []):
            tags = [seg.get('pos', ''), seg.get('role', '')]
            if seg.get('root'):
                tags.append(f"root {seg['root']}")
            if seg.get('lemma'):
                tags.append(f"lemma {seg['lemma']}")
            meta = ' · '.join(t for t in tags if t)
            lines.append(f"    {seg.get('ar', '')}  ({meta})")
        lines.append('')
    return '\n'.join(lines).rstrip()


def format_tafsir(surah: int, ayah: int, tafsir: dict) -> str:
    lines = [f"{ref_label(surah, ayah)}  {tafsir['title']}", '']
    if tafsir['inferred']:
        lines += ['(this tafsir does not name this ayah; closest passage shown)', '']
    for e in tafsir['entries']:
        if e['to'] > e['from']:
            lines.append(f"[{e['surah']}:{e['from']}-{e['to']}]")
        lines += [e['text'], '']
    lines.append(f"{tafsir['author']} · {tafsir['source']} · version {tafsir['version']}")
    return '\n'.join(lines)


def format_findings(surah: int, ayah: int, data: dict) -> str:
    lines = [ref_label(surah, ayah)]
    for s in data['switches']:
        lines += ['', f"Word switch ({s['status']})"]
        for a in s['ayahs']:
            words = ' '.join(f"[{w['ar']}]" if w['hit'] else w['ar'] for w in a['words'])
            lines.append(f"  {a['ref']}  {words}")
        lines.append(f"  {s['observation']}")
        lines += [f"  - \"{t['quote']}\" ({t['title']}, {t['ayah']})" for t in s['tafsir']]
        lines += [f"  - {b['text']} \"{b['quote']}\" ({b['book']['author']}, {b['book']['title']}, p. {b['page']})" for b in s['books']]
        lines += [f"  - {c['text']} (paper {c['id']}, PDF p. {c['pdf_page']})" for c in s['papers']]
        lines.append(f"  Our reading, not a tafsir: {s['reading']}")
    for o in data['oaths']:
        lines += ['', 'Oath' + (' (not every tafsir reads it as one)' if o['disputed'] else '')]
        speaker = {'allah': 'Allah', 'prophet': 'The Prophet, told to by Allah,'}.get(o['speaker'], o['speaker'])
        lines.append(f'  {speaker} swears by:')
        lines += [f"  - {x['ref']}  {x['text']}  {x['label']}" for x in o['objects']]
        lines.append(f"  Statement ({' '.join(o['answer']['ayahs']) or 'not in the text'}): {o['answer']['text']}")
        lines += [f"  - \"{t['quote']}\" ({t['title']}, {t['ayah']})" for t in o['tafsir']]
        ours = [o['reading']] if 'reading' in o else []
        lines += [f'  Our reading, not a tafsir: {n}' for n in ours + o['patterns']]
    for p in data['papers']:
        lines += ['', f"Paper: {p['title']} ({p['year']})", f"  {p['url']}"]
        for c in p['claims']:
            lines.append(f"  - {c['text']} (PDF p. {c['pdf_page']})")
            if c['check']:
                lines.append(f"    Our count ({c['check']['verdict'].replace('_', ' ')}): {c['check']['text']}")
        lines += [f'  Our note: {n}' for n in p['review_notes']]
    for c in data['comparisons']:
        lines += ['', f"Our comparison: {c['topic']}", f"  {c['note']}"]
    if len(lines) == 1:
        lines.append('no paper findings, word switches or oaths for this ayah')
    return '\n'.join(lines)


def format_find_results(
    matches: list[FindMatch],
    store,
    offset: int = 0,
    query: str = '',
    exact: bool = False,
) -> str:
    if not matches:
        return 'no matches'

    lines: list[str] = []
    for i, match in enumerate(matches, start=offset + 1):
        ayah_data = store.get_ayah(match.surah, match.ayah) or {}
        id_text = ayah_data.get('id', '')
        snippet = match.snippet
        if query:
            snippet = highlight_text(
                snippet, query, exact=exact, field=match.field
            )
            if id_text:
                id_text = highlight_text(
                    id_text, query, exact=exact, field=match.field
                )
        lines.append(
            f'{i:2d}. {ref_label(match.surah, match.ayah)}'
            f'  [{match.field}] {snippet}'
        )
        if id_text:
            lines.append(f'    {id_text}')
    return '\n'.join(lines)
