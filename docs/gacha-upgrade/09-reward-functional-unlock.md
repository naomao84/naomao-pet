# 09. 기능성 보상 해금 설계 (3D 인터랙티브 모션 · 로컬 AI 말투/기억 · 비전투 QoL 패시브 버프)

> **작성:** `@reward-4-functional`  
> **기준선:** `docs/gacha-upgrade/00-codebase-context.md` (`RARITY_META_V2`, 통합 재화 키, `main.py` 250KB 상한, 오프라인·저자원·무처벌 원칙)  
> **대상 모듈(읽기 전용 분석 완료):** `solo_play.js`, `pet_interactive_ai.py`, `services/pet_memory.py`, `expedition_engine.py`, `micro_event_director.py`, `workday_cairn.py`

---

## 0. 설계 목표 및 핵심 원칙

단순 외형 치장(모자·소품)을 넘어, 가챠 뽑기 및 도감 마일스톤 달성이 **펫의 살아있는 행동·대화·일상 편의성**으로 직결되는 기능성 보상 체계를 정의한다.

1. **체감되는 생동감:** 가챠/도감 해금으로 `solo_play.js`의 신규 3D 인터랙티브 모션(10종)이 열리며, `MAX_PROP_CACHE = 4` LRU 캐시 규약을 준수해 GPU 메모리 누수 없이 동작한다.
2. **기억하고 축하하는 동반자:** `PetMemoryStore`와 `PetContextualDialogueEngine`이 `Rare` / `Epic` / `Legendary` 뽑기 및 도감 마일스톤을 장기 기억에 기록하고, 성격(4축)에 맞춘 전용 축하 대사·말투 팩·모션 패키지를 트리거한다.
3. **무해한 비전투 QoL 패시브:** 탐험 시간 단축, 희귀 돌 드랍 보정, 마이크로 이벤트 빈도 증가 버프를 제공하되 **하드 캡(Hard Cap)**과 **집중 모드(Focus/Zen) 존중**을 강제해 업무 방해와 인플레이션을 차단한다.

---

## 1. 기존 미니펫 모듈과의 연결 지점

신규 기능성 보상 판정·버프 집계 로직은 `main.py`(현재 `249,321 B`) 비대화를 피하기 위해 독립 모듈(`services/functional_unlocks.py` 또는 `gacha/reward_buffs.py`)에 배치하고, 기존 모듈에는 최소 훅만 연결한다.

