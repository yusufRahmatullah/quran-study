"""Build a thesaurus of Quranic words from the word-by-word translation.

One entry per lemma. Two lemmas with different roots are near-synonyms when the
word-by-word translation gives them the same Indonesian meaning. That link is
`strong` when the English translation of those words agrees too. A link without
that agreement is dropped when it rests on one occurrence, or on a rare use of
both words.

A shared translation is a lead, not proof: Indonesian often has one word where
Arabic has several.

Also writes counts.csv: how many branches each word has in the graph.

Usage:
    python scripts/build_thesaurus.py
"""

import csv
import json
import os
import re
from collections import Counter, defaultdict
from itertools import combinations

from base import processed_path

# Words that carry grammar, not the meaning of the Arabic word. "tidak" is not
# here on purpose: "tidak mengetahui" must not become "mengetahui".
FUNCTION_ID = set('''
dan atau maka lalu kemudian serta sedang sedangkan padahal bahwa bahwasanya jika apabila ketika supaya agar
yang di ke dari pada dengan untuk bagi oleh atas akan telah sudah dalam kepada karena terhadap tentang antara
sungguh sesungguhnya benar-benar adalah ialah itu ini sebagai pasti niscaya hendaklah hendak apakah adakah wahai hai
aku saya ku kami kita kamu kalian engkau kau mu dia ia nya mereka orang orang-orang seorang seseorang suatu sebuah seekor para diantara
'''.split())
FUNCTION_EN = set('''
the a an of to and or in on for with by from at as into upon over about is are was were be been being will would shall
should may might can could do does did has have had who whom whose which that those these this there then than so if when
i me my we us our you your he him his she her it its they them their one ones any all surely indeed verily
'''.split())
# Dropped only when another word is left: "dua hati" -> "hati", "dua" stays.
WEAK_ID = set('dua kedua berdua beberapa merasa kelak tentu harus sangat'.split())
SPELLING = {'sorga': 'surga', 'dzalim': 'zalim', 'kedzaliman': 'kezaliman', 'adzab': 'azab', 'syurga': 'surga'}
# A repeated word is a plural ("kebun-kebun"), except in these.
NOT_PLURAL = {'hati-hati', 'tiba-tiba', 'sia-sia', 'olok-olok', 'mata-mata', 'kira-kira', 'laki-laki', 'sama-sama'}
MAX_REFS = 5
MIN_SHARE = 0.03
MAX_TOGETHER = 3


def load(path: str) -> dict:
    with open(processed_path(path), encoding='utf-8') as f:
        return json.load(f)


def parts(gloss: str) -> list[list[str]]:
    """'(dan) hati/jantung mereka' -> [['hati'], ['jantung', 'mereka']]"""
    text = re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', gloss.lower())
    return [re.findall(r"[a-z'-]+", part) for part in re.split(r'[/,;]', text)]


class Indonesian:
    """Reduce an Indonesian gloss to the meaning of the Arabic word."""

    def __init__(self, glosses: list[str]) -> None:
        self.vocab = Counter(w for g in glosses for part in parts(g) for w in part)

    def word(self, word: str) -> str:
        word = re.sub(r'-(nya|ku|mu)$', '', word)
        for suffix in ('nya', 'ku', 'mu', 'lah', 'kah', 'pun'):
            stem = word.removesuffix(suffix)
            # "seluruhnya" -> "seluruh"; "bertanya" stays, "berta" is not a word
            if stem != word and len(stem) > 2 and stem in self.vocab:
                word = stem
                break
        word = SPELLING.get(word, word)
        # Passive or bare -> active: "diciptakan" -> "menciptakan", "ketahui" -> "mengetahui"
        base = word
        if word.startswith('di') and len(word) > 5:
            base = word[2:]
        elif not (len(word) > 5 and word.endswith(('kan', 'i')) and word != 'sendiri'):
            return word
        forms = [p + base for p in ('me', 'mem', 'men', 'meng')]
        forms += [p + base[1:] for first, p in (('p', 'mem'), ('t', 'men'), ('k', 'meng'), ('s', 'meny')) if base[0] == first]
        return max((f for f in forms if f in self.vocab), key=self.vocab.__getitem__, default=word)

    def meanings(self, gloss: str) -> set[str]:
        out = set()
        for part in parts(gloss):
            words = [self.word(w) for w in part if w not in FUNCTION_ID]
            words = [w for w in words if w not in FUNCTION_ID]
            words = [w for w in words if w not in WEAK_ID] or words
            if words and words != ['tidak']:
                out.add(' '.join(words))
        return out


def singular(meaning: str, others: Counter) -> str:
    first, _, second = meaning.partition('-')
    if first == second and (meaning not in NOT_PLURAL or first in others):
        return first
    return meaning


def english(gloss: str) -> set[str]:
    return {
        re.sub(r'(?<=...)(ing|ed|es|s|ers|er)$', '', w)
        for part in parts(gloss) for w in part
        if w not in FUNCTION_EN and len(w) > 2
    }


