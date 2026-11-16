import re

from .ar_norm import ar_match_spans

_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)
_ANSI = '\033[1;33m'
_RESET = '\033[0m'


def _escape_regex(text: str) -> str:
    return re.escape(text)


def field_case_insensitive(field: str) -> bool:
    return field in ('en', 'id', 'wbw', 'wbw_id')


def _field_word_tokens(field: str) -> bool:
    return field == 'id'


def highlight_text(
    text: str,
    query: str,
    *,
    exact: bool = False,
    field: str = 'id',
    ansi: bool = True,
) -> str:
    """Wrap matching query occurrences for terminal or plain-text output."""
    if not text or not query:
        return text

    if field == 'ar':
        spans = ar_match_spans(text, query, exact=exact)
        out: list[str] = []
        last = 0
        for start, end in spans:
            if start < last:
                continue
            hit = text[start:end]
            out.append(text[last:start])
            out.append(f'{_ANSI}{hit}{_RESET}' if ansi else f'>>{hit}<<')
            last = end
        out.append(text[last:])
        return ''.join(out)

    case_insensitive = field_case_insensitive(field)
    word_tokens = _field_word_tokens(field)

    if exact:
        return _highlight_exact_tokens(
            text,
            query,
            case_insensitive=case_insensitive,
            word_tokens=word_tokens,
            ansi=ansi,
        )

    flags = re.IGNORECASE if case_insensitive else 0
    pattern = re.compile(_escape_regex(query), flags)

    def repl(match: re.Match[str]) -> str:
        hit = match.group(0)
        if ansi:
            return f'{_ANSI}{hit}{_RESET}'
        return f'>>{hit}<<'

    return pattern.sub(repl, text)


def _highlight_exact_tokens(
    text: str,
    query: str,
    *,
    case_insensitive: bool,
    word_tokens: bool,
    ansi: bool,
) -> str:
    cmp_q = query.casefold() if case_insensitive else query
    parts: list[str] = []
    last = 0

    if word_tokens:
        token_iter = ((m.group(0), m.span()) for m in _TOKEN_RE.finditer(text))
    else:
        offset = 0
        token_iter = []
        for token in text.split():
            start = text.find(token, offset)
            if start < 0:
                continue
            token_iter.append((token, (start, start + len(token))))
            offset = start + len(token)
        token_iter = iter(token_iter)

    for token, (start, end) in token_iter:
        cmp_t = token.casefold() if case_insensitive else token
        if cmp_t != cmp_q:
            continue
        parts.append(text[last:start])
        if ansi:
            parts.append(f'{_ANSI}{token}{_RESET}')
        else:
            parts.append(f'>>{token}<<')
        last = end

    if not parts:
        return text

    parts.append(text[last:])
    return ''.join(parts)
