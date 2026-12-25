"""mini-redis> 프롬프트를 띄우는 REPL."""

import sys

try:
    import readline  # noqa: F401  방향키로 이전 명령을 다시 부를 수 있다 (Windows에는 없음)
except ImportError:
    pass

from .commands import CommandProcessor

PROMPT = "mini-redis> "


def main():
    """exit, quit 또는 Ctrl+D/Ctrl+C를 입력할 때까지 명령을 읽고 실행한다."""
    # 터미널 설정이 달라도 한글이 깨지거나 프로그램이 죽지 않게 한다.
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    processor = CommandProcessor()
    while True:
        try:
            line = input(PROMPT)
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.strip().lower() in ("exit", "quit"):
            break
        output = processor.execute(line)
        if output:
            print(output)
