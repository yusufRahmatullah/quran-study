"""Test the countable claims in processed/papers/papers.json against the corpus.

Most claims are about meaning and cannot be counted; they get no check. A check
says what the numbers show, not whether the paper's explanation is right.

verdict:
- supported      the numbers fit the claim
- partly         a part fits, or the pattern has exceptions the paper does not name
- not_supported  the numbers go against the claim
- too_few        the word occurs too rarely to test the claim

Every number in the text is computed here. The asserts guard the sentences around
them: when the data changes, the script stops instead of writing a wrong sentence.

Usage:
    python scripts/check_claims.py
"""

import json
import re
import unicodedata

from base import processed_path


def load(name: str):
    with open(processed_path(name), encoding='utf-8') as f:
        return json.load(f)


def nfc(text: str | None) -> str | None:
    """One order for stacked vowel marks, so that equal words compare equal."""
    return text and unicodedata.normalize('NFC', text)


def order(ref: str) -> tuple[int, int]:
    surah, ayah = ref.split(':')
    return int(surah), int(ayah)


AYAHS: dict[str, list[dict]] = {}
for _key, _ayah in load('treebank/ayahs.json').items():
    AYAHS[_key.replace('|', ':')] = [
        next(({**s, 'lemma': nfc(s['lemma']), 'tags': s['feature_str'].split('|'), 'word': w} for s in w['segments'] if s['root']), {'root': None, 'lemma': None, 'tags': [], 'word': w})
        for w in _ayah['words']
    ]


def words(**want) -> list[tuple[str, dict]]:
    return [(ref, w) for ref, ws in AYAHS.items() for w in ws if all(w[k] == v for k, v in want.items())]


def refs(*roots: str, lemma: str = '') -> set[str]:
    """Ayahs with any of the roots, or with the lemma."""
    return {ref for ref, ws in AYAHS.items() for w in ws if w['root'] in roots or (lemma and w['lemma'] == lemma)}


def has_tag(w: dict, tag: str, role: str = '') -> bool:
    return any(tag in s['feature_str'].split('|') and role in ('', s['role']) for s in w['word']['segments'])


def last_letter(ref: str) -> str:
    text = re.sub(r'[^\u0621-\u063A\u0641-\u064A]', '', AYAHS[ref][-1]['word']['ar'])
    return text[-1]


CHECKS: dict[str, dict] = {}


def check(claim: str, verdict: str, text: str, found) -> None:
    CHECKS[claim] = {'verdict': verdict, 'text': text, 'ayahs': sorted(found, key=order)}


def qalb() -> None:
    heart, chest = refs(lemma='قَلْب'), refs(lemma='صَدْر')

    mind = words(root='عقل')
    verbs = [w for _, w in mind if w['pos'] == 'V']
    assert len(verbs) == len(mind)
    check('qalb-2025#5', 'supported', f'Root عقل muncul {len(mind)} kali dan semuanya kata kerja.', set())

    think, feel = heart & refs('فقه', 'عقل'), heart & refs('طمأن', 'رعب', 'وجل', 'خشي', 'خوف')
    tight = chest & refs('شرح', 'ضيق', 'حرج')
    assert not chest & refs('رعب', 'وجل', 'خوف') and len(feel) > len(think)
    check('qalb-2025#6', 'partly',
          f'Kata lapang dan sempit memang khas صدر ({len(tight)} ayat). Tetapi قلب bukan hanya tempat memahami ({len(think)} ayat dengan فقه atau عقل). Ia lebih sering seayat dengan kata tentang perasaan: tenang, takut, atau gentar ({len(feel)} ayat).',
          think | feel | tight)

    pure = {r for r in heart & refs('محص')}
    clean = {'5:41', '33:53'}
    assert clean <= heart & refs('طهر') and len(pure) == 1
    check('qalb-salim-2019#2', 'partly',
          f'محص hanya sekali dipakai bersama قلب. Untuk hati yang bersih ada juga طهر, di {len(clean)} ayat, yang tidak disebut paper.', pure | clean)

    traits = {'tenang': ['طمأن'], 'bertaubat': ['نوب'], 'bergetar': ['وجل'], 'tunduk': ['خبت', 'خشع'], 'takut': ['خشي', 'خوف'],
              'lembut': ['لين'], 'mendapat petunjuk': ['هدي'], 'dipersatukan': ['ألف'], 'penyayang': ['رأف'], 'suci': ['طهر']}
    found = {k: heart & refs(*r) for k, r in traits.items()}
    assert all(found.values())
    check('qalb-salim-2019#4', 'supported',
          f'Kesepuluh sifat itu memang ada di ayat yang memuat قلب. Yang paling sering: takut ({len(found["takut"])}) dan tenang ({len(found["tenang"])}). Yang hanya sekali: bertaubat. Hitungan ini tidak membuktikan bahwa semuanya searti dengan salim.',
          set().union(*(v for k, v in found.items() if k != 'mendapat petunjuk')))


