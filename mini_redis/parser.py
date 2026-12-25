"""입력 한 줄을 인자로 나누고, 문자열 정수를 검사한다."""

from .dynamic_array import DynamicArray

INT64_MIN = -(2 ** 63)
INT64_MAX = 2 ** 63 - 1


class ParseError(Exception):
    """따옴표 짝이 맞지 않을 때."""


def split_line(line):
    """공백으로 나누되 큰따옴표 안의 공백은 살린다.

    따옴표 안에서는 \\" 와 \\\\ 를 쓸 수 있다. "" 는 빈 문자열이다.
    """
    args = DynamicArray()
    i = 0
    while i < len(line):
        if line[i].isspace():
            i += 1
        elif line[i] == '"':
            text, i = _read_quoted(line, i + 1)
            args.append(text)
        else:
            start = i
            while i < len(line) and not line[i].isspace():
                i += 1
            args.append(line[start:i])
    return args


def _read_quoted(line, i):
    """여는 따옴표 다음부터 읽어 (내용, 다음 위치)를 돌려준다."""
    text = ""
    while i < len(line):
        char = line[i]
        if char == "\\" and i + 1 < len(line) and line[i + 1] in '"\\':
            text += line[i + 1]
            i += 2
        elif char == '"':
            if i + 1 < len(line) and not line[i + 1].isspace():
                raise ParseError()  # "abc"def 처럼 붙여 쓴 경우
            return text, i + 1
        else:
            text += char
            i += 1
    raise ParseError()


def parse_integer(text):
    """64비트 정수로 바꾼다. 정수가 아니거나 범위를 벗어나면 ValueError."""
    digits = text[1:] if text.startswith("-") else text
    # int()는 "1_000"이나 " 5 "도 받아 주므로 숫자만 있는지 먼저 본다.
    if not (digits.isascii() and digits.isdigit()) or len(digits) > 19:
        raise ValueError(text)
    number = int(text)
    if not INT64_MIN <= number <= INT64_MAX:
        raise ValueError(text)
    return number
