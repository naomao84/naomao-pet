# 03. 가챠 촉각 주스(Juice) · VFX · SFX · 3D 펫 반응 설계

> **작성:** `@game-3-juice-vfx`  
> **대상:** Cozy Tactile Twilight UI(`ui/ambient_hub_drawer.py`, `ui/theme_tokens.py`) + Three.js 3D 펫(`index.html`)  
> **원칙:** 외부 CDN/음원 파일 0개(100% 오프라인 절차적 렌더링·합성), `main.py` 250KB 상한 준수(신규 모듈 `gacha/juice_director.py`, `gacha/sfx_synth.py` 분리), Ghost/Idle/Quiet 모드 무방해·저부하 유지.

---

## 1. 기존 미니펫 모듈과의 연결 지점

| 기존 모듈 / 심볼 | 현재 동작 | 신규 주스(Juice) 연결 방식 |
| :--- | :--- | :--- |
| `main.py` `DesktopPetWindow.open_focus_capsule_action` / `buy_focus_capsule_action` (L2310~2335) | 즉시 `open_focus_capsule()` 후 `trigger_3d_action("HappySpin")` + 말풍선/드로어 갱신 | `GachaJuiceDirector.play_sequence(result)` 호출로 시퀀스 위임(`main.py` 훅 3줄 이내). 비포커스(`WindowDoesNotAcceptFocus`) 유지. |
| `main.py` `DesktopPetWindow.trigger_3d_action` (L990~1013) | `window.playAnimation(safe_action, opts)` + `window.triggerEmotionEmote` 호출 | 시퀀스 단계별 3D 브리지 호출: `Curious`(투입/대기) → `Jump`/`HappySpin`/`Proud`(결과 등급별 축하). |
| `ui/ambient_hub_drawer.py` `AmbientSanctuaryDrawer` & `_CapsuleHeroStage` (`self._gacha_card`, L56~148, L401) | 정적 `paintEvent` 유리 돔 + 썸네일/이모지 표시 | `self._gacha_card` 인스턴스 불변식 유지(`verify_v20` 호환). 내부에 `QTimer(33ms, 30 FPS)` 기반 연출 상태(`idle` / `insert` / `shake` / `tease` / `reveal` / `card`) 추가. |
| `ui/theme_tokens.py` `RARITY_TOKENS` (L75~112) | 4등급(`Common`, `Rare`, `Epic`, `Legendary`) 정의 | `RARITY_TOKENS_V2` 5등급(`Common`, `Uncommon`, `Rare`, `Epic`, `Legendary`)으로 확장. 기존 `rarity_token()` 하위 호환 매핑 유지. |
| `index.html` `playAnimation` (L5921) & `spawnSparkles` (L369) | `Jump`/`HappySpin`/`Proud` 클립 + `sparklePool` 파티클 재사용 | 신규 `window.triggerGachaJuice(tier, isNew, isTease)` JS 헬퍼 추가(기존 `sparklePool` 색상 팔레트만 등급색으로 임시 오버라이드). |
| `game_event_bus.py` `GameEventBus` | `publish()` / `subscribe()` 이벤트 버스 | `gacha.sequence.started`, `gacha.tease.triggered`, `gacha.sequence.completed` 이벤트 발행(유령/얌전 모드 시 자동 스킵 플래그 전달). |

---

## 2. 캡슐 머신 / 클로 인터랙션 시퀀스 (단차 기준 2,400ms)

PyQt6 드로어(`_CapsuleHeroStage`)의 **유리 돔 캡슐**과 Three.js 3D 펫 윈도우가 단일 타임라인(`GachaJuiceDirector`)으로 동기화된다.