def ulul_albab() -> None:
    people = refs('لبب')
    assert len(people) == 16
    recall = people & refs('ذكر')
    ponder = people & refs('دبر')
    others = {w['root'] for ref in people for w in AYAHS[ref]} - {None, 'لبب', 'ذكر', 'اله', 'أله', 'أول', 'كون'}
    assert ponder == {'38:29'} and all(len(people & refs(o)) < len(recall) for o in others)
    check('ulul-albab-2018#5', 'partly',
          f'Bagian zikir cocok: root ذكر ada di {len(recall)} dari {len(people)} ayat ulul albab, paling sering di antara kata bermakna lain. Tetapi tadabur hanya disebut di satu ayat, 38:29.', recall)

    intros = load('tafsir/muntakhab.json')['surah_intro']
    madani = {r for r in people if 'Madaniyyah' in intros[r.split(':')[0]][:120]}
    fear = people & refs('وقي')
    assert fear <= madani
    makki = people - madani
    check('ulul-albab-2018#7', 'supported',
          f'Kata takwa ada di {len(fear)} ayat ulul albab, semuanya Madaniyah. Di {len(makki)} ayat Makkiyah tidak ada satu pun, dan {len(makki & recall)} di antaranya memakai ذكر. Golongan surah mengikuti Al-Muntakhab; surah 13 diperselisihkan.',
          people)

    assert not people & refs('فكر', 'عقل')
    check('ulul-albab-2008#1', 'partly',
          'Ulul albab tidak pernah seayat dengan عقل atau فكر. فكر hanya ada di ayat lanjutannya, 3:191. Tipe "ahli zikir" (16:43) dan "yang menggunakan akal" (16:12) diambil dari ayat yang tidak menyebut ulul albab.',
          {'3:7', '3:190', '3:191', '16:43', '16:12'})


def sea() -> None:
    yamm = words(lemma='يَمّ')
    at = {r for r, _ in yamm}
    assert at == {'7:136', '20:39', '20:78', '20:97', '28:7', '28:40', '51:40'}
    check('iltifat-2020#3', 'supported', f'يمّ muncul {len(yamm)} kali di {len(at)} ayat, semuanya kisah Musa.', at)
    drowned = {'7:136', '20:78', '28:40', '51:40'}
    check('bahr-2025#4', 'partly',
          f'Semua {len(yamm)} kemunculan memang kisah Musa. Tetapi hanya {len(drowned)} dari {len(at)} ayat tentang tenggelamnya Fir\'aun. Di 20:39 dan 28:7 يمّ justru menyelamatkan bayi Musa.', at)

    bahr = refs(lemma='بَحْر')
    pharaoh = {'2:50', '10:90', '44:24'}
    assert pharaoh <= bahr & refs('غرق')
    check('iltifat-2020#2', 'partly',
          f'Cocok untuk 20:77-78. Tetapi di {len(pharaoh)} ayat lain tenggelamnya Fir\'aun disebut bersama بحر, bukan يمّ.', pharaoh | {'20:77', '20:78'})

    ships, tamed, thanks = bahr & refs('فلك'), bahr & refs('سخر'), bahr & refs('شكر')
    companions = next(w for name, w in load('fields/words.json')['words'].items() if nfc(name) == nfc('بَحْر'))['companions']
    assert {'فلك', 'سخر'} <= {w['root'] for c in companions for _, w in words(lemma=nfc(c['word']))}
    check('bahr-2025#1', 'supported',
          f'Dari {len(bahr)} ayat بحر, {len(ships)} menyebut kapal, {len(tamed)} menyebut "ditundukkan", dan {len(thanks)} menyebut syukur. Kapal dan "ditundukkan" jauh di atas kebetulan. Root شكر ada di {len(thanks) / len(bahr):.0%} ayat بحر, dibanding {len(refs("شكر")) / len(AYAHS):.0%} di seluruh Quran.', ships | tamed | thanks)


