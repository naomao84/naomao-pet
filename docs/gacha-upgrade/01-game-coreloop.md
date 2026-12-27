# 01. 듀얼 소스 무방해 코어 루프 설계 (`01-game-coreloop.md`)

> **작성:** `@game-1-coreloop`  
> **기준 문서:** [`00-codebase-context.md`](./00-codebase-context.md)  
> **목적:** 사용자의 업무를 방해하지 않고(`Zero-Friction`), 미접속·중단에 대한 불이익 없이(`Zero-Punishment`), `gold`·`gacha_tickets`·`focus_energy`가 자연스럽게 누적되는 이중 수급 코어 루프를 정의한다.

---

## 0. 코어 루프 구조 요약 (Dual-Source Architecture)

```text
[Source A: 수동·저자원 상시 누적]
  ├─ PC 활동 틱 (키/마우스 카운트, 키로깅 0) ─▶ focus_energy + gold + 상시 티켓 게이지
  └─ 오프라인 / AFK 경과 시간 (최대 24h 상한) ─▶ 시간당 gold + focus_energy + 복귀 티켓

[Source B: 집중 세션 & 기존 루프 완료 훅]
  ├─ 포모도로 / 연속 집중 (25m / 50m / 120m) ─▶ gold + standard/pickup 티켓
  └─ GameEventBus 완료 이벤트 (탐험/돌탑/마이크로/회의/알람/청소) ─▶ gold + 티켓 드랍
```

- **무방해(Zero-Friction):** 모든 적립은 백그라운드에서 자동 처리되며, 포커스를 뺏지 않는다(`WindowDoesNotAcceptFocus`).
- **유령/집중 모드 보호:** `ux.ghost_mode_changed` 또는 `ux.focus_mode_changed` 활성 시 재화는 정상 적립하되, 말풍선·토스트·3D 모션 알림을 0건으로 억제하고 모드 해제 후 요약만 표시한다.

---

## 1. 기존 미니펫 모듈과의 연결 지점

신규 코어 루프 보상 엔진은 `main.py` 250KB 예산(`249,321 B`)을 침범하지 않도록 독립 모듈 `gacha/core_loop_rewards.py` (`CoreLoopRewardBridge`)에 배치하고, 기존 모듈이 발행하는 `GameEventBus` 토픽만 구독한다.

| 연결 대상 모듈 | 기존 심볼 / 파일 경로 | 연결 방식 (`GameEventBus` / 메서드) | 신규 코어 루프 연동 역할 |
| :--- | :--- | :--- | :--- |
| **저수준 입력 집계** | `core/win32_desktop.py` (`flush_now`) | `activity_flushed` 시그널 (`keys`, `clicks`, `live_cpm`) | 키/마우스 **카운트만** 전달 (문자·키코드·창제목 미수집) |
| **리듬 브리지** | `ambient/cairn_loop.py` (`WorkdayAmbientBridge.on_activity_flushed`) | `event_bus.publish("activity.tick", ...)` | 틱당 `focus_energy` 및 60초 배치 `gold` 적립 트리거 |
| **월드 저장소** | `game_event_bus.py` (`PetWorldStateStore`) | `ingest_activity_tick()`, `check_return_gift()`, `add_rewards()` | 재화 정본(`pet_world_state.json`) 저장 및 4h+ 복귀 선물 확장 |
| **코어 상태** | `core/state.py` (`AmbientCompanionState`) | `record_activity()`, `capsule_progress_sec` (1800s) | 기존 30분 캡슐 게이지 ↔ `gacha_tickets.standard` 1:1 통합 |
| **30초 탐험** | `expedition_engine.py` (`ExpeditionEngine`) | `event_bus.publish("expedition.completed", entry)` | 탐험 완료 시 `standard` 티켓 확률 드랍 (3회차 천장) |
| **퇴근 돌탑** | `workday_cairn.py` (`WorkdayCairnManager`) | `"cairn.stone_added"`, `"cairn.daily_settled"` | 3층/9층 결산 시 `standard`/`pickup` 티켓 확정 지급 |
| **마이크로 이벤트** | `micro_event_director.py` (`MicroEventDirector`) | `event_bus.publish("micro_event.resolved", record)` | 선택지 해결 시 `standard` 티켓 보너스 확률 드랍 |
| **Outlook 회의** | `ambient/coordinator.py` (`_on_outlook_meeting_finished`) | `event_bus.publish("outlook.meeting_finished", payload)` | 회의 종료 응원 보너스에 `standard` 티켓 확률 추가 |
| **알람 확인** | `ambient/coordinator.py` (`_on_alarm_acknowledged`) | `event_bus.publish("alarm.acknowledged", payload)` | 알람 확인 보상에 `standard` 티켓 확률 추가 |
| **PC 청소** | `services/office_theater.py` (`on_pc_cleaned`) | `event_bus.publish("cleaner.completed", ...)` | 메모리 정리 완료 시 `standard` 티켓 확률 추가 |
| **낚시 미니게임** | `ambient/coordinator.py` | `event_bus.publish("fishing.fish_caught", res)` | `Epic`/`Legendary` 어종 포획 시 보너스 티켓 드랍 |
| **쉼터 & 지갑 UI** | `ui/ambient_hub_drawer.py` (`AmbientSanctuaryDrawer`), `ui/components/popup_shell.py` (`WalletBridge`) | `open_near_pet()` / `show_beside_pet()`, `refresh_ui()` | 코어 루프 재화 변동 시 `WalletBridge` 실시간 잔액 반영 |

