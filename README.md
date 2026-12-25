# Mini Redis

Redis의 핵심 기능을 파이썬으로 구현한 CLI 프로그램이다. 해시맵, 이중 연결 리스트, 힙을 직접 만들고, 그 위에 LRU 제거와 TTL 만료를 올렸다. `dict`, `set`, `collections`, `heapq`는 쓰지 않았다.

![실행 화면](results/screenshots/01_example.png)

## 실행

Python 3.8 이상이면 되고 따로 설치할 것은 없다.

```bash
python3 main.py            # 실행 (exit 또는 quit으로 종료)
python3 -m unittest        # 테스트
python3 bench.py           # 속도 측정
python3 -m bonus.binary_tree
python3 -m bonus.bst
```

## 파일

```
main.py                            시작 파일
mini_redis/
  doubly_linked_list.py            이중 연결 리스트
  hash_map.py                      해시맵 (체이닝)
  min_heap.py                      최소 힙
  dynamic_array.py                 동적 배열 (보너스)
  store.py                         LRU, TTL, 메모리 관리
  commands.py                      명령어 실행, 출력 형식
  parser.py                        입력 나누기, 정수 검사
  cli.py                           mini-redis> 프롬프트
  pubsub.py                        Pub/Sub (보너스)
bonus/                             이진 트리, 이진 탐색 트리 (보너스)
tests/                             테스트
results/                           실행 화면, 속도 측정 결과
STACK_QUEUE_DEQUE.md               스택/큐/덱 정리 (보너스)
```

## 명령어

| 명령어 | 결과 |
|---|---|
| `SET key value` | `OK`. 기존 TTL은 지워진다 |
| `GET key` | `"value"`, 없으면 `(nil)` |
| `DEL key` | 지웠으면 `(integer) 1`, 없으면 `(integer) 0` |
| `EXISTS key` | 있으면 `(integer) 1`, 없으면 `(integer) 0` |
| `DBSIZE` | `(integer) 키 개수` |
| `KEYS` | 키 목록, 없으면 `(empty array)` |
| `CONFIG SET maxmemory bytes` | `OK`. 0이면 무제한 |
| `INFO memory` | `used_memory`, `maxmemory`, `evicted_keys` |
| `EXPIRE key seconds` | 설정했으면 `(integer) 1`, 키가 없으면 `(integer) 0` |
| `TTL key` | 남은 초, 만료 시간이 없으면 `-1`, 키가 없으면 `-2` |
| `SUBSCRIBE channel [이름]` | 그 채널의 구독자 수 (보너스) |
| `PUBLISH channel message` | 메시지를 받은 구독자 수 (보너스) |
| `MESSAGES [이름]` | 쌓인 메시지를 꺼내 보여 준다 (보너스) |

명령어는 대소문자를 가리지 않는다. 값에 공백이 있으면 `"Alice Kim"`처럼 큰따옴표로 감싼다.

## 전체 구조

```
해시맵       "user:2" ──┐          "user:3" ──┐
                        ▼                      ▼
LRU 리스트   (최근) [user:3] ⇄ ... ⇄ [user:2] (오래됨)
                                        │ ttl_item
                                        ▼
TTL 힙                        (expire_at, "user:2")
```

- **해시맵**은 키로 LRU 리스트의 노드를 찾는다.
- **LRU 리스트의 노드**에 실제 값, 크기, 힙 항목의 위치가 들어 있다.
- **힙**에는 만료 시간이 있는 키만 들어간다.

키를 지우는 이유는 DEL, 만료, LRU 제거 세 가지지만 코드는 모두 `Store._delete_node`를 거친다. 여기서 세 구조와 `used_memory`를 한 번에 정리하기 때문에 한쪽에만 키가 남는 일이 없다.

## 동작 원리

### 해시맵: 해시 함수와 충돌 해결

해시 함수(`hash_key`)는 FNV-1a 방식이다. 키의 UTF-8 바이트를 하나씩 XOR하고 큰 소수를 곱한다. 곱셈이 매번 끼어들기 때문에 `ab`와 `ba`처럼 글자만 바뀐 키도 다른 값이 나온다. 글자 코드를 단순히 더하는 방식이라면 둘이 같은 값이 된다.

