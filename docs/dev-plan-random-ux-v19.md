# 개발계획서: 전 기능 비반복 랜덤 스케줄링·주기 완화 및 직관적 사용자 UX 개편 (`v19`)

## 1. 요구사항 및 완료 기준 (Requirements)

- [x] **REQ-01**: 듀얼 펫 교감·미니게임의 고정 순서(`% 15`) 폐지 및 전 항목 비반복 셔플 덱(Shuffle Bag) 적용
  - 완료 조건:
    1. `ambient/coordinator.py`의 고정 순환 인덱스(`self._interaction_cycle % 15`)를 완전히 제거하고, 스포츠 5종(`DUAL_SPORTS_CATALOG` 전체)·협동 취미 6종(`COOP_HOBBY_CATALOG` 전체)·경주·술래잡기·박치기·까꿍·폴더패스·낮잠깨우기·듀엣댄스·수다·인사·간식나누기·동반산책(총 22종) 전체를 아우르는 **비반복 셔플 덱(`_pop_next_social_action`)**으로 교체한다.
    2. 한 사이클 내 동일 교감 액션이 연속·중복 실행되지 않으며, 덱 소진 시 재셔플 시에도 직전 마지막 항목과 첫 항목이 겹치지 않도록 보장한다.
  - 검수 결과: `PASS`

- [x] **REQ-02**: 단독 자율 행동·32종 취미·특수 액션·방문객의 고른 랜덤 분포(비반복 이력 큐) 적용
  - 완료 조건:
    1. `main.py`의 `DesktopPetWindow`에 단독 취미 32종(`SOLO_ACTIONS_INFO` 중 자동 실행 가능 32종 전체) 셔플 덱(`_pop_next_solo_action`)과 특수 액션 비반복 이력(`_recent_special_actions`, 최근 6개 제외), 기본 모션 비반복 이력(`_recent_playful_motions`, 최근 3개 제외)을 도입한다.
    2. `_decide_next_autonomous_state()`에서 단일 `roll` 변수 재사용 편향을 제거하고 독립 확률 분기로 산책·휴식·32종 취미·특수 액션·대화 말풍선이 고르게 선택되게 한다.
    3. `ambient/visitor_ecosystem.py`의 `_select_weighted_visitor()`에 최근 방문 손님 이력(`_recent_visitors`, 최근 5명 가중치 감쇠)을 적용해 특정 손님만 반복 방문하는 현상을 방지한다.
  - 검수 결과: `PASS`

- [x] **REQ-03**: 전 영역 반복 주기 대폭 완화 및 비정형 랜덤 시간 간격(Jitter) 적용
  - 완료 조건:
    1. `main.py` 자율 의사결정 간격(`_schedule_next_decision`)을 기존 `25~62s`에서 보통 기준 `65~165s`(자주 `32~78s`, 가끔 `160~340s`)로 늦추고, 두 펫의 초기 시작 타이머를 서로 어긋나게(stagger) 배치한다. 특수 액션 쿨타임(`_roll_next_special_cooldown`)도 보통 기준 `210~480s`로 늦춘다.
    2. 마우스 근접/이동 반응 말풍선(`cursor_hover`, `cursor_meet`, `cursor_fast`, `evasion`, 무입력 낮잠) 쿨타임을 기존 `16~24s`에서 `150~360s`(낮잠 `360~600s`) 랜덤 범위로 대폭 늦춰 말풍선 도배를 차단한다.
    3. `ambient/coordinator.py` 듀얼 교감 쿨타임(`_roll_social_cooldown`)을 기존 `110~240s`에서 보통 기준 `300~660s`(5~11분 랜덤)로 늦추고 소셜 체크 타이머도 비정형 랜덤 간격으로 동작시킨다.
    4. `ambient/visitor_ecosystem.py` 자동 방문 타이머를 고정 `120s`에서 랜덤 원샷 스케줄링(평시 `360~840s`, 간식 활성 시 `180~390s`)으로 전환한다.
    5. `workday_cairn.py`의 `compute_next_mining_delay_sec()`에서 퇴근 임박·경과 시 `6~42s`마다 돌을 나르던 폭주를 제거하여 자동 채굴 최소 간격을 `150~360s`(평시 최대 `480s`, 넓은 랜덤 지터 적용)로 완화하고, `_is_parallel_catchup_needed()` 동시 채굴 폭주를 비활성화하며 일상 자동 채굴 시 불필요한 말풍선 반복을 줄인다.
  - 검수 결과: `PASS`

