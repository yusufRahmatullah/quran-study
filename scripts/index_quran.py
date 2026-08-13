# raw source: https://ia800406.us.archive.org/33/items/IndeksAlQuranLengkap/indeks%20al-Qur%27an%20lengkap.pdf
import json
import os
import re

from base import (
    ensure_file_exists,
    processed_path,
    raw_path,
)

ROOT = 'index_quran'
LETTERS = 'abcdefghijklmnoqrstuwyz'
LEN_LETTERS = 23
ayah_pat = re.compile(r'\d+\s*:\s*[0-9\,\s\-]+')
ayah_colon_splitter_pat = re.compile(r'\s*:\s*')
ayah_comma_splitter_pat = re.compile(r'\s*,\s*')
ayah_dash_splitter_pat = re.compile(r'\s*-\s*')
num_pat = re.compile(r'\d+')
index_pat = re.compile(r'\([0-9\:\;\-\,\s]+\)')


def read_raw_letter(letter: str) -> list[str]:
    input_path = raw_path(os.path.join(ROOT, f'{letter}.txt'))
    ensure_file_exists(input_path)

    with open(input_path) as f:
        data = f.read().splitlines()

    return data


def read_data() -> dict:
    data = dict((k, []) for k in LETTERS)
    for letter in LETTERS:
        data[letter] = read_raw_letter(letter)

    return data


def validate_line(line: str):
    assert index_pat.search(line), line


def validate_lines(lines: list[str]):
    is_topic = True

    for line in lines:
        if is_topic:
            is_topic = False
            continue

        if not line:
            is_topic = True
            continue

        validate_line(line)


class Pos:
    def __init__(self, surah: int, ayah: int):
        self.surah = surah
        self.ayah = ayah

    @classmethod
    def parse_poses(cls, ayah: str) -> list['Pos']:
        left_str, right_str = ayah_colon_splitter_pat.split(ayah)
        num_pat.fullmatch(
            left_str), f'Pos | left_str error: {left_str} from {ayah}'
        surah = int(left_str)

        # get any ayah representation
        # 107 or
        # 107-108
        ayahs = []
        list_ayah_repr = ayah_comma_splitter_pat.split(right_str)
        for repr in list_ayah_repr:
            if '-' not in repr:
                num_pat.fullmatch(
                    repr), f'Pos | repr not num: {repr} from {right_str}'
                ayahs.append(int(repr))
            else:
                begin_str, end_str = ayah_dash_splitter_pat.split(repr)
                assert num_pat.fullmatch(
                    begin_str), f'Pos | begin_str error: {begin_str} from {repr}'
                assert num_pat.fullmatch(
                    end_str), f'Pos | end_str error: {end_str} from {repr}'

                for ayah in range(int(begin_str), int(end_str) + 1):
                    ayahs.append(ayah)

        return list(map(lambda ayah: cls(surah, ayah), ayahs))


class Index:
    def __init__(self, topic: str, line: str):
        self.topic = topic
        self.ayahs: list[Pos] = []
        self.sub_topic: str = ''
        self._split_subtopic(line)

    def _split_subtopic(self, line: str):
        m = index_pat.search(line)
        assert m, f'Index | line not match with pattern: {line}'

        self.sub_topic = line[0:m.start()].strip()
        ayah = line[m.start():m.end()]
        self.ayahs = self._split_ayah(ayah)

    @staticmethod
    def _split_ayah(ayah: str) -> list[Pos]:
        temp = ayah_pat.findall(ayah)
        assert len(temp) > 0, f'Index | ayah not found: {ayah}'

        res = []
        for t in temp:
            res.extend(Pos.parse_poses(t))

        assert len(res) > 0, f'Index | ayah have no Pos: {ayah}'

        return res


def split_lines_to_index(lines: str) -> list[Index]:
    is_topic = True
    topic = ''
    indexes: list[Index] = []

    for line in lines:
        if is_topic:
            topic = line
            is_topic = False
            continue

        if not line:
            is_topic = True
            continue

        indexes.append(Index(topic, line))

    return indexes


class MyEncoder(json.JSONEncoder):
    def default(self, o):
        return o.__dict__


def write_index(index_data: dict):
    output_path = processed_path('index_quran.json')
    with open(output_path, 'w') as f:
        json.dump(index_data, f, sort_keys=True, indent=2, cls=MyEncoder)


def write_index_as_csv(index_data: dict):
    ctn = ['letter,topic,sub_topic,surah,ayah']
    for letter, indexes in index_data.items():
        index: Index
        for index in indexes:
            for pos in index.ayahs:
                ctn.append(
                    f'{letter},"{index.topic}","{index.sub_topic}",{pos.surah},{pos.ayah}')

    output_path = processed_path('index_quran.csv')
    with open(output_path, 'w') as f:
        f.write('\n'.join(ctn))


def main():
    assert len(LETTERS) == LEN_LETTERS

    data = read_data()
    assert len(data) == LEN_LETTERS

    index_data: dict = {}
    for letter, lines in data.items():
        validate_lines(lines)
        if letter not in index_data:
            index_data[letter] = []

        index_data[letter] = split_lines_to_index(lines)

    for letter, indexes in index_data.items():
        assert len(indexes) > 0, f'letter {letter} has no indexes'

    write_index(index_data)
    write_index_as_csv(index_data)


if __name__ == '__main__':
    main()
