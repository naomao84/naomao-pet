# 08. 보상방안 3: 5등급 3D 코스메틱 & 디오라마 카탈로그 규격

> **작성:** `@reward-3-cosmetic-3d`  
> **기준 문서:** `docs/gacha-upgrade/00-codebase-context.md` (`RARITY_META_V2`, 통합 재화 키, `main.py` 250KB 상한, 100% 오프라인·저자원 원칙)  
> **대상 범위:** 모자(`PET_HAT_CATALOG`), 캠프 소품(`CAMP_PROP_CATALOG`), 코너 디오라마(`DIORAMA_CATALOG`), 희귀 돌(`RARE_STONE_CATALOG`), 희귀 색변이(Shiny/Variant), 로우폴리 프로시저럴 3D 예산.

---

## 1. 기존 미니펫 모듈과의 연결 지점

신규 5등급 3D 코스메틱·디오라마 카탈로그는 기존 4개 계층의 데이터·렌더링 파이프라인과 비파괴 방식으로 연결된다.

| 기존 모듈 / 파일 | 현재 심볼 및 상태 | V2 확장 연결 지점 |
| :--- | :--- | :--- |
| `core/state.py` | `RARITY_META`(4등급), `PET_HAT_CATALOG`(13종+`none`), `CAMP_PROP_CATALOG`(8종), `RARE_STONE_CATALOG`(5종), `AmbientCompanionState` | `RARITY_META_V2`(5등급) 도입 및 기존 `rarity` 키 재매핑. `unlocked_variants: dict[str, list[str]]`(예: `"hat:aurora_halo": ["pastel_prism"]`) 및 `equipped_hat_variant: str` 필드 추가. `main.py` 250KB(`249,321 B`) 상한 준수를 위해 변이 롤/도감 메타는 `gacha/cosmetic_catalog.py`로 분리하고 `core/state.py`는 위임 참조만 유지. |
| `diorama_controller.py` | `DIORAMA_CATALOG`(8종), `DioramaStateStore` → `diorama_state.json` | 8종 기존 가구에 `rarity`(5등급) 및 `variant_unlocked` 메타 추가, 신규 가구 4종 등록. `MAX_PLACED_DIORAMA_ITEMS = 4` 슬롯 제약 유지. |
| `index.html` | `buildHatMesh(hatKey)`, `setEquippedHat(hatKey)`, `disposeSceneObject(obj)` | `buildHatMesh(hatKey, variantKey = 'normal')` 시그니처 확장. `disposeSceneObject`가 현재 `t.userData?.shared`만 가드하고 `node.geometry`는 무조건 `dispose()`하므로, **공유 지오메트리(`node.geometry.userData?.shared`) 가드**를 추가해 공유 풀 손상을 방지. |
| `camp_props_manager.js` | `PROP_META`(8종), `CAMP_PROP_SLOTS`(4티어 8슬롯), `makeCanvasTex` + `texCache`, `updateCampProps(elapsedSec)` | `PROP_META`에 5등급 티어·신규 4종·변이 머티리얼 오버라이드(`applyVariantFinish`) 연결. 기존 `texCache`(`userData.shared = true`) 재사용. |
| `diorama_manager.js` | `buildFurniture(itemId)`, `CORNER_SLOTS`(4좌표), `updateDiorama(dt, elapsedSec)` | 신규 4종 프로시저럴 빌더 추가 및 등급별 발광/오라/변이 스파클 훅 연결. |
| `cairn_3d_manager.js` | `buildStoneMesh(stoneId, opts)`, `ensureStudioEnvMap()`, `getCachedTex()` | 신규 희귀 돌 3종 빌더 추가. 기존 `studioEnvMap`(PMREM)을 모자·소품·디오라마의 `Epic`/`Legendary` 및 Shiny 변이 반사에 공용 연결. |
| `pet_ambient_save.json` | `schema_version` 미존재, `unlocked_hats`, `unlocked_props`, `unlocked_rare_stones` | 로드 시 `schema_version: 2` 자동 보정. 기존 해금 목록 100% 보존, 누락된 `unlocked_variants`는 `{}`로 초기화. |
| `ui/ambient_hub_drawer.py` | `AmbientSanctuaryDrawer.open_near_pet()` / `show_beside_pet()`, `WalletBridge` | 옷장·꾸미기 탭에서 5등급 배지, Shiny 변이 토글, 실시간 3D 미리보기(`buildHatMesh` / `buildCampPropMesh`) 및 `WalletBridge` 별조각 잔액 동기화. |
| `game_event_bus.py` & `core/win32_desktop.py` | `GameEventBus.publish()`, `PetWorldStateStore.star_shards`, `DwmVSyncClock` | 코스메틱·변이 해금 시 `GameEventBus` 이벤트 발행 및 `star_shards` 정본 동기화. `DwmVSyncClock` 유휴 `15 FPS` / 활성 `60 FPS` / 절전 `0 FPS` 프레임 페이싱과 오라·파티클 틱 동기화. |

