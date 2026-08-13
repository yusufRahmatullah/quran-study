import json

from base import (
    ensure_file_exists,
    processed_path,
    raw_path,
)

key_path = processed_path('ayah.json')
ensure_file_exists(key_path)

input_path = raw_path('quran.txt')
ensure_file_exists(input_path)

output_path = processed_path('quran.txt')

key_map: dict
with open(key_path) as f:
    key_map = json.load(f)

data: list[str]
with open(input_path) as f:
    data = f.read().splitlines()


ctn = []
for i, line in enumerate(data):
    key = str(i)
    surah, ayah = key_map[key]
    ctn.append(f'{surah}|{ayah}|{line}')


with open(output_path, 'w') as f:
    f.write('\n'.join(ctn))