> **호환성 규칙:** 기존 `capsules_available` 필드는 `gacha_tickets["standard"]`와 1:1로 동기화하여 구버전 세이브(`pet_ambient_save.json`)의 미개봉 캡슐이 유실되지 않도록 한다.

---

## 2. 수치 / 확률 표

### 2-1. 저자원 PC 활동 포인트 & 골드 적립

| 항목 | 산출 공식 / 조건 | 상한 / 주기 | 비고 |
| :--- | :--- | :--- | :--- |
| **`focus_energy`** | `ticks + round(active_seconds * 0.5)` (`ticks = keys + clicks`) | 제한 없음 (`30pt = 돌 1개`) | 기존 `PetWorldStateStore.ingest_activity_tick()` 유지 |
| **활동 `gold`** | 유효 분(`active_seconds >= 15` 또는 `ticks >= 20`)당 `+1G` | **일일 상한 `150G/일`** (8h 평균 `130~150G`) | `live_cpm >= 120` 시 2분마다 `+1G` 추가 (일일 상한 내) |
| **상시 티켓 게이지** | `capsule_progress_sec += sec + keys * 1.2 + clicks * 0.8` | `1,800.0` 도달 시 `standard +1` (**일 `1장` 상한**) | 기존 30분 캡슐 공식 승계, 상한 후 `focus_energy`만 누적 |

### 2-2. 오프라인 / AFK 시간당 보상 공식 (24시간 상한 · 무처벌)

- **적용 시점:** 앱 재시작 또는 무입력 15분(AFK) 이상 경과 후 첫 복귀 시 1회 정산.
- **경과 시간 캡:** `elapsed_h = min(24.0, max(0.0, elapsed_sec / 3600.0))` (24시간 초과분은 절삭, 감점 없음).

| 경과 구간 | `gold` 지급량 | `focus_energy` 지급량 | 추가 복귀 보너스 | 무처벌 보장 |
| :--- | :--- | :--- | :--- | :--- |
| **`0h ~ 4h` 미만** | `floor(elapsed_h * 5)` (`5G/h`) | `floor(elapsed_h * 15)` (`15pt/h`) | 없음 | `mood_score` 최소 `80` 유지 |
| **`4h ~ 12h` 미만** | `floor(elapsed_h * 5) + 40G` | `floor(elapsed_h * 15)` (`60~179pt`) | `star_shards +1` (기존 `return_gift`) | 연속 기록/스트릭 초기화 0건 |
| **`12h ~ 24h` (상한)** | `floor(elapsed_h * 5) + 40G` (최대 `160G`) | `floor(elapsed_h * 15)` (최대 `360pt`) | `star_shards +1` + **`standard +1`** | 24h 초과 미접속 시에도 최대치 보장 |

### 2-3. 집중 세션(포모도로 25m / 50m / 120m) 완료 보너스 티켓 규칙

| 집중 마일스톤 | 누적 기준 (`focus_seconds_today`) | 확정 보상 | 보너스 티켓 드랍 규칙 | 중단 시 처리 |
| :--- | :--- | :--- | :--- | :--- |
| **25분 집중 (`25m`)** | `1,500s` (25분) | `gold +20`, `standard +1` | 확정 지급 (`100%`) | 누적 초 100% 이월 (초기화 없음) |
| **50분 집중 (`50m`)** | `3,000s` (50분) | `gold +35` | `pickup +1` 확률 **`30%`** (미당첨 시 `star_shards +1`) | 25m 달성 후 25m 추가 시 즉시 발동 |
| **120분 완주 (`120m`)** | `7,200s` (120분) | `gold +45` | `pickup +1` 확률 **`50%`** (미당첨 시 `standard +1` 또는 `star_shards +1`) | 자정 롤오버 시만 일일 마일스톤 리셋 |

### 2-4. `GameEventBus` 이벤트 훅별 재화 & 티켓 드랍 표