| 대상 모듈 / 파일 | 기존 심볼 및 인터페이스 | 기능성 보상 연결 지점 (Hook) |
| :--- | :--- | :--- |
| **`solo_play.js`** | `createSoloPlaySubsystem(ctx)`<br>`register(key, def)`, `simple(key, cfg)`<br>`playSoloAction(key, customDuration)`<br>`MAX_PROP_CACHE = 4`, `_disposePropGroup()` | 신규 10종 모션 키를 `register()`/`simple()`로 등록. `getAllActions()`에 `unlockRequired` 메타를 노출하고, 미해금 키 호출 시 Python 브리지(`window.syncRPGStateFromPython`)의 `unlocked_solo_actions` 집합으로 가드. |
| **`pet_interactive_ai.py`** | `PERSONA_PROFILES` (`balanced`, `archivist`, `dreamer`, `caffeine`, `clockout_guardian`)<br>`PetContextualDialogueEngine`<br>`synthesize_line()`, `get_interactive_package()`, `generate_smart_chat_reply()` | `gacha.pull_completed` / `dex.milestone_reached` 시 `get_interactive_package(pet, situation="gacha_celebration")` 호출. 해금된 말투 팩(`unlocked_tones`)을 `PERSONA_PROFILES` 보조 오프닝/엔딩 풀로 병합. |
| **`services/pet_memory.py`** | `PetMemoryStore` (`pet_memory.json`)<br>`observe_user_message()`, `build_prompt_context()`, `notes` (최대 10개) | `observe_gacha_pull(rarity, item_name, is_new, pity_count)` 메서드 추가. `rare_memories` (최대 8개) 및 `unlocked_tones` 필드를 비파괴 기본값으로 추가하고 `build_prompt_context()`에 주입. |
| **`expedition_engine.py`** | `EXPEDITION_ZONES` (`misty_pantry` 900s, `ancient_archive` 1200s, `clockout_forest` 1500s)<br>`start_expedition()`, `_complete_active_expedition()` | `start_expedition()`에서 `dur = zone["duration_sec"] * (1.0 - buff_expedition_speed_pct)` 적용(단, `duration_override_sec` 및 `MINIPET_FAST_EXPEDITION_SEC` 우선순위 유지). 완료 시 희귀 돌/별조각 보너스 롤 추가. |
| **`workday_cairn.py`** | `WorkdayCairnState._make_completed_layer_record()` (L330 `random.random() < 0.45`) | 돌탑 층 완성 시 희귀 돌 배치 확률 `0.45`에 `buff_rare_stone_pct` 가산(상한 `0.80`), 미해금 희귀 돌 발견 이벤트 롤 연결. |
| **`micro_event_director.py`** | `MicroEventDirector._roll_spawn_delay_ms()` (기본 `7200~10800초`)<br>`is_focus_busy()`, `_pick_event()`, `resolve_choice()` | `_roll_spawn_delay_ms()`에서 기본 딜레이에 `(1.0 - buff_micro_event_freq_pct)` 곱셈 적용(`MINIPET_FAST_MICRO_EVENT_SEC` 우선). `is_focus_busy()`(Zen/WorkSafe/CPM≥150) 유예 로직은 100% 그대로 유지. |
| **`game_event_bus.py`** | `GameEventBus.publish()` / `subscribe()`<br>`PetWorldStateStore` (`pet_world_state.json`) | `gacha.pull_completed`, `dex.milestone_reached` 이벤트 구독으로 모션 해금, AI 축하 말풍선, `PetMemoryStore` 기록을 비동기 디커플링 처리. |

---

## 2. 기능성 보상 상세 설계 및 수치/확률 표

### 2-1. 해금형 3D 인터랙티브 모션 (10종)

기존 `solo_play.js`에 이미 존재하는 `fishing`, `music_guitar`, `party_dj`, `sleeping`, `reading` 등과 키가 충돌하지 않도록 신규 고유 키 10종을 정의한다. 모든 모션은 `solo_play.js`의 기존 템플릿(`A~F`) 또는 경량 `register()` 프로시저럴 지오메트리(모션당 메시 3~8개)로 구현한다.

