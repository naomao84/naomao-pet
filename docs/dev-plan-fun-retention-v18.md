# 개발계획서: `naomao-pet` 흥미·재미성 및 장기 리텐션 고도화 (`v18`)

## 1. 요구사항 및 완료 기준 (Requirements)

- [x] **REQ-01**: 집중 보물 캡슐(`Focus Capsule`) & `Gold` 순환 상점 및 4단 희귀도 수집품 확장
  - 완료 조건:
    1. `core/state.py`의 `PET_HAT_CATALOG`를 14종(`none` + 착용 모자 13종), `CAMP_PROP_CATALOG`를 8종으로 확장하고 각 항목에 4단계 희귀도(`Common`, `Rare`, `Epic`, `Legendary`)를 부여한다.
    2. 활성 작업 누적 30분(`1800s`)마다 `capsules_available`을 `+1` 지급하고, `Gold` 상점에서 `150G`를 실제로 차감(`gold -= 150`)하여 캡슐을 구매·개봉(`buy_and_open_capsule` / `open_focus_capsule`)할 수 있게 구현한다.
    3. 캡슐 개봉 시 희귀도 가중 추첨 및 천장(`pity_counter >= 5` 미보유 `Rare+` 보장, `>= 10` 미보유 `Epic/Legendary` 보장)을 적용하고, 중복 획득 시 등급별 `shiny_shard`(`+1~+3`)로 분해한다.
    4. `craft_random_unlock(shard_cost=3)`에서 `shiny_shard < 3`일 때 무료 제작을 차단(`False` 반환)하고 `3`개 이상일 때만 차감 후 미보유 아이템을 확정 연성한다.
  - 검수 결과: `PASS`

- [x] **REQ-02**: 조건부 14종 방문객 미끼 퍼즐(Neko Atsume식) & 실루엣 도감·인사 교감
  - 완료 조건:
    1. `VISITOR_GLB_CATALOG` 14종 전체에 `rarity`, `fav_prop`(선호 캠프 소품), `hint`(출몰 단서 문구)를 부여한다.
    2. 무료 무제한 초대 버튼 대신 `80G`를 차감(`gold -= 80`)하는 특식 간식 미끼 배치(`place_visitor_treat`)를 구현하여, 현재 배치된 `active_props`·시간대·타이핑 CPM과 일치하는 손님의 방문 가중치를 대폭 높인다(기존 `invite_visitor(glb_file)` 직접 지정 호출 하위 호환 유지).
    3. `ui/ambient_hub_drawer.py` 방문자 도감 탭에서 미방문 손님은 `❓ ???` 실루엣과 `hint` 단서만 표시하고, 방문 손님은 이름·희귀도·방문 횟수·선물을 표시한다.
    4. 방문 중인 손님과 교감하는 `greet_current_visitor()`를 구현해 방문당 1회 친밀도 기록 및 `+1 shiny_shard`, `+25G` 보상을 지급한다.
  - 검수 결과: `PASS`

- [x] **REQ-03**: 돌탑(`Workday Cairn`) 누적 완공 기반 5단계 미니 정원 영구 진화 & 희귀 원석 반영
  - 완료 조건:
    1. `workday_cairn.py`의 `WorkdayCairnState`에 영구 누적 완공 수 `total_completions`를 저장·유지하고(`garden_stage` 0~5 계산: `1, 3, 7, 14, 30`회 기준), 일일 리셋 시에도 정원 단계가 초기화되지 않는다.
    2. `WorkdayCairnWidget.paintEvent`에서 `garden_stage`에 따라 돌탑 주변에 1단계(이끼 받침), 2단계(들꽃), 3단계(반딧불 미니 석등), 4단계(미니 분재), 5단계(황금 풍경)를 프로시저럴 렌더링한다.
    3. 해금된 `unlocked_rare_stones` 원석 색상이 돌탑 적층 팔레트에 실제로 혼합 반영된다.
  - 검수 결과: `PASS`

- [x] **REQ-04**: 15초 마이크로 놀이의 원클릭 물리 개입(`Micro-Agency`) 및 최고 기록 경신
  - 완료 조건:
    1. `ambient/micro_toys.py`의 `MicroToyDirector`에 실행 중 사용자 개입 메서드 `interact_active_toy(global_pos=None)` 및 세션 스코어/최고 기록(`toy_records` in `AmbientCompanionState`)을 구현한다.
    2. `toy_fetch_ball` 실행 중 바탕화면 클릭/투척 또는 액션 칩 클릭 시 공이 새 위치로 튀어가며 펫이 달려가 물어오는 캐치 카운트가 증가한다.
    3. `toy_dash_challenge` 및 `toy_paper_plane` 실행 중 응원/바람 불어주기 개입 시 속도/비행 부스트가 발동하고 최고 기록 경신 시 보너스(`+1 shiny_shard` 또는 `+25G`)를 지급한다. 자율 상태 머신(`_decide_next_autonomous_state`) 자동 호출 금지 원칙은 그대로 유지한다.
  - 검수 결과: `PASS`

