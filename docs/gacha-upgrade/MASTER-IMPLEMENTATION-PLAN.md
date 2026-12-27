# naomao-pet 가챠·보상 체계 고도화 통합 마스터 구현 계획서 (MASTER-IMPLEMENTATION-PLAN)

> **총괄:** `@orchestra-lead` (Phase 2 교차 검수 10/10 `[PASS]` 확정본)  
> **원칙:** `main.py < 250,000 B` (현재 `249,321 B`, 잔여 `679 B`) 준수를 위해 신규 가챠·경제·도감·연출 로직은 독립 패키지 `gacha/`로 분리하고, 기존 파일에는 최소 어댑터/훅만 연결한다.

---

## 1. Phase 2 교차 검수 `[PASS]` 최종 통합 수치 기준선

### 1.1 5등급 가챠 확률 & 천장 규격
| 등급 | 기호/색상 | 상시/픽업 기본 확률 | 스타터(20회 한정) | 중복 `star_shards` 환급 | 확정 직구 비용 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Common** (`일반`) | `●` `#F8FAFC` | **55.0%** | 50.0% | `+1` | `5` 조각 |
| **Uncommon** (`고급`) | `◆` `#38BDF8` | **26.0%** | 28.0% | `+2` | `10` 조각 |
| **Rare** (`희귀`) | `★` `#A78BFA` | **13.0%** | 14.5% | `+4` | `20` 조각 |
| **Epic** (`영웅`) | `◈` `#F59E0B` | **5.0%** | 6.0% (20회 확정 풀 **85%**) | `+10` | `45` 조각 |
| **Legendary** (`전설`) | `♛` `#FBBF24` | **1.0%** | 1.5% (20회 확정 풀 **15%**) | `+25` | `100` 조각 |

- **뽑기 비용:** 상시/픽업 `150G` (10연차 `1,350G`, 10% 할인 + `Rare+` 1개 확정) 또는 티켓 `1장` / `9장`. 스타터 `120G` (10연차 `1,080G`, 20% 할인, 20회 한정).
- **듀얼 천장:** 상시/픽업 `Epic+` 소프트 `11회` / 하드 `15회`, `Legendary` 소프트 `40회(+4.5%/회)` / 하드 `60회`. 스타터 `Epic+` 하드 `10회`, `Legendary` 소프트 `14회` / 하드 `20회` (`Epic 85% / Leg 15%`). 천장 카운터(`pity_epic`, `pity_leg`)는 **오직 당첨 등급 기준**으로만 리셋되며, 중복 환급의 `craft_mileage`(100 누적 시 `standard_ticket +1`)와 분리된다.

### 1.2 일일 재화 수급 (평일 8시간 기준)
- **일일 기대 수급:** `gold` **450~520 G/일** + `standard_ticket` **2~3장/일** + `pickup_ticket` **0.5~1장/일** + `star_shards` **~8~9개/일** + `blueprints` **~1.3장/일**.
- **체감 뽑기 템포:** 무료 단차 포함 **하루 3~5회 단차** 또는 골드 저축 시 **2.5~3일마다 1회 10연차(`1,350G`)** 달성.

---

## 2. 단계별 구현 로드맵 (Phase A ~ D)

### Phase A: 확률 · 경제 · 코어루프 엔진 (`gacha/` 백엔드 신설)
1. **신규 파일 생성:**
   - `gacha/__init__.py`
   - `gacha/pity.py`: `DualPityState(pity_epic, pity_leg, pickup_guaranteed)` + 배너별 소프트/하드 천장 상태 머신 (`02-game-gacha-mechanics.md`).
   - `gacha/engine.py`: `GachaEngine.pull(banner_id, count=1|10)` 2단계 추첨, 10연차 `Rare+` 보장, 픽업 50/50 이월, 스타터 20회 아카이브 (`02`).
   - `gacha/economy.py`: `CoreLoopRewardBridge` — 활동/포모도로/AFK(24h 캡, 15G/h 이하 `<=160G`)/탐험/돌탑/업무유틸(`GameEventBus`) 훅 및 일일 캡 관리 (`01`, `06`, `10`).
2. **기존 파일 최소 수정:**
   - `core/state.py`: `RARITY_META_V2` 5등급 추가(기존 4등급 호환 매핑), `gacha_tickets`·`pity_states`·`craft_mileage` JSON 비파괴 마이그레이션(`schema_version=2`), `open_focus_capsule()` / `buy_and_open_capsule()`를 `GachaEngine` 어댑터로 위임.
   - `ambient/coordinator.py`: `CoreLoopRewardBridge` 및 `WalletBridge` 바인딩(티켓·별조각 실시간 UI 동기화).