| # | 모션 키 (`solo_play.js`) | 표시명 & 아이콘 | 연출 요약 (3D 소품 + 본 포즈) | 지속시간 | 템플릿 / 기반 | 해금 조건 (가챠 / 도감 마일스톤) |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `starlight_waltz` | ✨ 별빛 왈츠 | 반짝이는 별 링 주위를 회전하며 2박자 스텝 댄스 (`HappySpin` + 팔 리듬) | 6.5초 | `register()` | 도감 등록 **10종** 달성 또는 `Rare` 이상 모자 첫 획득 |
| 2 | `cloud_hammock` | ☁️ 구름 해먹 낮잠 | 반투명 구름 해먹 메시 위에서 좌우 흔들리며 Zzz 이모지 부유 | 8.0초 | `simple(F)` | 누적 뽑기 **15회** 달성 (첫 천장 마일스톤) |
| 3 | `moon_pond_fish` | 🌙 달빛 연못 낚시 | 발밑 연못 디스크 + 낚싯대, 월척 시 물방울 버스트 및 `FISH_CATALOG` 아이콘 팝업 | 7.5초 | `register()` | 물고기 도감 **5종** 해금 또는 `Uncommon` 소품 3종 보유 |
| 4 | `kalimba_serenade` | 🎶 칼림바 연주 | 손에 쥔 원목 칼림바 소품 + 음표 스프라이트(`♪ ♫`) 상승 연출 | 6.0초 | `simple(C)` | 누적 뽑기 **30회** 또는 `Rare` 등급 아이템 **3종** 수집 |
| 5 | `origami_crane` | 🦢 종이학 접기 | 책상 위 사각 종이가 3단계 폴딩 애니메이션 후 종이학으로 변해 선회 | 5.5초 | `simple(E)` | `archivist` 성격 30pt 또는 도감 등록 **20종** 달성 |
| 6 | `tea_ceremony` | 🍵 다도 티타임 | 찻주전자 기울이기 + 김(puff) 파티클 + 다과 쟁반 세팅 | 6.5초 | `simple(A)` | `Epic` 등급 이상 첫 획득 또는 `dreamer` 성격 30pt |
| 7 | `firefly_jar` | 🏮 반딧불이 채집 | 유리병 소품에 발광 구체 4개가 궤도 회전하며 펫 주변 조명 연출 | 7.0초 | `simple(B)` | 누적 뽑기 **50회** 또는 밤 시간대(`evening_night`) 뽑기 5회 |
| 8 | `prism_campfire` | 🔥 프리즘 모닥불 | 무지개빛 불꽃 콘(Cone) + 장작 + 불티 버스트(주변 동료 펫 합류 가능) | 8.5초 | `register()` | 도감 완성도 **50%** 달성 또는 `Epic` **3종** 보유 |
| 9 | `aurora_lantern` | 🌌 오로라 풍등 날리기 | 발광 풍등 2개가 천천히 상승하며 오로라 링 이펙트 전개 | 7.0초 | `simple(D)` | `Legendary` 등급 아이템 **1종** 이상 획득 |
| 10 | `crown_parade` | ♛ 전설의 팡파르 | 황금빛 기둥(`pillar()`) + 왕관 궤도 회전 + 3단 색종이 버스트 | 7.5초 | `register()` | 도감 완성도 **80%** 달성 또는 `Legendary` **2종** 수집 |

> **실행 규칙:** 해금된 모션은 우클릭 라디얼 메뉴(`radial_menu.py`) 또는 `solo_play` 랜덤 순환 풀에 자동 편입되며, 미해금 모션은 도감 UI에서 잠금 배지와 함께 "해금 조건"을 표시한다.

---

### 2-2. 로컬 AI 말투 · 기억 키워드 · 희귀 뽑기 축하 트리거

#### A. 희귀도별(`RARITY_META_V2`) 축하 대사 및 연출 트리거

가챠 결과 수신(`gacha.pull_completed`) 시 아래 표에 따라 `PetContextualDialogueEngine.get_interactive_package()`가 즉시 축하 패키지를 생성한다. (Focus/Zen 모드 중에는 말풍선을 띄우지 않고 로그/기억에만 조용히 기록한다.)

| 뽑기 등급 | 트리거 조건 | 말풍선 유지 | 3D 모션 / 이모트 | 기억 저장 여부 (`PetMemoryStore`) | 대사 톤 예시 (`balanced` 기준 / 페르소나 변주) |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `Common` | 일반/중복 | 0ms (생략) | 없음 (연속 뽑기 방해 방지) | 미저장 | — |
| `Uncommon` | 신규 도감 등록 시 | 2,800ms | `Wave` / `happy` | 미저장 | `"오, 새로운 [아이템]이에요! 책상 분위기가 한결 산뜻해졌어요!"` |
| `Rare` | 모든 `Rare` 획득 | 4,000ms | `HappySpin` / `excited` | `bond_points +3` | **`archivist`:** `"[희귀 등재] ★ [아이템] 확보! 도감에 반짝이는 색인을 추가했어요 📚"`<br>**`caffeine`:** `"우와아! 보랏빛 대박!! [아이템] 기운으로 오늘 집중력 풀충전!! ☕★"` |
| `Epic` | 모든 `Epic` 획득 | 5,200ms | `Jump` + `burst(0xf59e0b)` | `bond_points +6`<br>`notes` 요약 기록 | **`dreamer`:** `"황금빛 별똥별이 내려앉았어요... [아이템]과 함께 꿈결 같은 순간이에요 🌙◈"`<br>**`clockout_guardian`:** `"[특급 보급] ◈ [아이템] 획득! 오늘 칼퇴 운세가 최고조예요! ⏰"` |
| `Legendary` | 모든 `Legendary` 또는 천장 도달 | 6,500ms | `crown_parade` (미해금 시 `HappySpin`) + `pillar()` | `bond_points +12`<br>`rare_memories` 영구 박제 | `"♛ 전설의 순간!! {nick}님과 함께 뽑은 [{item}]을 평생 기억 노트에 새겨둘게요!! ✨"` |

