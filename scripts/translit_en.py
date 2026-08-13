from base import (
    ensure_file_exists,
    processed_path,
    raw_path,
)


if __name__ == '__main__':
    ref_path = processed_path('uthmani.txt')
    ensure_file_exists(ref_path)

    input_path = raw_path('translit_en.txt')
    ensure_file_exists(input_path)

    output_path = processed_path('translit_en.txt')

    ref = []
    with open(ref_path) as f:
        ref = f.read().splitlines()

    ctn = []
    with open(input_path) as f:
        ctn = f.read().splitlines()

    data = []
    for i in range(6236):
        ref_line = ref[i]
        ctn_line = ctn[i]
        tmp = ref_line.split('|')
        head = f'{tmp[0]}|{tmp[1]}'
        tmp = ctn_line.split('|')
        data.append(f'{head}|{tmp[1]}')

    with open(output_path, 'w') as f:
        f.write('\n'.join(data))