- [x] **REQ-04**: 신규 기능 전면 직관화 — 쉼터 드로어(`AmbientSanctuaryDrawer`) 쉬운 용어·진행바·가이드·기억 수첩 개편
  - 완료 조건:
    1. `ui/ambient_hub_drawer.py`에서 개발자/가챠 은어(`천장 0/5`, `확정 연성`, `방해 제로 가드레일`, `유휴 발굴`)를 사용자 친화적 한국어(`행운 보너스`, `별조각 3개로 새 아이템 100% 교환`, `업무 방해 방지 설정`, `보물 찾기`)로 전면 개편한다.
    2. 각 탭 상단에 **무엇을 하는 기능이고 왜 재미있는지** 한눈에 이해되는 직관적 안내 카드와, 무료 뽑기 캡슐 시각적 진행바(`QProgressBar`), 전체 수집 달성률(`보유/전체`), 모자·소품 호버 설명 툴팁(선호 손님 유인 효과 포함)을 제공한다.
    3. 방문객 도감 탭에 **현재 머물고 있는 손님 실시간 배너**(또는 현재 배치 소품으로 유인 중인 손님 안내)를 추가하고, 미방문 손님 카드(`???` 및 `단서:` 포함 유지)에 선호 소품 아이콘·이름을 명확히 표시한다.
    4. 펫이 대화에서 기억한 내 호칭·취향·관심사를 눈으로 확인하고 사용법을 알 수 있는 **`💭 뽕뽕이의 기억 수첩`** 카드를 쉼터 UI에 표시한다.
  - 검수 결과: `PASS`

- [x] **REQ-05**: 말풍선·돌탑 브리핑 팝업·방사형 메뉴의 사용자 눈높이 안내 및 흥미 유발 문구 개편
  - 완료 조건:
    1. `core/state.py`, `ambient/visitor_ecosystem.py`, `ambient/micro_toys.py`, `main.py`의 캡슐 개봉·중복 별조각 획득·아침 선물·손님 방문·15초 미니게임·기억 저장 알림 문구를 처음 보는 사용자도 보상 구조와 다음 행동을 즉시 이해할 수 있게 개선한다.
    2. `workday_cairn.py`의 `WorkdayStatusCardPopup`에 **5단계 돌탑 정원 진화 현황**(현재 단계 이름 + 다음 단계 진화까지 남은 완공 횟수)을 시각적으로 표시한다.
    3. `radial_menu.py`의 `world` 서브패널 항목명과 구성을 직관적인 행동 중심 이름(`쉼터·옷장 열기`, `오늘 출석 선물`, `무료 뽑기 개봉`, `손님 간식 놓기`, `손님 인사하기`, `15초 공던지기` 등) 및 툴팁으로 개편한다.
  - 검수 결과: `PASS`

- [x] **REQ-06**: 아키텍처 가드레일 유지, `verify_v19` + 기존 `v14`~`v18` 회귀 통과, Graphify 갱신 및 EXE 빌드
  - 완료 조건:
    1. `main.py` 파일 크기 `< 250,000` bytes 유지 및 `pet_config.json` 비훼손 보장.
    2. 신규 `verify_v19_random_and_ux.py` 작성(비반복 셔플 덱 전수 검증, 완화된 랜덤 주기 범위 검증, 돌탑 폭주 방지 검증, 쉼터 가이드/기억수첩/실시간 손님 배너/진행바/정원 팝업 검증) 및 기존 `verify_v14`~`v18` 전체 종료코드 `0` 통과.
    3. `graphify update .` 실행 및 `dist/Minipet.exe` 재빌드·스모크 검증 완료 후 `plan-verifier` `FINAL_DECISION: PASS` 획득.
  - 검수 결과: `PASS`

