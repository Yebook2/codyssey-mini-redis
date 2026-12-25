"""명령어 테스트. 시간은 가짜 시계로 넘기므로 실제로 기다리지 않는다."""

import random
import unittest

from mini_redis.commands import CommandProcessor
from mini_redis.store import Store, entry_size

NOT_INTEGER = "(error) ERR value is not an integer or out of range"


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class CommandTestCase(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.redis = CommandProcessor(Store(self.clock))

    def run_all(self, *pairs):
        """(명령, 기대 출력)을 차례로 실행해 비교한다."""
        for line, expected in pairs:
            self.assertEqual(self.redis.execute(line), expected, line)

    def memory(self):
        store = self.redis.store
        return store.used_memory, store.maxmemory, store.evicted_keys


class StringCommandTest(CommandTestCase):
    def test_basic(self):
        self.run_all(
            ("KEYS", "(empty array)"),
            ("GET a", "(nil)"),
            ("SET a 1", "OK"),
            ("GET a", '"1"'),
            ("EXISTS a", "(integer) 1"),
            ("KEYS", '1. "a"'),
            ("DBSIZE", "(integer) 1"),
            ("DEL a", "(integer) 1"),
            ("DEL a", "(integer) 0"),
            ("EXISTS a", "(integer) 0"),
            ("DBSIZE", "(integer) 0"),
        )

    def test_quotes(self):
        self.run_all(
            ('SET name "Alice Kim"', "OK"),
            ("get name", '"Alice Kim"'),
            ('SET empty ""', "OK"),
            ("GET empty", '""'),
            ('SET q "say \\"hi\\""', "OK"),
            ("GET q", '"say \\"hi\\""'),
            ('SET a "abc', "(error) ERR unbalanced quotes in request"),
            ('SET a "abc"d', "(error) ERR unbalanced quotes in request"),
            ("", ""),
            ("   ", ""),
        )

    def test_errors(self):
        self.run_all(
            ("HELLO", "(error) ERR unknown command 'HELLO'"),
            ("GET", "(error) ERR wrong number of arguments for 'GET' command"),
            ("SET a b c", "(error) ERR wrong number of arguments for 'SET' command"),
            ("DBSIZE x", "(error) ERR wrong number of arguments for 'DBSIZE' command"),
            ("CONFIG SET maxmemory", "(error) ERR wrong number of arguments for 'CONFIG' command"),
            ("CONFIG SET maxmemory abc", NOT_INTEGER),
            ("CONFIG SET maxmemory -1", NOT_INTEGER),
            ("CONFIG SET maxmemory 1.5", NOT_INTEGER),
            ("CONFIG SET maxmemory 9223372036854775808", NOT_INTEGER),
            ("SET a 1", "OK"),
            ("EXPIRE a 1_0", NOT_INTEGER),
            ("EXPIRE a abc", NOT_INTEGER),
            ("TTL a", "(integer) -1"),
        )


class MemoryTest(CommandTestCase):
    def test_assignment_example(self):
        self.run_all(
            ("CONFIG SET maxmemory 30", "OK"),
            ('SET user:1 "Alice"', "OK"),
            ('SET user:2 "Bob"', "OK"),
            ('SET user:3 "Charlie"', "OK"),
            ("GET user:1", "(nil)"),
            ("INFO memory", "used_memory:22\nmaxmemory:30\nevicted_keys:1"),
        )

    def test_get_and_set_refresh_lru_but_exists_does_not(self):
        self.run_all(("CONFIG SET maxmemory 6", "OK"))
        for key in "abc":
            self.redis.execute("SET {} 1".format(key))
        self.redis.execute("GET a")  # b가 가장 오래된 키가 된다
        self.redis.execute("EXISTS b")
        self.run_all(("SET d 1", "OK"), ("EXISTS b", "(integer) 0"), ("EXISTS a", "(integer) 1"))
        self.redis.execute("SET c 2")  # 이제 a가 가장 오래된 키다
        self.run_all(("SET e 1", "OK"), ("EXISTS a", "(integer) 0"), ("EXISTS c", "(integer) 1"))

    def test_exact_limit_is_allowed(self):
        self.run_all(("CONFIG SET maxmemory 4", "OK"), ("SET a 1", "OK"), ("SET b 1", "OK"))
        self.assertEqual(self.memory(), (4, 4, 0))

    def test_oom_changes_nothing(self):
        self.run_all(
            ("CONFIG SET maxmemory 5", "OK"),
            ("SET a 1", "OK"),
            ("EXPIRE a 10", "(integer) 1"),
            ("SET a 12345", "(error) OOM command not allowed when used_memory > 'maxmemory'"),
            ("GET a", '"1"'),
            ("TTL a", "(integer) 10"),
        )
        self.assertEqual(self.memory(), (2, 5, 0))

    def test_utf8_bytes_and_overwrite(self):
        self.run_all(("SET 이름 지민", "OK"))
        self.assertEqual(self.memory()[0], 12)
        self.run_all(("SET 이름 a", "OK"))
        self.assertEqual(self.memory()[0], 7)
        self.run_all(("DEL 이름", "(integer) 1"))
        self.assertEqual(self.memory()[0], 0)

    def test_overwrite_can_evict_several(self):
        self.run_all(("CONFIG SET maxmemory 6", "OK"))
        for key in "abc":
            self.redis.execute("SET {} 1".format(key))
        self.run_all(("SET a 12345", "OK"), ("KEYS", '1. "a"'))
        self.assertEqual(self.memory(), (6, 6, 2))

    def test_lowered_limit_applies_on_next_set(self):
        for key in "abc":
            self.redis.execute("SET {} 1".format(key))
        self.run_all(("CONFIG SET maxmemory 4", "OK"), ("DBSIZE", "(integer) 3"))
        self.run_all(("SET d 1", "OK"), ("DBSIZE", "(integer) 2"))
        self.assertEqual(self.memory(), (4, 4, 2))


class TtlTest(CommandTestCase):
    def test_expire_flow(self):
        self.run_all(
            ("EXPIRE a 3", "(integer) 0"),
            ("TTL a", "(integer) -2"),
            ("SET a 1", "OK"),
            ("TTL a", "(integer) -1"),
            ("EXPIRE a 3", "(integer) 1"),
            ("TTL a", "(integer) 3"),
        )
        self.clock.now += 1
        self.run_all(("TTL a", "(integer) 2"))
        self.clock.now += 2
        self.run_all(("GET a", "(nil)"), ("TTL a", "(integer) -2"))
        self.assertEqual(self.memory(), (0, 0, 0))  # 만료는 evicted_keys에 세지 않는다

    def test_every_command_sees_expired_key_as_missing(self):
        for command, expected in (
            ("GET a", "(nil)"),
            ("DEL a", "(integer) 0"),
            ("EXISTS a", "(integer) 0"),
            ("EXPIRE a 5", "(integer) 0"),
            ("TTL a", "(integer) -2"),
            ("DBSIZE", "(integer) 0"),
            ("KEYS", "(empty array)"),
            ("INFO memory", "used_memory:0\nmaxmemory:0\nevicted_keys:0"),
        ):
            self.redis.execute("SET a 1")
            self.redis.execute("EXPIRE a 1")
            self.clock.now += 1
            self.run_all((command, expected))

    def test_set_and_del_clear_ttl(self):
        self.run_all(("SET a 1", "OK"), ("EXPIRE a 3", "(integer) 1"), ("SET a 2", "OK"))
        self.run_all(("TTL a", "(integer) -1"))
        self.redis.execute("EXPIRE a 3")
        self.redis.execute("DEL a")
        self.assertEqual(self.redis.store._ttl.size(), 0)
        self.redis.execute("SET a 3")
        self.clock.now += 10
        self.run_all(("GET a", '"3"'))

    def test_expire_again_and_zero(self):
        self.run_all(("SET a 1", "OK"), ("EXPIRE a 3", "(integer) 1"), ("EXPIRE a 100", "(integer) 1"))
        self.clock.now += 50
        self.run_all(("TTL a", "(integer) 50"), ("EXPIRE a 0", "(integer) 1"), ("GET a", "(nil)"))
        self.run_all(("SET b 1", "OK"), ("EXPIRE b -1", "(integer) 1"), ("EXISTS b", "(integer) 0"))

    def test_expired_keys_go_before_live_keys_are_evicted(self):
        self.run_all(("CONFIG SET maxmemory 4", "OK"), ("SET a 1", "OK"), ("SET b 1", "OK"))
        self.redis.execute("EXPIRE b 1")
        self.clock.now += 1
        self.run_all(("SET c 1", "OK"), ("GET a", '"1"'))
        self.assertEqual(self.memory(), (4, 4, 0))


class PubSubTest(CommandTestCase):
    def test_each_subscriber_has_own_queue(self):
        self.run_all(
            ("PUBLISH news hi", "(integer) 0"),
            ("SUBSCRIBE news", "(integer) 1"),
            ("SUBSCRIBE news", "(integer) 1"),
            ("SUBSCRIBE news bob", "(integer) 2"),
            ("PUBLISH news first", "(integer) 2"),
            ('PUBLISH news "second one"', "(integer) 2"),
            ("MESSAGES", '1. [news] "first"\n2. [news] "second one"'),
            ("MESSAGES", "(empty array)"),
            ("MESSAGES bob", '1. [news] "first"\n2. [news] "second one"'),
            ("MESSAGES nobody", "(empty array)"),
        )


class NaiveModel:
    """느리지만 단순한 비교 대상. [키, 값, 만료 시각] 목록을 오래된 순서로 둔다."""

    def __init__(self, clock):
        self.clock = clock
        self.rows = []
        self.limit = 0
        self.evicted = 0

    def find(self, key):
        self.rows = [r for r in self.rows if r[2] is None or r[2] > self.clock()]
        return next((r for r in self.rows if r[0] == key), None)

    def used(self):
        self.find("")
        return sum(entry_size(r[0], r[1]) for r in self.rows)

    def set(self, key, value):
        if self.limit and entry_size(key, value) > self.limit:
            self.find(key)
            return
        row = self.find(key)
        if row:
            self.rows.remove(row)
        self.rows.append([key, value, None])
        while self.limit and self.used() > self.limit:
            self.rows.pop(0)
            self.evicted += 1

    def get(self, key):
        row = self.find(key)
        if row:
            self.rows.remove(row)
            self.rows.append(row)
        return row and row[1]


class RandomCompareTest(CommandTestCase):
    def test_same_as_naive_model(self):
        """명령을 무작위로 3만 번 섞어 실행하며 단순한 모델과 상태를 비교한다."""
        rng = random.Random(42)
        store, model = self.redis.store, NaiveModel(self.clock)
        for _ in range(30000):
            key = "k{}".format(rng.randrange(25))
            action = rng.randrange(10)
            if action < 4:
                value = "v" * rng.randrange(12)
                self.redis.execute('SET {} "{}"'.format(key, value))
                model.set(key, value)
            elif action < 6:
                self.assertEqual(store.get(key), model.get(key))
            elif action == 6:
                row = model.find(key)
                self.assertEqual(store.delete(key), row is not None)
                if row:
                    model.rows.remove(row)
            elif action == 7:
                seconds = rng.randrange(0, 15)
                row = model.find(key)
                self.assertEqual(store.expire(key, seconds), row is not None)
                if row:
                    row[2] = self.clock() + seconds
            elif action == 8:
                self.clock.now += rng.random() * 2
            elif rng.random() < 0.1:
                store.maxmemory = model.limit = rng.choice((0, 8, 40, 100))

            self.assertEqual(sorted(store.keys()), sorted(r[0] for r in model.rows if model.find(r[0])))
            self.assertEqual((store.used_memory, store.evicted_keys), (model.used(), model.evicted))
            self.assertEqual([e.key for e in store._lru], [r[0] for r in reversed(model.rows)])
            self.assertEqual(store._ttl.size(), sum(r[2] is not None for r in model.rows))


if __name__ == "__main__":
    unittest.main()
