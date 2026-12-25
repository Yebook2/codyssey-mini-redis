"""키 10만 개에서 어디가 느리고 메모리를 얼마나 쓰는지 잰다.

실행: python3 bench_scale.py
"""

import gc
import time
import tracemalloc

from mini_redis.commands import CommandProcessor
from mini_redis.store import Store

COUNT = 100000


def key_name(i):
    return "key:{:08d}".format(i)


def milliseconds(run):
    start = time.perf_counter()
    run()
    return (time.perf_counter() - start) * 1000


class GcTimer:
    """파이썬이 안 쓰는 객체를 정리(GC)하느라 멈춘 시간 중 가장 긴 것을 기록한다."""

    def __init__(self):
        self.started = 0
        self.longest = 0

    def __call__(self, phase, info):
        if phase == "start":
            self.started = time.perf_counter()
        else:
            self.longest = max(self.longest, (time.perf_counter() - self.started) * 1000)


def set_latency():
    """SET을 한 번씩 재서 평균, 마지막 버킷 확장, 가장 긴 GC 시간을 찾는다."""
    gc_timer = GcTimer()
    gc.callbacks.append(gc_timer)
    store = Store()
    total = 0
    resize_time = 0
    resize_at = 0
    for i in range(COUNT):
        before = store._map.bucket_count()
        elapsed = milliseconds(lambda: store.set(key_name(i), "value"))
        total += elapsed
        if store._map.bucket_count() != before:
            resize_time, resize_at = elapsed, i + 1
    gc.callbacks.remove(gc_timer)
    print("SET 평균              {:.4f} ms".format(total / COUNT))
    print("마지막 버킷 확장      {:.1f} ms ({}번째 SET, 버킷 {}개로)".format(
        resize_time, resize_at, store._map.bucket_count()))
    print("가장 긴 GC            {:.1f} ms".format(gc_timer.longest))
    return store


def full_scan(store):
    processor = CommandProcessor(store)
    print("KEYS 한 번            {:.1f} ms".format(milliseconds(lambda: processor.execute("KEYS"))))
    print("KEYS 출력 크기        {:.1f} MB".format(len(processor.execute("KEYS").encode("utf-8")) / 1000000))
    print("GET 한 번             {:.4f} ms".format(
        milliseconds(lambda: [store.get(key_name(i)) for i in range(1000)]) / 1000))


def mass_expire(store):
    """모든 키가 한꺼번에 만료된 뒤 들어온 첫 명령이 얼마나 걸리는지 본다."""
    now = time.monotonic()
    store._clock = lambda: now
    for i in range(COUNT):
        store.expire(key_name(i), 1)
    store._clock = lambda: now + 2
    print("10만 개 동시 만료     {:.1f} ms".format(milliseconds(lambda: store.get("x"))))


def memory_use(count):
    """used_memory와 파이썬이 실제로 할당한 메모리를 비교한다."""
    tracemalloc.start()
    store = Store()
    for i in range(count):
        store.set(key_name(i), "value{:04d}".format(i % 10000))
    actual = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    print("{:>7}개  used_memory {:>9} / 실제 {:>10} / 키 하나당 {:.0f} vs {:.0f} 바이트".format(
        count, store.used_memory, actual, store.used_memory / count, actual / count))


def main():
    store = set_latency()
    full_scan(store)
    mass_expire(store)
    for count in (1000, 10000, COUNT):
        memory_use(count)


if __name__ == "__main__":
    main()
