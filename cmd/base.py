import os
import sys

_dir_path = os.path.dirname(os.path.realpath(__file__))


def _ensure_file_exists(path: str):
    if not os.path.exists(path):
        print(f'"{path}" is not exists')
        sys.exit(1)

    if not os.path.isfile(path):
        print(f'"{path}" is not a file')
        sys.exit(1)


def open_file(directory: str, filename: str) -> list[str]:
    """Open file on `directory/filename` and return content as list of lines.
    Call `sys.exit(1)` if file not found
    """
    path = os.path.realpath(
        os.path.join(_dir_path, f'../{directory}/{filename}')
    )
    _ensure_file_exists(path)

    data = []
    with open(path) as f:
        data = f.read().splitlines()

    return data


def parse_line(line: str) -> tuple[tuple, str]:
    """Parse `line` with format `{surah}|{ayah}|content` to key-value pair
    with key is tuple of `(surah, ayah)` and value is `content`
    """
    tmp = line.split('|')
    surah = int(tmp[0])
    ayah = int(tmp[1])
    key = (surah, ayah)
    return key, tmp[2]
