# 10. 온보딩(5분 Aha 모멘트) 및 30일+ 리텐션 마일스톤 설계서

> **작성:** `@reward-5-retention`  
> **기준 문서:** `docs/gacha-upgrade/00-codebase-context.md`  
> **대상 코드(읽기 기준):** `game_event_bus.py`, `core/state.py`  
> **핵심 원칙:** 오프라인·저자원·무처벌(Zero-Punishment), `RARITY_META_V2` 5등급 및 통합 재화 키(`gold`, `gacha_tickets`, `star_shards`, `blueprints`, `focus_energy`) 준수, `main.py` 250KB 예산 보호를 위한 독립 모듈 분리.

---

## 0. 핵심 요약

| 축 | 핵심 메커니즘 | 정량 목표 / 상한 | 무처벌 보장 |
| :--- | :--- | :--- | :--- |
| **5분 온보딩** | 첫 무료 10연차 + 즉시 자동 장착/배치 | 실행 후 **5분 이내** 첫 10연차·첫 보상 체감 | 스킵 가능, `WindowDoesNotAcceptFocus` |
| **스타터 배너** | 20% 할인 + 20회 내 `Epic` 이상 100% 확정 | 1회 `120G` / 10회 `1,080G`, 최대 `20회` 한정 (soft@14) | 조기 당첨 시에도 20회 완주 보너스 지급 |
| **일/주간 미션** | 타자·집중·탐험·교감 기반 자연 달성 | 일간 4종 + 주간 4종 (올클리어 티켓) | 미달성 시 스트릭 초기화·감점 **0건** |
| **누적 마일스톤** | 총 뽑기 횟수 구간별 확정 보상 | `10 / 30 / 50 / 100회` (+50회 루프) | 배너 간 합산 카운트, 영구 유지 |
| **AFK 복귀 상자** | 부재 시간 비례 자동 축적 보상 | 최소 `4h` ~ **최대 `24h` 캡** | 장기 미접속 시 `mood_score` 하락 0건 |
| **요일/시즌 드롭** | 로컬 시스템 시계 기반 서프라이즈 티켓 | 요일별 버프 + 연 4회 시즌 티켓 | 외부 네트워크/API 호출 **0건** |

---

## 1. 기존 미니펫 모듈과의 연결 지점

`main.py`는 현재 `249,321 B`로 `250 KB` 상한에 근접해 있으므로, 신규 리텐션/마일스톤 로직은 독립 모듈 **`gacha/retention_milestones.py`** (또는 `services/retention_milestones.py`)로 분리하고 `main.py`에는 초기화 및 이벤트 구독 훅(10줄 이내)만 둔다.

| 기존 모듈 / 심볼 | 현재 역할 (`[사실]`) | 신규 연결 지점 및 확장 방식 |
| :--- | :--- | :--- |
| `game_event_bus.py`<br>`GameEventBus` | `publish()`/`subscribe()` 비동기 이벤트 버스 (`activity.tick`, `focus.energy_gained`, `cairn.stone_ready`, `return_gift.granted`) | `gacha.pull_completed`, `mission.progress_updated`, `mission.claimed`, `afk_chest.opened`, `milestone.unlocked` 토픽 구독/발행 추가 |
| `game_event_bus.py`<br>`PetWorldStateStore` | `pet_world_state.json` 관리 (`schema_version=1`), `ensure_today()`, `check_return_gift(threshold_sec=4*3600)`, `add_rewards()`, `spend_currency()` | `schema_version=2`로 비파괴 마이그레이션. `tickets: {"standard": int, "pickup": int, "starter": int}`, `retention_milestones` 블록 추가. 기존 `check_return_gift()`를 24h 캡 AFK 상자 엔진과 연동 |
| `core/state.py`<br>`AmbientCompanionState` | `pet_ambient_save.json` 관리 (`schema_version=3`), `typing_stats` (`today_keystrokes`, `focus_seconds_today`), `capsules_available`, `total_capsules_opened`, `claim_morning_parcel()` | `typing_stats["today_keystrokes"]`와 `focus_seconds_today`를 일일/주간 미션 진행도 소스로 직접 참조(중복 카운터 금지). `claim_morning_parcel()` 호출 시 요일/시즌 서프라이즈 티켓 판정 훅 연결 |
| `ui/components/popup_shell.py`<br>`UnifiedPopupShell` / `WalletBridge` | 비포커스 팝업(`WindowDoesNotAcceptFocus`) 및 통합 재화 표시 | 5분 온보딩 배너, 일간/주간 미션 탭, 누적 마일스톤 진행 바, AFK 복귀 상자 수령 모달을 `UnifiedPopupShell` 내부 카드로 렌더링 |
| `workday_cairn.py` & `expedition_engine.py` | 퇴근 돌탑 완공(`cairn_complete`), 일일 탐험(`expedition.daily_count`) | `cairn.completed`, `expedition.finished` 이벤트 발행 시 일간/주간 미션 카운터 자동 증가 |