#### B. 해금형 말투 팩(Speech Tone Packs) & `PetMemoryStore` 확장

1. **해금형 말투 팩 4종** (`services/pet_memory.py`의 `unlocked_tones: list[str]`에 저장, 사용자가 설정 드로어에서 ON/OFF 토글 가능):
   - **`tone_lucky_oracle` (행운의 점술가 톤):** `Rare` 5종 해금 시 오픈. 뽑기/탐험/아침 인사 시 행운 키워드·별자리 비유 추가(발동 가중치 `30%`).
   - **`tone_archivist_pro` (수석 큐레이터 톤):** 도감 30종 해금 시 오픈. `PetMemoryStore.recent_topic`과 획득 아이템을 연결해 브리핑형 멘트 생성.
   - **`tone_cozy_barista` (심야 카페지기 톤):** `tea_ceremony` 또는 `barista` 마일스톤 달성 시 오픈. `favorite_item`(아메리카노, 말차 등)과 연계한 위로 대사 강화.
   - **`tone_royal_fanfare` (전설의 단짝 톤):** `Legendary` 첫 획득 시 오픈. 호칭(`nickname`) 뒤에 다정한 애칭/찬사 접미사 선택 적용.
2. **`PetMemoryStore` 스키마 비파괴 확장 (`pet_memory.json`):**
   - 기존 필드(`nickname`, `favorite_item`, `recent_topic`, `bond_points`, `last_chat_date`, `notes`) 100% 유지.
   - 신규 필드(누락 시 기본값 자동 보정):
     - `rare_memories: list[dict]` — 최대 **8개** FIFO 큐 (`{"date": "YYYY-MM-DD", "rarity": "Epic", "item": "별빛 모자", "pity": 42}`).
     - `unlocked_tones: list[str]` — 해금된 말투 팩 키 목록.
     - `active_tone: str` — 현재 우선 적용 중인 말투 팩(기본 `""`).
   - 신규 기억 키워드(`_WORK_TOPIC_KEYWORDS` 보강 또는 가챠 전용 매칭): 사용자가 채팅으로 `"뽑기"`, `"가챠"`, `"도감"`, `"운세"`, `"행운"` 입력 시 `generate_smart_chat_reply()`가 `rare_memories`의 최근 `Epic`/`Legendary` 기록을 인용해 회상 답변을 생성한다.

---

## 3. 비전투 QoL 패시브 버프 (탐험 · 희귀 돌 · 마이크로 이벤트)

패시브 버프는 **도감 마일스톤 및 특정 기능성 보상 해금**에 따라 영구 활성화되며, 장착 슬롯 제한 없이 합산(Additive) 적용되되 **엄격한 상한(Hard Cap)**을 둔다.

### 3-1. 패시브 버프 수치 및 확률/주기 표

