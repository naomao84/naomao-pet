# 07. 보상 방안 2: 무손실 중복 환급 · 확정 교환 · 각성 성장 시스템 (`@reward-2-dupe-recycle`)

> **작성:** `@reward-2-dupe-recycle`  
> **목적:** 가챠 중복 획득 시 발생하는 박탈감을 0으로 만들고(`Zero-Waste`), 모든 중복이 **별조각(`star_shards`) + 제작 마일리지(`craft_mileage`) + 도감 각성(`★1~★5`)**으로 100% 전환되어 확정 직구·승급 합성·영구 패시브 성장으로 이어지는 순환 구조를 설계한다. (배너 천장 `pity_epic`/`pity_leg`는 `02-game-gacha-mechanics.md` 규격에 따라 오직 뽑힌 **등급** 기준으로만 초기화되며 중복 환급이 천장 확률/카운터에 간섭하지 않는다.)

---

## (1) 기존 미니펫 모듈과의 연결 지점

| 대상 모듈 / 파일 | 기존 심볼 / 구조 | 연결 및 확장 방식 (`main.py` 250KB 상한 준수) |
| :--- | :--- | :--- |
| **신규 독립 엔진** | `gacha/recycle_engine.py` *(신규)* | 중복 판정·환급 계산·확정 직구(`direct_exchange`)·승급 합성(`fuse_duplicates`)·각성 패시브 캐시(`get_awakening_bonuses()`)를 전담. `main.py`에는 1줄 훅만 연결. |
| **코어 상태** (`core/state.py`) | `RARITY_META` (4등급), `open_focus_capsule()`, `craft_random_unlock(3)`, `treasures["shiny_shard"]` | `RARITY_META_V2` (5등급: `Common`~`Legendary`)로 확장하고 기존 `Rare`/`Epic`/`Legendary` 하위 호환 유지. `open_focus_capsule()` 내 `is_duplicate` 분기에서 `RecycleEngine.process_duplicate()` 호출. 기존 `craft_random_unlock(3)`은 `직구 상점` 내 "랜덤 미보유 보급" 옵션으로 병존. |
| **카탈로그 풀** (`core/state.py` · `08-reward-cosmetic-3d.md`) | 기존 `PET_HAT_CATALOG`(13)·`CAMP_PROP_CATALOG`(8)·`FISH_CATALOG`(12)·`RARE_STONE_CATALOG`(5) → 확장 **총 78종 도감** | 가챠 풀 **52종**(모자 20·소품 12·디오라마 12·원석 8) + 비가챠 **26종**(물고기 12·손님 14)을 `{kind}:{key}` 네임스페이스로 통일하여 중복 각성 및 확정 직구(가챠 52종 우선, 물고기·원석 확장 가능) 적용. |
| **세이브 & 마이그레이션** (`pet_ambient_save.json`) | `unlocked_hats`, `unlocked_props`, `unlocked_rare_stones`, `treasures` | `schema_version: 2` 도입. `awakening_levels: dict[str, int]`(`0~5`), `dupe_tokens: dict[str, int]`(등급별 합성 토큰), `craft_mileage: int` 추가. 누락 시 `{}` / `0`으로 비파괴 자동 보정. |
| **이벤트 버스 & 지갑** (`game_event_bus.py`) | `PetWorldStateStore` (`star_shards`, `gold`, `spend_currency()`), `GameEventBus.publish()` | `PetWorldStateStore.star_shards` ↔ `AmbientCompanionState.treasures["shiny_shard"]` 양방향 동기화 유지. `gacha.duplicate_recycled`, `gacha.item_exchanged`, `gacha.fusion_completed`, `gacha.awakened` 이벤트 발행. |
| **패시브 적용 훅** (`core/state.py`, `expedition_engine.py`, `workday_cairn.py`) | `gold` 지급, `add_pet_xp()`, 탐험 보상 산출 함수 | `RecycleEngine.get_awakening_bonuses()`가 반환하는 캐시된 배율(`gold_mult`, `xp_mult`, `expedition_mult`)을 곱연산/합연산 적용. (`DwmVSyncClock` 루프에는 일절 훅/타이머를 추가하지 않아 유휴 부하 0% 유지.) |
| **UI 컴포넌트** (`ui/theme_tokens.py`, `ui/components/`, `ui/ambient_hub_drawer.py`) | `RARITY_TOKENS`, `WalletBridge`, `DualPityGaugeBar`, `RarityItemCard`, `AmbientSanctuaryDrawer` (`open_near_pet` / `show_beside_pet`) | `RARITY_TOKENS`에 `Uncommon`(`#38BDF8`, `◆`) 추가. `AmbientSanctuaryDrawer` 직구·합성 탭에서 `WalletBridge` 실시간 잔액 반영, `RarityItemCard` 우상단 `★1~★5` 각성 배지 및 확정 교환 버튼 표시. |

