# 개발계획서: `naomao-pet` 디펜스 폐기 및 3D 앰비언트 컴패니언 고도화 (`v17`)

## 1. 요구사항 및 완료 기준 (Requirements)

- [x] **REQ-01**: 디펜스·RPG 전면 폐기 및 패키징 경량화
  - 완료 조건: `world_rpg_defense.js`, `rpg_world_hub.py`, `office_defense_enemies.js`, `office_defense_towers.js` 및 `assets/enemies/`(37개 GLB), `assets/weapons/`(9개 GLB) 완전 삭제. `Minipet.spec`, `build_exe.bat`에서 해당 항목 제거. `main.py`, `index.html`, `radial_menu.py`, `chat_window.py`, `workday_cairn.py`, `pet_interactive_ai.py`에서 디펜스/스커미시/웨이브/무기/포탑/아레나 분기 제거.
  - 검수 결과: `PASS`

- [x] **REQ-02**: `core/`, `ui/`, `services/`, `ambient/` 패키지 분리 및 `main.py` 경량화
  - 완료 조건: `core/`, `ui/`, `services/`, `ambient/` 패키지(`__init__.py` 포함)로 모듈 분리 후 `main.py` 크기 `< 250KB` 달성(기존 437KB). `main.py`에서 기존 공개 심볼(`LocalAssetServer`, `AmbientCompanionState`, `RPGWorldState`, `FloatingChatWindow`, `DesktopPetWindow`, `MultiPetCoordinator`, `PetState`, `PetPreferences`, `GlobalTypingTracker`, `load_app_fonts`, `APP_DIR`, `BUNDLE_DIR`, `DATA_DIR`)을 재노출하여 하위 호환성 유지.
  - 검수 결과: `PASS`

- [x] **REQ-03**: 업무 리듬 무자각 게임화 (Workday Cairn + 타이핑·클릭 에너지 루프)
  - 완료 조건: 로컬 전용 프라이버시 안전 입력 카운터(`GlobalTypingTracker`)가 키보드·마우스 클릭 상승 엣지(내용/좌표 비저장)를 집계해 `WorkdayCairnManager` 돌 채굴 주기를 가속하고 미세한 3D 반응 유발. 집중 마일스톤(`25분`, `50분`, `120분`) 및 메일/청소 완료 시 희귀 돌(`crystal_quartz`, `moss_agate`, `golden_pebble`, `starlight_opal`, `rose_riverstone`) 및 모자/캠프 소품 해금. 미사용/휴식 시 네거티브 페널티(돌탑 붕괴/연속성 초기화/무드 하락) 0건.
  - 검수 결과: `PASS`

- [x] **REQ-04**: 살아있는 3D 데스크톱 물리·창 지형화
  - 완료 조건: `ambient/window_physics.py`를 통해 최대화되지 않은 활성 창 상단 테두리에 펫 퍼칭(`PetState.PERCHING`), 창 드래그 시 실시간 추종 및 균형 모션, 창 최소화/닫기/최대화 시 `PetState.FALLING` -> `DropLand` 탄성 낙하 복귀. 기존 드래그/쓰다듬기 유지. 타이핑 중 활성 캐럿/포커스 영역 근접 시 화면 가장자리로 부드럽게 비켜 앉기 동작.
  - 검수 결과: `PASS`

- [x] **REQ-05**: 유휴 자동 탐험 & 14종 GLB 동료 방문 생태계
  - 완료 조건: `solo_play.js`에 `idle_dig`(수상한 상자, 잃어버린 쪽지, 반짝이는 조각) 추가. `ambient/visitor_ecosystem.py` + `index.html`(`spawnVisitorGLB`/`dismissVisitorGLB`)로 `assets/models/` 내 14종 GLB 전체(`Fox.glb`, `Duck.glb`, `Flamingo.glb`, `Parrot.glb`, `Stork.glb`, `Horse.glb`, `RobotExpressive.glb`, `CesiumMan.glb`, `Michelle.glb`, `Soldier.glb`, `Xbot.glb`, `RiggedFigure.glb`, `BrainStem.glb`, `DamagedHelmet.glb`) 등록, 간식/캠프 소품 배치 시 방문·인사·선물·도감(`visitor_codex`) 기록 및 퇴장 시 GPU 리소스 해제.
  - 검수 결과: `PASS`