| 단계 | 시간 구간 | PyQt6 드로어 (`_CapsuleHeroStage`) | Three.js 3D 펫 (`index.html`) | SFX 큐 |
| :--- | :---: | :--- | :--- | :--- |
| **1. Insert (투입)** | `0 ~ 350ms` | 코인/티켓 슬롯 인디케이터 점등(`#FBBF24`), 캡슐이 돔 상단에서 페데스탈로 낙하(`OutBounce`, `y: -26px → 0`). 버튼 잠금 + 스킵 버튼 활성화. | `trigger_3d_action("Curious", emotion="surprised")` — 펫이 고개를 갸웃하며 돔 방향을 주시. | `sfx_coin_insert` (120ms, 상승 2음) |
| **2. Shake / Anticipation (진동·기대감)** | `350 ~ 1,150ms` | 캡슐 수평 진동(`±3px → ±7px` 가속, 18Hz) + 돔 내부 `QRadialGradient` 맥동(기본 슬레이트→예고 등급색). **Tease 당첨 시 `750ms` 지점에 균열(Crack) 분기 진입.** | `springs.earLeftPitch` / `earRightPitch` 미세 떨림 임펄스 + 60 FPS 활성 부스트 진입. | `sfx_capsule_rattle` (3회 반복 틱, 피치 상승) |
| **3. Tier Light Reveal (등급 광원 개방)** | `1,150 ~ 1,650ms` | 캡슐 상·하단 분리(`gap: 0 → 28px`), 등급별 광원 플래시(`opacity: 0 → 0.85 → 0.25`) + 테두리 `2px` 글로우 점등. `Legendary`는 프리즘 무지개 그라데이션 회전. | `spawnSparkles(count, 1.48)` 등급별 개수/팔레트 분사 + 등급별 축하 모션(`Jump`/`HappySpin`/`Proud`) 시작. | `sfx_pop_open` + 등급별 `sfx_reveal_<tier>` |
| **4. Result Card (결과 카드 안착)** | `1,650 ~ 2,400ms` | 3D 썸네일(`_thumb_pixmap`) 스케일 팝(`0.4 → 1.08 → 1.0`, `OutBack`), **`NEW!` 펄스 배지** 또는 `중복→✨` 태그 표시, `DualPityGaugeBar` 부드러운 증가 보간. | 축하 모션 종료 후 `Idle` 자연 복귀(`fadeDuration: 0.34`), 유휴 15 FPS로 복귀. | `sfx_new_badge` (`is_new=True` 시 80ms 반짝임) |

> **무방해·접근성 예외:** `유령 모드(Alt+Shift+H)` 또는 `얌전 모드(Ctrl+Shift+Z)` 활성 시 1~3단계를 건너뛰고 즉시 `Result Card` 상태로 진입(0ms)하며 SFX 음소거.

---

## 3. 5등급 색상 규격 (`RARITY_TOKENS_V2`) & 페이크아웃(Tease) 확률/연출

### 3-1. 5등급 색상·기호·연출 매핑 (`00-codebase-context.md` 준수)

| 등급 키 | 한글명 | 주 색상 (Hex) | 보조/배지 배경 (Pill BG / FG) | 기호 | 돔 광원 알파 & 글로우 | 3D 스파클 수 (`spawnSparkles`) | 3D 펫 축하 모션 & 감정 |
| :--- | :---: | :--- | :--- | :---: | :--- | :---: | :--- |
| `Common` | 일반 | 백 `#F8FAFC` / 슬레이트 `#CBD5E1` | `#334155` / `#F8FAFC` | `●` | 단색 원형 글로우 (`alpha 90`), 링 0개 | `8`개 (`0xF8FAFC`, `0xCBD5E1`) | `Jump` (`emotion="happy"`) |
| `Uncommon` | 고급 | 청 `#38BDF8` | `#0C4A6E` / `#BAE6FD` | `◆` | 청색 방사형 광원 (`alpha 125`), 링 1개 | `12`개 (`0x38BDF8`, `0x7DD3FC`) | `Jump` (`emotion="happy"`) |
| `Rare` | 희귀 | 보 `#A78BFA` | `#4C1D95` / `#DDD6FE` | `★` | 보라 광원 + 회전 별빛 (`alpha 155`), 링 1개 | `18`개 (`0xA78BFA`, `0xC4B5FD`) | `HappySpin` (`emotion="excited"`) |
| `Epic` | 영웅 | 금 `#F59E0B` | `#78350F` / `#FEF08A` | `◈` | 황금 2중 광원 + 샤인 스윕 (`alpha 190`), 링 2개 | `24`개 (`0xF59E0B`, `0xFBBF24`) | `HappySpin` (`emotion="excited"`) |
| `Legendary` | 전설 | 무지개 `#FBBF24` + 프리즘 (`#F472B6`→`#38BDF8`→`#FBBF24`) | `#78350F` / `#FEF9C3` | `♛` | 6색 프리즘 `QConicalGradient` 회전 (`alpha 230`), 링 3개 | `32`개 (6색 무지개 팔레트) | `Proud` → `HappySpin` 연쇄 (`emotion="proud"`) |

### 3-2. 페이크아웃 / 승격 'Tease' 확률 & 균열(Crack) 시퀀스

실제 추첨 결과(서버/로컬 RNG 확정본)가 `Rare` 이상일 때만 일정 확률로 **하위 등급 예고색을 먼저 보여준 뒤 균열을 내며 승격**하는 시각 연출이다. (실제 뽑기 확률표 자체는 변조하지 않으며 순수 연출 레이어에서만 동작한다.)