---

## (2) 수치 / 확률 표

### 표 1. 5등급별 중복 환급표 (Duplicate Refund Table)

중복 아이템 획득 시 **별조각(`star_shards`) + 제작 마일리지(`craft_mileage`) + 펫 경험치(`pet_xp`) + 합성 토큰(`dupe_token`)**을 동시에 지급한다. 이미 `★5`(최대 각성)에 도달한 아이템이 중복되면 **1.5배 오버플로우 보너스**(올림)로 전환된다.

| 등급 (`RARITY_META_V2`) | 기호 | 기본 환급 `star_shards` | `★5` 초과 시 `star_shards` (1.5x) | 제작 `craft_mileage` | `pet_xp` | 합성 토큰 (`dupe_token`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Common` (일반) | `●` | `+1` | `+2` | `+1` | `+12` | `Common 토큰 +1` |
| `Uncommon` (고급) | `◆` | `+2` | `+3` | `+1` | `+15` | `Uncommon 토큰 +1` |
| `Rare` (희귀) | `★` | `+4` | `+6` | `+2` | `+20` | `Rare 토큰 +1` |
| `Epic` (영웅) | `◈` | `+10` | `+15` | `+3` | `+30` | `Epic 토큰 +1` |
| `Legendary` (전설) | `♛` | `+25` | `+38` | `+5` | `+50` | `Legendary 토큰 +1` |

> **천장 독립성 원칙 (`02-game-gacha-mechanics.md` 연동):** 상시/픽업 배너(`150G` 단차·`1,350G` 10연차, `Epic hard@15`, `Legendary soft@40(+4.5%)/hard@60`)와 스타터 배너(`120G`/`1,080G`, 20회 내 `Epic 85%/Leg 15%`)의 기본 확률(`55% / 26% / 13% / 5% / 1%`) 및 `pity_epic`/`pity_leg` 카운터는 중복 여부와 무관하게 **뽑힌 등급(rolled tier)** 기준으로만 증가/초기화된다. 중복 시 지급되는 `craft_mileage`는 배너 천장 수식을 변경하지 않는 별도 제작 마일리지이며, `100` 누적 시 `standard_ticket +1` 보너스로 자동 전환된다. 일일 8h 수급(`450~520G + 상시 2~3장 + 픽업 0.5~1장`) 기준 일 3~5회 단차에서 발생하는 중복이 `star_shards` 순환을 안정적으로 공급한다.

---

### 표 2. 확정 직구 상점 가격표 (Deterministic Direct Exchange Shop)

보유한 `star_shards`를 소모해 **미보유 아이템을 100% 지정 구매**한다 (`RNG 0%`). 이미 보유한 아이템은 직구 목록에서 잠금(`보유중`) 처리되며, 기존 `craft_random_unlock(3)`은 하위 호환 "랜덤 미보유 보급"으로 유지한다.

| 대상 등급 | 직구 필요 `star_shards` | Common 중복 환산 기준 | 구매 가능 풀 | 구매 제한 / 비고 |
| :--- | :---: | :---: | :--- | :--- |
| `Common` (일반) | `5` | 일반 중복 5회 | 미보유 모자·소품·물고기·원석 | 제한 없음 (미보유만 가능) |
| `Uncommon` (고급) | `10` | 일반 중복 10회 | 미보유 모자·소품·물고기·원석 | 제한 없음 (미보유만 가능) |
| `Rare` (희귀) | `20` | 일반 중복 20회 | 미보유 모자·소품·물고기·원석 | 제한 없음 (미보유만 가능) |
| `Epic` (영웅) | `45` | 일반 중복 45회 | 미보유 모자·소품·물고기·원석 | 제한 없음 (미보유만 가능) |
| `Legendary` (전설) | `100` | 일반 중복 100회 | 미보유 모자·소품·물고기·원석 | 제한 없음 (미보유만 가능) |

---

### 표 3. 하위 → 상위 승급 합성표 (Duplicate Fusion System)

중복 시 적립되는 `dupe_tokens` (`3~5개`)를 조합해 **상위 등급 확정 캡슐(`FusionCapsule`)**을 제작한다. 골드 추가 비용은 `0G`로 설정해 무손실 순환을 보장한다.

| 합성 레시피 | 필요 재료 (동일 등급 토큰) | 결과물 (100% 확률) | 해당 등급 올컬렉트 시 대체 보상 |
| :--- | :---: | :--- | :--- |
| `Common → Uncommon` | `Common 토큰 x5` | **Uncommon 확정 캡슐** (미보유 우선) | `star_shards +4` + `standard_ticket +1` |
| `Uncommon → Rare` | `Uncommon 토큰 x4` | **Rare 확정 캡슐** (미보유 우선) | `star_shards +8` + `standard_ticket +1` |
| `Rare → Epic` | `Rare 토큰 x4` | **Epic 확정 캡슐** (미보유 우선) | `star_shards +20` + `pickup_ticket +1` |
| `Epic → Legendary` | `Epic 토큰 x3` | **Legendary 확정 캡슐** (미보유 우선) | `star_shards +50` + `pickup_ticket +2` |

> **미보유 우선 규칙:** 승급 합성 캡슐 개봉 시 대상 등급에 미보유 아이템이 1개라도 있으면 100% 미보유 아이템이 등장하며, 해당 등급을 모두 보유 중이면 즉시 표 우측의 대체 보상으로 전환된다.

---

### 표 4. 중복 각성(Awakening `★1~★5`) 및 영구 패시브 버프표

동일 아이템 중복 시 해당 아이템의 각성 게이지가 누적되어 `★0`(기본) → `★5`(완전 각성)까지 성장한다. 각성 보너스는 **장착 여부와 무관하게 도감 공명(Collection Resonance)**으로 상시 적용된다.

#### A. 등급별 각성 단계별 필요 중복 횟수
| 등급 | `★1` | `★2` | `★3` | `★4` | `★5` (MAX) | `★5`까지 누적 중복 수 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Common` / `Uncommon` | `1` | `2` | `3` | `4` | `5` | `15` |
| `Rare` | `1` | `1` | `2` | `2` | `3` | `9` |
| `Epic` | `1` | `1` | `1` | `2` | `2` | `7` |
| `Legendary` | `1` | `1` | `1` | `1` | `1` | `5` |

#### B. 각성 단계별 영구 패시브 버프 (아이템 1종당 기여치)
| 각성 단계 | 부여 패시브 효과 (도감 상시 적용) | 시각/연출 해금 |
| :---: | :--- | :--- |
| `★1` | `Gold` 획득량 `+0.2%` (`Epic +0.5%`, `Legendary +1.0%`) | 카드 테두리 `★1` 인장 |
| `★2` | 펫 `XP` 획득량 `+0.3%` (`Epic +0.6%`, `Legendary +1.2%`) | 카드 테두리 `★2` 인장 |
| `★3` | 탐험(`expedition_engine`) 보상 `+0.5%` | 카드 미세 광택 뱃지 |
| `★4` | 집중 에너지(`focus_energy`) 효율 `+0.5%` | 보유 카드 프리즘 림 |
| `★5` (MAX) | 전 재화(`Gold` + `XP`) 추가 `+1.0%` | `RarityItemCard` 왕관 `★5` 배지 + 3D 기존 오라 재사용 |

> **경제 인플레이션 방지 상한 (Global Hard Cap):** 모든 보유 아이템의 각성 패시브 합산치는 **최대 `Gold +25.0%` / `XP +25.0%` / `탐험 보상 +15.0%` / `집중 에너지 +15.0%`** 로 상한을 제한한다.

---

## (3) 리소스 (CPU / RAM / GPU) 영향

| 리소스 항목 | 영향 분석 및 최적화 설계 | Idle / Ghost 모드 부하 |
| :--- | :--- | :---: |
| **CPU** | 중복 환급·직구·합성은 모두 `dict` 해시 조회 및 정수 산술(`O(1)`). 각성 패시브 합산치는 `awakening_levels` 변경 시에만 1회 재계산해 `_cached_passive_bonuses`에 보관하므로 매 틱/`DwmVSyncClock` 프레임 연산 비용 `0`. | `0%` (이벤트 발생 시에만 동작) |
| **RAM** | 전체 도감 **78종**(가챠 52종 + 물고기 12종 + 손님 14종) 기준 `awakening_levels`(정수 dict), `dupe_tokens`(5키 dict) 추가 메모리 점유 `< 12 KB`, JSON 저장 용량 증가 `< 4 KB`. | 추가 점유 `< 12 KB` |
| **GPU** | UI 팝업(`UnifiedPopupShell`) 오픈 시에만 `★1~★5` 텍스트 배지 및 진행 바 렌더링. 3D 씬(`index.html`)에는 신규 셰이더·텍스처·GLB 메시를 추가하지 않고 기존 `Rarity` 오라 파티클만 재사용. | `0%` (0 FPS 절전 유지) |

---

## (4) 검증 테스트 기준 (`verify_gacha_recycle.py` 구현 시 필수 통과 항목)

1. **비파괴 세이브 마이그레이션:** `schema_version`이 없는 기존 `pet_ambient_save.json` 로드 시 `awakening_levels={}`, `dupe_tokens={}`가 안전하게 초기화되고, 기존 `unlocked_hats`, `unlocked_props`, `gold`, `treasures["shiny_shard"]` 값이 100% 보존되는지 검증.
2. **5등급 환급 및 `★5` 오버플로우 정합성:** `Common`~`Legendary` 각 등급 중복 시 `표 1`과 동일한 `star_shards`·`craft_mileage`·`dupe_token`이 지급되며, 배너 `pity_epic`/`pity_leg` 카운터는 간섭받지 않고 뽑힌 등급 기준으로만 동작하는지, `★5` 도달 아이템 재중복 시 정확히 `1.5x`(올림) `star_shards`가 지급되는지 검증.
3. **확정 직구 상점 원자성:** `star_shards` 부족 시 차감 없이 `False` 반환, 충분 시 정확한 비용(`5/10/20/45/100`)만 차감되고 지정 아이템이 해금되는지, 이미 보유한 아이템 직구 시 차단되는지 검증.
4. **승급 합성 및 올컬렉트 폴백:** `Common x5` → `Uncommon`, `Uncommon x4` → `Rare`, `Rare x4` → `Epic`, `Epic x3` → `Legendary` 합성이 토큰 부족 시 실패하고 충분 시 성공하는지, 상위 등급 올컬렉트 상태에서 합성 시 `표 3`의 대체 보상(`star_shards` + `ticket`)이 지급되는지 검증.
5. **각성 패시브 상한 및 지갑 양방향 동기화:** 다수 아이템 `★5` 달성 시 패시브 보너스가 글로벌 상한(`Gold +25%`, `XP +25%`, `탐험/집중 +15%`)을 초과하지 않는지, `AmbientCompanionState.treasures["shiny_shard"]`와 `PetWorldStateStore.star_shards`가 환급·직구·합성 직후 항상 일치하는지 검증.