---

## 2. 단계별 구현 계획 (Implementation Steps)

- [x] **STEP-01**: 듀얼·단독·방문객·돌탑 전 기능 비반복 셔플 덱 및 느긋한 랜덤 주기 적용 (연관: `REQ-01`, `REQ-02`, `REQ-03`)
  - 대상 파일: `ambient/coordinator.py`, `ambient/visitor_ecosystem.py`, `ambient/cairn_loop.py`, `workday_cairn.py`, `main.py`
  - 작업 내용: 22종 듀얼 교감 셔플 덱, 32종 단독 취미 셔플 덱, 특수 액션·방문객 비반복 이력 큐 도입, 모든 의사결정·마우스 반응·소셜·방문·돌탑 채굴 주기를 여유롭고 넓은 랜덤 간격으로 재조정.
  - 검증 방법: 단위 검증으로 연속 호출 시 중복 없음 및 랜덤 딜레이 하한선 확인.

- [x] **STEP-02**: 보상·미니게임·기억 알림 문구 직관화 및 돌탑 정원 진화 팝업·방사형 메뉴 개편 (연관: `REQ-04`, `REQ-05`)
  - 대상 파일: `core/state.py`, `ambient/micro_toys.py`, `ambient/visitor_ecosystem.py`, `workday_cairn.py`, `radial_menu.py`, `main.py`
  - 작업 내용: 가챠/개발 은어 제거 및 친절한 행동 유도 문구 적용, 대화 기억 시 즉시 피드백 표시, `WorkdayStatusCardPopup` 정원 진화 단계·다음 목표 안내 추가, 방사형 메뉴 직관적 명칭·툴팁 반영.
  - 검증 방법: `py_compile` 및 `main.py < 250,000` bytes 확인.

- [x] **STEP-03**: `ui/ambient_hub_drawer.py` 사용자 중심 UX 전면 리뉴얼 (연관: `REQ-04`)
  - 대상 파일: `ui/ambient_hub_drawer.py`
  - 작업 내용: 탭별 원클릭 스토리 가이드, 캡슐 `QProgressBar` + 행운 보너스 표시, 수집률 배지, `💭 뽕뽕이의 기억 수첩` 카드, 실시간 방문 손님 배너, 소품별 손님 유인 툴팁, 직관적 미니게임 설명 카드 구현.
  - 검증 방법: 드로어 위젯 렌더링 및 텍스트·하위 호환 검증.

- [x] **STEP-04**: `verify_v19_random_and_ux.py` 작성, `v14`~`v19` 전체 회귀 테스트 및 `graphify update .` 실행 (연관: `REQ-06`)
  - 대상 파일: `verify_v19_random_and_ux.py`, `graphify-out/graph.json`
  - 작업 내용: `REQ-01`~`REQ-05` 자동 검증 스크립트 작성 및 `v14`~`v19` 순차 실행 통과, 코드 그래프 갱신.
  - 검증 방법: 6개 검증 스크립트 모두 종료코드 `0` 확인.

- [x] **STEP-05**: 독립 검수 에이전트(`plan-verifier`) PASS 게이트 통과 및 `dist/Minipet.exe` 재빌드 (연관: `REQ-06`)
  - 대상 파일: `docs/dev-plan-random-ux-v19.md`, `dist/Minipet.exe`
  - 작업 내용: `plan-verifier` 검증 수행 -> `FINAL_DECISION: PASS` 획득 -> PyInstaller 단일 EXE 빌드 및 스모크 테스트 마감.
  - 검증 방법: `FINAL_DECISION: PASS` 및 `dist/Minipet.exe` 정상 기동 확인.

---

## 3. 검수 이력 (Verification Log)
- Round 1: `PASS` (`plan-verifier` 독립 검수 `REQ-01`~`REQ-06` 전 항목 통과, `verify_v19` 및 `verify_v14`~`v18` 모두 종료코드 `0`, `main.py=247,611B`, `graphify-out/graph.json` 및 `dist/Minipet.exe` 최신 빌드 검증 완료 -> `FINAL_DECISION: PASS`)
