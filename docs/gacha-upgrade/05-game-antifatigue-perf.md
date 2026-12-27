# 05. 가챠 시스템 무처벌(Zero-Punishment) · 업무 무방해(Work-Safe) · 저자원 가드레일 설계서

> **담당:** `@game-5-antifatigue`  
> **기준선:** `docs/gacha-upgrade/00-codebase-context.md`, `docs/optimization-report.md` (v23 최종 통합 기준)  
> **목표:** 가챠 도입으로 인한 사용자 피로·죄책감·업무 방해·리소스 폭증을 원천 차단한다.

---

## 1. 기존 미니펫 모듈과의 연결 지점

### 1.1 모듈별 연동 아키텍처

| 기존 모듈 / 파일 | 핵심 심볼 · 메커니즘 | 가챠 가드레일 연결 지점 (Hook & Invariant) |
| :--- | :--- | :--- |
| **`ambient/coordinator.py`** | `MultiPetCoordinator.is_focus_active()`, `set_ghost_mode()`, `set_focus_mode()`, `_on_outlook_meeting_started()`, `_on_outlook_meeting_finished()`, `_on_vsync_frame_tick()` (`DwmVSyncClock`) | 가챠 연출·알림 실행 전 `coordinator.is_focus_active()`를 단일 진실 공급원(SSOT)으로 조회한다. 회의 시작(`auto_focus_during_meeting`) 또는 Ghost(`Alt+Shift+H`) 진입 시 진행 중인 가챠 VFX/스핀을 즉시 중단하고 보상만 백그라운드 적립한다. `DwmVSyncClock` 데시메이션(절전 4Hz/250ms, 정지 Idle 15Hz/66ms)을 가챠 스핀 중에도 깨지 않는다. |
| **`ambient/window_physics.py`** | `WindowPerchPhysicsController.is_fullscreen_hidden()`, `_apply_fullscreen_state()`, `_is_zen_or_ghost()` | `_fullscreen_hidden == True` 또는 화면 잠금(`_session_locked`) 상태에서는 가챠 토스트·말풍선·3D 연출을 100% 억제하고 `DeferredGachaNoticeQueue`에 보류한다. |
| **`main.py`** | `DesktopPetWindow.set_zen_mode()` (`Ctrl+Shift+Z`), `set_work_safe_mode()` (`Ctrl+Shift+W`), `set_render_suspended()`, `_hit_timer`, `_cursor_timer` | `zen_mode` / `work_safe_mode` 활성 시 `WS_EX_TRANSPARENT` 클릭 관통과 `window.setFocusCalmMode(true)`를 유지한다. **`main.py` `250KB` 예산(`249,321 B`) 준수**를 위해 가챠 무처벌/보류 큐 로직은 `gacha/` 독립 모듈로 분리하고 최소 훅만 연결한다. |
| **`index.html`** | `getPowerTier()`, `getTargetFrameIntervalMs()`, `scheduleNextRenderTick()`, `wakeRenderLoopIfSleeping()`, `disposeSceneObject()`, `userData.shared` | 가챠 3D 스핀 전용 플래그 `activeGachaSpin`을 `getPowerTier()`의 `'active'` 조건에 연결한다. 스핀 종료·리빌 창 닫힘·`renderSuspended`·`document.hidden` 즉시 `activeGachaSpin = false`로 복귀해 15 FPS(`ambient`) 또는 0 FPS(`suspended`)로 환원한다. |
| **`core/state.py`** | `AmbientCompanionState` (`pity_counter`, `zen_mode`, `work_safe_mode`, `unlocked_hats` 등) | 오프라인/미접속 시 `pity_counter` 및 보유 아이템·재화 감쇠 로직을 영구 배제한다. 펫 가출/사망/이탈 상태 머신 자체가 존재하지 않음을 불변식으로 고정한다. |
| **`game_event_bus.py`** | `GameEventBus.publish()`, `PetWorldStateStore.check_return_gift()` (`RETURN_GIFT_THRESHOLD_SEC = 4 * 3600`) | 미접속 복귀 시 페널티 대신 4시간 이상 경과 시 `return_gift.granted` 이벤트를 통해 긍정적 복귀 선물(티켓/골드/별조각)만 지급한다. |
| **`ui/components/popup_shell.py`** | `UnifiedPopupShell`, `FocusShieldState`, `FocusShieldPopover`, `WalletBridge`, `Qt.WindowType.WindowDoesNotAcceptFocus` | 가챠 리빌/상점 창은 `UnifiedPopupShell`을 상속해 `WindowDoesNotAcceptFocus`로 띄워 작업 중인 IDE/문서 창에서 키보드 포커스를 빼앗지 않는다. `FocusShieldPopover`의 1-클릭 DND 토글과 즉시 동기화한다. |
| **`ui/ambient_hub_drawer.py`** | `AmbientSanctuaryDrawer.open_near_pet()` | `AmbientSanctuaryDrawer.open_near_pet()` 호출 시에도 `FocusShieldState` 및 `WalletBridge`와 동기화하며, `zen_mode` 중에는 펫 본체 3D 뷰를 0 FPS로 유지한 채 비포커스 상태로만 열람을 허용한다. |

