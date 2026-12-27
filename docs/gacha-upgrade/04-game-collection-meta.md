# 04. 통합 도감(Collection Codex) & 세트 시너지 메타 루프 설계서

> **작성:** `@game-4-collection`  
> **대상 파일(소유):** `docs/gacha-upgrade/04-game-collection-meta.md`  
> **기준 규격:** `docs/gacha-upgrade/00-codebase-context.md` (`RARITY_META_V2`, 통합 재화 키, `main.py` 250KB 상한 준수)

---

## 1. 핵심 설계 목표

기존 `core/state.py`에 흩어져 있는 5종 컬렉션(모자·소품·희귀 돌·어항 물고기·손님)과 `diorama_controller.py`의 3D 코너 디오라마를 **단일 통합 도감(총 78종 = 가챠 52종[기존 34 + 신규 18] + 물고기 12종 + 손님 14종)**으로 묶고, **실루엣+힌트 UX → 25/50/75/100% 마일스톤 버프 → 모자+3D 소품/디오라마 세트 시너지 → 4축 성격 및 탐험 로그 메타 루프**로 연결한다.

> **공통 기준선:** 5등급 확률(`Common 55% / Uncommon 26% / Rare 13% / Epic 5% / Legendary 1%`), 단차 `150G` / 10연차 `1,350G(Rare+ 확정)`, 스타터 `120G/1,080G`(20회 내 `Epic 85%/Leg 15%`), 상시 천장 `soft@40(+4.5%)/hard@60(Leg)`·`Epic hard@15`, 중복 환급 `+1/+2/+4/+10/+25 star_shards`, 확정 정가 `5/10/20/45/100 star_shards`, 일일 8h 수급 `450~520G + 상시 티켓 2~3장 + 픽업 0.5~1장` 규격과 100% 호환된다.

---

## 2. 실루엣 + 힌트 도감(Collection Codex) UI 구조

### 2-1. 도감 카테고리 및 기준 분모 (확장 후 78종, 기존 세이브 60종 하위 호환)

| 카테고리 키 | 원본 카탈로그 | 기존(Phase 0) | 확장(Phase 1~3) | 비고 |
| :--- | :--- | :---: | :---: | :--- |
| `hats` | `core/state.py::PET_HAT_CATALOG` | 13 | **20** | `"none"`(모자 벗기) 제외, 가챠 풀 포함 |
| `props` | `core/state.py::CAMP_PROP_CATALOG` | 8 | **12** | 쉼터 3D 소품, 가챠 풀 포함 |
| `diorama` | `diorama_controller.py::DIORAMA_CATALOG` | 8 | **12** | 코너 3D 가구, 가챠/설계도 풀 포함 |
| `stones` | `core/state.py::RARE_STONE_CATALOG` | 5 | **8** | 집중 리듬 채굴·가챠 풀 포함 |
| `fish` | `core/state.py::FISH_CATALOG` | 12 | **12** | 어항 물고기 |
| `visitors` | `core/state.py::VISITOR_GLB_CATALOG` | 14 | **14** | GLB 깜짝 손님 |
| **합계** | **동적 합산 (`sum(len(cat))`)** | **60** | **78** | **가챠 52종 + 물고기 12종 + 손님 14종** |

### 2-2. UI 구조 (`AmbientSanctuaryDrawer` 통합)

기존 `ui/ambient_hub_drawer.py`의 4탭 구조(`🎁 뽑기·출석`, `👑 옷장·꾸미기`, `🦊 손님 도감`, `✨ 제작·놀이`) 및 테스트 불변 속성(`self._visitor_cards`, `self._hat_btns`, `self._prop_btns`)을 깨지 않고, 3번째 탭(`🦊 손님 도감` → `📖 통합 도감`) 내부에 **상단 달성률 마일스톤 바 + 5개 서브필터(`손님` / `모자` / `소품·디오라마` / `물고기` / `원석`)**를 배치한다.

