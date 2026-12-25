from . import format
from .corpus_store import CorpusStore, root_label
from .data import QuranStore, parse_ref
from .index_store import IndexStore
from .search import search
from .study_store import TAFSIR_IDS, StudyStore
from .treebank_store import TreebankStore


def _parse_option_args(
    args: list[str],
    *,
    allowed: set[str],
    short: dict[str, str] | None = None,
) -> tuple[list[str], dict[str, str]]:
    positional: list[str] = []
    opts: dict[str, str] = {}
    short = short or {}
    i = 0
    while i < len(args):
        token = args[i]
        if token in short:
            key = short[token]
            if key not in allowed:
                raise ValueError(f'unknown option: {token}')
            if i + 1 < len(args) and not args[i + 1].startswith('-'):
                opts[key] = args[i + 1]
                i += 2
            else:
                opts[key] = ''
                i += 1
            continue
        if token.startswith('--'):
            key = token[2:]
            if key not in allowed:
                raise ValueError(f'unknown option: {token}')
            if i + 1 < len(args) and not args[i + 1].startswith('-'):
                opts[key] = args[i + 1]
                i += 2
            else:
                opts[key] = ''
                i += 1
            continue
        positional.append(token)
        i += 1
    return positional, opts


def _parse_find_args(args: list[str]) -> tuple[str, int, int, str, bool]:
    """Returns query, limit, offset, field, exact."""
    field = 'all'
    exact = False
    rest: list[str] = []

    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ('-e', '--exact'):
            exact = True
        elif arg in ('--ar',):
            field = 'ar'
        elif arg in ('--my',):
            field = 'my'
        elif arg in ('--en',):
            field = 'en'
        elif arg in ('--wbw',):
            field = 'wbw'
        elif arg in ('--id',):
            field = 'id'
        elif arg in ('--wbw-id', '--wbw_id'):
            field = 'wbw_id'
        elif arg in ('--all',):
            field = 'all'
        else:
            rest.append(arg)
        i += 1

    if not rest:
        raise ValueError(
            'usage: find <word> [limit] [offset] [--exact] [--ar|--my|--en|--wbw|--id|--wbw-id|--all]'
        )

    word = rest[0]
    limit = 10
    offset = 0
    if len(rest) >= 2:
        limit = max(int(rest[1]), 1)
        limit = min(limit, 50)
    if len(rest) >= 3:
        offset = max(int(rest[2]), 0)

    return word, limit, offset, field, exact