---

## 2. 수치/확률 표

### 2-1. 5등급 희귀도 & 시각 차별화 매트릭스 (`RARITY_META_V2`)

| 등급 | 기호/색상 | 기본 가챠 비중 | 3D 머티리얼·조명 규격 | 모션·오라·파티클 차별화 |
| :--- | :--- | :---: | :--- | :--- |
| **Common** (`일반`) | `●` `#CBD5E1` | **55.0%** | `MeshStandardMaterial` 무광 (`roughness 0.72~0.88`, `metalness 0.0~0.08`), Emissive 없음 | 정적 배치 (고유 Idle 모션 없음) |
| **Uncommon** (`고급`) | `◆` `#38BDF8` | **26.0%** | 2톤 팔레트 + 128px `CanvasTexture` 패턴 (`roughness 0.55~0.70`) | 미세 스웨이 (`sin(t) * 0.03 rad`) 또는 부유/김 오름 |
| **Rare** (`희귀`) | `★` `#A78BFA` | **13.0%** | 포인트 파츠 `emissiveIntensity 0.28~0.45`, 부분 메탈릭 (`metalness 0.35~0.60`) | 주기적 회전·호흡 맥동(`emissiveIntensity` 펄스) |
| **Epic** (`영웅`) | `◈` `#F59E0B` | **5.0%** | `emissiveIntensity 0.55~0.80`, `envMapIntensity 1.1`, 계절 테마 팔레트 지원 | Floating Aura(회전 링/헤일로) + 소형 궤도 스파클 2~4개 |
| **Legendary** (`전설`) | `♛` `#FBBF24` | **1.0%** | `MeshPhysicalMaterial` (`clearcoat 1.0`, `iridescence 0.65`) + 프리즘 `CanvasTexture`, `emissiveIntensity 0.85~1.20` | 다중 궤도 프리즘 스파클 4~6개 + 장착/배치 시 전용 축하 버스트 |

---

### 2-2. 기존 34종 재매핑 + 신규 18종 확장 카탈로그 (총 52종 · 통합 도감 78종)

> 기존 4등급 체계에서는 `Common`/`Rare` 간 밀도 편차가 크고 `Uncommon`이 비어 있었다. 아래 재매핑은 기존 보유 아이템 키를 100% 유지하면서 5등급 분포를 균형화한다.  
> **통합 도감 정렬 (`04-game-collection-meta.md` 기준):** 본 카탈로그 **52종**(기존 34종 + 신규 18종) + 어항 물고기 **12종**(`FISH_CATALOG`) + 동물 손님 **14종**(`VISITOR_GLB_CATALOG`) = **총 78종 통합 도감**을 구성한다.

#### A. 모자 (`PET_HAT_CATALOG`: 기존 13종 + 신규 7종 = 20종)