- **미해금(Locked) 카드 규격 (실루엣 + 힌트):**
  - **썸네일:** `assets/thumbnails/{kind}_{key}.png`를 PyQt `QGraphicsColorizeEffect`(단색 `#0F172A`, 강도 `1.0`) 또는 `QPainter` 알파 마스크 실루엣으로 렌더링 (추가 에셋 불필요).
  - **테두리:** `RARITY_META_V2` 등급 색상의 **점선(`1.5px dashed`)** 적용.
  - **텍스트:** 이름은 `???` 마스킹, 하단에 **1줄 획득 힌트** 표시.
    - 예) 손님: `VISITOR_GLB_CATALOG[i]["hint"]` 재사용 (`"캠핑 랜턴 불빛을 따라 놀러 와요"`)
    - 예) 모자/소품: `"✨ 별빛 캡슐 / 별조각 3개 확정 제작"`
    - 예) 디오라마: `"📜 고대 도면 서고 탐험(설계도)"`
    - 예) 원석: `"⏱️ 25분/50분 집중 리듬 채굴"`
- **해금(Unlocked) 카드 규격:**
  - 풀컬러 썸네일 + `RarityItemCard` 등급 테두리 실선 + 누적 획득/방문 수(`×N`) 및 툴팁 내 첫 해금 날짜(`unlocked_at`) 표시.

---

## 3. 세트 시너지 (Set Synergy) 6종 규격

장착 중인 **모자(`AmbientCompanionState.equipped_hat`)**와 배치된 **3D 코너 디오라마(`DioramaStateStore.placed_items`) 또는 쉼터 소품(`AmbientCompanionState.active_props`)**이 동시에 조건을 만족하면 **즉시 세트 시너지가 발동**한다. (중복 배치 시 최대 2개까지 동시 활성 가능)

| 세트 ID | 세트명 | 필수 모자 (`equipped_hat`) | 필수 3D 디오라마/소품 (`placed_items` ∪ `active_props`) | 전용 3D 모션 (`window.playAnimation` / `SOLO_ACTIONS_INFO`) | 전용 대사 (SpeechBubble) | 메타/보상 보너스 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `camping_set` | 🏕️ 밤별 캠핑 세트 | `camping_cap` | `camp_lantern` (보조: `snack_plate`) | `camping` (모닥불·랜턴 주변 순회) | `"랜턴 불빛 아래 모자 챙 눌러쓰니 진짜 캠핑 온 것 같아요! 🔥"` | 야간(18~06시) 손님(`Fox.glb`, `Soldier.glb`) 방문 가중치 **+35%** |
| `stargazer_set` | 🔭 별빛 천문대 세트 | `astronaut_visor` 또는 `star_antenna` | `corner_telescope` 또는 `star_telescope` | `telescope` (망원경 관측 루프) | `"수신 양호! 별빛 안테나에 은하수 신호가 잡혔어요! 🌠"` | `dreamer` 성격 +2/회, 탐험 완료 시 `star_shards` +1 확률 **+15%** |
| `archivist_set` | 📚 서재의 현자 세트 | `cozy_beret` 또는 `wizard_hat` | `mini_study_desk` (보조: `warm_teacup`) | `reading` (서재 스탠드 독서) | `"베레모 쓰고 책상 앞에 앉으니 도감 정리가 술술 돼요! 📖"` | `archivist` 성격 +2/회, `ancient_archive` 설계도 획득 확률 **+20%** |
| `barista_set` | ☕ 심야 바리스타 세트 | `chef_toque` | `espresso_station` 또는 `warm_teacup` | `barista` (라떼 추출 모션) | `"치이익~ 오늘도 향긋한 크레마 한 잔 내려드릴게요! ☕"` | `caffeine` 성격 +2/회, 타이핑 리듬 골드 보상 **+15%** |
| `garden_fisher_set` | 🌿 고요한 쉼터 세트 | `leaf_sprout` 또는 `flower_wreath` | `watering_planter` 또는 `fishing_pond` 또는 `mini_bonsai` | `gardening` 또는 `fishing` | `"새싹 핀에 물방울이 맺혀서 정원이 더 싱그러워졌어요! 🌱"` | `clockout_guardian` 성격 +2/회, 일일 `focus_energy` 변환 효율 **+10%** |
| `royal_melody_set` | 👑 황금 오르골 무도회 | `golden_crown` 또는 `aurora_halo` | `golden_fountain` 또는 `music_box` | `party_dj` / `HappySpin` | `"오르골 선율에 맞춰 전설의 춤을 춰볼까요~! 👑🎶"` | Epic/Legendary 손님(`Flamingo.glb`, `BrainStem.glb`) 방문 가중치 **+30%** |