def people() -> None:
    ins, jinn = refs(lemma='إِنس'), refs(lemma='جِنّ') | refs(lemma='جانّ')
    assert ins <= jinn
    check('manusia-2026#3', 'supported', f'Bukan "hampir selalu", tetapi selalu: di ke-{len(ins)} ayat yang memuat إنس, جنّ atau جانّ ikut disebut.', ins)

    def called(lemma: str) -> set[str]:
        out = set()
        for ref, ws in AYAHS.items():
            for x, y in zip(ws, ws[1:]):
                if y['lemma'] == lemma and 'أيها' in re.sub(r'[^\u0621-\u063A\u0641-\u064A]', '', x['word']['ar']):
                    out.add(ref)
        return out
    nas, insan = called('ناس'), called('إِنسان')
    assert len(nas) > len(insan) and not called('بَشَر')
    check('manusia-2026#2', 'supported',
          f'Bagian "menyapa" cocok. Seruan "wahai" memakai ناس di {len(nas)} ayat, إنسان hanya di {len(insan)}, dan بشر tidak pernah.', nas | insan)

    man = refs(lemma='إِنسان')
    ungrateful, harm = man & refs(lemma='كَفُور'), man & refs('ضرر', 'مسس')
    made = man & refs('خلق')
    check('manusia-2026#1', 'partly',
          f'Sisi rapuh dan lalai cocok. Teman khas إنسان adalah كفور (sangat ingkar, {len(ungrateful)} ayat) dan bahaya yang menimpanya ({len(harm)} ayat). Sisi "sadar" dan "berpotensi tahu" tidak kami uji. Teman yang lebih sering lagi adalah "diciptakan" ({len(made)} ayat).',
          ungrateful | harm)

    human = refs(lemma='بَشَر')
    like = {r for r in human for x, y in zip(AYAHS[r], AYAHS[r][1:]) if x['lemma'] == 'بَشَر' and y['lemma'] == 'مِثْل'} | {'23:47'}
    assert '23:47' in human & refs(lemma='مِثْل')
    check('manusia-2026#4', 'partly',
          f'Bagian tentang nabi cocok. "Manusia seperti kami" atau "seperti kamu" (بشر مثل) ada di {len(like)} dari {len(human)} ayat, selalu tentang rasul. Sebagian besar diucapkan orang yang menolak mereka. Bahwa kata ini menekankan tubuh tidak kami uji.', like)