| 실제 확정 등급 | 초기 예고 등급 (Fakeout) | Tease 발동 확률 | 균열(Crack) 연출 타이밍 & 시퀀스 |
| :--- | :--- | :---: | :--- |
| `Common` / `Uncommon` | 승격 없음 | `0.0%` | 일반 시퀀스 진행 |
| `Rare` (보 `#A78BFA`) | `Uncommon` (청 `#38BDF8`) | `12.0%` | `750ms`에 청색 빛 정지(180ms 정적) → `930ms`에 중앙 지그재그 균열선(`2px #A78BFA`) + `sfx_crack_tease` → `1,080ms`에 보라빛 폭발 개방 |
| `Epic` (금 `#F59E0B`) | `Rare` (보 `#A78BFA`) | `22.0%` | `750ms`에 보라색 정지 → `930ms`에 황금빛 균열 3갈래 + 캡슐 점프(`y: -8px`) → `1,100ms`에 금색 샤인 스윕 개방 |
| `Legendary` (무지개 `#FBBF24`) | `Epic` (금 `#F59E0B`) | `35.0%` | `750ms`에 금색 정지 → `900ms`에 프리즘 균열 5갈래 + 화면 미세 셰이크(`±2px`) + 3D 펫 `Proud` 선행 포즈 → `1,150ms`에 무지개 프리즘 개방 |

---

## 4. `NEW!` 배지, 10연차 배치 스킵, 오프라인 SFX 큐 규격

### 4-1. `NEW!` 배지 & 중복 변환 연출
- **신규 획득(`is_duplicate == False`):** 결과 카드 우상단에 `#EF4444`(배경) / `#F8FAFC`(텍스트) 알약 배지 `NEW!` 표시 + 1.2초간 부드러운 스케일 펄스(`1.0 ↔ 1.12`, `0.8Hz`).
- **중복 획득(`is_duplicate == True`):** 슬레이트 배지 `중복 → ✨+N` 표시 + 별조각 카운터 상승 플로팅 텍스트(`+N ✨`).

### 4-2. 10연차(10-Pull) 배치 스킵 & 요약 그리드
10회 연속 뽑기 시 피로도를 줄이기 위해 **스킵 버튼**과 **최고 등급 우선 연출**을 제공한다.

| 항목 | 규격 |
| :--- | :--- |
| **스킵 버튼 위치/크기** | `_CapsuleHeroStage` 우하단 오버레이(`44x28px`, `SLOT_BG #283548`, 텍스트 `건너뛰기 ⏭`). 시퀀스 시작 즉시 활성, 클릭 시 현재 애니메이션 즉시 종료. |
| **10연차 기본 재생 방식** | 10개를 개별 2.4초씩 재생하지 않고 **패스트 롤링(총 3,200ms)**: `Insert(250ms)` → `10연속 Shake(650ms)` → **최고 등급 캡슐 1개만 Reveal(800ms)**(Tease 포함) → `2x5 미니 카드 그리드 순차 팝(1,500ms, 카드당 120ms 스태거)`. |
| **스킵 시 동작** | `skip_requested` 시그널 수신 즉시 타이머 정지 → 10개 전체 `2x5` 요약 그리드 일괄 표시 + 최고 등급 3D 펫 축하 모션 1회만 트리거. |

### 4-3. 경량 오프라인 SFX 큐 규격 (외부 CDN·음원 파일 0개)

기존 프로젝트에 `QSoundEffect` / `AudioContext`가 없으므로 **표준 라이브러리(`wave` + `math` + `struct`)로 앱 시작 시 메모리/임시 캐시에 16-bit PCM(22,050Hz 모노) WAV를 절차 생성**하여 `PyQt6.QtMultimedia.QSoundEffect`(또는 `winsound.SND_ASYNC` 폴백)으로 재생하거나, 3D WebEngine 내부 WebAudio `AudioContext` 오실레이터로 합성한다.

| 큐 방식 | 채택 우선순위 | 세부 사양 | 동시 재생 & 쿨다운 |
| :--- | :---: | :--- | :--- |
| **1순위: Qt `QSoundEffect` + 절차적 PCM WAV** | **주력 (PyQt6 드로어 동기화)** | `gacha/sfx_synth.py`가 앱 부팅 시 단 1회 7종 WAV(`22,050Hz`, `16-bit Mono`, 총 크기 `< 65KB`)를 생성해 `QSoundEffect` 풀에 로드. | 동일 큐 최소 쿨다운 `60ms`, 최대 동시 보이스 `3개`(초과 시 가장 오래된 낮은 우선순위 채널 뮤트). |
| **2순위: Three.js WebAudio Synth** | **보조 (QtMultimedia 미지원 환경)** | `window.AudioContext` 내장 `OscillatorNode` (`sine` / `triangle`) + `GainNode` ADSR 엔벨로프. 외부 파일 로드 없음. | 유저 첫 클릭 후 `AudioContext.resume()`. 마스터 볼륨 `0.22` 상한. |