### 비파괴 JSON 스키마 확장안 (`pet_world_state.json`)

```json
{
  "schema_version": 2,
  "tickets": {
    "starter": 10,
    "standard": 0,
    "pickup": 0
  },
  "onboarding": {
    "starter_free_10_claimed": false,
    "starter_pulls_used": 0,
    "starter_epic_obtained": false,
    "starter_graduated": false,
    "first_run_ts": 0.0
  },
  "missions": {
    "daily_date": "2026-12-21",
    "daily_claimed": [],
    "daily_all_clear_claimed": false,
    "weekly_iso_week": "2026-W52",
    "weekly_progress": {
      "keystrokes": 0,
      "focus_seconds": 0.0,
      "expeditions": 0,
      "checkins": 0
    },
    "weekly_claimed": []
  },
  "pull_milestones": {
    "total_pulls": 0,
    "claimed_thresholds": []
  },
  "afk_chest": {
    "last_collect_ts": 0.0,
    "total_opened": 0,
    "last_seasonal_tag": ""
  }
}
```
- **하위 호환:** 로드 시 위 키가 누락된 기존 `schema_version=1` 세이브는 기본값으로 자동 보정하며, 기존 `gold`, `star_shards`, `blueprints`, `cairn_history`, `expedition` 데이터는 100% 보존한다.

---

## 2. 상세 설계 및 수치/확률 표

### 2-1. 5분 온보딩(Aha Moment) 플로우 & 스타터 확정 배너

첫 실행 후 사용자가 업무를 방해받지 않으면서 **5분 안에 "뽑기 → 획득 → 3D 펫/쉼터 변화"**의 핵심 재미를 1사이클 완주하도록 설계한다.

```text
[T+00s] 첫 앱 실행
   └─ onboarding.starter_free_10_claimed == false 감지
   └─ tickets.starter = 10 자동 지급 (기존 gold=250, capsules_available=1 유지)
        │
[T+30s] 3D 펫 환영 말풍선 + 비포커스 미니 토스트 ("🎁 첫 10연차 무료 선물이 도착했어요!")
        │
[T+01m~03m] 유저가 1회 클릭 → [스타터 확정 배너] 무료 10연차 실행
   ├─ 1~9회: 스타터 우대 확률 롤
   ├─ 10회차: 최소 Rare(★) 이상 1종 100% 확정
   └─ 획득한 모자/소품 즉시 자동 착용·배치 + 3D 펫 HappySpin 모션 + 별조각/도감 등록
        │
[T+03m~05m] 자연 업무 복귀 (타이핑 300~2,000타 또는 아침 출석 선물 수령)
   └─ 첫 일일 미션(또는 25분/아침 선물) 달성 → 추가 골드/티켓 획득
   └─ 스타터 배너 잔여 10회(총 20회 한정) 20% 할인(1회 120G / 10회 1,080G) 안내 후 온보딩 완료
```

#### 스타터 확정 배너 (`Starter Guaranteed Banner`) 규격

| 항목 | 상세 수치 및 규칙 | 비고 |
| :--- | :--- | :--- |
| **배너 총 상한** | **최대 20회** 뽑기 후 자동 졸업 (`starter_graduated = true`) | 무료 10연차 포함 총 20회 |
| **뽑기 비용 (20% 할인)** | 1회 `120G` (상시 `150G` 대비 **-20%**) / 10회 `1,080G` (상시 10연차 `1,350G` 대비 **-20%**) | 1~10회는 지급된 무료 티켓 10장 사용 |
| **10회차 소천장** | 10연차 내 `Rare` 이상 0건일 경우 10번째 슬롯 `Rare` 이상 100% 보장 | 무료 10연차에도 동일 적용 |
| **14회차~ 소프트 천장** | **14회차부터** `Epic+` 확률 점진 상승(Soft Pity), 미획득 누적 시 보정 | `02-game-gacha-mechanics.md` 규격 연동 |
| **20회차 대천장** | **20회 이내 `Epic(◈)` 또는 `Legendary(♛)` 1종 100% 확정** | 1~19회 미획득 시 20회차 확정 발동 |
| **조기 당첨 보너스** | 1~19회에 이미 `Epic+`를 획득한 유저가 20회 완주 시 `star_shards +3`, `blueprints +1` 추가 지급 | 조기 당첨자 역차별 방지 |
| **중복 환급** | 동일 등급 기준 `RARITY_META_V2` 별조각 환급 (`Common +1`, `Uncommon +2`, `Rare +4`, `Epic +10`, `Legendary +25`) | `PetWorldStateStore.star_shards` 정본 반영 |