### Phase B: 보상 · 중복 환급 · 도감 · 시너지 · 기능 버프 DB
1. **신규 파일 생성:**
   - `gacha/catalog.py`: 기존 34종 + 신규 18종 = 52종 가챠 풀(모자 20, 소품 12, 디오라마 12, 원석 8) + `3.5~5.0%` Shiny/Variant 변종 정의 (`08-reward-cosmetic-3d.md`).
   - `gacha/recycle.py`: 중복 `star_shards` 환급(`+1/+2/+4/+10/+25`), `duplication_tokens` 승급 연성(`5:1/4:1/4:1/3:1`), ★1~★5 각성 패시브(`Gold/XP +25%` 상한), 확정 직구 상점(`5/10/20/45/100`) (`07`).
   - `gacha/codex.py` & `gacha/synergy.py`: 78종 통합 도감(실루엣+힌트, 25/50/75/100% 구간 버프) & 세트 시너지 6종(모자+3D 소품/디오라마 조합 시 전용 모션·대사 해금, 최대 2개 동시 활성) (`04`).
   - `gacha/functional.py`: 10종 해금형 3D 상호작용 모션, AI 말투팩 4종·`rare_memories`(상한 8), 비전투 QoL 패시브(탐험 단축 `-35%` 캡, 희귀돌 확률 `+35%p` 캡, 이벤트 주기 `-30%` 캡) (`09`).
2. **기존 파일 최소 수정:**
   - `pet_interactive_ai.py` & `services/pet_memory.py`: `rare_memories` 및 희귀 획득 축하 대사 트리거 연동 (`09`).
   - `expedition_engine.py` & `micro_event_director.py`: QoL 패시브 캡 및 도감 시너지 탐험 로그 템플릿 연동 (`04`, `09`).

### Phase C: 뽑기 Juice UI · 3D 연출 · 무방해/절전 연동
1. **신규 파일 생성:**
   - `ui/gacha_machine_modal.py`: `UnifiedPopupShell` 기반 3D/2D 캡슐 머신 연출 모달(투입→진동/Tease 페이크아웃→5등급 광원 개방→결과 카드, 10연차 스킵, 오프라인 절차적 WAV 7종 `<65KB`) (`03`).
2. **기존 파일 수정:**
   - `ui/theme_tokens.py` & `ui/styles/cozy_tactile_dark.qss`: `Uncommon`(`#38BDF8` `◆`) 포함 5등급 이중 코딩 토큰 확장.
   - `ui/ambient_hub_drawer.py`: 4탭에 스타터 배너/배너 전환기/10연차 버튼/확정 직구·연성·도감 78종 실루엣 그리드 통합.
   - `index.html`, `camp_props_manager.js`, `diorama_manager.js`, `solo_play.js`: 저폴리곤(`<=250~500 tris`) 신규 18종·Shiny 머티리얼 3종·객체 풀(24개)·연출 종료 100ms 내 0/15 FPS 복귀 (`03`, `05`, `08`).
   - `ambient/window_physics.py`: `Ghost > Fullscreen > Meeting > Zen > Work-Safe` 5단계 무방해 가챠 알림 보류 규칙 적용 (`05`).
   - `Minipet.spec`, `build_exe.bat`: 신규 `gacha/`, `assets/sfx/`(있을 시) 패키징 반영.

### Phase D: 자동 검증 · 리소스 프로파일링 · EXE 빌드
1. `verify_v24_gacha_upgrade.py` 신설:
   - Monte-Carlo 100,000회 시뮬레이션으로 `E[N_Leg] ≈ 36.08` (`P_eff ≈ 2.77%`), `10연차 Rare+ >= 1` 100% 불변식, 천장 리셋/50-50 이월 검증.
   - 8시간 활동/AFK/집중/중복 환급/연성/★5 상한/세트 시너지/AI 메모리/마이그레이션 단위 테스트.
   - 5단계 무방해 모드 보류 및 가챠 연출 50회 반복 시 힙 증가 `<= 1.0 MB`, 스핀 CPU 증분 `< +5.0%`, 종료 후 0/15 FPS 복귀 검증.
2. 기존 `verify_v17~v23` 8종 순차 회귀 통과 + `main.py < 250,000 B` 확인 후 `Minipet.exe` 빌드.