---

## 4. 4축 성격 & 탐험 로그 연계 메타 루프

```text
[활동/가챠/탐험] ──▶ [신규 도감 해금] ──▶ [도감 달성률 상승 (25/50/75/100%)]
       ▲                                          │
       │                                          ▼
[성격×도감 전용 탐험 로그 & 보너스] ◀── [4축 성격 점수 가산 + 세트 시너지 발동]
```

1. **도감 해금 → 4축 성격 포인트 자동 반영:**
   - 신규 도감 해금 시 `GameEventBus.publish("codex.unlocked", {"category": ..., "key": ...})` 발행.
   - `PetWorldStateStore.add_personality_points(deltas, source="codex_unlock")` 호출:
     - `hats` / `stones` / `visitors(연구·도감형)` 해금: `archivist +4`
     - `fish` / `visitors(자연·휴식형)` 해금: `clockout_guardian +4`
     - `diorama(telescope/hammock/lamp)` / 우주·마법 테마 해금: `dreamer +4`
     - `props(teacup/snack)` / `diorama(espresso_station)` 해금: `caffeine +4`
2. **세트 시너지 × `DioramaController` 상호작용 연계:**
   - `DioramaController.trigger_interaction()` 실행 시 현재 활성 세트 시너지가 해당 가구와 매칭되면 일반 대사 대신 **세트 전용 대사 + 전용 모션**을 우선 재생하고 해당 축 성격 포인트 `+2` 추가.
3. **도감 진행도 × 탐험 로그(`expedition_engine.py`) 연계:**
   - `ExpeditionEngine._complete_active_expedition()`에서 `format_expedition_log_for_persona()` 호출 시, **도감 달성률 마일스톤(25%/50%/75%/100%)** 및 **활성 세트 시너지**가 있으면 탐험 로그 뒤에 전용 후일담 태그를 부가한다.
   - 예) `archivist` + `archivist_set` 활성 시: `"[탐사 보고] 고대 도면 서고 정밀 채집 완료 — ... [세트 시너지: 도감 색인 보너스 설계도 체크!]"`
   - 미보유 도감 아이템이 남아 있는 경우, 탐험 완료 시 일정 확률로 해당 구역과 연관된 **미보유 실루엣 힌트 쪽지**를 로그에 노출해 다음 목표를 자연스럽게 안내한다.

---

## 5. 필수 섹션 상세 명세

### (1) 기존 미니펫 모듈과의 연결 지점