#### 스타터 배너 확률표 (`RARITY_META_V2` 5등급 기준)

| 등급 키 | 한글명 | 기본 상시 배너 확률 | 스타터 배너 확률 (1~19회) | 20회차 대천장 발동 시 확률 |
| :--- | :--- | :---: | :---: | :---: |
| `Common` ● | 일반 | `55.0%` | `52.0%` | `0.0%` |
| `Uncommon` ◆ | 고급 | `26.0%` | `26.0%` | `0.0%` |
| `Rare` ★ | 희귀 | `13.0%` | `15.5%` | `0.0%` |
| `Epic` ◈ | 영웅 | `5.0%` | `5.5%` | **`85.0%`** |
| `Legendary` ♛ | 전설 | `1.0%` | `1.0%` | **`15.0%`** |
| **합계** | - | `100.0%` | `100.0%` | `100.0%` |

---

### 2-2. 일일/주간 업무 미션 & 누적 뽑기 마일스톤 (30일+ 리텐션)

모든 미션은 **백그라운드 업무 리듬**(`activity.tick`, `focus_seconds_today`, `expedition`)으로 자동 카운트되며, 미완료 시 다음 날/다음 주 초기화 외에 **어떠한 페널티도 없다**.

#### 일일 업무 미션 (Daily Work Missions, 매일 `00:00` 리셋)

| 미션 ID | 미션명 | 목표 조건 (기존 상태 소스) | 보상 |
| :--- | :--- | :--- | :--- |
| `daily_typing_2k` | 오늘의 경쾌한 타건 | `today_keystrokes >= 2,000` | `gold +60`, `focus_energy +15` |
| `daily_focus_2` | 집중 세션 2회 완주 | `focus_seconds_today >= 3,000` (25분×2, 50분) | `gold +80`, `star_shards +1` |
| `daily_expedition_1` | 30초 미니 탐험 1회 | `expedition.daily_count >= 1` | `gold +50`, `pet_xp +25` |
| `daily_care_1` | 어항 먹이/펫 쓰다듬기 1회 | 일일 교감 카운터 `>= 1` | `gold +40`, `mood_boost +3` |
| **일일 올클리어** | 위 4종 중 **3종 이상** 달성 시 자동 해금 | `len(daily_claimed) >= 3` | **`gacha_tickets.standard +1`**, `gold +100` |

> **설계 의도:** 바쁜 날에도 4종 중 3종만 달성하면 올클리어 티켓(`standard_ticket +1`)을 획득할 수 있어 피로도를 낮춘다.

#### 주간 업무 미션 (Weekly Work Missions, 매주 월요일 `00:00` 리셋)

| 미션 ID | 미션명 | 목표 조건 (ISO 주차 누적) | 보상 |
| :--- | :--- | :--- | :--- |
| `weekly_typing_15k` | 주간 키보드 워리어 | 주간 누적 타자 `>= 15,000`타 | `gold +250`, `gacha_tickets.standard +1` |
| `weekly_focus_5h` | 주간 몰입 5시간 | 주간 집중 시간 `>= 18,000초` (300분) | `star_shards +2`, `blueprints +1` |
| `weekly_expedition_5` | 주간 탐험 대장 | 주간 탐험 완료 `>= 5회` | `gold +200`, `gacha_tickets.standard +1` |
| `weekly_checkin_3d` | 주간 3일 출석 | 주간 아침 선물(`claim_morning_parcel`) `>= 3일` (비연속 허용) | **`gacha_tickets.pickup +1`**, `star_shards +1` |

#### 누적 뽑기 마일스톤 (Cumulative Pull Milestones, 영구 누적)

스타터·상시·픽업 배너의 모든 유료/티켓 뽑기 횟수(`pull_milestones.total_pulls`)를 합산한다.