버킷 번호는 `해시 % 버킷 수`다. 버킷 수가 8, 16, 32처럼 2의 거듭제곱이라 나머지 연산은 해시의 아래쪽 비트만 본다. 그래서 마지막에 위쪽 비트를 아래로 내려 한 번 더 섞는다.

서로 다른 키가 같은 버킷에 들어가면 그 버킷의 이중 연결 리스트에 이어 단다(체이닝). 찾을 때는 그 체인만 훑으면 된다.

키가 많아지면 체인이 길어지므로, 로드 팩터(키 수 / 버킷 수)가 0.75를 **넘으면** 버킷을 2배로 늘린다. 버킷이 8개일 때 6개까지는 0.75라 그대로고, 7개째에 16개로 늘어난다. 버킷 수가 바뀌면 나머지도 달라지므로 모든 항목을 다시 배치한다. 이때는 O(n)이지만 2배씩 늘리면 드물게 일어나서 `put` 한 번의 평균은 O(1)이다.

### LRU를 O(1)에 추적할 수 있는 이유

LRU에 필요한 일은 세 가지다.

| 필요한 일 | 쓰는 것 | 시간 |
|---|---|---|
| 키로 노드 찾기 | 해시맵 | 평균 O(1) |
| 그 노드를 맨 앞으로 옮기기 | `move_to_front` | O(1) |
| 가장 오래된 키 지우기 | 리스트의 맨 뒤 | O(1) |

둘 중 하나만으로는 안 된다. 해시맵만 있으면 어느 키가 오래됐는지 모르고, 리스트만 있으면 키를 찾으려고 처음부터 훑어야 한다. 해시맵이 **노드 자체**를 가리키게 해서 찾는 과정을 없앴다.

리스트가 이중이어야 하는 이유도 여기 있다. 노드를 떼어 내려면 앞 노드의 `next`를 고쳐야 하는데, 단일 연결 리스트에서는 앞 노드를 찾으려고 다시 처음부터 가야 한다.

키 개수를 100배로 늘리며 잰 결과다(`results/bench.txt`, 단위는 마이크로초).

| 키 개수 | GET | SET (덮어쓰기) | SET (매번 LRU 제거) |
|---|---|---|---|
| 1,000 | 2.89 | 3.22 | 9.18 |
| 10,000 | 4.10 | 4.84 | 16.09 |
| 100,000 | 7.19 | 7.75 | 16.50 |

키가 100배가 되어도 시간은 그만큼 늘지 않는다. 조금씩 느려지는 것은 메모리를 넓게 쓰면서 CPU 캐시에 덜 걸리기 때문으로 보인다. 절대값은 컴퓨터마다 다르다.

### TTL에 힙이 맞는 이유

만료 처리에서 알아야 하는 것은 "가장 먼저 만료될 키"뿐이다. 최소 힙은 그 키가 항상 맨 위에 있다. 맨 위가 아직 만료되지 않았으면 나머지도 전부 안 된 것이라 더 볼 필요가 없다.

| 방법 | 가장 빠른 만료 확인 | 추가 |
|---|---|---|
| 정렬 안 한 배열 | O(n) | O(1) |
| 정렬한 배열 | O(1) | O(n) |
| 최소 힙 | O(1) | O(log n) |

힙은 완전 이진 트리를 배열에 담은 것이다. `i`번의 부모는 `(i-1)//2`, 자식은 `2i+1`과 `2i+2`라서 포인터가 필요 없다.

DEL이나 SET으로 TTL을 없앨 때는 힙 가운데에 있는 항목을 지워야 한다. 지웠다는 표시만 해 두고 나중에 버리는 방법(lazy deletion)도 있지만, 같은 키에 EXPIRE를 반복하면 쓸모없는 항목이 계속 쌓인다. 그래서 항목마다 자기 위치(`index`)를 기억하게 해서 O(log n)에 바로 지운다.

### 메모리가 넘쳤을 때의 흐름

`used_memory`는 모든 키와 값의 UTF-8 바이트 수를 더한 값이다. 한글은 한 글자가 3바이트다. SET을 하면 이 순서로 처리한다.