- [x] **REQ-05**: 영구 기억 노트(`pet_memory.json`) & 일일 아침 출근 꾸러미(`Morning Parcel`)
  - 완료 조건:
    1. `services/pet_memory.py`(`PetMemoryStore`)를 신설해 사용자 채팅에서 호칭·선호 음료/음식·관심 키워드·최근 대화 요약을 로컬 `pet_memory.json`(최대 10개 핵심 메모, `.gitignore` 등록)에 영구 저장·로드한다.
    2. `main.py`의 LLM 프롬프트 및 로컬 스마트 응답에 `PetMemoryStore.build_prompt_context()`를 주입하여 재실행 후에도 사용자 맥락을 기억한다.
    3. 하루 1회 수령 가능한 아침 출근 꾸러미(`claim_morning_parcel()`)를 구현해 랜덤 `Gold(45~95G)` + `shiny_shard +1` + 집중 캡슐 게이지(`+300s`) 및 기억 기반 인사말을 제공한다.
  - 검수 결과: `PASS`

- [x] **REQ-06**: 3D 프로시저럴 메시 확장 및 아키텍처·저부하 가드레일 유지
  - 완료 조건:
    1. `index.html`의 `buildHatMesh` 및 `buildCampPropMesh`가 확장된 13종 모자·8종 캠프 소품을 모두 렌더링하며 교체 시 `disposeSceneObject()`로 GPU 리소스를 누수 없이 해제한다.
    2. `main.py` 파일 크기 `< 250,000` bytes 유지 및 `pet_config.json` 기존 라이브 자격증명 비훼손을 보장한다.
  - 검수 결과: `PASS`

- [x] **REQ-07**: `verify_v18_fun_retention.py` 검증·기존 회귀 통과·Graphify 최신화·EXE 빌드
  - 완료 조건:
    1. 신규 `verify_v18_fun_retention.py`가 `REQ-01`~`REQ-06` 전체 시나리오를 검증하여 종료코드 `0`(`ALL PASSED`)으로 통과한다.
    2. 기존 `verify_v14`, `verify_v15`, `verify_v16`, `verify_v17` 회귀 스크립트가 모두 종료코드 `0`으로 통과한다.
    3. `graphify update .` 실행 및 `dist/Minipet.exe` 단일 실행 파일 재빌드·스모크 검증을 완료한다.
  - 검수 결과: `PASS`

---

## 2. 단계별 구현 계획 (Implementation Steps)

- [x] **STEP-01**: `core/state.py` 수집 카탈로그·캡슐/천장/상점 경제·아침 꾸러미 구현 (연관: `REQ-01`, `REQ-02`, `REQ-04`, `REQ-05`)
  - 대상 파일: `core/state.py`, `.gitignore`
  - 작업 내용: 14종 모자·8종 소품·14종 방문객 메타데이터 확장, 30분 집중 캡슐 누적·천장 추첨·`150G` 상점 구매·`80G` 간식 미끼·`3조각` 확정 공방 연성·`claim_morning_parcel()`·`toy_records` 구현, `pet_memory.json` `.gitignore` 추가.
  - 검증 방법: 단위 상태 메서드 호출로 골드 차감·천장 보장·조각 부족 차단 확인.

- [x] **STEP-02**: `services/pet_memory.py` 및 `ambient/visitor_ecosystem.py` 고도화 (연관: `REQ-02`, `REQ-05`)
  - 대상 파일: `services/pet_memory.py`, `services/__init__.py`, `ambient/visitor_ecosystem.py`
  - 작업 내용: `PetMemoryStore` 로컬 영구 기억 추출·프롬프트 주입기 구현, `place_treat_and_attract()`(`80G` 미끼 + 배치 소품/시간대/CPM 가중 매칭) 및 `greet_current_visitor()` 구현.
  - 검증 방법: 기억 저장/재로드 및 방문객 가중 추첨·인사 보상 확인.