| 누적 뽑기 구간 | 보상 내역 | 핵심 역할 (리텐션 구간) |
| :---: | :--- | :--- |
| **10회** | `gold +150`, `gacha_tickets.standard +1` | 1일차 온보딩 직후 첫 리필 |
| **30회** | `star_shards +3`, `blueprints +1`, `gacha_tickets.standard +2` | 1주차 3D 디오라마·별조각 제작 연결 |
| **50회** | `gacha_tickets.pickup +2`, **`Epic` 이상 미보유 확정 캡슐 1개** | 2주차 중반 픽업 배너 진입 동기 부여 |
| **100회** | `gacha_tickets.pickup +3`, **`Legendary` 미보유 확정 캡슐 1개**, `gold +500` | 30일+ 장기 목표 및 전설 수집 보장 |
| **100회 이후 매 +50회** | `gacha_tickets.pickup +1`, `gacha_tickets.standard +2`, `star_shards +3` | 30일 이후 무한 리텐션 루프 |

---

### 2-3. 복귀 AFK 상자 (24h Cap, Zero Penalty) & 요일/시즌 서프라이즈 티켓

#### 복귀 AFK 상자 (`Welcome-Back AFK Chest`)

기존 `PetWorldStateStore.check_return_gift()`(`RETURN_GIFT_THRESHOLD_SEC = 4 * 3600`)를 확장하여, 퇴근·취침·주말 휴식 후 복귀 시 **미접속 시간만큼 상자에 보상이 쌓이되 최대 24시간으로 상한(Cap)을 고정**한다.

- **핵심 산식:**
  - `absence_sec = now_ts - last_active_ts`
  - 발동 조건: `absence_sec >= 14,400` (4시간 이상 부재)
  - 유효 적립 시간: `effective_hours = min(24.0, absence_sec / 3600.0)`
  - 기본 적립: `gold = int(round(effective_hours * 10))` (`40G ~ 240G`), `pet_xp = int(round(effective_hours * 4))` (`16 ~ 96 XP`)

| 부재 시간 구간 | 시나리오 예시 | `gold` 보상 | 추가 고정 보상 | 장기 휴식 보너스 / 페널티 |
| :--- | :--- | :---: | :--- | :--- |
| `0h ~ 4h 미만` | 잠깐 자리 비움/회의 | `0` | 미발동 | 페널티 0 |
| `4h ~ 8h 미만` | 점심+오후 반차 / 짧은 수면 | `40 ~ 79G` | `star_shards +1`, `mood_boost +5` | 페널티 0 |
| `8h ~ 16h 미만` | 퇴근 후 다음날 출근 | `80 ~ 159G` | `star_shards +1`, `focus_energy +20`, `mood_boost +5` | 페널티 0 |
| `16h ~ 24h` (Cap) | 주말/연휴 후 출근 | `160 ~ 240G` | `star_shards +2`, `focus_energy +30`, **`gacha_tickets.standard +1`** | 페널티 0 |
| `72h 이상` (3일+ 복귀) | 휴가·장기 미접속 후 복귀 | **`240G` (24h 캡 유지)** | 24h 캡 보상 + **1회 한정 `gacha_tickets.pickup +1`** | `mood_score >= 80` 유지, 돌탑·도감 보존 100% |

#### 요일별 & 시즌 서프라이즈 티켓 드롭

외부 서버 통신 없이 `time.localtime()` 기반 로컬 날짜·요일만 판정한다.

| 구분 | 발동 조건 (로컬 시계) | 트리거 시점 | 서프라이즈 보상 / 확률 |
| :--- | :--- | :--- | :--- |
| **월요일 (Mon)** | `tm_wday == 0` | 당일 첫 `claim_morning_parcel()` | `gacha_tickets.standard +1` (100% 확정, 월요병 응원) |
| **수요일 (Wed)** | `tm_wday == 2` | 일일 미션/탐험 완료 시 | 획득 `gold +20%` 보너스 + `25%` 확률로 `star_shards +1` |
| **금요일 (Fri)** | `tm_wday == 4` & `tm_hour >= 17` | 퇴근 돌탑(`cairn_complete`) 또는 50분 집중 달성 | `gacha_tickets.pickup +1` (주 1회 확정, 칼퇴 축하) |
| **주말 (Sat/Sun)** | `tm_wday in (5, 6)` | 어항 먹이/디오라마 교감 시 | `star_shards +1` (일 1회 확정) + `20%` 확률로 `gacha_tickets.standard +1` |
| **봄 시즌 (벚꽃)** | `04-01 ~ 04-15` | 시즌 기간 내 첫 접속 | `gacha_tickets.pickup +2`, `gold +150` |
| **여름 시즌 (바캉스)** | `07-15 ~ 08-15` | 시즌 기간 내 첫 접속 | `gacha_tickets.pickup +2`, `gold +150` |
| **가을 시즌 (단풍)** | `09-15 ~ 10-15` | 시즌 기간 내 첫 접속 | `gacha_tickets.pickup +2`, `gold +150` |
| **겨울 시즌 (윈터)** | `12-20 ~ 01-05` | 시즌 기간 내 첫 접속 | `gacha_tickets.pickup +2`, `blueprints +1` |