---

### 1.2 무처벌(Zero-Punishment) 4대 불변식

1. **`INV-ZP-01` (펫 이탈·소멸 영구 금지):** 미접속, 저활동, 가챠 미참여, 낮은 친밀도 어떤 사유로도 펫이 떠나거나 비활성화되지 않는다.
2. **`INV-ZP-02` (스탯·호감도·천장 감쇠 0%):** `pet_ambient_save.json` 및 `pet_world_state.json`의 친밀도, XP, `pity_epic`(`hard@15`)·`pity_leg`(`soft@40 +4.5% / hard@60`), 78종 도감(가챠 52종 + 물고기 12종 + 손님 14종) 진행도, `gold`, `gacha_tickets`, `star_shards`(중복 환급 `+1/+2/+4/+10/+25`), `blueprints`는 시간 경과에 따라 절대 감소하지 않는다.
3. **`INV-ZP-03` (스트릭 초기화 페널티 금지):** 출석·집중 보상은 연속 일수 끊김 시 0으로 초기화되는 스트릭 대신 **누적 마일스톤(Cumulative Milestone)** 방식을 사용한다. 하루를 쉬어도 기존 누적 진행도 및 8시간 업무 기준 일일 수급 목표(`450~520G + 상시 티켓 2~3장 + 픽업 0.5~1장`) 기대치는 100% 유지된다.
4. **`INV-ZP-04` (재화·티켓·스타터 배너 만료 금지):** 상시(`standard`), 픽업(`pickup`), 스타터(`starter`, `120G / 1,080G` 20회 내 `Epic 85% / Leg 15%`) `gacha_tickets` 및 천장 스택은 유효기간 없이 영구 이월된다. (단차 `150G`, 10연차 `1,350G Rare+ 확정`, 확정 상점 `5/10/20/45/100 star_shards` 가격·확률 역전 페널티 없음.)

---

### 1.3 업무 무방해 모드 통합 규칙 (우선순위 & 보류 큐)

모드 충돌 시 우선순위는 아래 순서를 따른다.
> **우선순위:** `Ghost Mode (Alt+Shift+H)` > `Fullscreen / Session Lock` > `Meeting Auto-Focus` > `Zen Mode (Ctrl+Shift+Z)` > `Work-Safe Mode (Ctrl+Shift+W)` > `Normal Ambient`

- **보류 알림 큐 (`DeferredGachaNoticeQueue`):** `coordinator.is_focus_active()` 또는 `perch_controller.is_fullscreen_hidden()`가 `True`인 동안 발생한 가챠 티켓 획득·천장 도달·무료 뽑기 충전 이벤트는 말풍선/토스트/사운드를 출력하지 않고 메모리 큐(최대 10건 병합)에 보관한다.
- **해제 시 단일 요약:** 집중/회의/풀스크린 모드가 해제되면 즉시 팝업을 띄우지 않고, 펫 말풍선 1줄 요약(`"🎁 집중하는 동안 뽑기 티켓 +2장 모였어요!"`) 또는 `AmbientHub` 배지 카운터로만 비침습 안내한다.
- **수동 가챠 진입 예외:** 사용자가 직접 쉼터 허브나 트레이 메뉴에서 가챠 버튼을 클릭한 경우, `work_safe_mode`는 유지하되 리빌 팝업(`UnifiedPopupShell`, `WindowDoesNotAcceptFocus`)만 1회 표시한다. 단, `Ghost Mode`와 `Fullscreen Hidden` 중에는 자동 팝업이 절대 열리지 않는다.

