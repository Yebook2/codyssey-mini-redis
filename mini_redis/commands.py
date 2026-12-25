"""명령어를 찾아 실행하고, 결과를 Redis 스타일 문자열로 만든다."""

from .hash_map import HashMap
from .parser import ParseError, parse_integer, split_line
from .pubsub import PubSub
from .store import OutOfMemoryError, Store

ERR_NOT_INTEGER = "(error) ERR value is not an integer or out of range"
ERR_OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"
ERR_QUOTES = "(error) ERR unbalanced quotes in request"


def format_integer(number):
    return "(integer) {}".format(number)


def format_string(text):
    """값을 큰따옴표로 감싼다. 안에 있는 \\ 와 " 는 앞에 \\ 를 붙인다."""
    return '"{}"'.format(text.replace("\\", "\\\\").replace('"', '\\"'))


class _Command:
    """실행 함수와 허용하는 인자 개수(명령어 이름 제외)."""

    __slots__ = ("run", "min_args", "max_args")

    def __init__(self, run, min_args, max_args):
        self.run = run
        self.min_args = min_args
        self.max_args = max_args


class CommandProcessor:
    """한 줄을 받아 출력할 문자열을 돌려준다. 화면 입출력은 하지 않는다."""

    def __init__(self, store=None):
        self.store = store if store is not None else Store()
        self.pubsub = PubSub()
        self._commands = HashMap()  # 명령어 표도 직접 만든 해시맵을 쓴다
        self._register("SET", self._set, 2)
        self._register("GET", self._get, 1)
        self._register("DEL", self._del, 1)
        self._register("EXISTS", self._exists, 1)
        self._register("DBSIZE", self._dbsize, 0)
        self._register("KEYS", self._keys, 0)
        self._register("CONFIG", self._config, 3)
        self._register("INFO", self._info, 1)
        self._register("EXPIRE", self._expire, 2)
        self._register("TTL", self._ttl, 1)
        self._register("SUBSCRIBE", self._subscribe, 1, 2)
        self._register("PUBLISH", self._publish, 2)
        self._register("MESSAGES", self._messages, 0, 1)

    def execute(self, line):
        """명령 한 줄을 실행한다. 빈 줄이면 빈 문자열."""
        try:
            args = split_line(line)
        except ParseError:
            return ERR_QUOTES
        if len(args) == 0:
            return ""

        name = args.remove(0)
        command = self._commands.get(name.upper())
        if command is None:
            return "(error) ERR unknown command '{}'".format(name)
        if not command.min_args <= len(args) <= command.max_args:
            return "(error) ERR wrong number of arguments for '{}' command".format(name)
        try:
            return command.run(args)
        except ValueError:
            return ERR_NOT_INTEGER
        except OutOfMemoryError:
            return ERR_OOM

    def _register(self, name, run, min_args, max_args=None):
        if max_args is None:
            max_args = min_args
        self._commands.put(name, _Command(run, min_args, max_args))

    # ---- String ----

    def _set(self, args):
        self.store.set(args.get(0), args.get(1))
        return "OK"

    def _get(self, args):
        value = self.store.get(args.get(0))
        return "(nil)" if value is None else format_string(value)

    def _del(self, args):
        return format_integer(1 if self.store.delete(args.get(0)) else 0)

    def _exists(self, args):
        return format_integer(1 if self.store.exists(args.get(0)) else 0)

    def _dbsize(self, args):
        return format_integer(self.store.size())

    def _keys(self, args):
        keys = self.store.keys()
        if len(keys) == 0:
            return "(empty array)"
        return "\n".join(
            "{}. {}".format(i + 1, format_string(keys.get(i))) for i in range(len(keys))
        )

    # ---- 메모리 ----

    def _config(self, args):
        if args.get(0).upper() != "SET" or args.get(1).lower() != "maxmemory":
            return "(error) ERR only 'CONFIG SET maxmemory <bytes>' is supported"
        limit = parse_integer(args.get(2))
        if limit < 0:
            return ERR_NOT_INTEGER
        self.store.maxmemory = limit
        return "OK"

    def _info(self, args):
        if args.get(0).lower() != "memory":
            return "(error) ERR only 'INFO memory' is supported"
        self.store.purge_expired()
        return "used_memory:{}\nmaxmemory:{}\nevicted_keys:{}".format(
            self.store.used_memory, self.store.maxmemory, self.store.evicted_keys
        )

    # ---- TTL ----

    def _expire(self, args):
        seconds = parse_integer(args.get(1))
        return format_integer(1 if self.store.expire(args.get(0), seconds) else 0)

    def _ttl(self, args):
        return format_integer(self.store.ttl(args.get(0)))

    # ---- Pub/Sub (보너스) ----

    def _subscribe(self, args):
        name = args.get(1) if len(args) == 2 else "me"
        return format_integer(self.pubsub.subscribe(args.get(0), name))

    def _publish(self, args):
        return format_integer(self.pubsub.publish(args.get(0), args.get(1)))

    def _messages(self, args):
        """쌓인 메시지를 먼저 온 순서대로 모두 꺼내 보여 준다."""
        name = args.get(0) if len(args) == 1 else "me"
        output = ""
        number = 1
        message = self.pubsub.next_message(name)
        while message is not None:
            output += "{}{}. [{}] {}".format(
                "\n" if output else "", number, message.channel, format_string(message.text)
            )
            number += 1
            message = self.pubsub.next_message(name)
        return output if output else "(empty array)"