- [x] **REQ-06**: 오피스 기능 3D 연기형 엔터테인먼트화
  - 완료 조건: `services/office_theater.py` 구현: (1) Outlook 메일 도착 시 종이비행기/편지 전달 3D 연기 + 절제된 말풍선 + 보상, `alarm_service.py` 10분 전 예고 시그널 수신 시 응원 깃발(`meeting_flag`) 연기; (2) `system_cleaner.py` PC 정리 완료 시 확보된 MB 비례 `DustBunnyWidget` 생성 및 펫 청소/먹기 보상 이벤트; (3) 채팅창이 닫혀 있어도 점심/퇴근 30분 전/2시간 연속 타이핑/심야 시간대 맥락형 1줄 위트 말풍선 제공.
  - 검수 결과: `PASS`

- [x] **REQ-07**: 온디맨드 15~30초 마이크로 놀이
  - 완료 조건: `ambient/micro_toys.py`에 4종 경량 놀이(`toy_fetch_ball`, `toy_paper_plane`, `toy_craft_prop`, `toy_dash_challenge`) 구현. 자율 상태 머신(`_decide_next_autonomous_state`)에서는 절대 자동 호출되지 않으며 방사형 메뉴, 쉼터 드로어, 알람 휴식 제안에서만 수동 실행.
  - 검수 결과: `PASS`

- [x] **REQ-08**: 적응형 3단 절전 렌더링 & GPU 메모리 누수/Overdraw 방어선
  - 완료 조건: `index.html`에서 `WebGLRenderer` `powerPreference: 'low-power'` 적용. 3단 FPS 쓰로틀링(`active` 60fps / `ambient` ~26fps / `sleep` 4fps 정지 타이머) 및 `window.setRenderSuspended(true)` 시 `requestAnimationFrame` 완전 정지(0 FPS). 대용량 GLB 4종(`DamagedHelmet`, `Michelle`, `BrainStem`, `Xbot`) 초기 비로드·지연 로드 + 텍스처 1024px 상한 + 퇴장/교체 시 `disposeSceneObject()`(`geometry`/`material`/`texture.dispose()`) 호출 및 `window.getPerformanceDiagnostics()` 노출.
  - 검수 결과: `PASS`

- [x] **REQ-09**: 작업 방해 제로 UX 가드레일
  - 완료 조건: 원클릭 클릭 관통(`Ctrl+Shift+W`), 전체화면 자동 회피(`auto_hide_fullscreen`: Shell 창 제외 전체화면 감지 시 자동 숨김 + 0 FPS 절전 + 해제 시 복원), 집중/Zen 모드(`Ctrl+Shift+Z` + 메뉴/드로어/트레이: 화면 횡단·장난 차단, 우측 하단 돌탑 옆 조용한 대기·적층만 허용) 구현.
  - 검수 결과: `PASS`

- [x] **REQ-10**: 자동화 통합 검증 및 Graphify 최신화
  - 완료 조건: `verify_v14_interactive_pet.py`, `verify_v15_fonts_and_craft_ui.py`, `verify_v16_sports_and_coop.py` 회귀 통과 및 신규 `verify_v17_ambient_companion.py` (`REQ-01`~`REQ-09` 검증) 종료코드 `0` 통과. `graphify update .` 실행 완료.
  - 검수 결과: `PASS`

---

## 2. 단계별 구현 계획 (Implementation Steps)

- [x] **STEP-01**: 디펜스·RPG 파일/GLB 삭제 및 빌드 설정 정리 (연관: `REQ-01`)
  - 대상 파일: `world_rpg_defense.js`, `rpg_world_hub.py`, `office_defense_enemies.js`, `office_defense_towers.js`, `assets/enemies/`, `assets/weapons/`, `Minipet.spec`, `build_exe.bat`, `.gitignore`
  - 작업 내용: 디펜스 JS/PY 4개 및 46개 GLB 삭제, 패키징 목록 정리, `pet_ambient_save.json` `.gitignore` 추가.
  - 검증 방법: 파일 부재 확인 및 `Select-String` 잔존 참조 점검.

- [x] **STEP-02**: `core/` 패키지 구축 (`state.py`, `runtime.py`, `win32_desktop.py`) (연관: `REQ-02`, `REQ-03`, `REQ-09`)
  - 대상 파일: `core/__init__.py`, `core/state.py`, `core/runtime.py`, `core/win32_desktop.py`
  - 작업 내용: `PetState`, `PetPreferences`, `AmbientCompanionState`(`RPGWorldState` 별칭 포함), `LocalAssetServer`, `GlobalTypingTracker`(키+클릭 상승 엣지), Win32 전체화면·창 프레임·캐럿 검사 함수 분리 구현.
  - 검증 방법: Python 임포트 및 상태 단위 테스트.