---

## 2. 수치 / 확률 표

### 2.1 무처벌(Zero-Punishment) & 피로도 방지 파라미터

| 항목 | 설계 수치 | 기존 대비 / 비고 |
| :--- | :---: | :--- |
| **미접속 스탯·친밀도 감쇠율** | **`0.0% / 일`** | 영구 보존 (`INV-ZP-02`) |
| **미접속 천장(`pity_epic`/`pity_leg`) 감쇠율** | **`0.0%`** | 배너 교체 시에도 `Epic hard@15`·`Leg soft@40/hard@60` 100% 이월 |
| **펫 이탈(Departure) 발생 조건** | **없음 (`False` 고정)** | 어떤 상태에서도 펫 이탈 불가 (`INV-ZP-01`) |
| **연속 출석 끊김 페널티** | **`0%` (초기화 없음)** | 누적 출석 일수 기반 마일스톤 채택 (`INV-ZP-03`) |
| **복귀 선물(Return Gift) 발동 임계** | **`>= 4시간 (14,400초)`** | `PetWorldStateStore.check_return_gift()` 기존 규격 유지 |
| **일일 가챠 피로도(스태미나) 상한** | **없음 (무제한 열람)** | 재화 보유 시 횟수 제한·확률 페널티 없음 |
| **보류 알림 큐 병합 상한** | **최대 `10건` → 해제 시 `1줄` 요약** | 다건 누적 시 스팸 방지 |

---

### 2.2 업무 무방해 모드별 가챠 동작 매트릭스

| 모드 (단축키 / 트리거) | 창 투명도 | 클릭 관통 | 펫/돌탑 3D FPS | 가챠 자동 알림 · 말풍선 | 가챠 3D 스핀 VFX | 포커스 탈취 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Normal Ambient** | `1.00` | OFF | 15 FPS (활성 60) | 허용 (말풍선 3.2s) | 허용 (스핀 2.2s 이내) | **금지** (`WindowDoesNotAcceptFocus`) |
| **Work-Safe (`Ctrl+Shift+W`)** | `0.78` | **ON** | 15 FPS (`FocusCalm`) | **억제** (보류 큐 적립) | **스킵/경량 카드만** (수동 클릭 시) | **금지** |
| **Zen (`Ctrl+Shift+Z` / 1-클릭 DND)** | `0.72` | **ON** | **0 FPS (절전)** | **억제** (보류 큐 적립) | **금지** (결과 텍스트만 즉시 표시) | **금지** |
| **Meeting Auto-Focus (Outlook 연동)** | `0.72` | **ON** | **0 FPS (절전)** | **억제** (보류 큐 적립) | **금지** | **금지** |
| **Fullscreen / Session Lock** | 숨김 (`hide`) | N/A | **0 FPS (완전 정지)** | **억제** (보류 큐 적립) | **금지** | **금지** |
| **Ghost (`Alt+Shift+H`)** | `0.25` | **ON** | **0 FPS (3뷰 정지)** | **완전 차단** | **완전 차단** | **금지** |

---

### 2.3 가챠 VFX / 3D 스핀 리소스 예산 상수표

| 가드레일 항목 | 상한 / 기준값 | 구현 규칙 |
| :--- | :---: | :--- |
| **가챠 스핀 중 CPU 증분 상한** | **`< +5.0%`** (전체 시스템 기준) | Python 추가 폴링 타이머 0개, JS 단일 활성 뷰만 60 FPS |
| **스핀 연출 최대 지속 시간** | **`<= 2,200 ms`** (10연차 포함) | 타임아웃 도달 시 강제 결과 확정 및 `activeGachaSpin = false` |
| **파티클 오브젝트 풀 크기** | **`24개` 고정 (`InstancedMesh`)** | 런타임 `new THREE.Mesh` 생성 0회, 풀 재사용 |
| **오라/스파크 텍스처 해상도** | **`<= 256 × 256 px`** | `userData.shared = true` 싱글턴 `CanvasTexture` 1회 생성 후 공유 |
| **캔버스 DPR 상한** | **`<= 1.25`** (`w > 600` 시 `1.0`) | `index.html` 기존 정책과 100% 일치 |
| **리빌 종료 후 0-FPS/15-FPS 복귀** | **`<= 100 ms` 이내** | 닫기 즉시 `cancelAnimationFrame` / 타이머 해제 |
| **연속 50회 가챠 후 JS Heap 누수** | **`<= +1.0 MB`** (목표 `0 MB`) | 일회성 지오메트리·머티리얼 즉시 `dispose()` |