| 버프 항목 | 연결 모듈 | 기본값 (버프 없음) | 해금 단계별 증가량 (예시) | 최대 상한 (Hard Cap) | 캡 도달 시 실제 결과값 |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **탐험 시간 단축**<br>(`expedition_speed_pct`) | `expedition_engine.py`<br>`start_expedition()` | 탕비실 `900s` (15분)<br>서고 `1200s` (20분)<br>숲 `1500s` (25분) | • 도감 10종: `-10%`<br>• 도감 25종: `-10%`<br>• `Epic` 모자/소품 3종: `-10%`<br>• `Legendary` 1종: `-5%` | **최대 -35%** | 탕비실 `585s` (9분 45초)<br>서고 `780s` (13분)<br>숲 `975s` (16분 15초) |
| **희귀 돌 드랍/등장 부스트**<br>(`rare_stone_boost_pct`) | `workday_cairn.py` (L330)<br>`expedition_engine.py` | 돌탑 희귀석 배치 확률 `45%`<br>탐험 추가 희귀석 롤 `0%` | • 광산/탐험 마일스톤 I: `+10%`<br>• 도감 20종: `+10%`<br>• `Rare` 이상 소품 5종: `+15%` | **배치 확률 +35%p** (상한 `80%`)<br>**탐험 보너스 롤 최대 25%** | 돌탑 희귀석 배치 `45% → 80%`<br>탐험 완료 시 미보유/희귀 돌 추가 획득 `0% → 25%` |
| **마이크로 이벤트 빈도 부스트**<br>(`micro_event_freq_pct`) | `micro_event_director.py`<br>`_roll_spawn_delay_ms()` | 스폰 간격 `7,200~10,800초`<br>(2.0 ~ 3.0시간) | • 도감 15종: `-10%`<br>• `firefly_jar` 해금: `-10%`<br>• 도감 40종: `-10%` | **최대 -30%**<br>(최소 간격 `3,600초` 하한 가드) | 스폰 간격 `5,040~7,560초`<br>(1.4 ~ 2.1시간) |
| **탐험 별조각 보너스**<br>(`expedition_shard_bonus_prob`) | `expedition_engine.py`<br>`_complete_active_expedition()` | 기본 `star_shards +1` 확정 | • 도감 30종: `15%` 확률로 `+1` 추가<br>• `Legendary` 1종: `15%` 추가 | **최대 30% 확률로 +1 추가** | 탐험당 평균 별조각 `1.0 → 1.3개` |

### 3-2. 무해성 및 예외 가드 규칙

1. **테스트 환경변수 우선:** `MINIPET_FAST_EXPEDITION_SEC` 및 `MINIPET_FAST_MICRO_EVENT_SEC`가 설정되어 있으면 버프 계산을 우회하여 즉시 테스트 값을 사용한다.
2. **집중 모드(Focus/Zen) 절대 존중:** 마이크로 이벤트 빈도가 올라가더라도 `MicroEventDirector.is_focus_busy()`가 `True`이면(`zen_mode`, `work_safe_mode`, `live_cpm >= 150`) 비콘을 띄우지 않고 `_deferred_pending = True`로 보류한다.
3. **무처벌 원칙:** 버프가 0%여도 기존 미니펫 플레이에 어떠한 페널티도 발생하지 않는다.

---

## 4. 리소스(CPU/RAM/GPU) 영향 분석

`00-codebase-context.md`의 3D 렌더러 사양(유휴 15 FPS / 활성 60 FPS / 절전 0 FPS) 및 저자원 원칙을 기준으로 산정한 영향도는 다음과 같다.

