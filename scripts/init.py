import json

from base import (
    ensure_file_exists,
    processed_path,
    raw_path,
)

input_path = raw_path('uthmani.min.txt')
ensure_file_exists(input_path)

input_trans_path = raw_path('id.indonesian.txt')
ensure_file_exists(input_trans_path)

output_path = processed_path('uthmani.txt')
output_path_ayah = processed_path('ayah.json')
output_path_ayah_key = processed_path('ayah_key.json')
output_trans_path = processed_path('indonesian.txt')

data = []
with open(input_path) as f:
    ctn = f.read().splitlines()
    data = ctn[:6236]

ayah_map = {}
ayah_key_map = {}
uthmani = []

for i, line in enumerate(data):
    t = line.split('|')
    surah = int(t[0])
    ayah = int(t[1])

    ayah_map[i] = [surah, ayah]
    ayah_key_map[i] = {'surah': surah, 'ayah': ayah}
    uthmani.append(f'{t[0]}|{t[1]}|{t[2]}')


with open(output_path, 'w') as f:
    f.write('\n'.join(uthmani))

with open(output_path_ayah, 'w') as f:
    json.dump(ayah_map, f)

with open(output_path_ayah_key, 'w') as f:
    json.dump(ayah_key_map, f)

data = []
with open(input_trans_path) as f:
    ctn = f.read().splitlines()
    data = ctn[:6236]

with open(output_trans_path, 'w') as f:
    f.write('\n'.join(data))