| 기존 모듈 | 연결 대상 심볼/저장소 | 연동 방식 (비파괴) |
| :--- | :--- | :--- |
| **신규 독립 모듈** (`services/collection_codex.py` 신설) | `CollectionCodexService`, `SET_SYNERGY_CATALOG`, `CODEX_MILESTONES` | `main.py` 250KB 상한(현재 249,321 B) 보호를 위해 도감 집계·시너지 판정·마일스톤 로직 전체를 독립 모듈로 분리 |
| `core/state.py` | `AmbientCompanionState` (`unlocked_hats`, `equipped_hat`, `unlocked_props`, `active_props`, `unlocked_rare_stones`, `fish_codex`, `visitor_codex`) | 기존 필드를 읽기 전용 집계 입력으로 사용. 신규 세이브 키는 `pet_world_state.json`에 `codex_meta: {"claimed_milestones": [], "unlocked_dates": {}}` 형태로 저장해 기존 `pet_ambient_save.json` 호환성 100% 유지 |
| `diorama_controller.py` | `DioramaStateStore.placed_items`, `DioramaController.sync_to_js()`, `trigger_interaction()` | `diorama.placed_changed` 이벤트 수신 시 세트 시너지 재계산; `sync_to_js()` 시 `active_synergies` 배열을 JS 브리지(`window.syncDioramaState`)에 함께 전달 |
| `game_event_bus.py` | `GameEventBus`, `PetWorldStateStore.add_personality_points()` | `codex.unlocked`, `synergy.activated`, `codex.milestone_claimed` 토픽 발행 및 4축 성격 점수(`archivist`/`dreamer`/`caffeine`/`clockout_guardian`) 누적 |
| `expedition_engine.py` | `ExpeditionEngine._complete_active_expedition()`, `format_expedition_log_for_persona()` | 완료 시 도감 마일스톤 버프(골드/별조각/설계도 확률 보정) 적용 및 활성 시너지 기반 탐험 로그/힌트 문구 결합 |
| `ui/ambient_hub_drawer.py` | `AmbientSanctuaryDrawer` (`open_near_pet` / `show_beside_pet`, `WalletBridge`) | 3번째 탭(`🦊 손님 도감` → `📖 통합 도감`)에 실루엣+힌트 그리드 및 마일스톤 버프 배지 추가 (`_visitor_cards` 속성 유지). 마일스톤 보상 지급 시 `WalletBridge`로 골드·티켓·별조각 즉시 동기화 |
| `core/win32_desktop.py` | `DwmVSyncClock` | 도감/시너지 계산은 `DwmVSyncClock` 틱 루프에 절대 연결하지 않고 `GameEventBus` 비동기 이벤트로만 실행해 저부하 제약 유지 |

### (2) 수치 / 확률 표

#### A. 도감 마일스톤 달성률 버프 & 보상표 (기준: 총 78종, `ceil(total * ratio)`)

| 달성률 티어 | 필요 해금 수 (78종 기준) | 1회성 축하 보상 (통합 재화 키) | 영구 패시브 버프 (누적 적용) |
| :---: | :---: | :--- | :--- |
| **25%** | **20종** (25.6%) | `gold +300`, `gacha_tickets.standard +2`, `star_shards +2` | 모든 활동·탐험 `gold` 획득량 **+10%** |
| **50%** | **39종** (50.0%) | `gold +600`, `gacha_tickets.pickup +2`, `blueprints +2` | 손님 방문 주기 **-10%** (더 자주 방문), 탐험 `star_shards` 추가 드롭 **+10%** |
| **75%** | **59종** (75.6%) | `gold +1,200`, `gacha_tickets.pickup +3`, `star_shards +5` | 중복 환급(`+1/+2/+4/+10/+25`) 시 `star_shards` **+1 추가 보너스**, 세트 시너지 성격 보너스 **1.5배** |
| **100%** | **78종** (100.0%) | `gold +3,000`, `gacha_tickets.pickup +5`, 전용 칭호 `🌌 마스터 콜렉터` | 전설(`Legendary`) 손님/물고기 조우 보정 **+25%** (상대 가중치), 전용 황금 오라 토글 해금 |

#### B. 세트 시너지 판정 및 확률 보정표

