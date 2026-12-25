"""키 개수가 늘어도 명령 하나에 걸리는 시간이 비슷한지 재 본다.

실행: python3 bench.py
"""

import time

from mini_redis.store import Store

SAMPLES = 20000


def measure(run):
    """run(i)를 SAMPLES번씩 5회 실행하고, 가장 빠른 회차의 평균 시간(마이크로초)을 돌려준다."""
    best = None
    for round_number in range(5):
        start = time.perf_counter()
        for i in range(SAMPLES):
            run(round_number * SAMPLES + i)
        elapsed = time.perf_counter() - start
        if best is None or elapsed < best:
            best = elapsed
    return best / SAMPLES * 1000000


print("{:>8} {:>10} {:>10} {:>12}".format("keys", "GET(us)", "SET(us)", "SET+LRU(us)"))
for count in (1000, 10000, 100000):
    store = Store()
    for i in range(count):
        store.set("key:{:08d}".format(i), "value")

    def name(i):
        return "key:{:08d}".format(i * 7919 % count)

    get_time = measure(lambda i: store.get(name(i)))
    set_time = measure(lambda i: store.set(name(i), "VALUE"))
    # 메모리를 꽉 찬 상태로 만들어 새 키를 넣을 때마다 하나씩 제거되게 한다.
    store.maxmemory = store.used_memory
    evict_time = measure(lambda i: store.set("new:{:08d}".format(i), "value"))
    print("{:>8} {:>10.2f} {:>10.2f} {:>12.2f}".format(
        count, get_time, set_time, evict_time))