| 키 (`hatKey`) | 이름 | 기존 등급 | **V2 등급** | 시각 차별화 / 계절 테마 |
| :--- | :--- | :---: | :---: | :--- |
| `leaf_sprout` | 새싹 머리핀 | Common | **Common** | 2잎 매트 실린더+스피어 |
| `cozy_beret` | 화가 베레모 | Common | **Common** | 테라코타 무광 베레모 |
| `camping_cap` | 탐험 모자 | Common | **Common** | 2색 돔+챙 캡 |
| `sakura_hairpin` | 벚꽃 머리핀 | Common | **Uncommon** | 5꽃잎+살랑 스웨이 (봄 테마 친화) |
| `chef_toque` | 파티시에 모자 | Rare | **Uncommon** | 주름 밴드+볼륨 퍼프 2톤 |
| `flower_wreath` | 들꽃 화관 | Rare | **Uncommon** | 6색 도데카 꽃송이 링 |
| `knit_beanie` *(신규)* | 포근 뜨개 비니 | - | **Uncommon** | 128px 니트 직조 `CanvasTexture` + 폼폼 |
| `paper_crown` *(신규)* | 종이별 왕관 | - | **Uncommon** | 저폴리 지그재그 크라운 + 파스텔 스트라이프 |
| `cat_ears` | 고양이 귀 밴드 | Rare | **Rare** | 벨벳 귀 + 쫑긋 틸트 모션 |
| `star_antenna` | 별빛 안테나 | Rare | **Rare** | 발광 옥타헤드론 별 펄스 (`emissive 0.65`) |
| `bunny_hood` *(신규)* | 토끼 귀 후드 | - | **Rare** | 2단 꺾임 귀 + 미세 바운스 모션 |
| `autumn_beret` *(신규)* | 단풍잎 베레모 | - | **Rare** | 가을 테마: 붉은 단풍 브로치 발광 |
| `wizard_hat` | 별빛 고깔모자 | Epic | **Epic** | 금테 밴드 + 공전하는 미니 별 3개 |
| `astronaut_visor` | 우주 비행 헬멧 | Epic | **Epic** | 반투명 유리 돔 + 성운 반사 링 |
| `dragon_horns` | 아기용 뿔 머리띠 | Epic | **Epic** | 에메랄드 발광 뿔 + 불씨 스파클 2개 |
| `snowflake_tiara` *(신규)* | 눈꽃 결정 티아라 | - | **Epic** | 겨울 테마: 6각 결정 + 회전 냉기 오라 링 |
| `cyber_headset` *(신규)* | 네온 고양이 헤드셋 | - | **Epic** | 사이버펑크 테마: 시안/마젠타 네온 펄스 링 |
| `golden_crown` | 미니 왕관 | Legendary | **Legendary** | 24K 메탈릭 + Clearcoat 보석 + 4개 왕관 스파클 |
| `aurora_halo` | 오로라 천사링 | Legendary | **Legendary** | 프리즘 토러스 부유 + 무지개 궤도 파티클 6개 |
| `celestial_orrery` *(신규)* | 천체 오러리 왕관 | - | **Legendary** | 머리 위 2중 자전 행성 고리 + 프리즘 중심핵 |

#### B. 캠프 소품 (`CAMP_PROP_CATALOG`: 기존 8종 + 신규 4종 = 12종)

| 키 (`propKey`) | 이름 | 기존 등급 | **V2 등급** | 시각 차별화 / 계절 테마 |
| :--- | :--- | :---: | :---: | :--- |
| `potted_plant` | 미니 화분 | Common | **Common** | 테라코타 다육이 (기본 해금) |
| `warm_teacup` | 따스한 찻잔 | Common | **Common** | 허브티 머그 + 김 상승 루프 |
| `snack_plate` | 간식 바구니 | Common | **Uncommon** | 위커 바스켓 `CanvasTexture` + 과자 |
| `mini_bonsai` | 미니 분재 소나무 | Rare | **Uncommon** | 수피 텍스처 + 살랑이는 잎 구름 |
| `wooden_windchime` *(신규)* | 원목 여름 풍경 | - | **Uncommon** | 여름 테마: 반투명 유리 종 + 스윙 |
| `camp_lantern` | 캠핑 랜턴 | Rare | **Rare** | 호박색 `glowMat` 호흡 펄스 |
| `cherry_blossom_lamp` *(신규)* | 벚꽃 가지 램프 | - | **Rare** | 봄 테마: 분홍 발광 꽃봉오리 5송이 |
| `music_box` | 태엽 오르골 | Epic | **Epic** | 회전 턴테이블 + 태엽 키 + 음표 오라 |
| `star_telescope` | 별빛 망원경 | Epic | **Epic** | 회전 경통 + 별빛 렌즈 플레어 |
| `snowglobe_shrine` *(신규)* | 겨울 스노우볼 | - | **Epic** | 겨울 테마: 투명 유리 돔 내부 눈송이 4개 공전 |
| `golden_fountain` | 황금 요정 분수 | Legendary | **Legendary** | 발광 물줄기 + 날갯짓 요정 2기 + 프리즘 반사 |
| `aurora_prism_tree` *(신규)* | 오로라 수정 나무 | - | **Legendary** | 결정질 잎사귀 + 6개 스파클 부유 + 무지개 줄기 |

