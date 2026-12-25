import argparse
import sys

from . import __version__
from . import format
from .commands import Commands
from .data import QuranStore
from .study_store import TAFSIR_IDS


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='quran',
        description='Quran study CLI — ayah lookup, word-by-word, search',
    )
    parser.add_argument('-V', '--version', action='version', version=__version__)

    sub = parser.add_subparsers(dest='command')

    sub.add_parser('repl', help='interactive mode (default)')

    p_ayah = sub.add_parser('ayah', aliases=['a'], help='show ayah text and translation')
    p_ayah.add_argument('ref', help='surah:ayah (e.g. 2:255)')

    p_wbw = sub.add_parser('wbw', aliases=['w'], help='word-by-word breakdown')
    p_wbw.add_argument('ref', help='surah:ayah (e.g. 1:1)')
    p_wbw.add_argument('--morph', action='store_true', help='include root/lemma/POS columns')

    p_find = sub.add_parser('find', aliases=['f'], help='search transliteration')
    p_find.add_argument('word', help='search term')
    p_find.add_argument('limit', nargs='?', type=int, default=10, help='max results (default 10)')
    p_find.add_argument('offset', nargs='?', type=int, default=0, help='skip first N matches')
    p_find.add_argument('-e', '--exact', action='store_true', help='match whole word/token only')
    p_find.add_argument(
        '--field',
        choices=['all', 'ar', 'my', 'en', 'wbw', 'id', 'wbw_id'],
        default='all',
        help='which field to search (default: all)',
    )

    p_index = sub.add_parser('index', help='list index topics')
    p_index.add_argument('-s', '--source', choices=['v1', 'v2'], default='v2')
    p_index.add_argument('-q', '--query', default='', help='search topic/group')
    p_index.add_argument('-e', '--exact', action='store_true')

    p_sub = sub.add_parser('index-subtopics', help='list sub-topics for a topic')
    p_sub.add_argument('topic')
    p_sub.add_argument('-s', '--source', choices=['v1', 'v2'], default='v2')

    p_idx_ayahs = sub.add_parser('index-ayahs', help='list ayahs for a sub-topic')
    p_idx_ayahs.add_argument('topic')
    p_idx_ayahs.add_argument('sub_topic')
    p_idx_ayahs.add_argument('-s', '--source', choices=['v1', 'v2'], default='v2')

    sub.add_parser('corpus-stats', help='corpus morphology statistics')

    p_csearch = sub.add_parser(
        'corpus-search',
        aliases=['cs'],
        help='search Arabic roots/lemmas/forms',
    )
    p_csearch.add_argument('query', help='Arabic word or root')
    p_csearch.add_argument('--limit', type=int, default=20)

    p_root = sub.add_parser('root', help='show root concordance')
    p_root.add_argument('key', help='3-letter root key (e.g. رحم)')
    p_root.add_argument('--lemma', default='', help='filter by lemma')
    p_root.add_argument('--gloss-group', default='', help='filter by meaning group')
    p_root.add_argument('--limit', type=int, default=20)
    p_root.add_argument('--offset', type=int, default=0)

    p_lemma = sub.add_parser('lemma', help='show lemma concordance')
    p_lemma.add_argument('key', help='lemma in Arabic script')
    p_lemma.add_argument('--gloss-group', default='', help='filter by meaning group')
    p_lemma.add_argument('--limit', type=int, default=20)
    p_lemma.add_argument('--offset', type=int, default=0)

    p_roots = sub.add_parser('roots', help='list roots by letter or search')
    p_roots.add_argument('query', nargs='?', default='', help='optional root search')
    p_roots.add_argument('--letter', default='', help='list roots for first letter')
    p_roots.add_argument('--limit', type=int, default=30)

    p_tree = sub.add_parser('treebank', aliases=['t'], help='morphology segment tree for ayah')
    p_tree.add_argument('ref', help='surah:ayah (e.g. 1:1)')

    p_tafsir = sub.add_parser('tafsir', help='Indonesian tafsir of an ayah')
    p_tafsir.add_argument('ref', help='surah:ayah (e.g. 2:255)')
    p_tafsir.add_argument('-s', '--source', choices=TAFSIR_IDS, default=TAFSIR_IDS[0])

    p_findings = sub.add_parser('findings', help='paper findings, word switches and oaths of an ayah')
    p_findings.add_argument('ref', help='surah:ayah (e.g. 2:60)')

    return parser


def _run_command(cmds: Commands, args: argparse.Namespace) -> int:
    if args.command in (None, 'repl'):
        from .repl import run_repl
        run_repl(cmds)
        return 0

    if args.command in ('ayah', 'a'):
        print(cmds.ayah([args.ref]))
    elif args.command in ('wbw', 'w'):
        morph_args = ['--morph'] if getattr(args, 'morph', False) else []
        print(cmds.wbw([args.ref, *morph_args]))
    elif args.command in ('find', 'f'):
        from .search import search
        matches = search(
            cmds.store,
            args.word,
            field=args.field,
            exact=args.exact,
        )
        page = matches[args.offset:args.offset + args.limit]
        print(format.format_find_results(
            page, cmds.store, args.offset, query=args.word, exact=args.exact
        ))
    elif args.command == 'index':
        print(cmds.index_topics([
            '--source', args.source,
            '-q', args.query,
            *(['--exact'] if args.exact else []),
        ]))
    elif args.command == 'index-subtopics':
        print(cmds.index_subtopics([args.topic, '--source', args.source]))
    elif args.command == 'index-ayahs':
        print(cmds.index_ayahs([args.topic, args.sub_topic, '--source', args.source]))
    elif args.command == 'corpus-stats':
        print(cmds.corpus_stats([]))
    elif args.command in ('corpus-search', 'cs'):
        print(cmds.corpus_search([args.query, '--limit', str(args.limit)]))
    elif args.command == 'root':
        print(cmds.root([
            args.key,
            '--lemma', args.lemma,
            '--gloss-group', args.gloss_group,
            '--limit', str(args.limit),
            '--offset', str(args.offset),
        ]))
    elif args.command == 'lemma':
        print(cmds.lemma([
            args.key,
            '--gloss-group', args.gloss_group,
            '--limit', str(args.limit),
            '--offset', str(args.offset),
        ]))
    elif args.command == 'roots':
        root_args: list[str] = []
        if args.letter:
            root_args.extend(['--letter', args.letter])
        elif args.query:
            root_args.extend(['-q', args.query, '--limit', str(args.limit)])
        print(cmds.roots(root_args))
    elif args.command in ('treebank', 't'):
        print(cmds.treebank([args.ref]))
    elif args.command == 'tafsir':
        print(cmds.tafsir([args.ref, '--source', args.source]))
    elif args.command == 'findings':
        print(cmds.findings([args.ref]))
    else:
        print(f'unknown command: {args.command}', file=sys.stderr)
        return 1

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    store = QuranStore()
    cmds = Commands(store)
    return _run_command(cmds, args)


if __name__ == '__main__':
    raise SystemExit(main())
