import json

from base import ensure_file_exists, processed_path

input_path = processed_path('quran.txt')
ensure_file_exists(input_path)

id_input_path = processed_path('indonesian.txt')
ensure_file_exists(id_input_path)

en_input_path = processed_path('translit_en.txt')
ensure_file_exists(en_input_path)

output_path = processed_path('quran.json')

data: list[str]
with open(input_path) as f:
    data = f.read().splitlines()

id_data: list[str]
with open(id_input_path) as f:
    id_data = f.read().splitlines()

en_data: list[str]
with open(en_input_path) as f:
    en_data = f.read().splitlines()


ctn = {}
for i, row in enumerate(data):
    surah_str, ayah_str, quran = row.split('|')
    _, _, id = id_data[i].split('|')
    _, _, en = en_data[i].split('|')

    surah = int(surah_str)
    ayah = int(ayah_str)
    if surah not in ctn:
        ctn[surah] = {}

    ctn[surah][ayah] = {
        'text': quran,
        'id': id,
        'en': en,
    }


with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(ctn, f, ensure_ascii=False)