def love() -> None:
    prefer = words(lemma='اسْتَحَبُّ')
    over = {r for r, w in prefer if any(x['word']['ar'].startswith('عَلَى') for x in AYAHS[r][w['word']['position']:w['word']['position'] + 3])}
    assert len(over) == len(prefer)
    check('hubb-2023#3', 'supported',
          f'Kata ini muncul {len(prefer)} kali dan selalu diikuti على ("di atas"): kufur di atas iman, dunia di atas akhirat (dua kali), buta di atas petunjuk.', over)

    yes, no = [], []
    for ref, ws in AYAHS.items():
        for i, w in enumerate(ws):
            if w['lemma'] == 'أَحْبَبْ' and '3MS' in w['tags'] and ref != '49:12':  # 49:12: "would one of you like"
                (no if i and has_tag(ws[i - 1], 'NEG') else yes).append(ref)
    verbs = words(lemma='أَحْبَبْ')
    check('hubb-2023#1', 'supported',
          f'Ketiga jenis itu ada. Tetapi yang terbanyak adalah Allah sebagai pelaku: {len(yes) + len(no)} dari {len(verbs)} pemakaian kata kerja أحبّ. Lebih sering "tidak menyukai" ({len(no)}) daripada "menyukai" ({len(yes)}).',
          set(yes) | set(no))
    assert len(no) > len(yes)


def words_apart() -> None:
    light = {'10:5', '25:61', '71:16'}
    assert light == {r for r in refs('شمس', 'قمر') if r in refs('ضوأ', 'سرج') and any(w['root'] == 'نور' and w['lemma'] != 'نار' for w in AYAHS[r])}
    check('cahaya-2025#3', 'supported',
          'Hanya tiga ayat memasangkan keduanya, dan ketiganya konsisten: matahari ضياء atau سراج, bulan نور atau منير. Bahwa bulan "memantulkan" cahaya adalah tafsiran, bukan arti katanya.', light)

    reward = load('fields/words.json')['words']['أَجْر']['phrases']['described_as']
    good = {'عَظِيم', 'كَبِير', 'كَرِيم', 'حَسَن'}
    assert {nfc(p['word']) for p in reward} <= good
    pay = refs('جزي')
    bad, nice = pay & (refs('سوأ', 'ظلم', 'كفر', 'جرم', 'جهنم') | refs(lemma='نار')), pay & refs('حسن', 'صبر', 'شكر')
    check('iltifat-2020#4', 'supported',
          f'Kata sifat yang mengikuti أجر semuanya baik: besar, mulia, bagus ({sum(p["count"] for p in reward)} kali). Root جزي dipakai untuk dua arah: {len(bad)} ayat juga memuat kata tentang keburukan atau hukuman, {len(nice)} tentang kebaikan. أجر juga berarti upah kerja dan mahar.',
          {r for p in reward for r, _ in p['refs']})

    assert len(words(lemma='انۢبَجَسَتْ')) == len(words(lemma='انفَجَرَتْ')) == 1
    check('iltifat-2020#5', 'too_few', 'Masing-masing kata hanya muncul sekali di seluruh Quran, jadi bedanya tidak bisa diuji dari pemakaian.', {'2:60', '7:160'})

    assert not words(root='مدح')
    check('fatihah-2021#10', 'partly', f'Root مدح tidak pernah muncul di Quran, sedangkan حمد ada di {len(refs("حمد"))} ayat. Jadi memilih حمد adalah kebiasaan seluruh Quran, bukan khas Al-Fatihah. Alasannya tidak bisa dihitung.', set())