#### C. 코너 디오라마 (`DIORAMA_CATALOG`: 기존 8종 + 신규 4종 = 12종)

| 키 (`itemId`) | 이름 | 기존 설계도 비용 | **V2 등급** | 시각 차별화 / 상호작용 |
| :--- | :--- | :---: | :---: | :--- |
| `plush_cushion` | 푹신한 구름 방석 | 0 | **Common** | 기본 3D 방석 + 앉기 스쿼시 |
| `cozy_hammock` | 구름 해먹 | 1 | **Uncommon** | 스윙 해먹 + 낮잠 모션 |
| `espresso_station` | 미니 커피머신 | 1 | **Uncommon** | 메탈 바디 + 김 파티클 |
| `watering_planter` | 미니 화분 정원 | 1 | **Uncommon** | 물주기 개화 스케일 업 |
| `corner_telescope` | 작은 별 망원경 | 1 | **Rare** | 발광 렌즈(`0.7`) + 회전 관측 |
| `mini_study_desk` | 작은 서재 책상 | 2 | **Rare** | 황동 스탠드 발광(`0.5`) + 책 |
| `record_player` *(신규)* | 레트로 턴테이블 | 1 | **Rare** | 회전 LP판(`CanvasTexture`) + 음표 링 |
| `starlight_lamp` | 야광 별 램프 | 2 | **Epic** | 회전 옥타헤드론 + 헤일로 링 오라 |
| `fishing_pond` | 미니 낚시 연못 | 2 | **Epic** | 반투명 수면 + 점프 잉어 + 물결 링 |
| `kotatsu_table` *(신규)* | 따스한 코타츠 | 2 | **Epic** | 겨울 테마: 귤 바구니 + 온기 주황 발광 오라 |
| `terrarium_dome` *(신규)* | 요정 이끼 테라리움 | 2 | **Epic** | 유리 돔 + 반딧불이 3마리 궤도 |
| `moonlight_gazebo` *(신규)* | 달빛 정자 미니어처 | 3 | **Legendary** | 부유 초승달 + 프리즘 기둥 + 스파클 6개 |

#### D. 희귀 돌 (`RARE_STONE_CATALOG`: 기존 5종 + 신규 3종 = 8종)

| 키 (`stoneKey`) | 이름 | **V2 등급** | 3D 재질 / 차별화 |
| :--- | :--- | :---: | :--- |
| `rose_riverstone` | 장미 조약돌 | **Common** | 부드러운 매트+범프 강돌 |
| `moss_agate` | 초록 이끼돌 | **Uncommon** | 이끼 텍스처 + 세미 글로스 |
| `crystal_quartz` | 투명 크리스탈석 | **Rare** | 반투명 육각 기둥 + PMREM 반사 |
| `amber_fossil` *(신규)* | 호박 화석석 | **Rare** | 반투명 호박색 + 내부 나뭇잎 포접체 |
| `golden_pebble` | 황금 조약돌 | **Epic** | 24K 금박 메탈릭 + 스파클 2개 |
| `starlight_opal` | 별빛 오팔석 | **Epic** | 프리즘 반사 오팔 + 오라 글로우 |
| `aurora_fluorite` *(신규)* | 오로라 형석 | **Epic** | 다면체 결정 + 보라/시안 그라데이션 발광 |
| `celestial_meteorite` *(신규)* | 별똥별 운석 | **Legendary** | 다크 메탈릭 코어 + 황금 맥 + 궤도 스파클 4개 |

