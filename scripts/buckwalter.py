from base import (
    ensure_file_exists,
    processed_path,
)

_group1 = [
    '>', '&', '<', '}', 'A',  # 1571 - 1575
    'b', 'p', 't', 'v', 'j',  # 1576 - 1580
    'H', 'x', 'd', '*', 'r',  # 1581 - 1585
    'z', 's', '$', 'S', 'D',  # 1586 - 1590
    'T', 'Z', 'E', 'g',  # 1591 - 1594
]
_group2 = [
    '_',  # 1600 tatweel
    'f', 'q', 'k', 'l', 'm',  # 1601 - 1605
    'n', 'h', 'w', 'Y', 'y',  # 1606 - 1610
    'F', 'N', 'K', 'a', 'u',  # 1611 - 1615
    'i', '~', 'o', '^', '#',  # 1616 - 1620
]
_group3 = {
    1648: '`', 1649: '{',
    1756: ':', 1759: '@', 1760: '"',
    1762: '[', 1763: ';', 1765: ',',
    1766: '.', 1768: '!', 1770: '-',
    # 1767 undefined on the website, but similar usage of 1766 (SmallYa)
    1767: '.',
    1771: '+', 1772: '%', 1773: ']',
}


def buckwalter(char: str) -> str:
    """Convert unicode character to buckwalter transliteration.
    source: https://corpus.quran.com/java/buckwalter.jsp
    Start from U+0621 (ord 1569) to U+06ED (ord 1773).
    If character undefined in Buckwalter transliteration, raises error
    Character outside 1569 - 1773 will return as is
    """
    dec = ord(char)
    if dec < 1569 or dec > 1773:
        return char

    if dec == 1569:
        return "'"

    if 1571 <= dec <= 1594:
        idx = dec - 1571
        return _group1[idx]

    if 1600 <= dec <= 1620:
        idx = dec - 1600
        return _group2[idx]

    if dec in _group3:
        return _group3[dec]

    raise ValueError(f'Invalid character "{char}" (ord {dec})')


def buckwalter_ayah(ayah: str) -> str:
    res = []
    for char in ayah:
        res.append(buckwalter(char))

    return ''.join(res)


# main scripts
if __name__ == '__main__':
    input_path = processed_path('uthmani.txt')
    ensure_file_exists(input_path)

    output_path = processed_path('uthmani_buckwalter.txt')

    data = []
    with open(input_path) as f:
        data = f.read().splitlines()

    res = map(buckwalter_ayah, data)
    with open(output_path, 'w') as f:
        f.write('\n'.join(res))