- [x] **STEP-03**: `workday_cairn.py` 5단계 미니 정원 진화 및 `ambient/micro_toys.py` 물리 개입 구현 (연관: `REQ-03`, `REQ-04`)
  - 대상 파일: `workday_cairn.py`, `ambient/micro_toys.py`
  - 작업 내용: `total_completions` 영구 보존 및 `garden_stage`(0~5) 프로시저럴 정원(이끼·들꽃·석등·분재·황금풍경) 렌더링 + 해금 희귀석 팔레트 반영, `interact_active_toy()`(공 재투척 캐치·스프린트/종이비행기 부스트·최고 기록 보상) 구현.
  - 검증 방법: 정원 단계 계산/렌더링 및 놀이 개입 시 스코어·기록 갱신 확인.

- [x] **STEP-04**: `index.html` 13종 모자·8종 소품 3D 메시 확장 (연관: `REQ-01`, `REQ-06`)
  - 대상 파일: `index.html`
  - 작업 내용: 신규 모자 8종(`star_antenna`, `flower_wreath`, `cat_ears`, `chef_toque`, `astronaut_visor`, `aurora_halo`, `dragon_horns`, `sakura_hairpin`) 및 신규 소품 4종(`mini_bonsai`, `star_telescope`, `music_box`, `golden_fountain`) 프로시저럴 3D 메시 추가 및 `disposeSceneObject()` 연동.
  - 검증 방법: WebGL 착용/배치 전환 후 JS 에러 0건 및 `disposedResourceCount` 증가 확인.

- [x] **STEP-05**: `ui/ambient_hub_drawer.py`, `radial_menu.py`, `main.py` UI·대화·이벤트 통합 연결 (연관: `REQ-01`~`REQ-06`)
  - 대상 파일: `ui/ambient_hub_drawer.py`, `radial_menu.py`, `main.py`
  - 작업 내용: 쉼터 드로어에 캡슐 개봉/`150G` 상점 구매/아침 꾸러미 버튼, 실루엣 도감(`❓ ???` + 단서) + `80G` 특식 미끼 + 손님 인사 버튼, 공방 `3조각` 표시 및 놀이 부스트 연결; `main.py`에 `PetMemoryStore`, 아침 꾸러미, 말풍선 칩(`reply_open_capsule`, `reply_morning_parcel`, `reply_greet_visitor`, `reply_toy_boost`), 캐치볼 클릭 연동 추가 (`main.py` `< 250KB` 유지).
  - 검증 방법: `py_compile` 및 `(Get-Item main.py).Length -lt 250000` 확인.

- [x] **STEP-06**: `verify_v18_fun_retention.py` 작성, `v14`~`v18` 전체 검증, `graphify update .` 실행 (연관: `REQ-07`)
  - 대상 파일: `verify_v18_fun_retention.py`, `graphify-out/graph.json`
  - 작업 내용: `REQ-01`~`REQ-06` 자동 검증 스크립트 작성 및 `v14`~`v18` 순차 통과, 코드 그래프 갱신.
  - 검증 방법: 5개 검증 스크립트 모두 종료코드 `0` 확인.

- [x] **STEP-07**: 독립 검수 에이전트(`plan-verifier`) PASS 게이트 통과 및 `dist/Minipet.exe` 빌드 마감 (연관: `REQ-07`)
  - 대상 파일: `docs/dev-plan-fun-retention-v18.md`, `dist/Minipet.exe`
  - 작업 내용: `plan-verifier` 호출 -> `FINAL_DECISION: PASS` 획득 -> 계획서 최종 마감 -> PyInstaller 단일 EXE 빌드 및 스모크 검증.
  - 검증 방법: `FINAL_DECISION: PASS` 및 `dist/Minipet.exe` 정상 생존 확인.

---

## 3. 검수 이력 (Verification Log)
- Round 1: `FAIL` (`REQ-02` `place_visitor_treat` 정식 명칭 누락, `REQ-05` `_on_user_chat_submitted` 조기 반환 시 기억 누락 및 `generate_smart_chat_reply` 로컬 응답 기억 미반영, `REQ-06` `buildCampPropMesh` 함수 분리 누락) -> `core/state.py`, `ambient/visitor_ecosystem.py`, `main.py`, `pet_interactive_ai.py`, `index.html`, `verify_v18_fun_retention.py` 수정 완료
- Round 2: `PASS` (`plan-verifier` 독립 재검수 `REQ-01`~`REQ-07` 전 항목 통과, `verify_v18` 및 `verify_v14`~`v17` 모두 종료코드 `0`, `graphify-out/graph.json` 및 `dist/Minipet.exe` 최신 빌드 검증 완료 -> `FINAL_DECISION: PASS`)
