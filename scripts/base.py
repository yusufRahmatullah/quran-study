import os
import sys

_dir_path = os.path.dirname(os.path.realpath(__file__))


def ensure_file_exists(path: str):
    if not os.path.exists(path):
        print(f'"{path}" is not exists')
        sys.exit(1)

    if not os.path.isfile(path):
        print(f'"{path}" is not a file')
        sys.exit(1)


def processed_path(file: str) -> str:
    """Returns processed/{file} path
    """
    return os.path.realpath(
        os.path.join(_dir_path, f'../processed/{file}')
    )


def raw_path(file: str) -> str:
    """Returns raw/{file} path
    """
    return os.path.realpath(
        os.path.join(_dir_path, f'../raw/{file}')
    )


def centralize(text: str, width: int):
    n = len(text)
    if n >= width:
        return text

    d = width - n
    r = d // 2
    l = d - r
    rs = ' ' * r
    ls = ' ' * l
    return f'{ls}{text}{rs}'
