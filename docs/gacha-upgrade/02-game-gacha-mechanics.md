# 02. F2P 5등급 가챠 확률·천장 엔진 설계서

> **작성:** `@game-2-gacha-mech`  
> **기준 문서:** [`00-codebase-context.md`](./00-codebase-context.md) (5등급 `RARITY_META_V2`, 통합 재화 키, `main.py` 250KB 예산 준수)  
> **핵심 목표:** 기존 4등급 단순 확률(`open_focus_capsule`)을 **공정하고 기대감이 있는 F2P 5등급 2단계 확률 + 듀얼 천장(소프트/하드) + 3종 배너 엔진**으로 고도화한다.

---

## 1. 기존 미니펫 모듈과의 연결 지점

### 1.1 기존 코드 자산 및 확장 매핑

| 기존 모듈 / 심볼 | 현재 동작 (`[사실]`) | 신규 가챠 엔진 연결 방식 |
| :--- | :--- | :--- |
| `core/state.py` → `RARITY_META` | 4등급 (`Common 76.5% / Rare 18.0% / Epic 4.8% / Legendary 0.7%`) | `RARITY_META_V2` 5등급(`Common / Uncommon / Rare / Epic / Legendary`)으로 확장. 기존 세이브 키(`Rare`, `Epic`, `Legendary`) 100% 하위 호환. |
| `core/state.py` → `open_focus_capsule()` | 단일 1회 뽑기, `pity_counter` 15(Rare+)/35(Epic+) 단순 분기, 중복 시 `shiny_shard` 1~3개 환급 | 신규 독립 모듈 `gacha/engine.py` (`GachaEngine.roll_single()`, `roll_ten()`)로 위임. 기존 메서드는 얇은 어댑터(`adapter`)로 유지. |
| `core/state.py` → `buy_and_open_capsule(cost=150)` | `gold -= 150` 차감 후 `open_focus_capsule()` 호출 | `GachaEngine.pull(banner_id, count=1\|10)` 연동. 1회 `150G`, 10연차 `1,350G`(10% 할인) 또는 `gacha_tickets` 차감. |
| `core/state.py` → `AmbientCompanionState` (`pet_ambient_save.json`) | 단일 `pity_counter: int`, `total_capsules_opened: int`, `capsules_available: int` | `schema_version` 마이그레이션 시 기존 `pity_counter`를 `gacha_pity["standard"]["epic"]` 및 `["legendary"]` 초기값으로 비파괴 이관. |
| `game_event_bus.py` → `GameEventBus` | `publish()` / `subscribe()` 비동기 이벤트 버스 | 뽑기 완료 시 `gacha.pull_completed` 이벤트 발행 → VFX(`03`), 도감(`04`), AI 대사(`pet_interactive_ai.py`) 자동 트리거. |
| `main.py` (`249,321 B < 250KB`) | 앱 진입점 및 브리지 호스트 | **`main.py` 직접 로직 추가 금지.** `gacha/` 패키지(`engine.py`, `banners.py`, `pity.py`)로 분리하고 최소 훅만 연결. |

### 1.2 신규 모듈 구조 (`gacha/` 패키지 제안)

```text
gacha/
├── __init__.py
├── tables.py      # RARITY_META_V2, 배너별 기본 확률표, 풀(Pool) 정의
├── pity.py        # DualPityState, 소프트/하드 천장 확률 계산 및 리셋 상태 머신
├── banners.py     # Standard / Theme Pickup / Starter 배너 규격 및 로테이션
└── engine.py      # 2단계 롤(Tier -> Item), 1회/10연차(10% 할인 + Rare+ 보장) 실행기
```

---

## 2. 1회 vs 10연차 및 2단계 롤(2-Stage Roll) 설계

### 2.1 1회 뽑기 vs 10연차 비교

| 구분 | 비용 (`gold` 기준) | 비용 (`gacha_tickets` 기준) | 핵심 보장 규칙 | 비고 |
| :--- | :--- | :--- | :--- | :--- |
| **1회 뽑기 (`1-pull`)** | `150G` (스타터: `120G`, 20% 할인) | 해당 배너 티켓 `1장` | 천장 카운터 1씩 진행 | 무료 집중 캡슐(`capsules_available`)은 상시 배너 1회 티켓과 동일 취급 |
| **10연차 (`10-pull`)** | `1,350G` (**10% 할인**, 스타터: `1,080G`) | 해당 배너 티켓 `9장` (**10% 할인**) | **10연차 내 `Rare+` 최소 1개 보장** | 1~9회차에 `Rare/Epic/Legendary`가 0개이면 10회차는 `Rare+` 조건부 풀에서 확정 추첨 |