---

### 2-3. 희귀 색변이 (`Shiny/Variant`) & 프리즘 셰이더 마감 확률표

- **발동 조건:** 가챠(`Standard` 150G/1,350G · `Pickup` · `Starter` 120G/1,080G 20회 내 `Epic 85%/Leg 15%`, 천장 `Epic hard@15` · `Leg soft@40(+4.5%)/hard@60`) 또는 별조각 확정 상점(`5/10/20/45/100 star_shards`)으로 모자·소품·디오라마 아이템 획득 시 독립 판정.
- **중복 획득 업그레이드:** 이미 일반판(`normal`)을 보유한 상태에서 동일 아이템이 당첨되면, 먼저 변이 롤을 수행하고 성공 시 신규 변이 해금(실패 시 등급별 `star_shards` 환급: `Common +1 / Uncommon +2 / Rare +4 / Epic +10 / Legendary +25`).

| 항목 | 일반 배너 (`Standard`) | 픽업 배너 (`Pickup`) | 별조각 확정 제작 | 비고 |
| :--- | :---: | :---: | :---: | :--- |
| **Shiny/Variant 판정 확률** | **3.5%** | **5.0%** | **4.0%** | 소수점 첫째 자리 고정, 독립 시행 |
| **변이 팔레트 1: `pastel_prism`** | 50.0% | 50.0% | 50.0% | 파스텔 무지개 `CanvasTexture` + `iridescence: 0.85` |
| **변이 팔레트 2: `midnight_neon`** | 30.0% | 30.0% | 30.0% | 다크 슬레이트(`#0F172A`) + 시안/보라 네온 `emissiveIntensity: 0.9` |
| **변이 팔레트 3: `champagne_gold`** | 20.0% | 20.0% | 20.0% | 24K 샴페인 골드(`#FFE28F`, `metalness: 0.85`, `clearcoat: 1.0`) |

- **프리즘/스파클 구현 규격 (Zero Custom Shader Compile):**
  - 별도 GLSL `ShaderMaterial` 컴파일 스파이크를 피하기 위해 Three.js 내장 `MeshPhysicalMaterial`의 `iridescence`(0.85), `iridescenceIOR`(1.3), `clearcoat`(1.0), `envMap`(기존 `cairn_3d_manager.js`의 `studioEnvMap`) 조합으로 프리즘 광택을 구현한다.
  - 스파클은 공유 64×64 방사형 별빛 `CanvasTexture`를 적용한 `THREE.Sprite` 2~4개(궤도 공전)로 제한한다.

---

## 3. 리소스(CPU/RAM/GPU) 영향

100% 오프라인·저자원 원칙(`15 FPS` 유휴 / `60 FPS` 활성 / `0 FPS` 절전)을 준수하기 위한 로우폴리 프로시저럴 예산 규격:

