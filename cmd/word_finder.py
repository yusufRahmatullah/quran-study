import readline

from base import open_file, parse_line


def _safe_parse(text: str, default: int) -> int:
    try:
        return int(text)
    except ValueError:
        return default


class QuranData:
    def __init__(self) -> None:
        self._raw_uthmani = open_file('processed', 'uthmani_my.txt')
        self._raw_trans = open_file('processed', 'indonesian.txt')
        self.uthmani = dict()
        self.trans = dict()
        self._parse_uthmani()
        self._parse_trans()

    def _parse_uthmani(self):
        for line in self._raw_uthmani:
            key, ctn = parse_line(line)
            self.uthmani[key] = ctn

    def _parse_trans(self):
        for line in self._raw_trans:
            key, ctn = parse_line(line)
            self.trans[key] = ctn

    def find_first_word(self, params: list[str]) -> str:
        """Find word in `self.uthmani` and returns the ayah. Returns
        empty string if word not found. `params` should at least one word.
        `params` on order:
        - `word (str)` - word to find in uthmani (my transliteration)
        - `limit (int)` - how many ayah returned, default 1, maximum 20
        - `offset (int)` - skip n first ayah. default 0
        """
        if len(params) < 1:
            return ''

        word = params[0]
        limit = 1
        if len(params) >= 2:
            limit = max(_safe_parse(params[1], 1), 1)
            limit = min(limit, 20)

        offset = 0
        if len(params) >= 3:
            offset = max(_safe_parse(params[2], 0), 0)

        res = []
        for k, v in self.uthmani.items():
            if word in v:
                res.append((k, v))

        end = offset + limit
        res = res[offset:end]
        if not res:
            return ''

        ctn = []
        for i, (k, v) in enumerate(res):
            ctn.append('%2d. %s %s' % (i + 1, k, v))
        return '\n'.join(ctn)

        return ''


class InputProcessor:
    def __init__(self) -> None:
        self._fn_map: dict[str, callable] = {}
        self.is_running = True

    def register_func(self, key: str, fn: callable):
        self._fn_map[key] = fn

    def process(self, inp: str):
        tmp = inp.split()
        cmd = tmp[0]
        params = tmp[1:]

        if cmd == '\q' or cmd == 'exit':
            self.is_running = False
            return
        elif cmd in self._fn_map:
            fn = self._fn_map[cmd]
            res = fn(params)
            if res:
                print(res)
        else:
            print('unknown command:', cmd)


if __name__ == '__main__':
    quran_data = QuranData()
    proc = InputProcessor()
    proc.register_func('find', quran_data.find_first_word)

    while proc.is_running:
        try:
            inp = input('> ')
            proc.process(inp)
        except KeyboardInterrupt:
            break