> **10연차 `Rare+` 보장 알고리즘:**
> 1. 1~9회차를 순차적으로 롤(각 회차마다 천장 상태 머신 실시간 갱신)하며 `rare_plus_hit` 플래그를 기록한다.
> 2. 10회차 진입 시 `rare_plus_hit == False`이면, `Common`과 `Uncommon` 확률을 `0.0`으로 두고 `Rare`, `Epic`, `Legendary` 가중치를 재정규화(Re-normalize)하여 등급을 결정한다. (만약 10회차에 이미 `Epic` 또는 `Legendary` 하드 천장이 도래했다면 상위 천장이 우선한다.)

### 2.2 2단계 롤 (Two-Stage Roll) 수식

모든 뽑기 1회는 반드시 **Stage 1(등급 결정)** → **Stage 2(등급 내 아이템 결정)** 순서로 실행된다.

1. **Stage 1 — 등급 롤 (Tier Roll):**
   현재 천장 카운터 $(n_{\text{epic}}, n_{\text{leg}})$와 10연차 보장 여부 $g_{10}$에 따라 동적 확률 벡터 $\mathbf{P}(T)$를 산출하고 누적분포함수(CDF)로 등급 $T \in \{\text{Common}, \text{Uncommon}, \text{Rare}, \text{Epic}, \text{Legendary}\}$를 1개 추첨한다.

   $$P(\text{Leg}) = p_{\text{leg}}(n_{\text{leg}}), \quad P(\text{Epic}) = \min\big(1 - P(\text{Leg}),\; p_{\text{epic}}(n_{\text{epic}})\big)$$

   나머지 하위 등급($T_{\text{low}} \in \{\text{Common}, \text{Uncommon}, \text{Rare}\}$ 또는 보장 시 $\{\text{Rare}\}$)은 잔여 확률 $R = 1 - P(\text{Leg}) - P(\text{Epic})$를 기본 가중치 비율 $w_T$로 비례 배분한다:

   $$P(T) = R \cdot \frac{w_T}{\sum_{k \in T_{\text{low}}} w_k}$$

2. **Stage 2 — 등급 내 아이템 롤 (Item Roll within Tier):**
   결정된 등급 $T$의 배너 풀 $\mathcal{I}_T$에서 아이템 $x \in \mathcal{I}_T$를 추첨한다.
   - **균등 롤 (Uniform Roll — 상시 / 스타터 배너):**
     $$P(x \mid T) = \frac{1}{|\mathcal{I}_T|}$$
     *(옵션: 스타터 배너는 보유하지 않은 아이템에 `2.0x` 가중치를 부여하는 미보유 우대 모드 적용 가능)*
   - **가중치 픽업 롤 (Weighted Pickup Roll — 테마 픽업 배너):**
     등급 $T$ 내 픽업 대상 집합을 $\mathcal{F}_T \subset \mathcal{I}_T$, 일반 풀을 $\mathcal{N}_T = \mathcal{I}_T \setminus \mathcal{F}_T$라 할 때:
     - `pickup_guaranteed == True` (직전 50/50 실패 확정 상태)이고 $T \in \{\text{Epic}, \text{Legendary}\}$이면, **100% $\mathcal{F}_T$ 내 균등 추첨** 후 `pickup_guaranteed = False`로 리셋.
     - 일반 상태이면 **50.0% 확률로 $\mathcal{F}_T$**, **50.0% 확률로 $\mathcal{N}_T$**에서 균등 추첨한다. (만약 $T \in \{\text{Epic}, \text{Legendary}\}$에서 $\mathcal{N}_T$가 당첨되면 `pickup_guaranteed = True`로 전환)

---

## 3. 5등급 확률표 & 소프트/하드 천장 상태 머신

### 3.1 5등급 기본 확률표 (Base Tier Probabilities)