---

## 3. 리소스(CPU/RAM/GPU) 영향

### 3.1 기준선 대비 가챠 스핀 증분 영향 (`docs/optimization-report.md` 실측 기반)

| 측정 지표 | v23 최적화 기준선 (현재) | 가챠 스핀/리빌 활성 시 (예산 상한) | 리빌 종료 후 복귀 상태 |
| :--- | :---: | :---: | :---: |
| **Idle(Ambient) 총 CPU %** | `14.12%` (Py `7.41%` / Web `6.71%`) | **`< 19.12%`** (**증분 `< +5.0%`**) | **`14.12%` 복원** |
| **Ghost Mode 총 CPU %** | `0.78%` (Py `0.71%` / Web `0.06%`) | **`0.78%` 불변** (가챠 VFX 차단) | **`0.78%` 유지** |
| **Fullscreen Hidden Web CPU** | `0.00%` (0 FPS / 0 Hz) | **`0.00%` 불변** (가챠 VFX 차단) | **`0.00%` 유지** |
| **총 JS Heap (단일 렌더러)** | `22.03 MB` | **`< 30.0 MB`** (풀링 + 공유 텍스처) | **`~22.03 MB` 복원** (누수 `<= 1.0 MB`) |
| **WebGL 추가 드로우콜** | 기본 씬 드로우콜 | **`+4 ~ +12 calls`** (`InstancedMesh` 1콜) | **`+0 calls`** (풀 가시성 `visible=false`) |
| **Python 메인 스레드 웨이크업** | Idle `61.7 Hz` / Ghost `10.0 Hz` | **추가 타이머 `0 Hz`** (이벤트 기반 완료) | **변동 없음** |

### 3.2 제로 메모리 누수(0-Leak) 및 즉시 해제 라이프사이클

1. **오브젝트 풀링 (`GachaVfxPool`):**
   - 스핀 시작 시 새로운 `BufferGeometry`나 `MeshStandardMaterial`을 할당하지 않고, 초기화 시 사전 확보한 `24`개 인스턴스 버퍼(`InstancedMesh`)와 `1`개의 256×256 공유 글로우 `CanvasTexture`(`userData.shared = true`)만 재사용한다.
   - 희귀도별 색상(`RARITY_META_V2`: `Common #F8FAFC`, `Uncommon #38BDF8`, `Rare #A78BFA`, `Epic #F59E0B`, `Legendary #FBBF24`)은 머티리얼 재생성 없이 `setColorAt()` 및 유니폼 `uGlowColor.value.setHex()` 갱신으로 처리한다.
2. **리빌 창 닫힘 / 모드 전환 즉시 해제 (`disposeGachaRevealResources()`):**
   - 사용자가 리빌 결과를 닫거나, `zen_mode` / `ghost_mode_active` / `_fullscreen_hidden` / `document.hidden`이 `True`가 되는 즉시 아래 순서를 1프레임 내 실행한다.
     1. 가챠 스핀 전용 `QTimer` 및 JS `setTimeout` / `requestAnimationFrame` 즉시 `stop()` · `clearTimeout()` · `cancelAnimationFrame()`.
     2. 임시 생성된 등급 배지/카드 텍스처 또는 일회성 지오메트리가 있다면 `userData.shared !== true` 확인 후 즉시 `.dispose()`.
     3. `GachaVfxPool` 인스턴스 `visible = false` 및 `activeGachaSpin = false` 설정.
     4. `scheduleNextRenderTick()` 호출 → `zen`/`ghost`/`hidden`이면 **0 FPS (`0 Hz`)** 즉시 정지, `normal`이면 **15 FPS**(`ambient`) 즉시 복귀.
