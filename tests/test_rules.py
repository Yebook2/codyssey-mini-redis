"""과제 제약 사항과 CLI 동작 확인."""

import ast
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BANNED_NAMES = ("dict", "set", "frozenset")
BANNED_MODULES = ("collections", "heapq", "queue", "functools")
BANNED_NODES = (ast.Dict, ast.Set, ast.DictComp, ast.SetComp)


class RulesTest(unittest.TestCase):
    def test_no_builtin_key_value_types(self):
        """구현 코드에 dict, set, collections 등이 없는지 구문 트리로 확인한다."""
        files = [ROOT / "main.py"]
        files += (ROOT / "mini_redis").glob("*.py")
        files += (ROOT / "bonus").glob("*.py")
        self.assertGreater(len(files), 10)
        for path in files:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                where = "{}:{}".format(path.name, getattr(node, "lineno", 0))
                self.assertNotIsInstance(node, BANNED_NODES, where)
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, BANNED_NAMES, where)
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], BANNED_MODULES, where)
                if isinstance(node, ast.ImportFrom) and node.level == 0:
                    self.assertNotIn(node.module.split(".")[0], BANNED_MODULES, where)


class CliTest(unittest.TestCase):
    def run_cli(self, data):
        return subprocess.run(
            [sys.executable, "main.py"], input=data, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, cwd=str(ROOT), timeout=20,
        )

    def test_repl_until_exit(self):
        for word in (b"exit", b"QUIT"):
            result = self.run_cli("SET 이름 지민\nGET 이름\n\n".encode() + word + b"\nGET x\n")
            self.assertEqual(result.returncode, 0)
            self.assertEqual(
                result.stdout.decode("utf-8").replace("\r\n", "\n"),
                'mini-redis> OK\nmini-redis> "지민"\nmini-redis> mini-redis> ',
            )

    def test_eof_and_broken_bytes(self):
        result = self.run_cli(b"SET a \xff\xfe\nGET a")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn(b"Traceback", result.stdout)


if __name__ == "__main__":
    unittest.main()