1. 만료된 키를 먼저 지운다. 이건 `evicted_keys`에 세지 않는다.
2. 새 항목 하나가 `maxmemory`보다 크면 OOM 에러를 내고 끝낸다.
3. 저장하고 `used_memory`를 갱신한다. 덮어쓸 때는 이전 크기와의 차이만 더한다.
4. 그 키를 LRU 리스트 맨 앞에 둔다.
5. `used_memory`가 `maxmemory` 이하가 될 때까지 맨 뒤 키를 지우고 `evicted_keys`를 1씩 올린다.

과제 예시(`maxmemory 30`)로 따라가면 이렇다.

| 명령 | 크기 | used_memory | 제거 |
|---|---|---|---|
| `SET user:1 "Alice"` | 6 + 5 = 11 | 11 | |
| `SET user:2 "Bob"` | 6 + 3 = 9 | 20 | |
| `SET user:3 "Charlie"` | 6 + 7 = 13 | 33 → 22 | user:1 (11) |

방금 넣은 키는 맨 앞에 있고 2번에서 혼자 들어갈 수 있는지 이미 확인했으므로, 5번에서 지워지지 않는다.

## 과제에 정해져 있지 않아 직접 정한 것

- **OOM일 때 기존 값**: 덮어쓰다가 OOM이 나면 원래 값과 TTL을 그대로 둔다.
- **maxmemory를 낮췄을 때**: 과제에 "SET 이후"라고 되어 있어 바로 지우지 않고 다음 SET에서 정리한다.
- **LRU 갱신**: GET과 SET만 갱신한다. EXISTS, TTL, EXPIRE는 순서를 바꾸지 않는다.
- **TTL 표시**: 남은 시간을 반올림한다. `EXPIRE user:2 3` 직후에는 3, 0.5초가 지나면 2로 보인다.
- **만료 확인 시점**: 명령이 들어올 때 확인한다. 그래서 DBSIZE, KEYS, INFO에도 만료된 키는 나오지 않는다.
- **KEYS 순서**: 버킷 순서대로 나온다. 과제 예시와 순서가 다를 수 있다.

## 테스트

테스트 32개가 Python 3.8과 3.13에서 통과한다. 시간은 가짜 시계로 넘겨서 실제로 기다리지 않는다.

- **무작위 비교**: 명령 3만 개를 섞어 실행하면서, 느리지만 단순하게 만든 모델과 매번 상태를 비교한다. 키 목록, LRU 순서, `used_memory`, `evicted_keys`, 힙 크기를 본다.
- **제약 사항**: 구현 코드에 `dict`, `set`, `collections`, `heapq`가 없는지 구문 트리로 검사한다.

파이썬 리스트는 구현 코드에서 `[None] * n` 형태의 고정 길이 배열로만 썼다. 크기를 늘리는 일은 `DynamicArray`와 `HashMap`이 직접 한다.

## 실행 화면

| 내용 | 화면 |
|---|---|
| 과제 예시 | [01_example.png](results/screenshots/01_example.png) |
| 에러 처리 | [02_errors.png](results/screenshots/02_errors.png) |
| LRU 순서와 TTL 초기화 | [03_lru_ttl.png](results/screenshots/03_lru_ttl.png) |
| Pub/Sub | [04_pubsub.png](results/screenshots/04_pubsub.png) |
| 테스트, 이진 트리, BST | [05_tests.png](results/screenshots/05_tests.png) |

## 보너스

| 과제 | 위치 |
|---|---|
| 동적 배열 | `mini_redis/dynamic_array.py`. 힙의 저장소와 명령어 인자 목록에 쓴다 |
| 스택/큐/덱 | [STACK_QUEUE_DEQUE.md](STACK_QUEUE_DEQUE.md) |
| 이진 트리 순회 | `bonus/binary_tree.py` |
| 이진 탐색 트리 | `bonus/bst.py`. 범위 조회도 있다 |
| Pub/Sub | `mini_redis/pubsub.py` |

진짜 Redis는 구독하면 그 연결이 메시지를 기다리는 상태가 된다. 여기는 프롬프트가 하나뿐이라, 구독자를 이름으로 구분하고 쌓인 메시지를 `MESSAGES`로 꺼내 보게 했다.
