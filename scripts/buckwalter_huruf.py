from base import (
    ensure_file_exists,
    processed_path,
)
from buckwalter import _group1, _group2


def buckwalter_huruf(char: str) -> str:
    """Convert unicode character to buckwalter transliteration
    Returns character outside 1569 - 1773 as is
    Returns harakat as empty character
    Only Returns huruf (1569 - 1610) and Shadda (1617)
    """
    dec = ord(char)
    if dec < 1569 or dec > 1773:
        return char

    if dec == 1617:
        return '~'

    if dec > 1610:
        return ''

    if dec == 1569:
        return "'"

    if 1571 <= dec <= 1594:
        idx = dec - 1571
        return _group1[idx]

    if 1600 <= dec <= 1620:
        idx = dec - 1600
        return _group2[idx]

    raise ValueError(f'Invalid character "{char}" (ord {dec})')


def buckwalter_huruf_ayah(ayah: str) -> str:
    return ''.join(map(buckwalter_huruf, ayah))


# main scripts
if __name__ == '__main__':
    input_path = processed_path('uthmani.txt')
    ensure_file_exists(input_path)

    output_path = processed_path('uthmani_buckwalter_huruf.txt')

    data = []
    with open(input_path) as f:
        data = f.read().splitlines()

    res = map(buckwalter_huruf_ayah, data)
    with open(output_path, 'w') as f:
        f.write('\n'.join(res))