---

## 3. 리소스(CPU / RAM / GPU) 영향

| 리소스 항목 | 영향 및 설계 제약 | 근거 |
| :--- | :--- | :--- |
| **CPU** | 유휴/고스트 모드 시 **`0.0%`** (신규 폴링 타이머 생성 금지). 활성 시 기존 `activity.tick` 및 `focus.energy_gained` 이벤트 콜백 내 단순 정수 비교(`O(1)`)만 수행하므로 추가 CPU 점유 **`< 0.1%`** | `GameEventBus` 이벤트 드리븐 구독 구조 재사용, `save()`는 기존 60초/상태 변경 시점에만 병합 저장 |
| **RAM** | Python 메모리 상주 객체(`RetentionMilestoneManager` + 미션 정의 상수 dict + 상태 필드) 약 **`< 1.5 MB`** | 대용량 에셋/이미지 프리로드 없음, JSON 상태 크기 증가분 `< 2 KB` |
| **GPU** | 추가 GPU 사용량 **`0%`** (백그라운드 연산 없음). 온보딩 10연차/상자 오픈 시에만 기존 QtWebEngine Three.js(`60 FPS` 활성 전환) 및 `UnifiedPopupShell` 카드 애니메이션 1~2초 재생 후 기존 `15 FPS` 유휴 / `0 FPS` 절전 복귀 | 기존 `index.html` 및 `UnifiedPopupShell` 렌더링 파이프라인 재사용 |

---

## 4. 검증 테스트 기준

신규 테스트 파일 `tests/verify_retention_milestones.py` (가칭, 무헤드리스 오프라인 단위 테스트)에서 아래 6개 기준을 **모두 PASS**해야 완료로 판정한다.

| 테스트 ID | 검증 항목 | 입력 / 모킹 조건 | 기대 결과 (Assert 기준) |
| :--- | :--- | :--- | :--- |
| **T-01** | 5분 온보딩 & 무료 10연차 | 신규 `PetWorldStateStore` 생성 | `tickets["starter"] == 10`, 첫 10연차 시 `tickets["starter"] == 0`, 최소 1개 `Rare` 이상 포함, `starter_pulls_used == 10` |
| **T-02** | 스타터 20회 대천장 & 20% 할인 | 1~19회 모두 `Common` 모킹 후 `gold=120`으로 20회차 실행 (10연차 `1,080G` 및 `soft@14` 확인 포함) | 1회 비용 `120G` / 10회 `1,080G` 차감, 20회차 결과 `rarity in {"Epic", "Legendary"}`, `starter_graduated == True` |
| **T-03** | 일간/주간 미션 & 무처벌 롤오버 | `today_keystrokes=2000`, `focus_seconds_today=3000`, `daily_count=1` 후 날짜 `+1일` 변경 | 3종 클레임 및 올클리어 `tickets["standard"] +1` 확인. 날짜 변경 시 미클리어 미션 페널티 0건(`mood_score >= 80`, `gold` 감소 없음) |
| **T-04** | 누적 뽑기 마일스톤 (`10/30/50/100`) | `total_pulls`를 `10, 30, 50, 100`으로 순차 도달 | 각 구간 보상 정확히 1회씩만 지급(중복 수령 불가), 50회 `Epic+`, 100회 `Legendary` 캡슐 지급 확인 |
| **T-05** | 복귀 AFK 상자 24h 캡 | `absence_sec = 4*3600`, `24*3600`, `96*3600` (4일) 시뮬레이션 | `4h`: `40G`, `24h`: `240G + standard +1`, `96h`: `240G`(캡 초과 금지) + `pickup +1`(장기 복귀 1회), `mood_score >= 80` |
| **T-06** | 요일/시즌 드롭 & 비파괴 마이그레이션 | `time.localtime` 금요일 17시 / `12-25` 모킹 + `schema_version=1` 레거시 JSON 로드 | 금요일 `pickup +1`, 겨울 시즌 `pickup +2 + blueprints +1` 1회 지급. 기존 `gold`, `star_shards`, `cairn_history` 100% 보존 |
