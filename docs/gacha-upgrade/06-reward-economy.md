# 06. 지속 가능한 F2P 인게임 재화 경제 및 인플레이션 억제 설계

> **작성:** `@reward-1-economy`  
> **기준 문서:** `docs/gacha-upgrade/00-codebase-context.md` (5등급 희귀도 `RARITY_META_V2`, 통합 재화 키, 무처벌·저자원 원칙)  
> **목적:** 8시간 근무 직장인 패턴에 맞춘 일일 수급·소비 밸런스(일 3~5회 단차 또는 2~3일당 10연차 1회), 랜덤 가챠와 확정 제작(`star_shards`)의 ROI 공존 모델, 장기 인플레이션 싱크 3종을 정의한다.

---

## 1. 기존 미니펫 모듈과의 연결 지점

신규 경제 엔진(`gacha/economy_engine.py` 신규 분리 권장, `main.py` 250KB 상한 준수)은 기존 상태 저장소 및 이벤트 버스와 아래 인터페이스로 직접 연결된다.

| 기존 모듈 / 파일 | 연결 심볼 · 메서드 · 데이터 키 | 경제 시스템 연동 역할 |
| :--- | :--- | :--- |
| `core/state.py` | `AmbientCompanionState.gold`, `treasures["shiny_shard"]`, `capsules_available`, `capsule_progress_sec` | 기본 골드·별조각·캡슐 게이지 정본. 기존 `buy_and_open_capsule(cost=150)`, `craft_random_unlock(shard_cost)`, `claim_morning_parcel()`, `spend_gold_for_treat(cost=80)`의 수치를 신규 경제 테이블에 맞춰 리밸런싱·래핑 |
| `core/state.py` | `record_activity(keystrokes, clicks, active_seconds, live_cpm)` | 키 입력·클릭·활성 시간을 `capsule_progress_sec`로 환산. 일일 무료 티켓 상한(`DAILY_FREE_TICKET_CAP = 2`) 및 환산 기준(`3,600s / 1장`) 적용 지점 |
| `game_event_bus.py` | `GameEventBus.publish()` / `subscribe()`, `PetWorldStateStore` (`pet_world_state.json`) | `activity.tick`, `focus.energy_gained`, `cairn.stone_ready`, `return_gift.granted` 이벤트 구독. `gold`, `star_shards`, `blueprints`, `gacha_tickets` 통합 지갑 동기화(`sync_with_ambient_state()`, `spend_currency()`, `add_rewards()`) |
| `expedition_engine.py` | `ExpeditionEngine` (일 3회 제한 탐험) | 탐험 완료 보상(`gold` 45~55G, `star_shards` +1, `blueprints` +1)을 일일 확정 수급원으로 편입 |
| `workday_cairn.py` | `record_cairn_settlement()` | 퇴근 돌탑 일일 결산 보상(Tier 1: `45G + 1 shard`, Tier 2: `90G + 2 shards`, Tier 3: `180G + 3 shards`) 및 완공 시 `blueprints +1` 연동 |
| `diorama_controller.py` | `diorama_state.json` | 장기 싱크 #3(어항·디오라마 폴리싱)의 `blueprints`·`gold`·`star_shards` 소비 및 슬롯 오라 상태 저장 |
| `ui/ambient_hub_drawer.py` | `AmbientSanctuaryDrawer.open_near_pet()`, `show_beside_pet()`, `WalletBridge` | 쉼터 열기/토글 시 최신 `gold`, `gacha_tickets`, `star_shards`, `blueprints` 잔액 및 10연차/확정 교환 버튼 상태 실시간 동기화 |
| `core/win32_desktop.py` | `DwmVSyncClock` | VSync 루프와 무관하게 경제 집계(`activity.tick`)는 저빈도 이벤트 드리븐으로 동작하여 틱/렌더 부하 0% 유지 |

### 통합 지갑 스키마 확장 (`pet_world_state.json` / `pet_ambient_save.json`)
기존 `schema_version: 1` 세이브 로드 시 누락 필드는 기본값으로 비파괴 보정한다.
- `gacha_tickets`: `{"standard": int, "pickup": int, "starter": int}` (기본 `{"standard": 0, "pickup": 0, "starter": 0}`)
- `daily_economy_caps`: `{"date": "YYYY-MM-DD", "free_tickets_from_activity": 0, "bonus_gold_from_digs": 0}`
- `economy_sinks`: `{"unlocked_dyes": [], "diorama_polish_level": 0, "aquarium_polish_level": 0, "premium_upgrades_used": 0}`

---

## 2. 수치 / 확률 표