| 리소스 영역 | 영향 요소 | 정량적 예산 / 상한 | 안전 장치 및 근거 |
| :--- | :--- | :--- | :--- |
| **GPU VRAM & Draw Call** | 신규 3D 모션 10종 소품 | **동시 캐시 최대 4개** (`MAX_PROP_CACHE = 4`)<br>모션당 메시 **3~8개**, 추가 Draw Call **≤ 8** | `solo_play.js`의 `_touchPropCache(key)`가 4개 초과 시 LRU 방식으로 `_disposePropGroup()`을 호출해 `geometry.dispose()` 및 `material.dispose()`를 즉시 수행한다. |
| **텍스처 메모리** | 음표/별/이모지 2D 스프라이트 | `texCache` 재사용, 텍스처당 `128×128` 이하 | `disposeSoloPlay()` 호출 시 `texCache.clear()`와 함께 GPU 텍스처를 전량 해제한다. |
| **CPU (Python 메인 스레드)** | QoL 패시브 버프 계산 | `O(1)` 딕셔너리 조회 (**< 0.05ms** / 이벤트당) | `expedition_engine.py`와 `micro_event_director.py`는 `QTimer` 이벤트 기반이므로 Idle 상태 CPU 점유율 **0%**를 유지한다. |
| **CPU (AI / 기억 저장)** | `PetMemoryStore` 축하 기록 | `Rare` 이상 뽑기 시에만 `json` 쓰기 (1KB 미만) | `Common`/`Uncommon` 뽑기 시 디스크 I/O 0회. `rare_memories`는 최대 8개, `notes`는 최대 10개로 상한을 고정해 파일 크기 **< 4KB** 유지. |
| **`main.py` 용량 예산** | 신규 코드 추가량 | `main.py` 추가 **< 400 B** (현재 `249,321 B < 250 KB`) | 버프 계산기와 해금 레지스트리는 `services/functional_unlocks.py`에 분리하고, `main.py`에는 이벤트 구독 초기화 3~5줄만 배치한다. |

---

## 5. 검증 테스트 기준 (Verification Plan)

구현 완료 후 `verify_v20_functional_unlocks.py`(가칭)를 작성하여 아래 6개 시나리오를 자동화 `assert`로 검증한다.

| ID | 검증 항목 | 테스트 조건 / 입력 | 기대 결과 (Assertion) |
| :-: | :--- | :--- | :--- |
| **T1** | **3D 모션 해금 가드 & 캐시 해제** | 미해금 모션(`aurora_lantern`) 호출 후 해금 조건(`Legendary` 획득) 충족 뒤 5개 모션 연속 재생 | 미해금 시 거부(`False`), 해금 후 정상 재생. `solo_play.js`의 `propCacheOrder.length <= 4` 유지 및 이전 소품 `_disposePropGroup` 호출 확인. |
| **T2** | **희귀 뽑기 AI 축하 트리거** | `gacha.pull_completed` 이벤트로 `Common`, `Rare`, `Legendary` 순차 발행 (비집중 모드) | `Common`은 말풍선 미출력, `Rare`/`Legendary`는 `PERSONA_PROFILES` 어조가 반영된 축하 텍스트와 `action`/`emotion` 반환. |
| **T3** | **PetMemoryStore 비파괴 마이그레이션** | 신규 필드가 없는 구버전 `pet_memory.json` 로드 후 `observe_gacha_pull("Legendary", "왕관", True, 75)` 10회 호출 | 기존 `nickname`/`favorite_item`/`notes` 100% 보존, `len(rare_memories) == 8` 상한 유지, `"가챠"` 질의 시 최근 전설 아이템 회상 응답 포함. |
| **T4** | **탐험 시간 단축 및 하드 캡** | 버프 합계가 50%를 초과하는 더미 상태 입력 후 `expedition_engine.start_expedition("misty_pantry")` 호출 | `duration_sec`가 최대 캡(-35%)인 `585.0`초로 클램핑됨(`900 * 0.65`). `MINIPET_FAST_EXPEDITION_SEC=0.1` 설정 시 `0.1`초 우선 적용. |
| **T5** | **희귀 돌 드랍 부스트 상한** | `rare_stone_boost_pct = 0.50` 입력 후 `WorkdayCairnState` 층 생성 200회 시뮬레이션 | 적용 확률이 상한 `0.80`(`0.45 + 0.35`)을 초과하지 않으며, 버프 0% 대비 유의미한 빈도 증가 확인. |
| **T6** | **마이크로 이벤트 빈도 & 집중 모드 존중** | `micro_event_freq_pct = 0.30` 상태에서 `zen_mode = True` 또는 `live_cpm = 160` 설정 후 타이머 만료 | `_roll_spawn_delay_ms()`는 `5,040,000 ~ 7,560,000 ms` 범위 반환. 집중 모드 중 타이머 발화 시 팝업 미표시 및 `_deferred_pending == True` 유지. |