| `GameEventBus` 토픽 | 발동 조건 | 코어루프 정산 보상 (`gold`) | 신규 `gacha_tickets` 드랍 훅 | 일일 상한 |
| :--- | :--- | :--- | :--- | :--- |
| `expedition.completed` | 30초 탐험 완료 | `gold 25~30` + `star_shards +1` | `standard +1` (`25%` 확률, **3회차 미획득 시 100% 보장**) | 일 `3회` (티켓 최대 `1장`) |
| `cairn.daily_settled` | 돌탑 3층(30돌) 이상 결산 | `gold +45` + `star_shards +2` | `standard +1` (`50%` 확률) | 일 `1회` |
| `cairn.daily_settled` | 돌탑 9층(90돌) 완공 결산 | `gold +90` + `star_shards +3` | **`pickup +1`** (`40%` 확률, 미당첨 시 `standard +1`) | 일 `1회` |
| `micro_event.resolved` | 돌발 이벤트 선택 완료 | `gold +15` (일일 유틸/이벤트 `80G` 풀) | `standard +1` (`15%` 확률) | 일 `3회` |
| `outlook.meeting_finished` | Outlook 회의 종료 | `gold +20`, `focus_energy +45` | `standard +1` (`20%` 확률) | 일 `2회` |
| `alarm.acknowledged` | 3D 알람 확인 완료 | `gold +15`, `star_shards +1`, `focus_energy +15` | `standard +1` (`15%` 확률) | 일 `1회` |
| `cleaner.completed` | PC 메모리 정리 완료 | `gold +20`, `star_shards +1`, `focus_energy +25` | `standard +1` (`15%` 확률) | 일 `1회` |
| `fishing.fish_caught` | `Epic`/`Legendary` 포획 | `gold +15` | `standard +1` (`30%` 확률) | 일 `1회` |

- **유틸/이벤트 통합 상한:** `micro_event`, `outlook`, `alarm`, `cleaner`, `fishing`에서 얻는 추가 `gold`는 일일 **`80G`**, 추가 `standard` 티켓은 일일 **`1장`**을 상한으로 제한한다.
- **일일 기대 획득량 (평일 8시간 근무 기준):** `gold` **`450 ~ 520 G/일`** (활동 `140G` + 집중 `80~100G` + 돌탑 `90G` + 탐험 `85G` + 유틸 `65G`), `standard_ticket` **`2 ~ 3 장/일`**, `pickup_ticket` **`0.5 ~ 1 장/일`** → 일 3~5회 단차(`150G`) 또는 2.5~3일마다 10연차(`1,350G`, Rare+ 확정 / 티켓 `9장`) 달성.

---

## 3. 리소스 (CPU / RAM / GPU) 영향

| 리소스 | 영향도 | 설계 근거 및 억제 장치 |
| :--- | :--- | :--- |
| **CPU** | **< 0.05% 추가** | `GameEventBus.subscribe()` 기반 푸시 처리만 수행하며 **신규 폴링 타이머 0개**. `DwmVSyncClock` 프레임 틱과 완전히 분리되어 60 FPS 루프에 부하를 주지 않으며, 활동 골드 정산은 60초 배치 단위로 인메모리 합산 후 기존 저장 주기에만 JSON `save()` 수행(틱당 디스크 I/O 금지). |
| **RAM** | **< 50 KB 추가** | `CoreLoopRewardBridge` 인스턴스와 일일 드랍 카운터(`dict[str, int]`, 8개 키 이하)만 상주. 히스토리 배열 추가 없음. |
| **GPU** | **0% 추가** | 코어 루프 보상 엔진은 순수 Python 데이터 계층으로 3D WebEngine/렌더러를 호출하지 않음. 유령 모드(`0 FPS`)·절전 상태의 GPU 점유율에 영향 없음. |

---

## 4. 검증 테스트 기준 (Acceptance Criteria)

구현 후 `verify_gacha_coreloop.py` (신규 독립 검증 스크립트)에서 아래 5개 항목이 모두 `PASS`해야 한다.

1. **프라이버시(무키로깅) 검증:**
   - `activity.tick` 페이로드에 `keys`, `clicks`, `active_seconds`, `live_cpm` 외 키코드·문자열·활성 창 제목 필드가 포함되지 않음을 단언(`assert`).
2. **오프라인/AFK 24h 상한 & 무처벌 검증:**
   - 경과 시간 `0h`, `4h`, `12h`, `24h`, `72h` 시뮬레이션 시 `72h` 결과가 `24h` 상한(`gold <= 160`, `focus_energy <= 360`)과 동일하고 `mood_score >= 80`이 유지됨을 확인.
3. **포모도로 중단 이월 & 중복 방지 검증:**
   - `1,440s`(24분) 진행 후 세션 중단 → 재시작 후 `60s` 추가 시 `25m` 마일스톤이 정확히 1회만 지급되고, 동일 날짜 내 재도달 시 중복 지급되지 않음을 확인.
4. **`GameEventBus` 전 훅 & 일일 캡·천장 검증:**
   - `expedition.completed` 3회 발행 시 최소 1장 이상 `standard` 티켓 보장(3회차 천장) 확인.
   - `cairn.daily_settled` (90돌 완공), `micro_event.resolved`, `outlook.meeting_finished`, `alarm.acknowledged`, `cleaner.completed` 발행 시 일일 상한 초과 지급이 차단되고 `pet_world_state.json` ↔ `pet_ambient_save.json` 잔액이 일치함을 확인.
5. **무방해(Ghost/Focus) 모드 보호 검증:**
   - `ux.ghost_mode_changed(enabled=True)` 및 `ux.focus_mode_changed(enabled=True)` 상태에서 모든 보상 이벤트 발행 시 재화는 정상 증가하되, 말풍선/팝업 호출 횟수가 `0`임을 목(Mock) 객체로 검증.