### 2-1. 재화 정의 및 기준 단가
| 재화 키 | 정본 저장소 | 기본 단가 / 환산 가치 | 주요 획득처 | 주요 소비처 |
| :--- | :--- | :--- | :--- | :--- |
| `gold` | `AmbientCompanionState.gold` ↔ `PetWorldStateStore.gold` | 상시/픽업: 단차 `150G` · 10연차 `1,350G` (`Rare+` 확정, 10% 할인)<br>스타터(20회 한시): `120G` / `1,080G` (20% 할인) | 출석, 집중 마일스톤, 탐험, 돌탑 결산, 발굴, 복귀 선물 | 캡슐 뽑기, 손님 특식 간식(80G), 장기 싱크 3종 |
| `gacha_tickets` | `PetWorldStateStore.gacha_tickets` | `standard` 1장 = `150G` 등가<br>`pickup` 1장 = `200G` 등가 | 아침 출석 선물, 활동 리듬 게이지, 집중/돌탑 완공 보너스 | 상시/픽업 배너 단차(1장) 및 10연차(10장, `Rare+` 확정) |
| `star_shards` | `PetWorldStateStore.star_shards` ↔ `treasures["shiny_shard"]` | 1조각 ≈ `30G` 등가<br>(중복 환급 및 확정 교환 재화) | 가챠 중복 환급, 출석, 탐험, 돌탑 결산, 복귀 선물 | 확정 교환 상점(미보유 지정), 염색, 캡슐 업그레이드 |
| `blueprints` | `PetWorldStateStore.blueprints` | 1장 ≈ `120G` 등가 | 탐험(고대 기록보관소 등), 돌탑 Tier 3 완공 | 디오라마 가구 해금, 어항·디오라마 폴리싱(싱크 #3) |

---

### 2-2. 8시간 직장인 일일 수급 및 소비 모델 (Baseline)
**페르소나 가정:** 8시간 사무실 근무(체류 28,800초, 실 활성 14,400초, 키 입력 `6,000타`, 마우스 클릭 `2,500회`, 아침 출석 1회, 탐험 3회, 돌탑 Tier 2 결산, 보물 발굴 2회).

#### (A) 일일 수급(Income) 상세 표
| 수급원 | 트리거 / 조건 | `gold` (일일) | `gacha_tickets` (일일) | `star_shards` (일일) | `blueprints` (일일) | 비고 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **아침 출석 선물** | `claim_morning_parcel()` 일 1회 | `+70G` (45~95G) | `+1` (`standard`) | `+1` | `0` | 1일 1회 확정 보상 |
| **활동 리듬 게이지** | `sec + ks*1.2 + cl*0.8` 3,600s당 1장 | `0G` | `+1~2` (`standard`, 일 상한 2장) | `0` | `0` | 기존 1,800s 캡슐 과잉 방지 위해 3,600s/일 2장 캡 적용 |
| **집중 마일스톤** | 일일 25m / 50m / 120m (`35G × 3`) | `+105G` | `+0.5` (`pickup`, 120m 달성 시) | `0` | `0` | `core/state.py` 기존 골드 수치 유지 |
| **30초 탐험 (일 3회)** | `ExpeditionEngine` 3회 완료 | `+150G` (45+50+55) | `0` | `+3` | `+1` (기록보관소) | 30초×3회 저부하 루프 |
| **돌탑 일일 결산** | `workday_cairn` Tier 2 기준 (Tier 1/3) | `+90G` (45/180) | `+0.5` (`pickup`, Tier 3 시 +1) | `+2` (1/3) | `+0.3` (완공 시 +1) | 8h 근무 시 평균 Tier 2~3 |
| **발굴 · 레벨업 · 이벤트** | `record_treasure_dig()` 등 일 2회 평균 | `+55G` | `0` | `+0.5` | `0` | 랜덤 보물/타자 레벨업 |
| **가챠 중복 환급** | 일 4회 뽑기 중 평균 중복 1.2회 가정 | `0G` | `0` | `+2.5` | `0` | 수집률 40% 기준 (`+1/+2/+4/+10/+25` 가중 평균) |
| **일일 합계 (평균)** | **8시간 직장인 표준** | **`+470G`** (450~520G) | **`standard 2~3장` + `pickup 0.5~1장`** | **`+9.0개`** | **`+1.3장`** | 무과금·무처벌 기준 |

#### (B) 일일 소비(Sink) 및 뽑기 횟수 도출
| 소비 항목 | 비용 | 일일 빈도 | 순수 `gold` 소비 | 결과 (뽑기 환산) |
| :--- | :---: | :---: | :---: | :--- |
| **손님 특식 간식** (`spend_gold_for_treat`) | `80G` | 1~2회 (평균 1.5회) | `-120G` | 정원 손님 방문 활성화 |
| **가챠 단차 (골드)** (`buy_and_open_capsule`) | `150G` | 2회 (또는 3일 모아 10연) | `-300G` | **골드 뽑기 일 2회** (잔여 `+50G` 저축) |
| **가챠 단차 (티켓)** | `1장` | 3장 (보너스 시 4장) | `0G` | **티켓 뽑기 일 3회** |
| **일일 총 뽑기 횟수** | — | **단차 4~5회 / 일** | 잔여 `+50G/일` | **목표 달성: 일 3~5회 단차** |
| **10연차 저축 시나리오** | `1,350G` 또는 `10장` | **2.5 ~ 3일마다 1회** | 3일 누적 순골드 `+1,050G` + 티켓 `9~10장` | **목표 달성: 2~3일당 10연차 1회 이상** |

> **유저 구간별 편차:** 라이트 유저(4시간/저입력)도 출석+25m/50m+탐험2회+티켓2장으로 **일 3회 단차** 가능. 헤비 유저(8시간+돌탑 완공)는 **일 5~6회 단차** 가능.

---

### 2-3. 랜덤 가챠 vs 확정 제작(`star_shards`) ROI 비교 모델

기존 `craft_random_unlock(shard_cost=3)`은 별조각 3개만으로 미보유 최고 등급(Legendary)을 확정 지급하여, 일일 별조각 수급량(8.5개) 대비 1~2일 만에 전설 아이템이 고갈되는 문제가 있었다. 이를 **등급별 차등 확정 상점 + 랜덤 제작**으로 개편하여 초반 확정 성장과 중후반 가챠 설렘이 공존하도록 설계한다.

#### (A) 개편된 별조각(`star_shards`) 확정 교환 및 중복 환급 단가표
| 등급 (`RARITY_META_V2`) | 가챠 기본 확률 | 중복 시 환급 (`star_shards`) | 확정 지정 교환 비용 (`star_shards`) | 랜덤 미보유 제작 비용 (`star_shards`) |
| :--- | :---: | :---: | :---: | :---: |
| `Common` (일반) | `55.0%` | `+1` | `5개` | `3개` (Common~Uncommon) |
| `Uncommon` (고급) | `26.0%` | `+2` | `10개` | `7개` (Uncommon~Rare) |
| `Rare` (희귀) | `13.0%` | `+4` | `20개` | `15개` (Rare 이상) |
| `Epic` (영웅) | `5.0%` | `+10` | `45개` | `35개` (Epic 이상) |
| `Legendary` (전설) | `1.0%` | `+25` | `100개` | — (직접 지정만 가능) |

#### (B) 구간별 ROI 비교 (랜덤 가챠 1회 `150G` vs 확정 상점 `star_shards`)
| 게임 진행 구간 | 도감 수집률 | 랜덤 가챠 신규 획득 확률 | 신규 1종당 기대 비용 (가챠) | 확정 상점 기대 소요일 (`9.0개/일`) | 권장 성장 전략 (공존 구조) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **초반 (1~7일)** | `0% ~ 30%` | `70% ~ 100%` | **`150G ~ 215G`** | Common 0.6일 / Uncommon 1.1일 | **가챠 효율 최고.** 티켓/골드로 빠르게 다수 해금하고, 별조각은 시너지 세트 부족 파츠(Common/Uncommon) 메꾸기에 사용 |
| **중반 (8~30일)** | `31% ~ 75%` | `35% ~ 65%` | **`230G ~ 430G`** (+중복 환급) | Rare 2.2일 / Epic 5.0일 | **가챠+상점 하이브리드.** 가챠 천장(`Epic hard@15`, `Leg soft@40(+4.5%)/hard@60`) 노리며 중복 별조각 축적, 원하는 Rare/Epic은 확정 상점 구매 |
| **후반 (31일+)** | `76% ~ 100%` | `5% ~ 25%` | **`600G ~ 3,000G`** | Legendary **11.1일** 확정 | **확정 상점 천장화.** 총 도감 78종(가챠 52 + 물고기 12 + 손님 14) 중 가챠 52종 완성 단계에서 중복 환급(`+1~+25`)으로 7~8일마다 전설 확정 |

---

### 2-4. 장기 인플레이션 방지 싱크(Sink) 3종

수집률 80% 이후 남는 `gold`, `star_shards`, `blueprints`가 무가치하게 쌓이는 것을 막기 위해 **비전투 감성·꾸미기 중심의 영구 싱크 3종**을 도입한다.

| 싱크 명칭 | 해금 조건 | 소비 재화 및 비용 | 제공 가치 (보상) | 경제적 역할 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 염색 & 프리즘 공방**<br>*(Variant Recolor / Dye)* | 해당 모자/소품 보유 시 | - 기본 파스텔/다크 염색: `300G + 3 shards`<br>- 네온/메탈릭 염색: `700G + 8 shards`<br>- 프리즘 홀로그램 코팅: `1,500G + 20 shards` | 보유 아이템의 3D 머티리얼 컬러/발광 변형 영구 해금 (도감 변형 뱃지) | 중·후반 `gold`와 `star_shards`를 가장 폭넓게 흡수하는 무한 확장 싱크 |
| **2. 프리미엄 공명 캡슐**<br>*(Premium Capsule Upgrade)* | 도감 수집률 30% 이상 | 일반 뽑기 시 추가 투자:<br>- 고급 공명: `+200G + 5 shards`<br>- 테마 픽업 공명: `+350G + 10 shards` | Uncommon 이상 확정, Shiny/Variant 출현 확률 2배(3%→6%), 선택 세트/테마 확률 2배 | 티켓/골드 가치가 떨어지는 중반 유저에게 고가치 도박·설렘 제공 |
| **3. 어항·디오라마 폴리싱**<br>*(Aquarium & Diorama Polish)* | 디오라마 슬롯 2개 이상 보유 | 단계별 업그레이드 (Lv.1 → Lv.5):<br>- Lv.1~2: `500G + 2 blueprints`<br>- Lv.3~4: `1,200G + 5 blueprints + 8 shards`<br>- Lv.5 (명품): `2,500G + 10 blueprints + 20 shards` | 어항 수질 반사광·파티클, 디오라마 슬롯 받침대 금장/오라 연출, 동물 손님 방문 쿨타임 소폭 단축(-10%) | 후반에 남아도는 `blueprints`와 대량 `gold`를 소각하는 엔드게임 목표 |

---

## 3. 리소스(CPU/RAM/GPU) 영향

- **CPU (< 0.1%):** 모든 재화 증감·천장 카운트·일일 캡 판정은 O(1) 정수 사칙연산으로 처리한다. `activity.tick` 수신 시 매 틱마다 디스크 I/O를 발생시키지 않고 인메모리 누적 후 **최소 10초 디바운스 또는 상태 변경(뽑기/구매/결산) 시점**에만 JSON 저장한다. Idle/Ghost 모드 시 타이머·연산 0%.
- **RAM (< 1 MB):** 경제 설정 테이블(`RARITY_META_V2`, 싱크 비용 상수) 및 일일 카운터는 수 KB 수준의 파이썬 딕셔너리로 상주한다.
- **GPU (0%):** 경제 계산 자체는 GPU를 전혀 사용하지 않으며, 장기 싱크 #1(염색) 및 #3(폴리싱)의 3D 반영은 신규 텍스처/GLB 로딩 없이 기존 Three.js 머티리얼의 `color`/`emissive`/`roughness` 파라미터만 변경하므로 추가 VRAM 점유가 없다.

---

## 4. 검증 테스트 기준

구현 완료 후 아래 4개 항목을 단위 테스트(`verify_economy_balance.py` 등)로 자동 검증한다.

1. **8시간 직장인 30일 몬테카를로 시뮬레이션 검증:**
   - 30일 연속 `8h 근무(6,000타 / 2,500클릭 / 탐험 3회 / 출석 1회 / 돌탑 Tier 2)` 시뮬레이션 시, 일일 평균 뽑기 횟수가 **`3.0 ~ 5.0회/일`** 범위 내에 수렴하고 3일 누적 자원으로 **10연차(`1,350G` 또는 `10장`) 1회 이상** 가능함을 검증.
2. **재화 음수 및 상한(Cap) 무결성 검증:**
   - `spend_currency()` 호출 시 잔액 부족이면 `False`를 반환하고 모든 재화가 1도 차감되지 않음을 검증.
   - `record_activity()`에서 하루 `free_tickets_from_activity`가 `DAILY_FREE_TICKET_CAP(2)`을 초과하지 않음을 검증.
3. **비파괴 마이그레이션 & 무처벌 불변성 검증:**
   - `gacha_tickets`, `economy_sinks` 키가 없는 기존 `schema_version: 1` JSON 로드 시 기존 `gold`, `star_shards`, `blueprints`가 100% 보존됨을 검증.
   - 7일 미접속 후 복귀(`ensure_today()`, `check_return_gift()`) 시 모든 재화 감소 0건 및 복귀 선물 정상 지급 검증.
4. **ROI 및 인플레이션 싱크 동작 검증:**
   - 확정 상점 교환 시 등급별 비용(`5/10/20/45/100 star_shards`)이 정확히 차감되고 미보유 아이템만 해금됨을 검증.
   - 중복 환급 시 등급별 별조각(`+1/+2/+4/+10/+25 star_shards`)이 정확히 가산됨을 검증.
   - 염색/폴리싱 싱크 구매 시 중복 해금 방지 및 재화 차감 원자성(Atomic) 검증.
