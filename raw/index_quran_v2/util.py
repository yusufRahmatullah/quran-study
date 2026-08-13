# regex
# sub topic to qs   \t{2,}Q -> : Q
# tab to space      \t ->
# line without ayah ^[A-Za-z\s\-\(\)',]+$

import os


def validate_file(filename):
    # read file
    here = os.path.dirname(os.path.realpath(__file__))
    with open(os.path.join(here, f'{filename}.txt')) as f:
        ctn = f.read().splitlines()
        assert len(ctn) > 0, f'{filename} have no contents'


# validate format in all lines
    for i, line in enumerate(ctn):
        # validate blank line
        if not line:
            if i+1 < len(ctn) and '[' not in ctn[i+1]:
                print('not a topic after blank space',
                      f'({filename} line {i+1})')
            # skip blank line
            continue
        if line[0] == ' ':
            print('line started with blank space', f'({filename} line {i+1})')

        # validate [topic]
        if line[0] == '[' and line[-1] != ']':
            print('topic not surrounded by []', f'({filename} line {i+1})')
        if '[' in line and ']' in line:
            if i+1 >= len(ctn):
                print('topic have no sub topic', f'({filename} line {i+1})')
            elif '[' in ctn[i+1]:
                print('topic have no sub topic', f'({filename} line {i+1})')
            if i-1 > 0 and ctn[i-1]:
                print('line before topic is not empty',
                      f'({filename} line {i+1})')
            # skip topic
            continue

        # validate sub topic
        if 'Qs' not in line:
            print('line have no ayah', f'({filename} line {i+1})')
        if '  ' in line:
            print('line have many space', f'({filename} line {i+1})')
        if ': Q' not in line:
            print('line have no delimiter (:)', f'({filename} line {i+1})')

        # validate ayahs
        _, _, ayahs = line.partition(': ')
        assert len(ayahs) > 0, f'{filename} - line {i+1}: empty ayahs'
        assert '  ' not in ayahs, f'{filename} - line {i+1}: ayahs contains double spaces'

        ayahs = ayahs.split(' ')
        assert len(ayahs) > 0, f'{filename} - line {i+1}: empty ayahs'
        for ayah in ayahs:
            assert 'Qs.' in ayah, f'{filename} - line {i+1}: ayah have no Qs.'
            assert ':' in ayah, f'{filename} - line {i+1}: ayah have no :'
            tmp = ayah.split('Qs.')
            assert len(
                tmp) == 2, f'{filename} - line {i+1}: split Qs. more than 2'
            l, r = tmp
            assert not l, f'{filename} - line {i+1}: left of Qs. not empty'
            assert ':' in r, f'{filename} - line {i+1}: right of Qs. have no :'
            surah, ayah = r.split(':')
            _ = (int(surah), int(ayah))


filenames = [
    'akhlaq dan adab',
    "al qur'an",
    'bangsa-bangsa terdahulu',
    'hukum pidana dan jinayah',
    'hukum privat',
    'ibadah',
    'ilmu',
    'iman',
    'jihad',
    'makanan dan minuman',
    'muamalat',
    'pakaian dan perhiasan',
    'peradilan dan hakim',
    'sejarah'
]
assert len(filenames) == 14

for fn in filenames:
    validate_file(fn)