- [x] **STEP-03**: `services/` 및 `ui/` 패키지 구축 (연관: `REQ-02`, `REQ-06`, `REQ-07`)
  - 대상 파일: `services/__init__.py`, `services/llm_client.py`, `services/office_theater.py`, `alarm_service.py`, `ui/__init__.py`, `ui/overlays.py`, `ui/ambient_hub_drawer.py`
  - 작업 내용: LLM 클라이언트, 오피스 3D 연기 디렉터, `alarm_service.py` 10분 전 예고 시그널, 오버레이 위젯(`DustBunnyWidget` 포함), `AmbientSanctuaryDrawer` 3탭 UI 구현.
  - 검증 방법: 모듈 임포트 및 UI 인스턴스/시그널 동작 점검.

- [x] **STEP-04**: `ambient/` 패키지 구축 및 `workday_cairn.py` 정비 (연관: `REQ-03`, `REQ-04`, `REQ-05`, `REQ-07`, `REQ-09`)
  - 대상 파일: `ambient/__init__.py`, `ambient/cairn_loop.py`, `ambient/window_physics.py`, `ambient/visitor_ecosystem.py`, `ambient/micro_toys.py`, `ambient/coordinator.py`, `workday_cairn.py`
  - 작업 내용: 돌탑-입력 리듬 브리지, 창 상단 퍼칭/낙하/캐럿 회피/전체화면 자동 숨김/Zen 모드 컨트롤러, 14종 GLB 방문객 매니저, 4종 15초 마이크로 놀이, `MultiPetCoordinator` 분리, `workday_cairn.py` 무페널티 및 아레나 참조 제거.
  - 검증 방법: 각 매니저 클래스 상태 전이 및 연동 점검.

- [x] **STEP-05**: `index.html` & `solo_play.js` 업그레이드 (연관: `REQ-01`, `REQ-05`, `REQ-06`, `REQ-07`, `REQ-08`)
  - 대상 파일: `index.html`, `solo_play.js`
  - 작업 내용: `world_rpg_defense.js` 로더 및 전투 API 제거, `powerPreference: 'low-power'`, 3단 절전 루프 + `setRenderSuspended(bool)` 0 FPS 정지, `disposeSceneObject()` 및 1024px 텍스처 상한, 모자/캠프 소품/14종 GLB 방문객 로더, `idle_dig`/`meeting_flag`/`craft_prop` 솔로 액션 추가.
  - 검증 방법: `QWebEngineView` 실행 후 `window.getPerformanceDiagnostics()` 및 JS 오류 0건 확인.

- [x] **STEP-06**: `main.py`, `radial_menu.py`, `chat_window.py`, `pet_interactive_ai.py` 통합 연결 및 경량화 (연관: `REQ-01`~`REQ-09`)
  - 대상 파일: `main.py`, `radial_menu.py`, `chat_window.py`, `pet_interactive_ai.py`
  - 작업 내용: 추출된 클래스 제거 및 재노출로 `main.py` `< 250KB` 달성, 디펜스 메뉴/키/대화 분기 제거, Zen/Perch/MicroToy/OfficeTheater/Visitor 연결.
  - 검증 방법: `main.py` 바이트 크기 확인 및 전체 통합 부팅 테스트.

- [x] **STEP-07**: `verify_v17_ambient_companion.py` 작성 및 전체 회귀/신규 검증 + Graphify 갱신 (연관: `REQ-10`)
  - 대상 파일: `verify_v17_ambient_companion.py`, `graphify-out/graph.json`
  - 작업 내용: `REQ-01`~`REQ-09` 검증 스크립트 작성 후 `verify_v14`, `verify_v15`, `verify_v16`, `verify_v17` 순차 실행 및 `graphify update .` 실행.
  - 검증 방법: 4개 검증 스크립트 모두 exit code 0 및 `PASSED` 확인.

- [x] **STEP-08**: 독립 검수 서브에이전트(`plan-verifier`) PASS 게이트 통과 및 계획서 마감 (연관: `REQ-10`)
  - 대상 파일: `docs/dev-plan-ambient-pet-v17.md`
  - 작업 내용: `plan-verifier` 호출 -> `FINAL_DECISION: PASS` 확인 후 체크박스 및 검수 로그 최종 갱신.
  - 검증 방법: `plan-verifier` 최종 출력 `FINAL_DECISION: PASS` 확인.

---

## 3. 검수 이력 (Verification Log)
- Round 1: `FAIL` (`REQ-03` `WorkdayCairnState.load()` 연속성 초기화 및 `date` 테스트 속성 오타, `REQ-09` Zen 모드 중 돌탑 횡단 채굴 차단 누락) -> `workday_cairn.py`, `main.py`, `index.html`, `verify_v17_ambient_companion.py` 수정 완료
- Round 2: `PASS` (`plan-verifier` 독립 검수 `REQ-01`~`REQ-10` 전체 통과, `FINAL_DECISION: PASS`)