| SFX ID | 용도 | 파형 & 주파수 엔벨로프 | 길이 |
| :--- | :--- | :--- | :---: |
| `sfx_coin_insert` | 1단계 투입 | `triangle` `523Hz → 784Hz` (C5→G5) | `120ms` |
| `sfx_capsule_rattle` | 2단계 진동 | 필터링된 짧은 펄스 `180Hz → 240Hz` (60ms 간격 3회) | `240ms` |
| `sfx_crack_tease` | Tease 균열 | `sawtooth` 짧은 다운스윕 `920Hz → 280Hz` + 노이즈 버스트 | `160ms` |
| `sfx_pop_open` | 3단계 개방 | `sine` `330Hz → 660Hz` 급상승 | `140ms` |
| `sfx_reveal_low` | `Common`/`Uncommon` | `triangle` C5-E5-G5 아르페지오 | `260ms` |
| `sfx_reveal_high` | `Rare`/`Epic`/`Legendary` | `sine`+`triangle` C5-E5-G5-B5-C6 화음 + 5도 쉬머(`Legendary`) | `520ms` |
| `sfx_new_badge` | `NEW!` 배지 | `sine` `1,046Hz → 1,318Hz` (C6→E6) | `90ms` |

---

## 5. 리소스(CPU / RAM / GPU) 영향 분석

| 리소스 항목 | 유휴(Idle) / 유령 모드 | 가챠 연출 활성(Active, 2.4~3.2초) | 상한 및 안전장치 |
| :--- | :--- | :--- | :--- |
| **CPU** | **0.0%** (`QTimer` 완전 정지, SFX 미재생) | **+1.5% ~ 3.0%** (`30 FPS` `QPainter` 1개 위젯 리페인트) | 연출 종료 즉시 `QTimer.stop()` 호출, 백그라운드 폴링 없음. |
| **RAM** | **~0.1 MB** (절차적 WAV 7종 `< 65KB` + 상태 딕셔너리) | **+0.5 MB** 이내 (기존 `_thumb_pixmap` 캐시 재사용) | 신규 이미지/사운드 에셋 디스크 로드 0건, GC 누수 방지용 고정 풀. |
| **GPU (Three.js)** | **변화 없음** (기존 15 FPS / 0 FPS 절전 유지) | **+4% ~ 8%** (2.4초간 60 FPS 부스트 + 기존 `sparklePool` 최대 32개) | `SPARKLE_POOL_SIZE` 상한 내 재사용, 신규 `THREE.Mesh`/`Geometry` 동적 생성 금지. |

---

## 6. 검증 테스트 기준 (Acceptance & Automated Checks)

구현 완료 후 아래 항목을 단위 테스트(`tests/verify_gacha_juice.py` 등) 및 수동 체크로 검증한다.

1. **5등급 토큰 및 하위 호환 검증:**
   - `RARITY_TOKENS_V2`에 `Common`(`#F8FAFC`/`#CBD5E1`), `Uncommon`(`#38BDF8`), `Rare`(`#A78BFA`), `Epic`(`#F59E0B`), `Legendary`(`#FBBF24`)가 모두 존재하고 `contrast_ratio(pill_fg, pill_bg) >= 4.5`를 만족한다.
   - 기존 4등급 코드 호출부(`rarity_token("Rare")` 등)가 예외 없이 동작한다.
2. **시퀀스 타이밍 & 상태 전이 검증:**
   - 단차 시퀀스 총 소요 시간이 `2,400ms ± 100ms` 이내이며 종료 후 `QTimer.isActive() == False`로 복귀한다.
   - 10연차 스킵 버튼 클릭 시 `150ms` 이내에 `2x5` 결과 그리드가 표시되고 3D 펫은 최고 등급 모션 1회만 호출된다.
3. **Tease 확률 및 무변조 검증:**
   - 10,000회 시뮬레이션 시 Tease 발동률이 `Rare 12% ± 1.5%`, `Epic 22% ± 1.5%`, `Legendary 35% ± 1.5%`, `Common/Uncommon 0%`이며, Tease 발생 전후의 최종 지급 아이템 ID와 등급이 100% 동일하다.
4. **오프라인 SFX & 무방해 모드 검증:**
   - 네트워크 차단 상태에서도 `sfx_synth`가 7종 유효 WAV 헤더(`RIFF`/`WAVE`)를 생성하며 총 크기 `< 65KB`다.
   - 유령 모드(`Alt+Shift+H`) 또는 얌전 모드(`Ctrl+Shift+Z`) 활성 시 애니메이션 타이머가 기동되지 않고(`0ms` 즉시 결과) SFX 재생 호출 횟수가 `0`이다.
5. **기존 불변식 & 예산 검증:**
   - `AmbientSanctuaryDrawer._gacha_card` 속성이 유지되어 기존 `verify_v20` 테스트가 통과한다.
   - `main.py` 파일 크기가 `250,000 B` 미만으로 유지된다.
