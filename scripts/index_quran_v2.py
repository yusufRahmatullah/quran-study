import os

from base import (
    ensure_file_exists,
    processed_path,
    raw_path,
)

ROOT = 'index_quran_v2'
FILENAMES = [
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
LEN_FILENAMES = 14


def read_raw_file(filename: str) -> list[str]:
    input_path = raw_path(os.path.join(ROOT, f'{filename}.txt'))
    ensure_file_exists(input_path)

    with open(input_path) as f:
        data = f.read().splitlines()

    return data


def parse_line(topic: str, line: str) -> list[str]:
    res = []

    tmp = line.split(': ')
    assert len(tmp) == 2, f'contains more than one delimiters (: ) - {line}'

    sub_topic = tmp[0].replace('"', "'")
    raw_ayah = tmp[1]
    tmp = raw_ayah.split(' ')
    assert len(tmp) > 0, f'not contains ayahs - {sub_topic}'

    letter = topic[0]
    for ayah in tmp:
        pos = ayah.strip('Qs.')
        pos = pos.split(':')
        assert len(pos) == 2, f'ayah not valid - {sub_topic}'

        surah, ayah = pos
        res.append(f'{letter},"{topic}","{sub_topic}",{surah},{ayah}')

    return res


def parse_content(filename: str, lines: list[str]) -> list[str]:
    res = []

    is_topic = False
    topic = f'{filename} - {lines[0].strip("[]")}'

    for line in lines[1:]:
        if is_topic:
            topic = f'{filename} - {line.strip("[]")}'
            is_topic = False
            continue

        if not line:
            is_topic = True
            continue

        indexes = parse_line(topic, line)
        res.extend(indexes)

    return res


def write_index_to_csv(index_data: list[str]):
    header = 'letter,topic,sub_topic,surah,ayah\n'
    # todo

    output_path = processed_path('index_quran_v2.csv')
    with open(output_path, 'w') as f:
        f.write(header)
        f.write('\n'.join(index_data))


def main():
    assert len(FILENAMES) == LEN_FILENAMES

    index_data = []
    for fn in FILENAMES:
        data = read_raw_file(fn)
        ctn = parse_content(fn.title(), data)
        index_data.extend(ctn)

    write_index_to_csv(index_data)


if __name__ == '__main__':
    main()