| 등급 키 | 한글명 | 색상 코드 | 상시 / 픽업 / 스타터 기본 확률 | 기존 4등급 대비 변화 |
| :--- | :--- | :--- | :---: | :--- |
| `Common` | 일반 (`●`) | `#F8FAFC` / `#CBD5E1` | **55.0%** | 기존 76.5%를 Common(55%)+Uncommon(26%)로 세분화 |
| `Uncommon` | 고급 (`◆`) | `#38BDF8` | **26.0%** | 신규 중간 성장 구간 (감성 소품·원석) |
| `Rare` | 희귀 (`★`) | `#A78BFA` | **13.0%** | 10연차 최소 보장 등급 |
| `Epic` | 영웅 (`◈`) | `#F59E0B` | **5.0%** | 상시/픽업 15회 · 스타터 20회(85%) 하드 천장 |
| `Legendary` | 전설 (`♛`) | `#FBBF24` + 프리즘 | **1.0%** | 상시/픽업 60회 · 스타터 20회(15%) 하드 천장 |
| **합계** | — | — | **100.0%** | — |

### 3.2 소프트 천장(Soft Pity) & 하드 천장(Hard Pity) 구간표

`n`은 마지막 해당 등급 당첨 이후 **현재 시도 회차(1-indexed)**이다 (`n = pity_counter + 1`).

1. **전설 (`Legendary`) 천장 — 상시 · 픽업 배너 (하드 천장 60회):**
   $$p_{\text{leg}}(n) = \begin{cases} 0.010 & (1 \le n \le 39) \\ \min\big(1.0,\; 0.010 + 0.045 \times (n - 39)\big) & (40 \le n \le 59) \\ 1.000 & (n = 60) \end{cases}$$

   | 구간 (`n`) | 1~39회 (기본) | 40회 (소프트 시작) | 45회 | 50회 | 55회 | 59회 | **60회 (하드 천장)** |
   | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
   | **전설 확률** | 1.00% | **5.50%** | 28.00% | 50.50% | 73.00% | 91.00% | **100.00%** |

2. **영웅 (`Epic+`) 천장 — 상시 · 픽업 배너 (하드 천장 15회):**
   $$p_{\text{epic}}(n) = \begin{cases} 0.050 & (1 \le n \le 10) \\ \min\big(1.0,\; 0.050 + 0.150 \times (n - 10)\big) & (11 \le n \le 14) \\ 1.000 & (n = 15) \end{cases}$$

   | 구간 (`n`) | 1~10회 (기본) | 11회 (소프트 시작) | 12회 | 13회 | 14회 | **15회 (하드 천장)** |
   | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
   | **영웅 확률** | 5.00% | **20.00%** | 35.00% | 50.00% | 65.00% | **100.00%** |

### 3.3 천장 카운터 리셋 상태 머신 (Pity Reset State Machine)

각 배너 카테고리(`standard`, `pickup`, `starter`)는 독립된 `DualPityState(pity_epic: int, pity_leg: int, pickup_guaranteed: bool)`를 유지한다. 단, **테마 픽업 배너 로테이션 간에는 `pickup` 천장과 `pickup_guaranteed`가 100% 이월(Carryover)** 된다.

```mermaid
stateDiagram-v2
    [*] --> Ready: "pity_epic=0, pity_leg=0"
    Ready --> RollStage1: "pull(banner_id)"
    RollStage1 --> HitCommonLow: "Common / Uncommon / Rare"
    RollStage1 --> HitEpic: "Epic"
    RollStage1 --> HitLegendary: "Legendary"

    HitCommonLow --> Ready: "pity_epic += 1, pity_leg += 1"
    HitEpic --> CheckPickupEpic: "pity_epic = 0, pity_leg += 1"
    HitLegendary --> CheckPickupLeg: "pity_epic = 0, pity_leg = 0"

    CheckPickupEpic --> Ready: "픽업 배너 시 50/50 판정(실패 시 guaranteed=True)"
    CheckPickupLeg --> Ready: "픽업 배너 시 50/50 판정(성공 시 guaranteed=False)"
```

> **상태 전이 불변식 (Invariants):**
> - `0 <= pity_epic <= hard_epic - 1` (상시/픽업 `0..14`, 스타터 `0..19` 통합 천장)
> - `0 <= pity_leg <= hard_leg - 1` (상시/픽업 `0..59`, 스타터는 20회 통합 천장에서 `Epic 85% / Legendary 15%` 분기)
> - `Legendary` 당첨 시 `pity_leg`와 `pity_epic` **모두 `0`으로 리셋**된다 (최상위 등급 획득 시 하위 천장 동시 충족).
> - 중복 아이템 여부는 천장 카운터를 증가시키지 **않는다** (신규/중복 무관하게 **등급 기준**으로만 리셋하여 예측 가능성 보장; 중복은 `star_shards`로 보상).