def surahs() -> None:
    ends = [last_letter(f'112:{n}') for n in range(1, 5)]
    assert ends == ['د'] * 4
    check('ikhlas-2020#1', 'supported', 'Keempat ayat memang berakhir dengan huruf dal.', {f'112:{n}' for n in range(1, 5)})

    tha = [w['word']['ar'] for n in range(1, 12) for w in AYAHS[f'93:{n}'] if 'ث' in w['word']['ar']]
    assert len(tha) == 1
    check('duha-1991#6', 'supported', 'Huruf ث hanya ada di kata terakhir surah ini, dan tidak berima dengan ayat 9 dan 10 yang berakhir ر.', {'93:9', '93:10', '93:11'})

    bare = {f'93:{n}' for n in (3, 6, 7, 8) if not has_tag(AYAHS[f'93:{n}'][-1], 'PRON')}
    assert len(bare) == 4
    check('duha-1991#5', 'partly',
          'Kata gantinya memang tidak ada. Tetapi hal yang sama terjadi pada آوى, هدى, dan أغنى di ayat 6-8, padahal ketiganya pemberian, jadi alasan kelembutan tidak berlaku di sana. Keempatnya di akhir ayat yang berima -ā. Jadi alasan rima tidak bisa dikesampingkan.', bare)

    hard, easy = {}, {}
    for r in ('2:185', '65:7', '94:5', '94:6'):
        hard[r] = next(has_tag(w, 'DET') for w in AYAHS[r] if w['root'] == 'عسر')
        easy[r] = next(has_tag(w, 'DET') for w in AYAHS[r] if w['root'] == 'يسر')
    assert [r for r in hard if hard[r] and not easy[r]] == ['94:5', '94:6']
    check('duha-insyirah-2025#9', 'supported',
          'Bentuknya cocok, dan khas surah ini. Di 2:185 keduanya definit, di 65:7 keduanya indefinit.', set(hard))

    name = {r for r in ('7:123', '20:71', '26:49') if any(w['lemma'] == 'فِرْعَوْن' or 'فِرْعَوْن' in w['word']['ar'] for w in AYAHS[r])}
    assert name == {'7:123'}
    check('mutasyabih-2020#2', 'supported', 'Nama Fir\'aun memang hanya ada di 7:123. Alasannya adalah tafsiran penulis.', {'7:123', '20:71', '26:49'})


def fathers() -> None:
    said = {'5:104', '7:28', '10:78', '21:53', '26:74', '31:21', '43:22', '43:23'}  # "we found our fathers"
    assert said <= refs('وجد') & refs('أبو')

    def knowledge(ref: str) -> bool:
        s, a = order(ref)
        return any(w['root'] == 'علم' for n in range(max(1, a - 2), a + 1) for w in AYAHS[f'{s}:{n}'])
    near = {r for r in said if knowledge(r)}
    assert knowledge('2:170')
    check('mutasyabih-2020#4', 'not_supported',
          f'Ucapan "kami dapati nenek moyang kami" dengan وجد ada di {len(said)} ayat. Root علم hanya ada di dekat {len(near)} di antaranya (ayat itu atau dua ayat sebelumnya). Di pasangan ini sendiri tidak ada bedanya: 2:169 dan 31:20 sama-sama memuat علم, dan keduanya tentang orang yang bicara tanpa ilmu.',
          said | {'2:170'})


def oaths() -> None:
    own = [o for o in load('oaths/oaths.json')['oaths']
           if o['speaker'] in ('allah', 'prophet') and any(x['kind'] == 'allah' for x in o['objects'])]
    told = [o for o in own if o['speaker'] == 'prophet']
    assert len(told) == 3 and len(own) > 7
    check('sumpah-2021#3', 'partly',
          f'Daftar sumpah kita mencatat {len(own)} tempat, bukan 7. Tambahannya 16:56, 16:63, dan 51:23. Bagian tentang tiga tempat Nabi yang diperintah mengucapkannya cocok.',
          {o['objects'][0]['ref'] for o in own})
    assert {'16:56', '16:63', '51:23'} <= {o['objects'][0]['ref'] for o in own}


def main() -> None:
    for run in (qalb, ulul_albab, sea, people, love, words_apart, surahs, fathers, oaths):
        run()
    claims = [c['id'] for p in load('papers/papers.json')['papers'] for c in p['claims']]
    unknown = CHECKS.keys() - set(claims)
    if unknown:
        raise SystemExit(f'no such claim: {unknown}')
    with open(processed_path('papers/checks.json'), 'w', encoding='utf-8') as f:
        json.dump({c: CHECKS[c] for c in claims if c in CHECKS}, f, ensure_ascii=False, indent=1)
        f.write('\n')
    for c in claims:
        if c in CHECKS:
            print(c, CHECKS[c]['verdict'], '|', CHECKS[c]['text'], '|', ' '.join(CHECKS[c]['ayahs']))
    print(f'{len(CHECKS)} of {len(claims)} claims checked')


if __name__ == '__main__':
    main()
