# 00. naomao-pet 코드베이스 컨텍스트 및 공통 데이터 규격

> **작성:** `@orchestra-lead` (Phase 0 코드베이스 스캔 확정본)  
> **목적:** 게임성 5종(`@game-1`~`5`)과 보상방안 5종(`@reward-1`~`5`)이 동일한 아키텍처·재화·희귀도·JSON 스키마 위에서 충돌 없이 설계하도록 기준선을 고정한다.

---

## 1. 현재 프로젝트 아키텍처 요약 (`[사실]`)

| 계층 / 모듈 | 핵심 파일 | 현재 역할 및 인터페이스 |
| :--- | :--- | :--- |
| **앱 진입 · 3D 펫 호스트** | `main.py` (`249,321 B < 250KB` 상한!), `index.html`, `solo_play.js`, `camp_props_manager.js`, `diorama_manager.js` | PyQt6 `DesktopPetWindow` + QtWebEngine Three.js(단일 렌더러 프로세스, 15 FPS 유휴 / 60 FPS 활성 / 0 FPS 절전). `window.playAnimation`, `window.setCampProps`, `window.syncRPGStateFromPython` 브리지 제공. |
| **코어 상태 & 기존 가챠** | `core/state.py` (`AmbientCompanionState` → `pet_ambient_save.json`) | 현재 4등급 `RARITY_META`(`Common 76.5% / Rare 18.0% / Epic 4.8% / Legendary 0.7%`), 모자 13종(`PET_HAT_CATALOG`), 소품 8종(`CAMP_PROP_CATALOG`), 희귀 돌 5종(`RARE_STONE_CATALOG`), 물고기 12종(`FISH_CATALOG`), 보물 3종(`TREASURE_CATALOG`), 손님 14종(`VISITOR_GLB_CATALOG`). `open_focus_capsule()`(15/35 천장), `buy_and_open_capsule(150G)`, `craft_random_unlock(3 별조각)` 보유. |
| **이벤트 버스 & 메타 저장소** | `game_event_bus.py` (`GameEventBus`, `PetWorldStateStore` → `pet_world_state.json`) | `publish()`/`subscribe()` 기반 비동기 이벤트 버스. 집중 에너지(`focus_energy_today`), 일일 결산, 복귀 선물(`4h+`), 4축 성격(`archivist`, `dreamer`, `caffeine`, `clockout_guardian`), `star_shards`, `blueprints` 관리. |
| **활동·업무·메타 루프** | `workday_cairn.py`, `cairn_3d.html`, `cairn_3d_manager.js`, `expedition_engine.py`, `micro_event_director.py`, `diorama_controller.py`, `ambient/coordinator.py` | 3D 퇴근 돌탑+어항(90돌), 30초 탐험(일 3회), 돌발 마이크로 이벤트(16종), 3D 코너 디오라마(8종 가구, 4슬롯, `diorama_state.json`), 듀얼 펫 협동/장난(`MultiPetCoordinator`). |
| **UI · AI · 무방해 보호** | `ui/theme_tokens.py`, `ui/components/popup_shell.py`, `ui/ambient_hub_drawer.py`, `radial_menu.py`, `ui/overlays.py`, `pet_interactive_ai.py`, `services/pet_memory.py` | Cozy Tactile Twilight UI(`UnifiedPopupShell`, `WalletBridge`, `DualPityGaugeBar`, `RarityItemCard`), `WindowDoesNotAcceptFocus` 비포커스 팝업, `Alt+Shift+H` 유령 모드, `Ctrl+Shift+Z` 얌전 모드, `Ctrl+Shift+W` 클릭 투과, 로컬 AI 기억 수첩(`PetMemoryStore`). |

---

## 2. 전 에이전트 공통 불변 규격 (Phase 1~3 헌법)

### A. 5등급 희귀도 표준 (`RARITY_META_V2`)
기존 4등급(`core/state.py`, `ui/theme_tokens.py`)을 아래 **5등급**으로 확장한다. 기존 세이브의 `"Rare"`/`"Epic"`/`"Legendary"` 키는 하위 호환 매핑을 유지한다.

| 등급 키 | 한글명 | 색상 코드 (연출/테두리) | 기호 | 기본 역할 |
| :--- | :--- | :--- | :---: | :--- |
| `Common` | 일반 | 백 `#F8FAFC` / 슬레이트 `#CBD5E1` | `●` | 일상 기본 모자·소품·기초 원석 |
| `Uncommon` | 고급 | 청 `#38BDF8` | `◆` | 활동/탐험 연계 감성 소품·꾸미기 |
| `Rare` | 희귀 | 보 `#A78BFA` | `★` | 전용 이펙트/상호작용 시작 구간 |
| `Epic` | 영웅 | 금 `#F59E0B` | `◈` | 3D 오라·전용 모션·AI 대사 트리거 |
| `Legendary` | 전설 | 무지개 `#FBBF24` + 프리즘 글로우 | `♛` | 최고 희귀 풀·전용 축하/시너지 코어 |

### B. 통합 재화 키 (Currency Keys)
모든 설계 문서는 아래 단일 키 이름만 사용한다 (`WalletBridge` 연동):
- `gold`: 기본 골드 (PC 활동, 출석, 미니게임, 탐험, 유틸 보상)
- `gacha_tickets`: 뽑기 티켓 (`standard_ticket` 상시, `pickup_ticket` 픽업, `starter_ticket` 스타터 — 또는 `tickets: {"standard": int, "pickup": int, "starter": int}`)
- `star_shards`: 별조각 (`PetWorldStateStore.star_shards` 정본 ↔ `AmbientCompanionState.treasures["shiny_shard"]` 미러링)
- `blueprints`: 디오라마 설계도 (`PetWorldStateStore.blueprints`)
- `focus_energy`: 집중 에너지 (`PetWorldStateStore.focus_energy_today`)

### C. JSON 스키마 & 호환 규칙
1. **비파괴 마이그레이션:** 기존 `pet_ambient_save.json`, `pet_world_state.json`, `diorama_state.json`을 로드할 때 `schema_version` 누락 시 기본값으로 자동 보정하고 기존 보유 아이템(`unlocked_hats`, `unlocked_props`, `aquarium_fish`, `gold`, `star_shards`)을 100% 보존한다.
2. **`main.py` 250KB 예산:** 현재 `249,321 B`이므로 신규 가챠/보상/도감 엔진은 반드시 독립 모듈(`gacha/` 또는 `services/` 하위)로 분리하고 `main.py`에는 최소 훅만 둔다.
3. **오프라인 & 저자원 & 무처벌:** 외부 CDN/API 추가 금지, Idle/Ghost 시 CPU/GPU 0~저부하 유지, 미접속·미수행 페널티 0건.