3. **WebGL 컨텍스트 보호:**
   - `preserveDrawingBuffer: false`, `stencil: false`, `DPR <= 1.25` 규격을 가챠 리빌 중에도 절대 변경하지 않는다.

---

## 4. 검증 테스트 기준

신규 가챠 시스템 구현 완료 후 아래 검증 시나리오(가칭 `verify_gacha_antifatigue_perf.py` 및 통합 벤치마크)를 **100% PASS**해야 배포 가능하다.

| 테스트 ID | 검증 영역 | 테스트 시나리오 (입력 조건) | PASS 판정 기준 (정량/정성) |
| :--- | :--- | :--- | :--- |
| **`TC-AF-01`** | **무처벌 불변식** | `pet_ambient_save.json`, `pet_world_state.json`의 타임스탬프를 `+30일(2,592,000초)` 오프라인 경과로 모의 로드 | 1. 펫 이탈/삭제 플래그 `False`<br>2. 친밀도·XP·`pity_epic`/`pity_leg`·`gold`·`gacha_tickets`·`star_shards`·78종 도감 감소량 `0`<br>3. `check_return_gift()` 정상 트리거(1회 지급) |
| **`TC-AF-02`** | **스트릭 무페널티** | 3일 활동 후 2일 미접속, 6일차 재접속 시뮬레이션 | 누적 출석 카운터가 `0`으로 초기화되지 않고 `3 → 4`로 이어지며 페널티 메시지 `0건` |
| **`TC-AF-03`** | **`main.py` 예산 격리** | 가챠 무처벌·보류 큐·가드레일 모듈 구현 후 파일 크기 검증 | `main.py` 크기 `< 250,000 B` 유지 (`gacha/` 독립 모듈 분리 확인) |
| **`TC-WS-01`** | **Work-Safe / Zen / Ghost 억제** | `zen_mode=True`, `work_safe_mode=True`, `ghost_mode_active=True` 각각 활성 상태에서 가챠 티켓 획득 및 천장 도달 이벤트 `5회` 발행 | 1. 강제 팝업·말풍선 노출 `0회`<br>2. `DeferredGachaNoticeQueue`에 병합 적립 확인<br>3. Ghost/Zen 상태 3뷰 WebGL `0.0 FPS / 0 Hz` 유지 |
| **`TC-WS-02`** | **Fullscreen / Meeting 자동 정지** | 가챠 스핀 진행 중(`activeGachaSpin=True`) `outlook.meeting_started` 또는 `_apply_fullscreen_state(True)` 트리거 | 1. `100ms` 이내 스핀 애니메이션 중단 및 `0 FPS` 전환<br>2. 획득 아이템은 정상 저장(`save()` 완료)<br>3. 포커스 탈취(`QApplication.activeWindow()` 변경) `0회` |
| **`TC-WS-03`** | **비포커스 창 규격** | Normal 상태에서 수동 가챠 리빌 팝업 오픈 | 팝업 `windowFlags()`에 `WindowDoesNotAcceptFocus` 포함 확인 및 타 앱 포커스 유지 |
| **`TC-PF-01`** | **CPU 증분 예산** | 12논리코어 기준 Idle(`14.12%`) 상태에서 가챠 3D 스핀 연속 실행 중 프로파일링 | 1. 가챠 스핀 중 총 CPU 증분 `< +5.0%`<br>2. Python 추가 폴링 타이머 `0개` 증가 |
| **`TC-PF-02`** | **메모리 누수 0건** | 가챠 스핀 + 리빌 열기/닫기 `50회` 연속 반복 후 GC 강제 실행(`gc.collect()` / V8 heap snapshot) | 1. 시작 전 대비 JS Heap 잔여 증가량 `<= +1.0 MB`<br>2. `renderer.info.memory.geometries` 및 `textures` 증가량 `0` |
| **`TC-PF-03`** | **0-FPS / 15-FPS 즉시 복귀** | 가챠 리빌 창 닫기 직후 `1,000ms` 동안 Chromium rAF 호출 횟수 계측 | 1. Normal 복귀 시 `11~18 Hz` (15 FPS 대역) 복원<br>2. Zen/Ghost/Hidden 복귀 시 `0 calls / 0 frames` (완전 `0 Hz`) 확인 |