---

## 4. 3종 배너 규격 및 Python 기대값·몬테카를로 수학 모델

### 4.1 3종 배너 비교표

| 항목 | 1. 상시 캡슐 배너 (`standard`) | 2. 테마 픽업 배너 (`pickup`) | 3. 스타터 단축 배너 (`starter`) |
| :--- | :--- | :--- | :--- |
| **대상 풀** | 상시 모자 + 캠핑 소품 + 일반 디오라마 + 희귀 돌 전체 | 3종 로테이션: ① **모자 픽업** ② **디오라마 가구 픽업** ③ **희귀 돌·원석 픽업** | 신규/복귀 정착용 핵심 모자·소품·디오라마 엄선 풀 |
| **1회 / 10연차 비용** | `150G` / `1,350G` (또는 `standard_ticket` 1 / 9장) | `150G` / `1,350G` (또는 `pickup_ticket` 1 / 9장) | `120G` (20% 할인) / `1,080G` (또는 `starter_ticket` 1 / 9장) |
| **전설 소프트 / 하드 천장** | **40회** (`+4.5%/회`) / **60회** | **40회** (`+4.5%/회`) / **60회** | **14회** 소프트 (`Epic+ +14.0%/회`) → **20회** 통합 하드 천장 (`Epic 85% / Legendary 15%`) |
| **영웅 소프트 / 하드 천장** | **11회** (`+15.0%/회`) / **15회** | **11회** (`+15.0%/회`) / **15회** | 위 **14회 소프트 / 20회 통합 하드 천장**에 포함 |
| **픽업 / 특수 규칙** | 균등 롤, 무료 집중 캡슐 사용 가능 | 등급 내 **50% 픽업 가중치** + 실패 시 **다음 동일 등급 100% 확정** | **계정당 총 20회 한정** (20회 완료 시 자동 아카이브, 천장 이월 없음) |
| **해석적 전설 기대값 $E[N_{\text{Leg}}]$** | **36.08회** (실효 확률 **2.77%**) | **36.08회** (실효 확률 **2.77%**, 픽업 평균 54.12회) | 20회 완주 기준 전설 누적 확률 **15.78%** |
| **해석적 영웅+ 기대값 $E[N_{\text{Epic+}}]$** | **9.62회** (실효 확률 **10.39%**) | **9.62회** (실효 확률 **10.39%**) | **10.43회** (실효 확률 **9.58%**) |

### 4.2 이산 생존 분석(Discrete Hazard) 기대값 수식 및 Python 검증 코드

$k$번째 시도($1 \le k \le H$)에서 처음으로 목표 등급에 도달할 확률(First-Passage Probability)과 기대 뽑기 횟수 $E[N]$, 실효 확률 $P_{\text{eff}}$는 다음과 같다:

$$P(\text{Hit at } k) = p_k \prod_{i=1}^{k-1} (1 - p_i), \qquad E[N] = \sum_{k=1}^{H} k \cdot P(\text{Hit at } k), \qquad P_{\text{eff}} = \frac{1}{E[N]}$$

아래 Python 스크립트는 해석적 기대값과 $N = 100{,}000$회 몬테카를로 시뮬레이션을 동시에 검증한다(외부 라이브러리 없이 표준 라이브러리만 사용):

```python
import random
from dataclasses import dataclass

@dataclass(frozen=True)
class PitySpec:
    base: float
    soft_start: int
    slope: float
    hard_cap: int

    def prob_at(self, pull_index: int) -> float:
        if pull_index >= self.hard_cap:
            return 1.0
        if pull_index >= self.soft_start:
            return min(1.0, self.base + self.slope * (pull_index - self.soft_start + 1))
        return self.base

def analytical_expectation(spec: PitySpec) -> tuple[float, float]:
    survival = 1.0
    exp_pulls = 0.0
    for k in range(1, spec.hard_cap + 1):
        p = spec.prob_at(k)
        exp_pulls += k * survival * p
        survival *= (1.0 - p)
    return exp_pulls, 1.0 / exp_pulls

def monte_carlo_sim(spec: PitySpec, total_pulls: int = 100_000, seed: int = 42) -> tuple[float, float]:
    rng = random.Random(seed)
    pity = 0
    hits = 0
    for _ in range(total_pulls):
        pity += 1
        if rng.random() < spec.prob_at(pity):
            hits += 1
            pity = 0
    eff_rate = hits / total_pulls
    return (1.0 / eff_rate) if hits else float("inf"), eff_rate

# 상시/픽업 전설: E[N] = 36.0795회, P_eff = 2.7717%
STD_LEG = PitySpec(base=0.01, soft_start=40, slope=0.045, hard_cap=60)
# 스타터 Epic+ 통합 천장: E[N] = 10.4339회, P_eff = 9.5842% (20회차 Epic 85% / Leg 15%)
STARTER_EPIC_PLUS = PitySpec(base=0.06, soft_start=14, slope=0.14, hard_cap=20)
```