def write_counts(lemmas: dict[str, dict], links: list[dict]) -> None:
    """One row per word: branch 1 is its meanings plus its root, branch 2 the words behind them."""
    near: dict[str, set] = defaultdict(set)
    shared: dict[str, set] = defaultdict(set)
    for link in links:
        a, b = link['words']
        near[a].add(b)
        near[b].add(a)
        shared[a].update(link['meanings'])
        shared[b].update(link['meanings'])
    family = Counter(entry['root'] for entry in lemmas.values())
    rows = []
    for word, entry in lemmas.items():
        same_root = family[entry['root']] - 1
        rows.append([
            word, entry['root'], entry['count'],
            len(shared[word]) + bool(same_root), len(near[word]) + same_root,
            len(shared[word]), len(near[word]), same_root,
        ])
    rows.sort(key=lambda r: (-r[4], -r[3], r[0]))
    with open(processed_path('thesaurus/counts.csv'), 'w', encoding='utf-8', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['word', 'root', 'count', 'branch_1', 'branch_2', 'meanings', 'near_synonyms', 'same_root'])
        out.writerows(rows)


def main() -> None:
    tokens = load('corpus/tokens.json')
    wbw = load('wbw.json')
    clean = Indonesian([w['id'] for words in wbw.values() for w in words])

    lemmas: dict[str, dict] = {}
    places: dict[str, dict] = defaultdict(lambda: defaultdict(list))  # lemma -> ayah -> positions
    raw: dict[str, Counter] = defaultdict(Counter)
    refs: dict[tuple, list] = defaultdict(list)
    en: dict[tuple, Counter] = defaultdict(Counter)
    for key, words in wbw.items():
        for w in words:
            token = tokens.get(key, {}).get(str(w['position'])) or {}
            if not token.get('root') or token.get('pos') == 'PN':
                continue
            lemma = token['lemma']
            entry = lemmas.setdefault(lemma, {'root': token['root'], 'pos': token['pos'], 'count': 0})
            entry['count'] += 1
            places[lemma][key.replace('|', ':')].append(w['position'])
            for meaning in sorted(clean.meanings(w['id'])):
                raw[lemma][meaning] += 1
                en[lemma, meaning].update(english(w['en']))
                refs[lemma, meaning].append([key.replace('|', ':'), w['position']])

    by_meaning: dict[str, Counter] = defaultdict(Counter)
    english_of: dict[tuple, Counter] = defaultdict(Counter)
    for lemma, entry in lemmas.items():
        merged = Counter()
        found = defaultdict(list)
        for meaning, n in raw[lemma].items():
            base = singular(meaning, raw[lemma])
            merged[base] += n
            found[base] += refs[lemma, meaning]
            english_of[lemma, base] += en[lemma, meaning]
        entry['meanings'] = [
            {'id': m, 'count': n, 'refs': found[m][:MAX_REFS]} for m, n in merged.most_common()
        ]
        for m, n in merged.items():
            by_meaning[m][lemma] = n

    pairs: dict[tuple, dict] = {}
    for meaning, counts in by_meaning.items():
        for a, b in combinations(sorted(counts), 2):
            if lemmas[a]['root'] == lemmas[b]['root']:
                continue
            pair = pairs.setdefault((a, b), {'meanings': {}, 'share': 0.0, 'strong': False})
            pair['meanings'][meaning] = min(counts[a], counts[b])
            pair['share'] += min(counts[a] / lemmas[a]['count'], counts[b] / lemmas[b]['count'])
            pair['strong'] |= bool(english_of[a, meaning].keys() & english_of[b, meaning].keys())

    links = []
    for words, pair in pairs.items():
        support = sum(pair['meanings'].values())
        if not pair['strong'] and (support < 2 or pair['share'] < MIN_SHARE):
            continue
        a, b = (places[w] for w in words)
        together = sorted(
            (min((abs(x - y), x, y) for x in a[ref] for y in b[ref]), ref) for ref in a.keys() & b.keys()
        )
        links.append({
            'words': words,
            'meanings': sorted(pair['meanings'], key=lambda m: -pair['meanings'][m]),
            'share': round(pair['share'], 3),
            'strong': pair['strong'],
            'together_count': len(together),
            'together': [[ref, x, y] for (_, x, y), ref in together[:MAX_TOGETHER]],  # closest first
        })
    links.sort(key=lambda x: (-x['strong'], -x['share']))

    os.makedirs(processed_path('thesaurus'), exist_ok=True)
    with open(processed_path('thesaurus/words.json'), 'w', encoding='utf-8') as f:
        json.dump({'words': lemmas, 'links': links}, f, ensure_ascii=False, separators=(',', ':'))
    write_counts(lemmas, links)
    strong = sum(x['strong'] for x in links)
    linked = {w for x in links for w in x['words']}
    print(f'{len(lemmas)} words, {len(links)} near-synonym links ({strong} strong), {len(linked)} words linked')


if __name__ == '__main__':
    main()