class Commands:
    def __init__(self, store: QuranStore, index_store: IndexStore | None = None) -> None:
        self.store = store
        self.index_store = index_store or IndexStore()
        self._corpus: CorpusStore | None = None
        self._treebank: TreebankStore | None = None
        self._study = StudyStore(store)
        self.last_ref: tuple[int, int] | None = None

    def _treebank_store(self) -> TreebankStore:
        if self._treebank is None:
            self._treebank = TreebankStore()
        if not self._treebank.available():
            raise RuntimeError('treebank not built — run scripts/build_treebank.py')
        return self._treebank

    def _corpus_store(self) -> CorpusStore:
        if self._corpus is None:
            self._corpus = CorpusStore()
        if not self._corpus.available():
            raise RuntimeError(
                'corpus not built — run scripts/fetch_corpus.py && scripts/build_corpus.py'
            )
        return self._corpus

    def _enrich_wbw_words(self, surah: int, ayah: int, words: list[dict]) -> list[dict]:
        try:
            corpus = self._corpus_store()
        except RuntimeError:
            return words
        morph = corpus.tokens_for_ayah(surah, ayah)
        enriched: list[dict] = []
        for word in words:
            row = dict(word)
            meta = morph.get(str(word.get('position', '')), {})
            root = meta.get('root')
            row['root'] = root
            row['root_label'] = root_label(root) if root else ''
            row['lemma'] = meta.get('lemma')
            row['pos'] = meta.get('pos')
            if row.get('pos'):
                row['pos_label'] = corpus.pos_label(row['pos'])
            enriched.append(row)
        return enriched

    def _remember(self, surah: int, ayah: int) -> None:
        self.last_ref = (surah, ayah)

    def ayah(self, args: list[str]) -> str:
        if not args:
            return 'usage: ayah <surah:ayah>'
        surah, ayah = parse_ref(args[0])
        data = self.store.get_ayah(surah, ayah)
        if not data:
            return f'ayah not found: {format.ref_label(surah, ayah)}'

        self._remember(surah, ayah)
        body = format.format_ayah(
            surah,
            ayah,
            data.get('text', ''),
            data.get('id', ''),
            data.get('en', '') or self.store.get_translit_en(surah, ayah),
        )
        tags = self.index_store.tags_for_ayah(surah, ayah)
        if tags:
            lines = [body, '', 'Index:']
            for tag in tags:
                source = tag['source'].upper()
                group = f"{tag['group']} › " if tag.get('group') else ''
                lines.append(
                    f"  [{source}] {group}{tag['topic']} › {tag['sub_topic']}"
                )
            body = '\n'.join(lines)
        try:
            roots = self._corpus_store().roots_for_ayah(surah, ayah)
            if roots:
                labels = ', '.join(r['label'] for r in roots)
                body = f"{body}\n\nRoots: {labels}"
        except RuntimeError:
            pass
        return body

    def wbw(self, args: list[str]) -> str:
        try:
            positional, opts = _parse_option_args(args, allowed={'morph', 'limit'})
        except ValueError as exc:
            return str(exc)
        if not positional:
            return 'usage: wbw <surah:ayah> [--morph]'
        surah, ayah = parse_ref(positional[0])
        data = self.store.get_ayah(surah, ayah)
        words = self.store.get_wbw(surah, ayah)
        if not words:
            return f'word-by-word data not found: {format.ref_label(surah, ayah)}'

        self._remember(surah, ayah)
        ayah_text = data.get('text', '') if data else ''
        morphology = 'morph' in opts
        if morphology:
            words = self._enrich_wbw_words(surah, ayah, words)
        return format.format_wbw(surah, ayah, ayah_text, words, morphology=morphology)

    def find(self, args: list[str]) -> str:
        try:
            word, limit, offset, field, exact = _parse_find_args(args)
        except ValueError as exc:
            return str(exc)

        matches = search(self.store, word, field=field, exact=exact)
        page = matches[offset:offset + limit]
        return format.format_find_results(
            page, self.store, offset, query=word, exact=exact
        )

    def index_topics(self, args: list[str]) -> str:
        source = 'v2'
        query = ''
        exact = False
        i = 0
        while i < len(args):
            if args[i] in ('--source', '-s') and i + 1 < len(args):
                source = args[i + 1]
                i += 2
                continue
            if args[i] in ('-q', '--query') and i + 1 < len(args):
                query = args[i + 1]
                i += 2
                continue
            if args[i] in ('-e', '--exact'):
                exact = True
                i += 1
                continue
            i += 1

        topics = self.index_store.list_topics(source, q=query, exact=exact)
        if not topics:
            return 'no topics found'
        lines = [f'{source} topics ({len(topics)}):']
        for item in topics[:50]:
            group = f"[{item['group']}] " if item.get('group') else ''
            lines.append(
                f"  {group}{item['topic']} "
                f"({item['sub_topic_count']} entries, {item['ayah_count']} ayahs)"
            )
        if len(topics) > 50:
            lines.append(f'  ... and {len(topics) - 50} more')
        return '\n'.join(lines)

    def index_subtopics(self, args: list[str]) -> str:
        if not args:
            return 'usage: index-subtopics <topic> [--source v1|v2]'
        source = 'v2'
        topic = args[0]
        if '--source' in args:
            idx = args.index('--source')
            if idx + 1 < len(args):
                source = args[idx + 1]
        subs = self.index_store.list_sub_topics(source, topic)
        if not subs:
            return f'topic not found: {topic}'
        lines = [f'{topic} ({len(subs)} sub-topics):']
        for item in subs[:50]:
            lines.append(f"  {item['sub_topic']} ({item['ayah_count']} ayahs)")
        return '\n'.join(lines)

    def index_ayahs(self, args: list[str]) -> str:
        if len(args) < 2:
            return 'usage: index-ayahs <topic> <sub_topic> [--source v1|v2]'
        source = 'v2'
        topic = args[0]
        sub_topic = args[1]
        if '--source' in args:
            idx = args.index('--source')
            if idx + 1 < len(args):
                source = args[idx + 1]
        if not self.index_store.has_sub_topic(source, topic, sub_topic):
            return f'not found: {topic} › {sub_topic}'
        ayahs = self.index_store.list_ayahs(source, topic, sub_topic)
        refs = ', '.join(item['ref'] for item in ayahs)
        return f'{topic} › {sub_topic}\n{refs}'

    def corpus_stats(self, _args: list[str]) -> str:
        try:
            return format.format_corpus_stats(self._corpus_store().stats())
        except RuntimeError as exc:
            return str(exc)

    def corpus_search(self, args: list[str]) -> str:
        try:
            positional, opts = _parse_option_args(args, allowed={'limit'})
        except ValueError as exc:
            return str(exc)
        if not positional:
            return 'usage: corpus-search <arabic word or root> [--limit N]'
        query = positional[0]
        limit = int(opts.get('limit', '20') or '20')
        limit = max(1, min(limit, 50))
        try:
            data = self._corpus_store().search(query, limit=limit)
        except RuntimeError as exc:
            return str(exc)
        return format.format_corpus_search(data)

    def root(self, args: list[str]) -> str:
        try:
            positional, opts = _parse_option_args(
                args, allowed={'lemma', 'gloss-group', 'limit', 'offset'},
            )
        except ValueError as exc:
            return str(exc)
        if not positional:
            return 'usage: root <root-key> [--lemma L] [--gloss-group G] [--limit N]'
        key = positional[0]
        limit = int(opts.get('limit', '20') or '20')
        offset = int(opts.get('offset', '0') or '0')
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        try:
            data = self._corpus_store().root_detail(
                key,
                lemma=opts.get('lemma', ''),
                gloss_group=opts.get('gloss-group', ''),
                limit=limit,
                offset=offset,
            )
        except KeyError:
            return f'root not found: {key}'
        except RuntimeError as exc:
            return str(exc)
        return format.format_root_detail(data)

    def lemma(self, args: list[str]) -> str:
        try:
            positional, opts = _parse_option_args(
                args, allowed={'gloss-group', 'limit', 'offset'},
            )
        except ValueError as exc:
            return str(exc)
        if not positional:
            return 'usage: lemma <lemma> [--gloss-group G] [--limit N]'
        key = positional[0]
        limit = int(opts.get('limit', '20') or '20')
        offset = int(opts.get('offset', '0') or '0')
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        try:
            data = self._corpus_store().lemma_detail(
                key,
                gloss_group=opts.get('gloss-group', ''),
                limit=limit,
                offset=offset,
            )
        except KeyError:
            return f'lemma not found: {key}'
        except RuntimeError as exc:
            return str(exc)
        return format.format_lemma_detail(data)

    def roots(self, args: list[str]) -> str:
        try:
            positional, opts = _parse_option_args(
                args,
                allowed={'letter', 'q', 'limit'},
                short={'-q': 'q'},
            )
        except ValueError as exc:
            return str(exc)
        try:
            corpus = self._corpus_store()
        except RuntimeError as exc:
            return str(exc)

        letter = opts.get('letter', '')
        if letter:
            return format.format_roots_for_letter(letter, corpus.roots_for_letter(letter))

        query = opts.get('q', '') or (positional[0] if positional else '')
        if not query:
            letters = corpus.letters()
            lines = ['Arabic letters (root counts):', '']
            for item in letters:
                lines.append(f"  {item['letter']}  {item['root_count']} roots")
            return '\n'.join(lines)

        limit = int(opts.get('limit', '30') or '30')
        limit = max(1, min(limit, 100))
        data = corpus.list_roots(q=query, limit=limit)
        lines = [f'roots matching {query!r} ({data["total"]}):', '']
        for item in data['roots']:
            lines.append(
                f"  {item['label']:<10} {item['token_count']:>5} tokens  "
                f"{item['lemma_count']} lemmas"
            )
        return '\n'.join(lines)

    def treebank(self, args: list[str]) -> str:
        if not args:
            return 'usage: treebank <surah:ayah>'
        surah, ayah = parse_ref(args[0])
        try:
            data = self._treebank_store().for_ayah(surah, ayah)
        except RuntimeError as exc:
            return str(exc)
        if not data:
            return f'treebank not found: {format.ref_label(surah, ayah)}'
        self._remember(surah, ayah)
        return format.format_treebank(data)

    def tafsir(self, args: list[str]) -> str:
        usage = f'usage: tafsir <surah:ayah> [--source {"|".join(TAFSIR_IDS)}]'
        try:
            positional, opts = _parse_option_args(args, allowed={'source'}, short={'-s': 'source'})
        except ValueError as exc:
            return str(exc)
        source = opts.get('source', TAFSIR_IDS[0])
        if not positional or source not in TAFSIR_IDS:
            return usage
        surah, ayah = parse_ref(positional[0])
        if not self.store.get_ayah(surah, ayah):
            return f'ayah not found: {format.ref_label(surah, ayah)}'
        self._remember(surah, ayah)
        tafsir = next(t for t in self._study.tafsirs(surah, ayah) if t['id'] == source)
        return format.format_tafsir(surah, ayah, tafsir)

    def findings(self, args: list[str]) -> str:
        if not args:
            return 'usage: findings <surah:ayah>'
        surah, ayah = parse_ref(args[0])
        if not self.store.get_ayah(surah, ayah):
            return f'ayah not found: {format.ref_label(surah, ayah)}'
        self._remember(surah, ayah)
        return format.format_findings(surah, ayah, self._study.findings(surah, ayah))

    def next_ayah(self, _args: list[str]) -> str:
        if not self.last_ref:
            return 'no previous ayah — run ayah or wbw first'
        surah, ayah = self.last_ref
        ayah += 1
        if ayah > self.store.ayah_count(surah):
            surah += 1
            ayah = 1
        if surah > 114:
            return 'end of Quran'
        return self.ayah([f'{surah}:{ayah}'])

    def prev_ayah(self, _args: list[str]) -> str:
        if not self.last_ref:
            return 'no previous ayah — run ayah or wbw first'
        surah, ayah = self.last_ref
        ayah -= 1
        if ayah < 1:
            surah -= 1
            if surah < 1:
                return 'start of Quran'
            ayah = self.store.ayah_count(surah)
        return self.ayah([f'{surah}:{ayah}'])