| 리소스 항목 | 상한 예산 (Budget Cap) | 구현 및 절감 메커니즘 |
| :--- | :--- | :--- |
| **외부 에셋 (GLB/텍스처)** | **0 B (추가 없음)** | 모든 신규 모자·소품·디오라마·돌은 Three.js 기본 프리미티브(`Lathe`, `Extrude`, `Octahedron`, `Torus`)로만 생성 |
| **모자 1종 기하/드로우콜** | `<= 250 tris`, `<= 4 draw calls` | 변이 스파클 포함 시 최대 6 드로우콜. `setEquippedHat` 교체 시 비공유 머티리얼만 `dispose()` |
| **캠프 소품 (8슬롯 합산)** | 개당 `<= 450 tris` (합산 `<= 3,600 tris`), `<= 48 draw calls` | 공유 지오메트리 풀(`sharedGeoCache`)로 `Sphere(10,8)`, `Cylinder(8)`, `Octahedron(0)` 재사용 |
| **디오라마 (4슬롯 합산)** | 개당 `<= 500 tris` (합산 `<= 2,000 tris`), `<= 24 draw calls` | `CORNER_SLOTS` 4슬롯 상한 유지 |
| **공유 `CanvasTexture` VRAM** | 총 `< 3.5 MB` | 기본 `128×128 RGBA` (~64KB/장) × 최대 16종 + 스파클 `64×64` (~16KB) + 기존 돌 `192×192`. 모두 `tex.userData.shared = true`로 캐시 |
| **CPU 프레임 타임 (애니메이션)** | `< 0.4 ms / frame` | `updateCampProps`, `updateDiorama`, `updateHatAura`는 유휴 `15 FPS` 주기로만 실행. `Alt+Shift+H` 유령 모드·절전(`0 FPS`) 시 즉시 중단 |
| **메모리 누수 방지** | 0 leak / 100회 교체 후 증가량 `< 1 MB` | `disposeSceneObject`에 `!(node.geometry.userData && node.geometry.userData.shared)` 가드 추가 필수 |

---

## 4. 검증 테스트 기준

구현 단계에서 아래 5가지 자동화·수동 검증 게이트를 모두 통과해야 완료로 판정한다.

1. **카탈로그 스키마 & 하위 호환 테스트 (Python `pytest` / `unittest`)**
   - `RARITY_META_V2` 5등급(`Common` 55.0%, `Uncommon` 26.0%, `Rare` 13.0%, `Epic` 5.0%, `Legendary` 1.0%) 가중치 합계가 정확히 `100.0%`인지 검증.
   - 코스메틱/돌 52종(기존 34 + 신규 18) + 물고기 12종 + 손님 14종 = 총 78종 통합 도감 키 무결성 검증.
   - 기존 세이브(`schema_version` 누락, `unlocked_hats: ["none", "leaf_sprout"]`, `unlocked_props: ["potted_plant"]`) 로드 시 기존 보유 아이템 100% 보존 및 `unlocked_variants == {}` 초기화 확인.
   - `main.py` 파일 크기가 `250,000 B` 미만으로 유지되는지 확인.
2. **Shiny/Variant 확률 분포 몬테카를로 검증**
   - 100,000회 시뮬레이션 시 일반 배너 변이율 `3.5% ± 0.2%`, 픽업 배너 `5.0% ± 0.2%` 수렴 여부 검증.
   - 변이 팔레트 비율(`pastel_prism` 50% / `midnight_neon` 30% / `champagne_gold` 20%) 오차 `± 1.0%` 이내 확인.
3. **3D 프로시저럴 빌더 & 예산 준수 검증 (Headless/QtWebEngine JS 콘솔)**
   - 모자 20종 × 변이 4종(`normal` + 3종), 소품 12종, 디오라마 12종, 돌 8종 전체를 순차 빌드 시 JS 예외 `0건` 확인.
   - 각 카테고리별 트라이앵글 수 및 드로우콜이 Section 3 상한(`모자 <= 250 tris`, `소품 <= 450 tris`, `디오라마 <= 500 tris`)을 초과하지 않는지 `renderer.info.render`로 어설션.
4. **메모리 누수 & 공유 리소스 보호 테스트**
   - `setEquippedHat` 100회 연속 교체 및 `setCampProps` 50회 재빌드 후 `renderer.info.memory.geometries` / `textures` 카운트가 초기값 대비 단조 증가하지 않음을 확인(`shared` 플래그 유지).
5. **오프라인 & 절전 모드 무부하 테스트**
   - 네트워크 차단 상태에서 모든 텍스처·PMREM·메시가 정상 렌더링되는지 확인.
   - `Alt+Shift+H`(유령 모드) 전환 시 스파클·오라·스웨이 틱이 `0 FPS`로 정지하고 CPU 점유율이 유휴 기준치 이하로 내려가는지 확인.
