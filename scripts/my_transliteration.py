from base import (
    ensure_file_exists,
    processed_path,
    raw_path,
)

# similar to buckwalter but accept double character
_map = {
    # Hamza, Alif Hamza Above, Waw Hamza Above, Alif Hamza Below, Ya Hamza Above
    1569: "'", 1571: '>', 1572: '&', 1573: '<', 1574: '}',
    # Alif, Ba, Ta Marbuta, Ta, Tsa
    1575: 'A', 1576: 'B', 1577: 'o', 1578: 'T', 1579: 'Ts',
    # Jim, ha, Kha, Dal, Dzal
    1580: 'J', 1581: 'h', 1582: 'Kh', 1583: 'D', 1584: 'Dz',
    # Ra, Za, Sa, Sya, Sha
    1585: 'R', 1586: 'Z', 1587: 'S', 1588: 'Sy', 1589: 'Sh',
    # Dha, Tha, Zha, Ain, Ghain
    1590: 'Dh', 1591: 'Th', 1592: 'Zh', 1593: '3', 1594: 'G',
    # Fa, Qaf, Kaf, Lam, Mim
    1601: 'F', 1602: 'Q', 1603: 'K', 1604: 'L', 1605: 'M',
    # Nun, Ha, Waw, Alif Maksura (similar to Ya), Ya
    1606: 'N', 1607: 'H', 1608: 'W', 1609: 'y', 1610: 'Y',
    # Syaddah
    1617: '^',
}


def transform_char(char: str) -> str:
    """Convert unicode character to my transliteration
    based on https://corpus.quran.com/java/buckwalter.jsp
    Character that have ordinal below 1569 or above 1773 will be returned as is
    Character that defined will be converted
    Otherwise, will be deleted
    """
    dec = ord(char)
    if dec < 1569 or dec > 1773:
        return char

    if dec in _map:
        return _map[dec]

    return ''


def transform_ayah(ayah: str) -> str:
    return ''.join(map(transform_char, ayah))


# main scripts
if __name__ == '__main__':
    input_path = raw_path('uthmani.min.txt')
    ensure_file_exists(input_path)

    output_path = processed_path('uthmani_my.txt')

    data = []
    with open(input_path) as f:
        ctn = f.read().splitlines()
        data = ctn[:6236]

    output = []
    output_ayah = []
    for line in data:
        tmp = line.split('|')
        head = f'{tmp[0]}|{tmp[1]}'
        trans = transform_ayah(tmp[2])
        output.append(f'{head}|{trans}')

    with open(output_path, 'w') as f:
        f.write('\n'.join(output))
