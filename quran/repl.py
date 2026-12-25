import readline

HELP = """\
commands:
  ayah, a <surah:ayah>   show Arabic + Indonesian + transliteration
  wbw, w <surah:ayah> [--morph]   word-by-word table (optional root/lemma/POS)
  find, f <word> [n] [o] [--exact] [--my|--en|--wbw|--id|--wbw-id|--all]
                         search transliteration (default: substring, all fields)
  corpus-stats           corpus root/lemma statistics
  corpus-search, cs <q> [--limit N]   search roots/lemmas/forms
  roots [--letter X] [-q query]       list roots by letter or search
  root <key> [--lemma L] [--gloss-group G] [--limit N]
  lemma <key> [--gloss-group G] [--limit N]
  treebank, t <surah:ayah>   morphology segment tree
  tafsir <surah:ayah> [--source jalalayn|muntakhab|mukhtashar|saadi]
  findings <surah:ayah>  paper findings, word switches, oaths
  next, n                next ayah (after ayah/wbw)
  prev, p                previous ayah
  help, h                this help
  quit, q, exit          exit
"""


def run_repl(cmds) -> None:
    handlers = {
        'ayah': cmds.ayah,
        'a': cmds.ayah,
        'wbw': cmds.wbw,
        'w': cmds.wbw,
        'find': cmds.find,
        'f': cmds.find,
        'corpus-stats': cmds.corpus_stats,
        'corpus-search': cmds.corpus_search,
        'cs': cmds.corpus_search,
        'roots': cmds.roots,
        'root': cmds.root,
        'lemma': cmds.lemma,
        'treebank': cmds.treebank,
        't': cmds.treebank,
        'tafsir': cmds.tafsir,
        'findings': cmds.findings,
        'next': cmds.next_ayah,
        'n': cmds.next_ayah,
        'prev': cmds.prev_ayah,
        'p': cmds.prev_ayah,
        'help': lambda _a: HELP.rstrip(),
        'h': lambda _a: HELP.rstrip(),
    }

    print('quran study CLI — type help for commands')
    while True:
        try:
            inp = input('> ').strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not inp:
            continue

        parts = inp.split()
        cmd, args = parts[0], parts[1:]

        if cmd in ('quit', 'q', 'exit'):
            break

        handler = handlers.get(cmd)
        if not handler:
            print(f'unknown command: {cmd} (type help)')
            continue

        res = handler(args)
        if res:
            print(res)