---

## 5. 리소스(CPU/RAM/GPU) 영향

| 리소스 영역 | 예상 사용량 | 설계 근거 및 저자원 보장 |
| :--- | :--- | :--- |
| **CPU** | **< 0.01%** (1회 롤 `< 0.05 ms`, 10연차 `< 0.2 ms`) | 순수 Python `random.Random` 및 O(1) 딕셔너리 조회만 사용. 백그라운드 폴링/타이머 0개. |
| **RAM** | **< 2 MB** | 정적 카탈로그 및 배너 테이블(`dict` 100개 미만 항목) + `DualPityState` 정수 6개만 상주. |
| **GPU** | **0%** (확률 엔진 자체) | 확률/천장 엔진은 순수 Python 백엔드 계산이며 Three.js 렌더링을 호출하지 않음 (`03-game-juice-vfx.md`에서 연출 분리). |
| **디스크 I/O** | **1회 저장 / 뽑기 트랜잭션** | 10연차 실행 시 10회 개별 `save()` 호출 대신 배치 완료 후 `pet_ambient_save.json` 1회만 원자적 저장. |

---

## 6. 검증 테스트 기준

구현 단계에서 `tests/test_gacha_mechanics.py` (또는 `verify_gacha_mechanics.py`)로 아래 5가지 기준을 필수 통과해야 한다:

1. **몬테카를로 적합도 검증 (Monte-Carlo Convergence):**
   - $N = 100{,}000$회 시뮬레이션 시 상시/픽업 배너의 실효 전설 확률이 해석적 값 `2.7717%` 대비 **오차 $\pm 0.08\%$ 이내**, 스타터 배너의 실효 `Epic+` 확률은 `9.5842%` 대비 **오차 $\pm 0.12\%$ 이내**여야 한다.
2. **하드 천장 및 10연차 보장 불변식 (Hard Pity & 10-Pull Invariant):**
   - 임의 시드 10,000회 반복 중 `pity_leg`가 상시/픽업에서 `60` 이상 도달하는 경우가 **0건**이어야 하며, 스타터 배너는 `20`회차에서 `Epic`(85%) 또는 `Legendary`(15%)가 **100% 보장**되어야 한다.
   - 모든 `10-pull` 결과에서 `Rare` 이상(`Rare`, `Epic`, `Legendary`) 아이템 개수는 항상 **$\ge 1$**이어야 하며, 비용은 정확히 `1,350G`(스타터 `1,080G`) 또는 티켓 `9장`만 차감되어야 한다.
3. **천장 리셋 및 50/50 이월 상태 머신 검증:**
   - `Legendary` 획득 시 `(pity_epic, pity_leg) == (0, 0)`으로 동시 초기화, `Epic` 획득 시 `pity_epic == 0` 및 `pity_leg += 1` 검증.
   - 픽업 배너에서 비픽업 `Legendary` 획득 시 `pickup_guaranteed == True`가 설정되고, 다음 `Legendary`는 100% 픽업 풀에서 나오며 직후 `False`로 복귀함을 검증.
4. **스타터 배너 20회 상한 및 아카이브:**
   - `starter_pulls_used == 20` 도달 시 추가 뽑기 요청이 `False`로 거부되고, 배너 상태가 `archived=True`로 전환됨을 검증.
5. **레거시 세이브 비파괴 마이그레이션:**
   - 기존 `pet_ambient_save.json` (`pity_counter=18`, 4등급 아이템 보유) 로드 시 예외 없이 `gacha_pity["standard"]["legendary"] == 18`로 승계되고 기존 `unlocked_hats`/`unlocked_props`가 100% 보존됨을 검증.