| 항목 | 기본값 | 시너지 활성 시 | 비고 |
| :--- | :---: | :---: | :--- |
| 동시 활성 가능 세트 수 | 0 | 최대 **2개** | 착용 모자 1개 + 3D 슬롯(디오라마 4 + 소품 다수) 기준 |
| `DioramaController` 시너지 모션 선택률 | 0% | **65%** | 자율 상호작용(`95~150초` 틱) 시 활성 시너지 가구 우선 선택 확률 |
| 탐험 완료 시 미보유 도감 힌트 로그 출력률 | 0% | **40%** | 미보유 도감이 1종 이상 남았을 때만 작동 |
| 도감 신규 해금 시 4축 성격 포인트 | 0 | **+4 pt** | `PERSONALITY_EVOLUTION_THRESHOLD = 30` 기준 약 8종 해금 시 진화 |

### (3) 리소스 (CPU / RAM / GPU) 영향

| 리소스 항목 | 영향 분석 | 절감 대책 (저자원·무방해 준수) |
| :--- | :--- | :--- |
| **CPU** | 도감 달성률(`78종` Set 교집합) 및 시너지 판정 연산은 상시 루프가 아닌 **이벤트 기반(해금/장착/배치 시 1회)**으로만 실행되어 유휴 CPU 증가 **0%** | `QTimer` 폴링 및 `DwmVSyncClock` 훅 금지, `GameEventBus` 구독(`hat.equipped`, `diorama.placed_changed`, `codex.unlocked`)으로만 재계산 |
| **RAM** | 78종 메타데이터 및 실루엣 썸네일 캐시 추가 시 약 **+2.5~4.5 MB** | `AmbientSanctuaryDrawer._thumb_cache`에 44×44px 축소본만 캐싱하고, 드로어 숨김(`hide()`) 상태에서는 실루엣 위젯을 지연 생성(Lazy-build) |
| **GPU** | 실루엣 렌더링은 PyQt 2D 드로어 창 열람 시에만 동작하며, 3D 시너지 모션은 기존 `window.playAnimation` / `SOLO_ACTIONS_INFO` 모션 재활용 | 신규 3D 메쉬/셰이더 추가 없음. Idle(15 FPS) / 절전·가림(0 FPS) 프레임 정책 그대로 유지 |

### (4) 검증 테스트 기준 (`verify_collection_meta.py` 기준)

1. **도감 집계 & 비파괴 호환성 테스트:**
   - 기존 `pet_ambient_save.json` / `pet_world_state.json`에 `codex_meta`가 없는 레거시 세이브 로드 시 크래시 없이 기본값으로 마이그레이션되고, 초기 보유(`leaf_sprout`, `potted_plant`, `plush_cushion`, `killifish`, `goldfish`) = `5 / 78 (6.4%)` (또는 60종 기준 `5 / 60`)로 정확히 계산되는지 검증.
2. **실루엣 + 힌트 & 마일스톤 테스트:**
   - 미보유 아이템 카드가 `locked=True` 및 `hint != ""` 상태를 반환하고, 해금 수를 20/39/59/78(78종 기준)으로 증가시킬 때 각 마일스톤(`25%`/`50%`/`75%`/`100%`) 보상이 `WalletBridge`를 통해 **정확히 1회만** 지급(중복 수령 불가)되는지 검증.
3. **세트 시너지 발동/해제 테스트:**
   - 모자(`camping_cap`)만 착용하거나 소품(`camp_lantern`)만 배치했을 때는 `camping_set`이 비활성(`False`)이고, 둘 다 충족 시 즉시 활성(`True`), 모자를 `"none"`으로 벗으면 즉시 비활성화되는지 검증.
4. **4축 성격 & 탐험 로그 메타 루프 테스트:**
   - 도감 신규 해금 이벤트 발행 시 `PetWorldStateStore.personality_scores`가 정확히 `+4` 증가하고, `ExpeditionEngine._complete_active_expedition()` 호출 시 활성 세트 시너지에 따른 추가 보상/로그가 정상 반영되는지 검증.
5. **기존 테스트 회귀 확인:**
   - `AmbientSanctuaryDrawer`의 기존 14개 시그널 및 `_visitor_cards`, `_hat_btns`, `_prop_btns`, `_gacha_card` 속성 보존 여부 검증.
