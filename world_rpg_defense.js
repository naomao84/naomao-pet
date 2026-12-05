/**
 * world_rpg_defense.js — v8.0 (Professional CC0 .glb 3D Character Assets, Skeletal Animation FSM, TTK Balance & Tactical Defense)
 * =================================================================================================================================
 * Implements:
 * 1. Authentic 3D Character & Weapon .glb Asset Pipeline (`EnemyGlbAssetRegistry`, `GLTFLoader`, `SkeletonUtils.clone()`):
 *    - 23 Rigged Bracket/Role 3D Enemy Models (KayKit CC0 + Quaternius CC0) across Beasts, Mecha Golems, Undead Knights & Apex Overlords.
 *    - Auto-normalization to target scale & ground plane (`y = 0`), embedded light stripping, SSS + Fresnel Rim shader upgrade.
 *    - Real 3D .glb weapons & shields (`Sword_Golden`, `Shield_Heater`, `Shield_Celtic_Golden`, `Spear`, `Hammer_Double`, `Bow_Evil`, `Scythe`)
 *      bound to discovered skeleton hand sockets via world-matrix bone tracking.
 * 2. Skeletal Animation FSM (`THREE.AnimationMixer` + `crossFadeTo` + Post-Mixer Additive Bone Layering):
 *    - 6 canonical states (`IDLE`, `WALK`, `RUN`, `ATTACK`, `HIT`, `DEATH`), velocity-locked `timeScale`, Hit-Frame attack impact sync,
 *      rest-pose-relative missing clip synthesis, Look-At tracking, Hit Recoil, Stun Wobble & Boss Phase 2 Enrage / Cast layers.
 * 3. TTK-Balanced Combat Math, 4 Tactical Roles, Every-5-Wave Bosses, 3D Turrets, Chronicles & Tactical HUD (`[Q/W/E/1~4]`).
 */

import {
  SECRET_OFFICE_ENEMY_ROSTER,
  MAZE_CORRIDOR_WAYPOINTS,
  DEFAULT_DESKTOP_ICON_BARRICADES,
  pickSecretOfficeEnemySpec,
  pickWaveBossOfficeSpec,
  getOfficeEnemyNameplateTexture,
  buildSecretOfficeEnemy3D,
  updateSecretOfficeEnemyAnimation,
  buildDesktopIconBarricade3D,
} from './office_defense_enemies.js';
import {
  OFFICE_TOWER_SPECS,
  OFFICE_TOWER_KEYS,
  TOWER_EVOLUTION_DIFFICULTY,
  normalizeTowerTypeKey,
  registerOfficeTowerSpec,
  getMaxTowerSlotsForLevel,
  getTowerStageSpec,
  getTowerEvolutionChanceInfo,
  buildOfficeTower3D,
  updateOfficeTowerAnimation,
  buildOfficeTowerProjectile3D,
  computeTacticalWallLinks,
  rebuildTacticalPathAndWallVisuals,
  updateTacticalPathAndWallVisuals,
} from './office_defense_towers.js';

export function createWorldRPGDefenseSubsystem(ctx) {
  const {
    THREE,
    GLTFLoader,
    DRACOLoader,
    SkeletonUtils,
    createSoftVinylMaterial,
    scene,
    camera,
    characterPivot,
    stageGroup,
    hemiLight,
    keyLight,
    fillLight = null,
    backRimLight,
    getRigBones,
    setStageYawOverride,
    setHeroAnimTimeScale,
    addBoneEulerOffset,
    playAnimation,
    triggerEmotionEmote,
    primaryCharId = 'ppong',
    partnerCharId = 'tree',
    partnerStageGroup = null,
    partnerPivot = null,
    getPartnerRigBones = null,
    ensurePartnerRigReady = null,
    playPartnerAnimation = null,
    isPartnerReady = null,
  } = ctx;

  const PARTNER_LABEL = partnerCharId === 'tree' ? 'TREE' : 'PPONG';
  const PARTNER_NAME_KR = partnerCharId === 'tree' ? '트리' : '퐁퐁이';

  // ===========================================================================
  // 1. Persistent RPG State, TTK Weapon Specs, Tactical Roles & Chronicles
  // ===========================================================================
  const rpgState = {
    worldview: 'fantasy',
    gold: 250,
    etherCores: 3,
    highestWave: 1,
    equippedWeapon: 'fist',
    unlockedWeapons: ['fist'],
    weaponEnhance: 0,
    weaponTier: 1,
    petLevel: 1,
    petCombatXp: 0,
    maxTowerSlots: 1,
    turrets: {
      barricade: 1,
      ballista: 1,
      cannon: 0,
      frost: 0,
      arc: 0,
    },
    towerPads: {
      pad_0: { type: null, level: 0 },
      pad_1: { type: null, level: 0 },
      pad_2: { type: null, level: 0 },
      pad_3: { type: null, level: 0 },
      pad_4: { type: null, level: 0 },
      pad_5: { type: null, level: 0 },
      pad_6: { type: null, level: 0 },
      pad_7: { type: null, level: 0 },
    },
    typingStats: {
      level: 1,
      totalKeystrokes: 0,
      curLevelProgress: 0,
      curLevelReq: 10000,
      liveCpm: 0,
      atkMult: 1.0,
      towerDmgMult: 1.0,
      towerSpdMult: 1.0,
      upgradeDiscount: 0.0,
      skillCdMult: 1.0,
      armorPenBonus: 0.0,
    },
    dualHeroEnabled: true,
    farm: {
      planted: true,
      cropType: '튼튼 감자',
      growth: 0.45,
    },
    bentos: {
      potato_fish: 1,
      trout_steak: 0,
      carp_stew: 0,
      star_emperor: 0,
    },
    consumables: {
      hp_potion: 2,
      haste_elixir: 1,
      rage_elixir: 1,
      meteor_scroll: 1,
      shield_scroll: 1,
      luck_potion: 1,
    },
    excavation: {
      active: false,
      progress: 0.0,
    },
    basecampVisible: true,
    workSafeMode: false,
  };

  // Camera Distance Constants: wide panoramic Z (39.5) keeps Ppong-ppong-i, enemies & tower at compact minimum size across desktop
  const NORMAL_CAMERA_POS = { x: 0, y: 1.15, z: 6.65, lookY: 1.05 };
  const DEFENSE_CAMERA_POS = { x: 0, y: 1.02, z: 39.5, lookY: 1.02 };

  // Deliberate, Weighty Weapon Specs (slower readable attack rhythm + higher per-hit impact)
  const WEAPON_SPECS = {
    fist: {
      key: 'fist',
      name: '👊 맨손 무투 (격투)',
      engageRange: 1.35,
      apsMult: 0.96,
      atkMult: 1.28,
      armorPen: 0.00,
      knockback: 0.55,
      animDur: 0.72,
      hitRatio: 0.40,
      isRanged: false,
    },
    sword: {
      key: 'sword',
      name: '🗡️ 기사단 룬 명검 (칼)',
      engageRange: 1.78,
      apsMult: 0.86,
      atkMult: 1.52,
      armorPen: 0.15,
      knockback: 0.78,
      animDur: 0.86,
      hitRatio: 0.42,
      isRanged: false,
    },
    bow: {
      key: 'bow',
      name: '🏹 엘프의 바람 장궁 (활)',
      engageRange: 7.40,
      apsMult: 0.84,
      atkMult: 1.44,
      armorPen: 0.20,
      knockback: 0.45,
      animDur: 0.88,
      hitRatio: 0.48,
      isRanged: true,
    },
    gun: {
      key: 'gun',
      name: '🔫 네온 플라즈마 블래스터',
      engageRange: 9.20,
      apsMult: 0.92,
      atkMult: 1.48,
      armorPen: 0.35,
      knockback: 0.62,
      animDur: 0.80,
      hitRatio: 0.34,
      isRanged: true,
    },
  };

  // Stage-Bracket Secret Office Defense Enemies (Balanced TTK HP & Armor)
  const STAGE_BRACKET_SPECS = [
    {
      bracket: 0,
      stageRange: '1~10단계',
      speciesKey: 'office_paperwork',
      speciesTitle: '야근 서류·메신저 군단',
      bodyHex: 0xffb703,
      bellyHex: 0xfefce8,
      sssHex: 0xf97316,
      rimHex: 0x38bdf8,
      eyeHex: 0x1e1024,
      baseHp: 115,
      baseArmor: 2,
      baseAtk: 9,
      baseSpeed: 1.38,
      loot: { name: '미결재 서류 뭉치', icon: '📑', tier: 'Common' },
    },
    {
      bracket: 1,
      stageRange: '11~20단계',
      speciesKey: 'office_managers',
      speciesTitle: '팀장·부장 반려 압박단',
      bodyHex: 0xd6c1a3,
      bellyHex: 0xf8fafc,
      sssHex: 0xf59e0b,
      rimHex: 0xfbbf24,
      eyeHex: 0x22d3ee,
      baseHp: 460,
      baseArmor: 7,
      baseAtk: 18,
      baseSpeed: 1.46,
      loot: { name: '부장님의 HOLD ON 도장', icon: '🧱', tier: 'Rare' },
    },
    {
      bracket: 2,
      stageRange: '21~30단계',
      speciesKey: 'office_revisions',
      speciesTitle: '무한수정·화상회의 드론단',
      bodyHex: 0x38bdf8,
      bellyHex: 0xf5f3ff,
      sssHex: 0x0284c7,
      rimHex: 0xf43f5e,
      eyeHex: 0xfacc15,
      baseHp: 1850,
      baseArmor: 14,
      baseAtk: 30,
      baseSpeed: 1.54,
      loot: { name: '진짜최종_최종v2 수정펜', icon: '✏️', tier: 'Epic' },
    },
    {
      bracket: 3,
      stageRange: '31단계+',
      speciesKey: 'office_executives',
      speciesTitle: '상무·대표님 ASAP 친위대',
      bodyHex: 0xfb7185,
      bellyHex: 0xfff1f2,
      sssHex: 0xf43f5e,
      rimHex: 0xfacc15,
      eyeHex: 0xfde047,
      baseHp: 7400,
      baseArmor: 24,
      baseAtk: 46,
      baseSpeed: 1.62,
      loot: { name: '대표님의 황금 ASAP 의사봉', icon: '🔨', tier: 'Legendary' },
    },
  ];

  // Tactical Combat Roles + Dedicated Boss Archetype (Kingdom Rush / Arknights Inspired)
  const TACTICAL_ROLE_SPECS = {
    vanguard: {
      key: 'vanguard',
      title: '돌격병',
      roleBadge: '⚔️ 돌격병',
      icon: '⚔️',
      hpMult: 1.00,
      shieldMult: 0.00,
      armorBonus: 0,
      spdMult: 1.12,
      atkMult: 1.00,
      attackRange: 0.95,
      scaleMult: 1.12,
      hpBarColor: 0x22c55e,
    },
    shield_tank: {
      key: 'shield_tank',
      title: '방패병',
      roleBadge: '🛡️ 중갑 방패병',
      icon: '🛡️',
      hpMult: 1.55,
      shieldMult: 0.90,
      armorBonus: 6,
      spdMult: 0.82,
      atkMult: 1.20,
      attackRange: 1.05,
      scaleMult: 1.26,
      hpBarColor: 0x38bdf8,
    },
    arcane_ranger: {
      key: 'arcane_ranger',
      title: '마도사',
      roleBadge: '🔮 원거리 포격병',
      icon: '🔮',
      hpMult: 0.85,
      shieldMult: 0.00,
      armorBonus: 0,
      spdMult: 0.96,
      atkMult: 1.15,
      attackRange: 4.60,
      scaleMult: 1.14,
      hpBarColor: 0xc084fc,
    },
    support_shaman: {
      key: 'support_shaman',
      title: '주술사',
      roleBadge: '🚩 치유 샤먼',
      icon: '🚩',
      hpMult: 1.15,
      shieldMult: 0.30,
      armorBonus: 2,
      spdMult: 0.86,
      atkMult: 0.85,
      attackRange: 3.60,
      healInterval: 3.5,
      scaleMult: 1.18,
      hpBarColor: 0x4ade80,
    },
    boss: {
      key: 'boss',
      title: '군단장',
      roleBadge: '👑 군단장 보스',
      icon: '👑',
      hpMult: 6.50,
      shieldMult: 1.65,
      armorBonus: 10,
      spdMult: 0.78,
      atkMult: 1.85,
      attackRange: 1.38,
      scaleMult: 1.00,
      hpBarColor: 0xf43f5e,
    },
  };

  // Wave Story Chronicles across 4 Worldviews
  const WAVE_STORY_CHRONICLES = {
    fantasy: {
      worldTitle: '🏢 사무실 몰래 랜덤 디펜스: 칼퇴 성소 수호기',
      intro: {
        badge: 'SECRET OFFICE RANDOM DEFENSE',
        speaker: '🦄 칼퇴 수호자 뽕뽕이',
        title: '퇴근을 방해하는 10인의 오피스 적들 출현!',
        line: '“바탕화면 폴더·문서 방어막 미로를 따라 몰려온다! 길 주변 빈 땅을 클릭해 [🎲 랜덤 타워]를 소환하고 같은 타워 2개를 [✨ 합성]해 막아내자!”',
        accent: '#38bdf8',
      },
      waveMilestones: {
        1: { title: 'Stage 1 · 산더미 서류 & 메신저 폭탄 러시!', line: '📁 폴더·문서 미로 길 주변 빈 땅을 클릭하거나 [🎲 랜덤소환]으로 방어탑을 세우세요!' },
        2: { title: 'Stage 2 · 부장님 HOLD ON & 무한 수정 등장!', line: '⚠️ 같은 종류·등급 타워 2개를 [✨ 합성]하면 상위 등급(★2~★4) 랜덤 타워로 진화합니다!' },
        3: { title: 'Stage 3 · 야근 시계(11:55) & 화상 회의 드론!', line: '⚠️ 원거리 공격을 퍼붓는 야근 시계와 음소거 해제 드론을 저격/번개 타워로 요격하세요!' },
        4: { title: 'Stage 4 · 상무님 KPI 차트 & 월요병 슬라임!', line: '⚠️ 아이스 아메리카노 슬라임과 상무님의 회복 오라를 [Q] 유성우와 [E] 거대화로 돌파하세요!' },
        5: { title: 'Stage 5 · 대표님 (The CEO - FINAL BOSS) 강림!', line: '🔥 “오늘까지 ASAP!” 대표님의 붉은 회의 장판은 마우스 클릭 2타로 차단하세요!' },
      },
      bosses: [
        {
          bracket: 0,
          name: '대표님 (The CEO - FINAL BOSS)',
          title: '👑 황금 ASAP 의사봉의 지배자',
          introLine: '“퇴근이라고? 주말에 잠깐 볼까? 이 기획안 오늘까지 ASAP으로 다시 가져와!!”',
          phase2Line: '“감히 내 ASAP 결재를 미뤄?! 전사 긴급 회의 장판 강제 소집!!”',
        },
        {
          bracket: 1,
          name: '대표님 & 상무님 합동 감사단',
          title: '📈 KPI 무한 압박 총괄',
          introLine: '“실적이 왜 이 모양이야! 전 부서 퇴근 보류(HOLD ON) 및 야근 시계 가동!”',
          phase2Line: '“경고: 퇴근 게이지 위험! 황금 ASAP 메테오 장판 강제 개방!!”',
        },
        {
          bracket: 2,
          name: '진짜최종_최최종 대표님',
          title: '✏️ 무한 반려 & 수정의 제왕',
          introLine: '“내 반려 클립보드와 수정테이프를 뚫고 퇴근할 수 있을 것 같으냐?”',
          phase2Line: '“최종_진짜최종_v99로 전면 재작성하라!!”',
        },
        {
          bracket: 3,
          name: '초월자 대표님 (The CEO - APEX)',
          title: '👑 월요병과 야근의 절대군주',
          introLine: '“데스크톱의 칼퇴 수호자여, 99+ 메신저 폭탄 앞에 무릎 꿇어라!”',
          phase2Line: '“감히 정시 퇴근을 꿈꾸다니! 전사 비상 소집 장판을 견뎌보아라!”',
        },
      ],
      victory: {
        speaker: '🦄 칼퇴 수호기사 뽕뽕이',
        title: '✨ 사무실 몰래 디펜스 & 칼퇴근 대승리!',
        line: '“대표님과 10인의 야근 군단을 모두 물리쳤어! 보너스 골드로 무기와 타워를 강화하자!”',
      },
    },
    cyberpunk: {
      worldTitle: '🌃 네온 시티: 메인프레임 방화벽 수호',
      intro: {
        badge: 'NET-DEFENSE · 방화벽 가동',
        speaker: '🕶️ 오퍼레이터 제로',
        title: '블랙 아이스 해커 군단 침투!',
        line: '“뽕뽕이! 좌하단 양자 서버 코어가 뚫리기 전에 방패 기갑병과 해커 마도사를 부숴!”',
        accent: '#f43f5e',
      },
      waveMilestones: {
        1: { title: 'Stage 1 · 크롬 스카우트 패킷 침투', line: '고속 돌파형 돌격 드론과 방화벽 방패병이 접근합니다!' },
        2: { title: 'Stage 2 · 방패 방화벽 장갑대', line: '⚠️ 전면 실드 탱커의 에너지 방패를 집중 사격으로 붕괴시키세요!' },
        3: { title: 'Stage 3 · 바이러스 스나이퍼 전개', line: '⚠️ 후열 원거리 해커 마도사의 보라색 패킷탄을 먼저 끊으세요!' },
        4: { title: 'Stage 4 · 나노 복구 봇 합류', line: '⚠️ 아군 적을 수리하는 주술사 유닛을 [Q] 유성우로 제압하세요!' },
        5: { title: 'Stage 5 · 오버로드 백신 파괴 보스!', line: '🔥 붉은 EMP 예고 장판은 커서 클릭(강타) 2타로 차단할 수 있습니다!' },
      },
      bosses: [
        {
          bracket: 0,
          name: '네온 팬텀 K-9',
          title: '🦊 크롬 폭스 넷러너',
          introLine: '“방화벽이 꽤 귀여운데? 3분 안에 루트 권한을 탈취해주지!”',
          phase2Line: '“오버클럭 200%!! EMP 플라즈마 장판을 피할 수 있을까?!”',
        },
        {
          bracket: 1,
          name: '메카 타이탄 MK-II',
          title: '⚙️ 사이버 팩토리 수호기갑',
          introLine: '“시스템 장악 개시. 모든 방어 터렛 무력화 프로토콜 실행.”',
          phase2Line: '“코어 온도 임계점 돌파!! 전 구역 고압 스파크 방출!”',
        },
        {
          bracket: 2,
          name: '사이퍼 리퍼 V',
          title: '🛡️ 블랙 아이스 집행관',
          introLine: '“내 양자 룬 방패를 뚫고 서버를 지킬 수 있을 것 같으냐?”',
          phase2Line: '“암호 해독 완료! 데이터 소멸 장판을 전개한다!!”',
        },
        {
          bracket: 3,
          name: '제네시스 코어 오메가',
          title: '👑 네오 도쿄 최후의 AI',
          introLine: '“디지털 세계의 주인은 나다! 인간과 수호 펫을 소거한다!”',
          phase2Line: '“최종 셧다운 시퀀스 개시! 차원 바이러스 폭풍을 견뎌봐라!”',
        },
      ],
      victory: {
        speaker: '🦄 넷러너 뽕뽕이',
        title: '⚡ 해킹 웨이브 완벽 차단!',
        line: '“악성 군단 클리어! 확보한 크레딧으로 플라즈마 무장을 업그레이드하자!”',
      },
    },
    scifi: {
      worldTitle: '🚀 오비탈 스테이션: 다크매터 코어 방어',
      intro: {
        badge: 'ORBITAL ALERT · 궤도 방어',
        speaker: '🛰️ 함교 AI 아테나',
        title: '외계 보이드 함대 강습 부대 워프!',
        line: '“주 동력로를 사수하십시오! 발리스타와 아크 캐논, 전술 스킬을 총동원하세요!”',
        accent: '#60a5fa',
      },
      waveMilestones: {
        1: { title: 'Stage 1 · 궤도 정찰 포드 착륙', line: '외계 선봉대와 궤도 장갑병이 도킹 베이를 향해 돌격합니다!' },
        2: { title: 'Stage 2 · 플라즈마 실드 대열', line: '⚠️ 전면 궤도 방패를 집중 타격해 가드 브레이크를 유도하세요!' },
        3: { title: 'Stage 3 · 다크매터 저격수 출현', line: '⚠️ 원거리 에너지 볼트를 발사하는 마도사 유닛을 우선 제거하세요!' },
        4: { title: 'Stage 4 · 생체 재생 드론 배치', line: '⚠️ 주변 침략군을 회복시키는 주술사 개체를 먼저 격추하세요!' },
        5: { title: 'Stage 5 · 기함 사령관 강하!', line: '🔥 보스의 궤도 폭격 예고 원(Red AoE)은 커서 클릭으로 저지하세요!' },
      },
      bosses: [
        {
          bracket: 0,
          name: '보이드 제독 볼텍스',
          title: '🛸 성간 침략군 선봉장',
          introLine: '“이 정거장의 다크매터 코어는 우리 제국이 접수한다!”',
          phase2Line: '“주포 궤도 폭격 좌표 입력 완료! 붉은 타겟 구역을 소멸시켜라!”',
        },
        {
          bracket: 1,
          name: '오비탈 골렘 X-7',
          title: '⚙️ 심우주 중장갑 거신',
          introLine: '“선체 외부 장갑 전개. 방어선 돌파까지 12초.”',
          phase2Line: '“리액터 폭주! 중력자 충격파를 방사한다!!”',
        },
        {
          bracket: 2,
          name: '네뷸라 팔라딘 자르',
          title: '🛡️ 성운 기사단 단장',
          introLine: '“별빛 아래 내 포톤 방패를 깰 자는 존재하지 않는다!”',
          phase2Line: '“성운 심판 가동! 정거장을 산산조각 내주마!!”',
        },
        {
          bracket: 3,
          name: '코스모스 파괴신 보이드',
          title: '👑 은하계 정복 군주',
          introLine: '“작은 유니콘 수호자여, 은하 함대의 위압감 앞에 무릎 꿇어라!”',
          phase2Line: '“슈퍼노바 붕괴 프로토콜! 전 함대 일제 포격 개시!!”',
        },
      ],
      victory: {
        speaker: '🦄 우주 사령관 뽕뽕이',
        title: '🌟 궤도 스테이션 방어 완료!',
        line: '“침략군 격퇴! 획득한 코어로 오리할콘 아크포를 증축하자!”',
      },
    },
    cozy: {
      worldTitle: '🌼 코지 힐링 아일랜드: 낮잠 쿠션 성소',
      intro: {
        badge: 'COZY GUARD · 평화 수호',
        speaker: '🌼 정원사 요정',
        title: '장난꾸러기 솜사탕 친구들의 소동!',
        line: '“뽕뽕아~ 장난꾸러기들이 별사탕 쿠션을 탐내며 몰려와! 비눗방울과 포옹으로 진정시켜주자!”',
        accent: '#fde047',
      },
      waveMilestones: {
        1: { title: 'Stage 1 · 말랑 여우 소동 시작!', line: '장난꾸러기 젤리 여우들이 별사탕 성소를 향해 달려옵니다!' },
        2: { title: 'Stage 2 · 폭신 방석 방패대', line: '⚠️ 푹신한 방석을 앞세운 방패병을 톡톡 두드려 깨워주세요!' },
        3: { title: 'Stage 3 · 별사탕 마법사 등장', line: '⚠️ 멀리서 보라색 꿀방울을 던지는 장난꾸러기 마도사를 먼저 진정시키세요!' },
        4: { title: 'Stage 4 · 간식 나누미 주술사', line: '⚠️ 친구들에게 체력을 나눠주는 주술사를 [Q] 별똥별로 놀라게 해주세요!' },
        5: { title: 'Stage 5 · 낮잠 대장 보스 행차!', line: '🔥 붉은 딸기 시럽 예고 장판이 뜨면 톡톡 클릭해서 취소시키세요!' },
      },
      bosses: [
        {
          bracket: 0,
          name: '대왕 모찌 폭신왕',
          title: '👑 낮잠 방해꾼 대장',
          introLine: '“헤헤! 별빛 도시락이랑 쿠션은 전부 내 차지다~!”',
          phase2Line: '“간지럼 태우지 마~! 왕큰 딸기 시럽 방울을 던질 거야!!”',
        },
        {
          bracket: 1,
          name: '오르골 거인 팅클',
          title: '⚙️ 태엽 장난감 대장',
          introLine: '“딸랑딸랑~ 태엽 소리 들으면서 전부 낮잠 시간이다!”',
          phase2Line: '“태엽이 너무 빨리 감겼어!! 왕큰 멜로디 충격파 나간다~!”',
        },
        {
          bracket: 2,
          name: '베개 기사 펌킨',
          title: '🛡️ 푹신 요새 수호병',
          introLine: '“내 황금 구름 베개 방패는 뚫을 수 없을걸~!”',
          phase2Line: '“베개 깃털 대폭발! 폭신폭신 구름 소나기 받아라~!”',
        },
        {
          bracket: 3,
          name: '별사탕 드래곤 슈가',
          title: '👑 달콤한 섬의 장난왕',
          introLine: '“세상에서 제일 달콤한 도시락 파티를 차지하러 왔다!”',
          phase2Line: '“초대형 카라멜 유성우 소환! 모두 달콤함에 빠져봐라~!”',
        },
      ],
      victory: {
        speaker: '🦄 힐링 뽕뽕이',
        title: '🌈 평화로운 티타임 수호!',
        line: '“모두 사이좋게 돌아갔어! 수확한 작물과 물고기로 맛있는 도시락을 만들자!”',
      },
    },
  };

  const WORLDVIEW_THEMES = {
    fantasy: {
      key: 'fantasy',
      name: '🏰 판타지 왕국',
      hemiSky: 0xfff8fc,
      hemiGround: 0xdbeafe,
      keyColor: 0xfff5ea,
      fillColor: 0xffe8dc,
      rimColor: 0x93c5fd,
      portalColor: 0x38bdf8,
      weaponColor: [0x93c5fd, 0x38bdf8, 0xa855f7, 0xfacc15],
    },
    cyberpunk: {
      key: 'cyberpunk',
      name: '🌃 사이버펑크 네온 시티',
      hemiSky: 0xf5d0fe,
      hemiGround: 0x0f172a,
      keyColor: 0xe0f2fe,
      fillColor: 0x38bdf8,
      rimColor: 0xf43f5e,
      portalColor: 0xf43f5e,
      weaponColor: [0x22d3ee, 0xf43f5e, 0xd946ef, 0xfacc15],
    },
    scifi: {
      key: 'scifi',
      name: '🚀 SF 오비탈 스테이션',
      hemiSky: 0xe0f2fe,
      hemiGround: 0x1e293b,
      keyColor: 0xf8fafc,
      fillColor: 0x93c5fd,
      rimColor: 0x38bdf8,
      portalColor: 0x60a5fa,
      weaponColor: [0x60a5fa, 0x34d399, 0x818cf8, 0xfbbf24],
    },
    cozy: {
      key: 'cozy',
      name: '🌼 코지 힐링 아일랜드',
      hemiSky: 0xfef9c3,
      hemiGround: 0xd9f99d,
      keyColor: 0xffedd5,
      fillColor: 0xfef08a,
      rimColor: 0xfde047,
      portalColor: 0x38bdf8,
      weaponColor: [0xf9a8d4, 0x6ee7b7, 0xfde047, 0xc4b5fd],
    },
  };

  function makePlumpStarGeo(outerR = 0.22, innerR = 0.11, points = 5, depth = 0.06) {
    const s = new THREE.Shape();
    for (let i = 0; i < points * 2; i++) {
      const a = (i * Math.PI) / points - Math.PI * 0.5;
      const r = i % 2 === 0 ? outerR : innerR;
      const x = Math.cos(a) * r;
      const y = Math.sin(a) * r;
      if (i === 0) s.moveTo(x, y);
      else s.lineTo(x, y);
    }
    s.closePath();
    const g = new THREE.ExtrudeGeometry(s, {
      depth,
      bevelEnabled: true,
      bevelThickness: depth * 0.48,
      bevelSize: depth * 0.38,
      bevelSegments: 2,
    });
    g.center();
    return g;
  }

  const SHARED_GEO = {
    unitPlane: new THREE.PlaneGeometry(1, 1),
    ringBase: new THREE.RingGeometry(0.18, 0.30, 28),
    shadowDisc: new THREE.PlaneGeometry(1.18, 1.18),
    slashRibbon: new THREE.RingGeometry(0.32, 0.90, 28, 1, -Math.PI * 0.48, Math.PI * 0.96),
    whirlwindRibbon: new THREE.RingGeometry(0.38, 1.18, 36),
    particleSphere: new THREE.SphereGeometry(0.064, 8, 8),
    particleStar: makePlumpStarGeo(0.085, 0.038, 4, 0.025),
    meteorRock: new THREE.DodecahedronGeometry(0.36, 1),
    meteorCore: new THREE.SphereGeometry(0.24, 12, 12),
    meteorHalo: new THREE.SphereGeometry(0.50, 14, 12),
    arrowShaft: new THREE.CylinderGeometry(0.018, 0.014, 0.68, 8),
    arrowHead: new THREE.OctahedronGeometry(0.056, 0),
    arrowFeather: new THREE.BoxGeometry(0.08, 0.13, 0.01),
    bulletTracer: new THREE.CapsuleGeometry(0.036, 0.30, 6, 8),
    cannonShell: new THREE.SphereGeometry(0.13, 14, 12),
    cannonHalo: new THREE.SphereGeometry(0.22, 12, 10),
    plasmaOrb: new THREE.SphereGeometry(0.095, 12, 12),
    enemyBolt: new THREE.OctahedronGeometry(0.105, 1),
    frostOrb: new THREE.OctahedronGeometry(0.14, 0),
    starOrb: makePlumpStarGeo(0.22, 0.115, 5, 0.07),
    starComet: makePlumpStarGeo(0.16, 0.082, 5, 0.045),
    telegraphQuad: new THREE.PlaneGeometry(3.8, 3.8),
    shockwaveQuad: new THREE.PlaneGeometry(2.0, 2.0),
    ribbonQuad: new THREE.PlaneGeometry(1.0, 1.0),
    orb: new THREE.SphereGeometry(0.16, 12, 12),
    orbRing: new THREE.TorusGeometry(0.38, 0.034, 10, 28),
  };
  SHARED_GEO.arrowShaft.rotateX(Math.PI / 2);
  SHARED_GEO.arrowHead.rotateX(Math.PI / 2);
  SHARED_GEO.arrowHead.translate(0, 0, 0.34);
  SHARED_GEO.arrowFeather.translate(0, 0, -0.28);
  SHARED_GEO.bulletTracer.rotateX(Math.PI / 2);

  const SHARED_MAT = {
    softContactShadow: new THREE.ShaderMaterial({
      uniforms: {},
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        varying vec2 vUv;
        void main() {
          vec2 p = vUv * 2.0 - 1.0;
          float r2 = dot(p, p);
          if (r2 > 1.0) discard;
          float g = exp(-r2 * 3.1) * (1.0 - smoothstep(0.58, 1.0, sqrt(r2)));
          gl_FragColor = vec4(0.06, 0.09, 0.16, g * 0.36);
        }
      `,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
    bossAuraRing: new THREE.MeshBasicMaterial({
      color: 0xf43f5e,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.65,
      depthWrite: false,
      toneMapped: false,
    }),
  };

  // ===========================================================================
  // 2. Scene Hierarchy, Story Chronicle Banner & Tactical Skill HUD (DOM)
  // ===========================================================================
  const worldRoot = new THREE.Group();
  worldRoot.name = 'WorldRPGDefenseRoot';
  scene.add(worldRoot);

  const enemiesGroup = new THREE.Group();
  enemiesGroup.name = 'DesktopIndependentEnemies';
  worldRoot.add(enemiesGroup);

  const projectilesGroup = new THREE.Group();
  projectilesGroup.name = 'ProjectilesAndVFX';
  worldRoot.add(projectilesGroup);

  const excavationGroup = new THREE.Group();
  excavationGroup.visible = false;
  worldRoot.add(excavationGroup);

  const heroCombatShadow = new THREE.Mesh(SHARED_GEO.shadowDisc, SHARED_MAT.softContactShadow);
  heroCombatShadow.rotation.x = -Math.PI * 0.34;
  heroCombatShadow.scale.setScalar(1.20);
  heroCombatShadow.renderOrder = 3;
  heroCombatShadow.visible = false;
  worldRoot.add(heroCombatShadow);

  const partnerCombatShadow = new THREE.Mesh(SHARED_GEO.shadowDisc, SHARED_MAT.softContactShadow);
  partnerCombatShadow.rotation.x = -Math.PI * 0.34;
  partnerCombatShadow.scale.setScalar(1.16);
  partnerCombatShadow.renderOrder = 3;
  partnerCombatShadow.visible = false;
  worldRoot.add(partnerCombatShadow);

  const padTowersGroup = new THREE.Group();
  padTowersGroup.name = 'DesktopBuildPadTowers';
  padTowersGroup.visible = false;
  worldRoot.add(padTowersGroup);

  const TOWER_DEFS = OFFICE_TOWER_SPECS;
  function getTowerDef(typeKey) {
    const k = normalizeTowerTypeKey(typeKey);
    return k ? TOWER_DEFS[k] : null;
  }

  const PAD_SLOT_SPECS = [
    { id: 'pad_0', nx: 0.13, ny: 0.70, plotCost: 15, label: '서북쪽 성문 부지', slotIndex: 0 },
    { id: 'pad_1', nx: 0.31, ny: 0.75, plotCost: 20, label: '성벽 앞 초소 부지', slotIndex: 1 },
    { id: 'pad_2', nx: 0.19, ny: 0.50, plotCost: 20, label: '절벽 위 감시 부지', slotIndex: 2 },
    { id: 'pad_3', nx: 0.41, ny: 0.57, plotCost: 25, label: '중앙 성벽 요충지', slotIndex: 3 },
    { id: 'pad_4', nx: 0.35, ny: 0.31, plotCost: 25, label: '남서쪽 곡선 부지', slotIndex: 4 },
    { id: 'pad_5', nx: 0.55, ny: 0.45, plotCost: 30, label: '왕성 앞 왼편 부지', slotIndex: 5 },
    { id: 'pad_6', nx: 0.65, ny: 0.40, plotCost: 30, label: '왕성 수비 초소', slotIndex: 6 },
    { id: 'pad_7', nx: 0.89, ny: 0.37, plotCost: 35, label: '왕성 오른편 부지', slotIndex: 7 },
  ];

  // S-Curve Desktop Icon Maze Corridor Waypoint Chains (routing all spawns between the 3D Desktop Icon/Folder/Document Baffle Walls!)
  const LANE_WAYPOINTS = [
    MAZE_CORRIDOR_WAYPOINTS,
    MAZE_CORRIDOR_WAYPOINTS,
    MAZE_CORRIDOR_WAYPOINTS,
    MAZE_CORRIDOR_WAYPOINTS,
  ];

  // Story Banner & AAA 3D Defense Tactical Command Dock (DOM)
  let storyBannerTimer = null;
  let lastHudSyncAt = 0;
  let prevHudSnap = null;
  let lastPopoverGold = -1;
  let coachToastTimer = null;
  function ensureDefenseDomOverlays() {
    if (typeof document === 'undefined') return;
    if (!document.getElementById('defense-hud-styles')) {
      const styleEl = document.createElement('style');
      styleEl.id = 'defense-hud-styles';
      styleEl.textContent = `
        #defense-story-banner {
          position: fixed;
          top: 66px;
          left: 50%;
          transform: translateX(-50%) translateZ(0);
          width: max-content;
          min-width: min(300px, calc(100vw - 24px));
          max-width: min(580px, calc(100vw - 24px));
          padding: 12px 24px 13px;
          background: linear-gradient(165deg, rgba(20, 29, 48, 0.84) 0%, rgba(11, 16, 30, 0.90) 100%);
          border: 1px solid rgba(255, 255, 255, 0.16);
          border-radius: 18px;
          color: #f8fafc;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Malgun Gothic", sans-serif;
          text-align: center;
          z-index: 9998;
          pointer-events: none;
          box-shadow:
            0 8px 24px rgba(2, 6, 23, 0.36),
            inset 0 1px 0 rgba(255, 255, 255, 0.20),
            inset 0 0 18px rgba(255, 255, 255, 0.04),
            inset 0 -1px 2px rgba(2, 6, 23, 0.55);
          opacity: 0;
          transition: opacity 0.24s cubic-bezier(0.22, 1, 0.36, 1);
        }
        #kingshot-top-coin-pill {
          position: fixed;
          top: 18px;
          right: 24px;
          display: none;
          align-items: center;
          gap: 10px;
          padding: 6px 12px 6px 20px;
          border-radius: 999px;
          background: linear-gradient(180deg, rgba(46, 52, 64, 0.94), rgba(28, 33, 42, 0.96));
          border: 3px solid #f8fafc;
          box-shadow: 0 6px 18px rgba(0, 0, 0, 0.38), inset 0 2px 0 rgba(255, 255, 255, 0.18);
          color: #ffffff;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          font-size: 25px;
          font-weight: 900;
          letter-spacing: -0.4px;
          text-shadow: 0 2px 4px rgba(0, 0, 0, 0.65);
          z-index: 10005;
          pointer-events: auto;
          user-select: none;
          transition: transform 0.14s ease;
        }
        #kingshot-wave-header {
          position: fixed;
          top: 16px;
          left: 50%;
          transform: translateX(-50%);
          display: none;
          align-items: center;
          gap: 12px;
          padding: 7px 18px;
          border-radius: 999px;
          background: linear-gradient(180deg, #2596f3 0%, #1474d4 100%);
          border: 2.5px solid rgba(255, 255, 255, 0.85);
          box-shadow: 0 6px 20px rgba(14, 116, 214, 0.42), inset 0 2px 0 rgba(255, 255, 255, 0.35);
          color: #ffffff;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          font-size: 16px;
          font-weight: 900;
          letter-spacing: -0.2px;
          text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
          z-index: 10004;
          pointer-events: auto;
          user-select: none;
        }
        #ks-bg-toggle-btn {
          padding: 3px 9px;
          border-radius: 999px;
          border: 1.5px solid rgba(255, 255, 255, 0.65);
          background: rgba(15, 23, 42, 0.32);
          color: #f8fafc;
          font-size: 11px;
          font-weight: 800;
          cursor: pointer;
        }
        #defense-tactical-hud {
          position: fixed;
          bottom: 18px;
          left: 50%;
          transform: translateX(-50%) translateZ(0);
          display: none;
          align-items: stretch;
          gap: 12px;
          padding: 10px 16px;
          background: linear-gradient(165deg, rgba(20, 29, 48, 0.84) 0%, rgba(11, 16, 30, 0.90) 100%);
          border: 1px solid rgba(255, 255, 255, 0.16);
          border-radius: 20px;
          z-index: 9999;
          pointer-events: auto;
          user-select: none;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Malgun Gothic", sans-serif;
          box-shadow:
            0 10px 28px rgba(2, 6, 23, 0.40),
            inset 0 1px 0 rgba(255, 255, 255, 0.20),
            inset 0 0 20px rgba(255, 255, 255, 0.04),
            inset 0 -1px 2px rgba(2, 6, 23, 0.58);
        }
        #defense-tactical-hud::before {
          content: '';
          position: absolute;
          inset: 1px;
          border-radius: 19px;
          border: 1px solid rgba(255, 255, 255, 0.04);
          pointer-events: none;
        }
        .def-hud-section {
          display: flex;
          align-items: center;
          gap: 8px;
          position: relative;
        }
        .def-hud-divider {
          width: 1px;
          align-self: stretch;
          margin: 6px 2px;
          background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.16), rgba(255,255,255,0.02));
        }
        .def-telemetry-col {
          display: flex;
          flex-direction: column;
          justify-content: center;
          gap: 5px;
          min-width: 174px;
          padding: 7px 12px;
          background: rgba(9, 13, 24, 0.56);
          border: 1px solid rgba(255, 255, 255, 0.07);
          border-radius: 14px;
          box-shadow:
            inset 2px 2px 5px rgba(2, 6, 23, 0.68),
            inset -1px -1px 1px rgba(255, 255, 255, 0.06);
        }
        .def-bar-row {
          display: flex;
          flex-direction: column;
          gap: 2px;
        }
        .def-bar-meta {
          display: flex;
          justify-content: space-between;
          align-items: center;
          font-size: 10px;
          font-weight: 700;
          letter-spacing: 0.2px;
          color: #cbd5e1;
          white-space: nowrap;
        }
        .def-bar-track {
          position: relative;
          height: 6px;
          width: 100%;
          border-radius: 99px;
          background: rgba(6, 10, 20, 0.88);
          box-shadow: inset 1px 1px 3px rgba(0, 0, 0, 0.72), inset 0 -1px 0 rgba(255, 255, 255, 0.06);
          overflow: hidden;
        }
        .def-bar-fill {
          height: 100%;
          width: 100%;
          border-radius: 99px;
          transition: width 0.16s ease-out;
        }
        .def-skill-card {
          position: relative;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          width: 68px;
          height: 64px;
          padding: 5px 4px 4px;
          border-radius: 14px;
          border: 1px solid rgba(255, 255, 255, 0.13);
          background: linear-gradient(165deg, rgba(24, 34, 54, 0.78), rgba(13, 19, 33, 0.88));
          color: #f8fafc;
          cursor: pointer;
          overflow: hidden;
          transition: transform 0.14s cubic-bezier(0.22,1,0.36,1), filter 0.14s ease, border-color 0.16s ease;
          box-shadow:
            0 4px 10px rgba(2, 6, 23, 0.34),
            inset 1px 1px 0 rgba(255, 255, 255, 0.14),
            inset -1px -1px 2px rgba(2, 6, 23, 0.52);
        }
        .def-skill-card:hover:not(.is-cooling) {
          transform: translateY(-2px);
          filter: brightness(1.10);
          border-color: rgba(255, 255, 255, 0.28);
        }
        .def-skill-card:active {
          transform: translateY(1px) scale(0.98);
          box-shadow: inset 2px 2px 5px rgba(2, 6, 23, 0.65);
        }
        .def-skill-card[data-accent="fire"] {
          background: linear-gradient(165deg, rgba(58, 28, 24, 0.78), rgba(26, 14, 16, 0.88));
          border-color: rgba(251, 146, 60, 0.38);
        }
        .def-skill-card[data-accent="aegis"] {
          background: linear-gradient(165deg, rgba(18, 44, 66, 0.78), rgba(11, 24, 42, 0.88));
          border-color: rgba(56, 189, 248, 0.38);
        }
        .def-skill-card[data-accent="titan"] {
          background: linear-gradient(165deg, rgba(64, 22, 34, 0.78), rgba(28, 12, 22, 0.88));
          border-color: rgba(251, 113, 133, 0.42);
        }
        .def-skill-card.is-ready {
          box-shadow:
            0 4px 12px rgba(2, 6, 23, 0.36),
            inset 1px 1px 0 rgba(255, 255, 255, 0.16),
            inset -1px -1px 2px rgba(2, 6, 23, 0.50);
        }
        .def-skill-card.is-cooling {
          border-color: rgba(148, 163, 184, 0.16);
          filter: saturate(0.45) brightness(0.78);
        }
        .def-cd-wipe {
          z-index: 2;
          position: absolute;
          left: 0;
          right: 0;
          bottom: 0;
          height: var(--cd-pct, 0%);
          background: rgba(6, 10, 22, 0.82);
          border-top: 1px solid rgba(255, 255, 255, 0.24);
          pointer-events: none;
          transition: height 0.12s linear;
        }
        .def-cd-text {
          position: absolute;
          inset: 0;
          display: none;
          align-items: center;
          justify-content: center;
          font-size: 14.5px;
          font-weight: 800;
          color: #f8fafc;
          text-shadow: 0 1px 4px rgba(2, 6, 23, 0.85);
          z-index: 3;
          pointer-events: none;
        }
        .def-skill-card.is-cooling .def-cd-text {
          display: flex;
        }
        .def-keycap {
          position: absolute;
          top: 4px;
          left: 5px;
          min-width: 16px;
          height: 15px;
          padding: 0 4px;
          border-radius: 5px;
          background: rgba(15, 23, 42, 0.72);
          border: 1px solid rgba(255, 255, 255, 0.16);
          font-size: 9px;
          font-weight: 800;
          line-height: 13px;
          color: #e2e8f0;
          text-align: center;
          z-index: 4;
          box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10);
        }
        .def-slot-icon {
          width: 24px;
          height: 24px;
          margin-top: 5px;
          margin-bottom: 2px;
          filter: drop-shadow(0 1px 2px rgba(2, 6, 23, 0.45));
          z-index: 1;
        }
        .def-slot-label {
          font-size: 10.5px;
          font-weight: 700;
          letter-spacing: -0.2px;
          color: #f1f5f9;
          z-index: 1;
        }
        .def-wep-card {
          position: relative;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          width: 58px;
          height: 64px;
          padding: 5px 4px 4px;
          border-radius: 13px;
          border: 1px solid rgba(255, 255, 255, 0.10);
          background: linear-gradient(165deg, rgba(22, 30, 48, 0.72), rgba(12, 17, 30, 0.84));
          color: #94a3b8;
          cursor: pointer;
          transition: transform 0.12s ease, border-color 0.14s ease, box-shadow 0.14s ease;
          box-shadow:
            0 3px 8px rgba(2, 6, 23, 0.28),
            inset 1px 1px 0 rgba(255, 255, 255, 0.10),
            inset -1px -1px 2px rgba(2, 6, 23, 0.48);
        }
        .def-wep-card:hover {
          transform: translateY(-2px);
          border-color: rgba(255, 255, 255, 0.24);
          color: #f8fafc;
        }
        .def-wep-card.is-equipped {
          border-color: rgba(56, 189, 248, 0.65);
          background: linear-gradient(165deg, rgba(24, 52, 82, 0.84), rgba(14, 30, 52, 0.92));
          color: #f8fafc;
          box-shadow:
            0 4px 12px rgba(14, 165, 233, 0.22),
            inset 1px 1px 0 rgba(255, 255, 255, 0.22),
            inset -1px -1px 2px rgba(2, 6, 23, 0.52);
          transform: translateY(-1px);
        }
        .def-wep-card .def-keycap {
          border-color: rgba(255, 255, 255, 0.12);
          color: #94a3b8;
        }
        .def-wep-card.is-equipped .def-keycap {
          border-color: rgba(56, 189, 248, 0.55);
          color: #7dd3fc;
          background: rgba(12, 74, 110, 0.72);
        }
        #def-live-coach-toast {
          position: fixed;
          bottom: 112px;
          left: 50%;
          transform: translateX(-50%) translateY(6px);
          padding: 8px 18px;
          border-radius: 999px;
          background: linear-gradient(165deg, rgba(20, 29, 48, 0.86), rgba(10, 15, 28, 0.92));
          border: 1px solid rgba(255, 255, 255, 0.17);
          color: #f8fafc;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Malgun Gothic", sans-serif;
          font-size: 12px;
          font-weight: 700;
          letter-spacing: -0.2px;
          z-index: 10000;
          pointer-events: none;
          opacity: 0;
          transition: opacity 0.22s ease, transform 0.22s ease;
          box-shadow:
            0 6px 18px rgba(2, 6, 23, 0.36),
            inset 0 1px 0 rgba(255, 255, 255, 0.18),
            inset 0 0 14px rgba(255, 255, 255, 0.04);
          white-space: nowrap;
        }
        #def-live-coach-toast.visible {
          opacity: 1;
          transform: translateX(-50%) translateY(0);
        }
        #defense-pad-popover {
          position: fixed;
          display: none;
          min-width: 252px;
          max-width: 300px;
          padding: 13px 14px;
          border-radius: 18px;
          background: linear-gradient(165deg, rgba(20, 29, 48, 0.86), rgba(10, 15, 28, 0.92));
          border: 1px solid rgba(255, 255, 255, 0.17);
          color: #f8fafc;
          z-index: 10010;
          pointer-events: auto;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Malgun Gothic", sans-serif;
          box-shadow:
            0 12px 28px rgba(2, 6, 23, 0.44),
            inset 0 1px 0 rgba(255, 255, 255, 0.20),
            inset 0 0 16px rgba(255, 255, 255, 0.04),
            inset 0 -1px 2px rgba(2, 6, 23, 0.55);
        }
        .def-pad-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 7px;
          margin-top: 9px;
        }
        .def-pad-btn {
          display: flex;
          flex-direction: column;
          align-items: flex-start;
          gap: 2px;
          padding: 7px 9px;
          border-radius: 11px;
          border: 1px solid rgba(255, 255, 255, 0.10);
          background: rgba(24, 34, 54, 0.68);
          color: #e2e8f0;
          cursor: pointer;
          font-size: 11px;
          font-weight: 700;
          text-align: left;
          box-shadow: inset 1px 1px 0 rgba(255, 255, 255, 0.08), inset -1px -1px 2px rgba(2, 6, 23, 0.45);
          transition: transform 0.1s ease, border-color 0.12s ease, background 0.12s ease;
        }
        .def-pad-btn:hover:not(:disabled) {
          transform: translateY(-1px);
          border-color: rgba(56, 189, 248, 0.55);
          background: rgba(36, 50, 76, 0.84);
        }
        .def-pad-btn:disabled {
          opacity: 0.42;
          cursor: not-allowed;
        }
        #defense-defeat-report {
          position: fixed;
          top: 50%;
          left: 50%;
          transform: translate(-50%, -50%);
          display: none;
          width: min(560px, 92vw);
          max-height: 86vh;
          overflow-y: auto;
          padding: 20px 22px;
          border-radius: 22px;
          background: linear-gradient(165deg, rgba(20, 29, 48, 0.88), rgba(10, 15, 28, 0.94));
          border: 1px solid rgba(255, 255, 255, 0.17);
          color: #f8fafc;
          z-index: 10020;
          pointer-events: auto;
          font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Malgun Gothic", sans-serif;
          box-shadow:
            0 18px 42px rgba(2, 6, 23, 0.52),
            inset 0 1px 0 rgba(255, 255, 255, 0.16),
            inset 0 -1px 2px rgba(2, 6, 23, 0.58);
        }
        .def-diag-card {
          margin-top: 8px;
          padding: 10px 12px;
          border-radius: 13px;
          background: rgba(15, 23, 42, 0.62);
          border: 1px solid rgba(255, 255, 255, 0.09);
          box-shadow: inset 1px 1px 2px rgba(2, 6, 23, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.06);
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
        }
        .def-diag-cta {
          padding: 6px 12px;
          border-radius: 9px;
          border: 1px solid rgba(56, 189, 248, 0.45);
          background: linear-gradient(180deg, rgba(14, 116, 144, 0.78), rgba(12, 74, 110, 0.88));
          color: #e0f2fe;
          font-size: 11px;
          font-weight: 700;
          cursor: pointer;
          white-space: nowrap;
          box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
        }
      `;
      document.head.appendChild(styleEl);
    }

    if (!document.getElementById('defense-story-banner')) {
      const banner = document.createElement('div');
      banner.id = 'defense-story-banner';
      banner.innerHTML = '<div id="dsb-badge" style="display:inline-block;padding:2px 10px;border-radius:999px;background:rgba(15,23,42,0.58);border:1px solid rgba(255,255,255,0.12);font-size:10.5px;font-weight:700;color:#38bdf8;letter-spacing:0.6px;text-transform:uppercase;"></div>'
        + '<div id="dsb-title" style="font-size:15px;font-weight:700;color:#f8fafc;margin:6px 0 3px;letter-spacing:-0.3px;"></div>'
        + '<div id="dsb-line" style="font-size:12px;color:#cbd5e1;line-height:1.45;font-weight:500;letter-spacing:-0.15px;"></div>';
      document.body.appendChild(banner);
    }

    if (!document.getElementById('def-live-coach-toast')) {
      const toast = document.createElement('div');
      toast.id = 'def-live-coach-toast';
      document.body.appendChild(toast);
    }

    if (!document.getElementById('kingshot-top-coin-pill')) {
      const coinPill = document.createElement('div');
      coinPill.id = 'kingshot-top-coin-pill';
      coinPill.innerHTML = `<span id="ks-coin-val">0</span>`
        + `<svg width="30" height="30" viewBox="0 0 36 36" fill="none">`
        + `<circle cx="18" cy="18" r="16" fill="#fbbf24" stroke="#92400e" stroke-width="2.5"/>`
        + `<circle cx="18" cy="18" r="12" fill="#f59e0b" stroke="#fef08a" stroke-width="1.6"/>`
        + `<path d="M12 22L13.5 14.5L18 17.5L22.5 14.5L24 22H12Z" fill="#fef08a" stroke="#b45309" stroke-width="1.2" stroke-linejoin="round"/>`
        + `</svg>`;
      coinPill.addEventListener('pointerdown', (e) => { e.stopPropagation(); });
      document.body.appendChild(coinPill);
    }

    if (!document.getElementById('kingshot-wave-header')) {
      const hdr = document.createElement('div');
      hdr.id = 'kingshot-wave-header';
      hdr.innerHTML = `<span id="ks-wave-title">⚔️ 적군 막기 · WAVE 1</span>`
        + `<span id="ks-wave-remain" style="font-size:13px;font-weight:800;background:rgba(15,23,42,0.32);padding:2px 10px;border-radius:999px;">적군 0</span>`
        + `<button id="ks-bg-toggle-btn" title="풀밭 왕국 배경 / 투명 바탕화면 전환">🌿 숲 배경</button>`;
      hdr.addEventListener('pointerdown', (e) => { e.stopPropagation(); });
      document.body.appendChild(hdr);
      const bgBtn = document.getElementById('ks-bg-toggle-btn');
      if (bgBtn) {
        bgBtn.onclick = (ev) => {
          if (ev) ev.stopPropagation();
          combatState.opaqueTerrain = combatState.opaqueTerrain === false;
          bgBtn.textContent = combatState.opaqueTerrain ? '🌿 숲 배경' : '🖥️ 바탕화면';
          rebuildDynamicDesktopPath();
        };
      }
    }

    if (!document.getElementById('defense-pad-popover')) {
      const pop = document.createElement('div');
      pop.id = 'defense-pad-popover';
      pop.addEventListener('pointerdown', (e) => { e.stopPropagation(); });
      document.body.appendChild(pop);
    }

    if (!document.getElementById('defense-defeat-report')) {
      const rep = document.createElement('div');
      rep.id = 'defense-defeat-report';
      rep.addEventListener('pointerdown', (e) => { e.stopPropagation(); });
      document.body.appendChild(rep);
    }

    if (!document.getElementById('defense-tactical-hud')) {
      const hud = document.createElement('div');
      hud.id = 'defense-tactical-hud';
      hud.innerHTML = `
        <div class="def-telemetry-col">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;white-space:nowrap;">
            <span id="def-hud-wave" style="font-size:11px;font-weight:800;color:#f8fafc;letter-spacing:-0.1px;white-space:nowrap;">STAGE 1</span>
            <span id="def-readiness-pill" style="font-size:10px;font-weight:700;padding:1px 7px;border-radius:99px;background:rgba(34,197,94,0.18);border:1px solid rgba(74,222,128,0.28);color:#86efac;white-space:nowrap;">🟢 우세</span>
          </div>
          <div style="height:4px;width:100%;border-radius:99px;background:rgba(6,10,20,0.88);overflow:hidden;">
            <div id="def-wave-prog-fill" style="height:100%;width:0%;border-radius:99px;background:linear-gradient(90deg,#38bdf8,#facc15);transition:width 0.18s ease-out;"></div>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;white-space:nowrap;">
            <span id="def-next-boss-pill" style="font-size:9.5px;font-weight:800;color:#fca5a5;white-space:nowrap;">👑 보스 대기</span>
            <span id="def-synergy-pill" style="font-size:9.5px;font-weight:800;color:#fde047;white-space:nowrap;">⚡ 시너지 대기</span>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;white-space:nowrap;">
            <span id="def-typing-pill" style="font-size:10px;font-weight:700;color:#93c5fd;white-space:nowrap;">⭐ Lv.1</span>
            <span id="def-tower-slots-pill" style="font-size:10px;font-weight:800;color:#c084fc;white-space:nowrap;">🗼 1/1기</span>
            <span id="def-hud-gold" style="font-size:10.5px;font-weight:800;color:#fbbf24;white-space:nowrap;">0 G</span>
          </div>
          <div class="def-bar-row">
            <div class="def-bar-meta"><span>HERO</span><span id="def-hero-hp-txt">100%</span></div>
            <div class="def-bar-track"><div id="def-hero-hp-bar" class="def-bar-fill" style="background:linear-gradient(90deg,#16a34a,#4ade80);"></div></div>
          </div>
          <div class="def-bar-row">
            <div class="def-bar-meta"><span>${PARTNER_LABEL}</span><span id="def-partner-hp-txt">100%</span></div>
            <div class="def-bar-track"><div id="def-partner-hp-bar" class="def-bar-fill" style="background:linear-gradient(90deg,#059669,#fde047);"></div></div>
          </div>
          <div class="def-bar-row">
            <div class="def-bar-meta"><span>NEXUS</span><span id="def-base-hp-txt">100%</span></div>
            <div class="def-bar-track"><div id="def-base-hp-bar" class="def-bar-fill" style="background:linear-gradient(90deg,#0284c7,#38bdf8);"></div></div>
          </div>
        </div>
        <div class="def-hud-divider"></div>
        <div class="def-hud-section">
          <button id="tac-btn-q" class="def-skill-card is-ready" data-accent="fire" title="전술 유성우 폭격 [Q]">
            <span class="def-keycap">Q</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <path d="M25 5L14 16" stroke="#fde047" stroke-width="2.4" stroke-linecap="round"/>
              <path d="M27 11L19 19" stroke="#fb923c" stroke-width="2" stroke-linecap="round"/>
              <circle cx="12" cy="20" r="6.5" fill="url(#mGrad)" stroke="#fef08a" stroke-width="1.5"/>
              <defs><radialGradient id="mGrad" cx="35%" cy="35%"><stop offset="0%" stop-color="#fef08a"/><stop offset="55%" stop-color="#f97316"/><stop offset="100%" stop-color="#9a3412"/></radialGradient></defs>
            </svg>
            <span class="def-slot-label">유성우</span>
            <div class="def-cd-wipe"></div>
            <div class="def-cd-text"></div>
          </button>
          <button id="tac-btn-w" class="def-skill-card is-ready" data-accent="aegis" title="성소 절대방어막 + 수리 [W]">
            <span class="def-keycap">W</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <path d="M16 4L26 8.2V15.6C26 21.8 21.7 26.8 16 28.5C10.3 26.8 6 21.8 6 15.6V8.2L16 4Z" fill="#0ea5e9" fill-opacity="0.35" stroke="#7dd3fc" stroke-width="2"/>
              <path d="M16 9V23M11 16H21" stroke="#e0f2fe" stroke-width="2.4" stroke-linecap="round"/>
            </svg>
            <span class="def-slot-label">보호막</span>
            <div class="def-cd-wipe"></div>
            <div class="def-cd-text"></div>
          </button>
          <button id="tac-btn-e" class="def-skill-card is-ready" data-accent="titan" title="거대화 오버드라이브 [E]">
            <span class="def-keycap">E</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <path d="M16 4C19.5 9.2 24 12.2 24 18.2C24 23.2 20.4 27 16 27C11.6 27 8 23.2 8 18.2C8 14.3 10.6 11.4 12.6 9.2C13 11.8 14.4 12.8 15.6 11.4C16.2 9.4 15.8 6.4 16 4Z" fill="#ef4444" stroke="#fde047" stroke-width="1.6"/>
              <path d="M16 14.5C17.8 16.5 19.2 18.2 19.2 20.5C19.2 22.4 17.8 24 16 24C14.2 24 12.8 22.4 12.8 20.5C12.8 18.2 14.2 16.5 16 14.5Z" fill="#fef08a"/>
            </svg>
            <span class="def-slot-label">거대화</span>
            <div class="def-cd-wipe"></div>
            <div class="def-cd-text"></div>
          </button>
        </div>
        <div class="def-hud-divider"></div>
        <div class="def-hud-section">
          <button id="tac-wep-fist" class="def-wep-card" title="맨손 격투 [1]">
            <span class="def-keycap">1</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <rect x="7" y="11" width="18" height="13" rx="5" fill="#fbbf24" fill-opacity="0.24" stroke="#fde047" stroke-width="1.8"/>
              <path d="M11 11V8M16 11V7.5M21 11V8.5" stroke="#fef08a" stroke-width="2" stroke-linecap="round"/>
            </svg>
            <span class="def-slot-label">맨손</span>
          </button>
          <button id="tac-wep-sword" class="def-wep-card" title="성검 참격 [2]">
            <span class="def-keycap">2</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <path d="M24.5 5.5L26 11L13.5 23.5L8.5 18.5L21 6L24.5 5.5Z" fill="#38bdf8" fill-opacity="0.32" stroke="#bae6fd" stroke-width="1.8"/>
              <path d="M7 20L12 25M6.5 25.5L9.5 22.5" stroke="#fde047" stroke-width="2.2" stroke-linecap="round"/>
            </svg>
            <span class="def-slot-label">성검</span>
          </button>
          <button id="tac-wep-bow" class="def-wep-card" title="별빛 활 [3]">
            <span class="def-keycap">3</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <path d="M10 6C20 8.5 20 23.5 10 26" stroke="#c084fc" stroke-width="2.4" stroke-linecap="round"/>
              <path d="M10 6V26" stroke="#e2e8f0" stroke-width="1.2"/>
              <path d="M7 16H25M22 13L25.5 16L22 19" stroke="#fde047" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <span class="def-slot-label">장궁</span>
          </button>
          <button id="tac-wep-gun" class="def-wep-card" title="마도 캐논건 [4]">
            <span class="def-keycap">4</span>
            <svg class="def-slot-icon" viewBox="0 0 32 32" fill="none">
              <rect x="6" y="11" width="18" height="7" rx="2" fill="#f43f5e" fill-opacity="0.3" stroke="#fda4af" stroke-width="1.8"/>
              <path d="M10 18L8 25H13L15 18" fill="#475569" stroke="#cbd5e1" stroke-width="1.5"/>
              <circle cx="26.5" cy="14.5" r="2.2" fill="#fde047"/>
            </svg>
            <span class="def-slot-label">총포</span>
          </button>
        </div>
        <div class="def-hud-divider"></div>
        <div class="def-hud-section">
          <button id="tac-btn-gacha" class="def-wep-card is-equipped" style="border-color:rgba(250,204,21,0.55);width:66px;" title="빈자리에 랜덤 타워(LV.1~2) 소환 [R]">
            <span class="def-keycap" style="color:#fde047;border-color:rgba(250,204,21,0.5);">R</span>
            <span style="font-size:15px;line-height:1;">🗼</span>
            <span id="tac-btn-gacha-lbl" class="def-slot-label" style="color:#fef08a;">랜덤 40G</span>
          </button>
          <button id="tac-btn-merge" class="def-wep-card" style="border-color:rgba(192,132,252,0.48);width:64px;" title="같은 종류·등급 타워 2개를 상위 등급으로 즉시 합성 [M]">
            <span class="def-keycap" style="color:#e9d5ff;">M</span>
            <span style="font-size:15px;line-height:1;">🔼</span>
            <span id="tac-btn-merge-lbl" class="def-slot-label" style="color:#e9d5ff;">타워합성</span>
          </button>
          <button id="tac-btn-folder" class="def-wep-card" style="border-color:rgba(56,189,248,0.42);width:60px;" title="길목에 📁 새 폴더 방어막 추가 설치 (인접 사거리 +18%) [F]">
            <span class="def-keycap" style="color:#7dd3fc;">F</span>
            <span style="font-size:15px;line-height:1;">🧱</span>
            <span class="def-slot-label" style="color:#bae6fd;">폴더 45G</span>
          </button>
        </div>
        <div class="def-hud-divider"></div>
        <div class="def-hud-section">
          <button id="tac-item-hp" class="def-wep-card" title="생명 회복 물약 사용 [5]">
            <span class="def-keycap">5</span>
            <span style="font-size:15px;line-height:1;">🧪</span>
            <span id="tac-item-hp-cnt" class="def-slot-label">포션 0</span>
          </button>
          <button id="tac-item-haste" class="def-wep-card" title="질풍 가속 비약 사용 [6]">
            <span class="def-keycap">6</span>
            <span style="font-size:15px;line-height:1;">⚡</span>
            <span id="tac-item-haste-cnt" class="def-slot-label">가속 0</span>
          </button>
          <button id="tac-btn-retreat" class="def-wep-card" style="border-color:rgba(248,113,113,0.32);" title="디펜스 후퇴 및 종료 [ESC]">
            <span class="def-keycap">ESC</span>
            <span style="font-size:14px;line-height:1;">🏳️</span>
            <span class="def-slot-label" style="color:#fca5a5;">후퇴</span>
          </button>
        </div>
      `;
      document.body.appendChild(hud);

      const bindHudBtn = (id, fn) => {
        const el = document.getElementById(id);
        if (!el) return;
        let lastTs = 0;
        const handler = (ev) => {
          if (ev) ev.stopPropagation();
          const now = Date.now();
          if (now - lastTs < 180) return;
          lastTs = now;
          fn();
        };
        el.onpointerdown = handler;
        el.onclick = handler;
      };
      bindHudBtn('tac-btn-q', () => triggerTacticalSkill('Q'));
      bindHudBtn('tac-btn-w', () => triggerTacticalSkill('W'));
      bindHudBtn('tac-btn-e', () => triggerTacticalSkill('E'));
      bindHudBtn('tac-wep-fist', () => setWeaponType('fist'));
      bindHudBtn('tac-wep-sword', () => setWeaponType('sword'));
      bindHudBtn('tac-wep-bow', () => setWeaponType('bow'));
      bindHudBtn('tac-wep-gun', () => setWeaponType('gun'));
      bindHudBtn('tac-btn-gacha', () => summonRandomTowerAuto());
      bindHudBtn('tac-btn-merge', () => autoMergeBestMatchingTowers());
      bindHudBtn('tac-btn-folder', () => deployExtraFolderBarricade());
      bindHudBtn('tac-item-hp', () => tryUseBattleQuickItem('hp_potion'));
      bindHudBtn('tac-item-haste', () => tryUseBattleQuickItem('haste_elixir'));
      bindHudBtn('tac-btn-retreat', () => retreatFromDefense());
      hud.addEventListener('pointerdown', (e) => { e.stopPropagation(); });
    }
  }

  function showDefenseStoryBanner(badge, title, line, accent = '#38bdf8', durationMs = 4200) {
    ensureDefenseDomOverlays();
    const banner = document.getElementById('defense-story-banner');
    if (!banner) return;
    const elBadge = document.getElementById('dsb-badge');
    const elTitle = document.getElementById('dsb-title');
    const elLine = document.getElementById('dsb-line');
    if (elBadge) {
      elBadge.textContent = badge || '';
      elBadge.style.color = accent;
      elBadge.style.borderColor = 'rgba(255, 255, 255, 0.14)';
    }
    if (elTitle) elTitle.textContent = title || '';
    if (elLine) elLine.textContent = line || '';
    banner.style.borderColor = 'rgba(255, 255, 255, 0.16)';
    banner.style.opacity = '1';
    if (storyBannerTimer) clearTimeout(storyBannerTimer);
    storyBannerTimer = setTimeout(() => {
      if (banner) banner.style.opacity = '0';
    }, durationMs);
  }

  function computeActiveOfficeSynergy() {
    const uniqueTypes = new Set();
    let highGroundBuffedCount = 0;
    for (let i = 0; i < buildPads.length; i++) {
      const p = buildPads[i];
      if (!p || !p.type || (p.level || 0) <= 0) continue;
      const nt = normalizeTowerTypeKey(p.type);
      if (nt) uniqueTypes.add(nt);
      if (p.hasHighGroundBuff) highGroundBuffedCount += 1;
    }
    const cnt = uniqueTypes.size;
    if (cnt >= 4) {
      return { count: cnt, highGroundCount: highGroundBuffedCount, label: '🚌4종 칼퇴완전체 (공+35%·속+25%)', dmgMult: 1.35, spdMult: 1.25, goldBonus: 4 };
    }
    if (cnt === 3) {
      return { count: cnt, highGroundCount: highGroundBuffedCount, label: '📩3종 반려폭격 (공+22%·속+18%)', dmgMult: 1.22, spdMult: 1.18, goldBonus: 2 };
    }
    if (cnt === 2) {
      return { count: cnt, highGroundCount: highGroundBuffedCount, label: '☕2종 카페인각성 (공+5%·속+15%)', dmgMult: 1.05, spdMult: 1.15, goldBonus: 1 };
    }
    return { count: cnt, highGroundCount: highGroundBuffedCount, label: '⚡ 시너지 대기 (2종+)', dmgMult: 1.0, spdMult: 1.0, goldBonus: 0 };
  }

  function triggerChronicleStoryBanner(eventKind, waveNum = 1, bossObj = null) {
    const ch = WAVE_STORY_CHRONICLES[rpgState.worldview] || WAVE_STORY_CHRONICLES.fantasy;
    const waveBoss = (bossObj && bossObj.officeSpec) ? bossObj.officeSpec : pickWaveBossOfficeSpec(waveNum);
    if (eventKind === 'intro') {
      const title = waveBoss ? `STAGE ${waveNum} · ${waveBoss.waveTitleKr || waveBoss.nameKr}` : ch.intro.title;
      const line = waveBoss ? (waveBoss.waveBriefKr || ch.intro.line) : ch.intro.line;
      const accent = (waveBoss && waveBoss.accentCss) || ch.intro.accent;
      showDefenseStoryBanner(`${ch.worldTitle} | ${ch.intro.badge}`, title, line, accent, 4600);
    } else if (eventKind === 'boss_intro') {
      const bName = waveBoss ? `👑 BOSS [${waveBoss.num}] ${waveBoss.nameKr} (${waveBoss.nameEn})` : (bossObj?.name || '보스 출현!');
      const bLine = waveBoss ? (waveBoss.bossIntroLine || waveBoss.callout) : '결전을 준비하세요!';
      showDefenseStoryBanner(`🚨 BOSS WAVE ${waveNum} 결전`, bName, bLine, '#f43f5e', 4800);
    } else if (eventKind === 'boss_phase2') {
      const p2 = (bossObj && bossObj.officeSpec && bossObj.officeSpec.bossPhase2Line)
        || (waveBoss && waveBoss.bossPhase2Line)
        || '“전력 개방! 붉은 경고 장판을 클릭해 차단하라!!”';
      showDefenseStoryBanner('🔥 BOSS PHASE 2 광폭화!', bossObj ? bossObj.name : (waveBoss?.nameKr || '보스 각성'), p2, '#ef4444', 4400);
    } else if (eventKind === 'victory') {
      const vTitle = waveBoss ? `✨ STAGE ${waveNum} · [${waveBoss.num}] ${waveBoss.nameKr} 격파!` : ch.victory.title;
      const vLine = (waveBoss && waveBoss.victoryLine) || ch.victory.line;
      showDefenseStoryBanner(`✨ ${ch.victory.speaker}`, vTitle, vLine, '#4ade80', 4400);
    }
  }

  function showDefenseNotice(text, accent = '#38bdf8') {
    const clean = String(text || '').trim();
    if (!clean) return false;
    const lines = clean.split('\n');
    const title = lines[0] || '';
    const detail = lines.slice(1).join(' · ') || '';
    showDefenseStoryBanner('⚔️ 전술 알림', title, detail, accent, 3200);
    return true;
  }

  function updateTacticalHudVisibility(visible) {
    const hud = typeof document !== 'undefined' ? document.getElementById('defense-tactical-hud') : null;
    const coinPill = typeof document !== 'undefined' ? document.getElementById('kingshot-top-coin-pill') : null;
    const waveHdr = typeof document !== 'undefined' ? document.getElementById('kingshot-wave-header') : null;
    if (coinPill) coinPill.style.display = visible ? 'flex' : 'none';
    if (waveHdr) waveHdr.style.display = visible ? 'flex' : 'none';
    if (!hud) return;
    if (!visible) {
      if (hud.style.display !== 'none') hud.style.display = 'none';
      prevHudSnap = null;
      return;
    }
    if (hud.style.display !== 'flex') hud.style.display = 'flex';

    const nowMs = (typeof performance !== 'undefined') ? performance.now() : Date.now();
    lastHudSyncAt = nowMs;

    let aliveEnemiesCount = 0;
    for (let i = 0; i < activeEnemies.length; i++) {
      if (activeEnemies[i].dyingTimer < 0) aliveEnemiesCount++;
    }
    const aliveCount = aliveEnemiesCount + (combatState.enemiesToSpawn || 0);
    const totalWaveCnt = Math.max(aliveCount, combatState.waveTotalCount || 24);
    const progPct = combatState.mode === 'WAVE_DEFENSE'
      ? Math.max(0, Math.min(100, Math.round(((totalWaveCnt - aliveCount) / Math.max(1, totalWaveCnt)) * 100)))
      : 0;
    const waveStr = combatState.mode === 'WAVE_DEFENSE'
      ? `STAGE ${combatState.wave} · ${aliveCount}/${totalWaveCnt}`
      : `SKIRMISH · 적 ${aliveCount}`;
    const waveBossSpec = pickWaveBossOfficeSpec(combatState.wave || 1);
    const bossAlive = activeEnemies.some((en) => en.dyingTimer < 0 && en.isBoss);
    const nextBossTxt = bossAlive
      ? `🔥 ${waveBossSpec.nameKr} 교전 중!`
      : (combatState.bossSpawnedThisWave ? `✅ 보스 격파` : `👑 보스: [${waveBossSpec.num}] ${waveBossSpec.nameKr}`);
    const synInfo = computeActiveOfficeSynergy();
    const gachaCostNow = getRandomSummonCost();
    const goldVal = Math.floor(rpgState.gold || 0);
    if (combatState.selectedPadId && goldVal !== lastPopoverGold) {
      const popEl = typeof document !== 'undefined' ? document.getElementById('defense-pad-popover') : null;
      if (!popEl || !popEl.matches(':hover')) {
        lastPopoverGold = goldVal;
        openBuildPadPopover(combatState.selectedPadId);
      }
    }
    const hMax = Math.max(1, combatState.heroMaxHp || 1);
    const hCur = Math.max(0, Math.round(combatState.heroHp));
    const hPct = Math.max(0, Math.min(100, Math.round((combatState.heroHp / hMax) * 100)));
    const pMax = Math.max(1, combatState.partnerMaxHp || 1);
    const pCur = Math.max(0, Math.round(combatState.partnerHp));
    const pPct = Math.max(0, Math.min(100, Math.round((combatState.partnerHp / pMax) * 100)));
    const bMax = Math.max(1, combatState.baseMaxHp || 1);
    const bCur = Math.max(0, Math.round(combatState.baseHp));
    const bPct = Math.max(0, Math.min(100, Math.round((combatState.baseHp / bMax) * 100)));
    const cdQ = combatState.skillCdQ > 0 ? Math.ceil(combatState.skillCdQ * 10) : 0;
    const cdW = combatState.skillCdW > 0 ? Math.ceil(combatState.skillCdW * 10) : 0;
    const cdE = combatState.skillCdE > 0 ? Math.ceil(combatState.skillCdE * 10) : 0;
    const rdy = computeDefenseReadiness();
    const tInfo = getTypingLevelInfo();
    const tLv = tInfo.level;
    const maxSlots = typeof getMaxTowerSlots === 'function' ? getMaxTowerSlots() : getMaxTowerSlotsForLevel(tLv);
    const activeTowerCnt = typeof getActiveTowerCount === 'function' ? getActiveTowerCount() : 0;
    const hpPotCnt = Math.max(0, parseInt((rpgState.consumables && rpgState.consumables.hp_potion) || 0, 10));
    const hsPotCnt = Math.max(0, parseInt((rpgState.consumables && rpgState.consumables.haste_elixir) || 0, 10));
    const snap = `${waveStr}|${progPct}|${nextBossTxt}|${synInfo.label}|${gachaCostNow}|${goldVal}|${hCur}/${hMax}|${pCur}/${pMax}|${bCur}/${bMax}|${cdQ}|${cdW}|${cdE}|${rpgState.equippedWeapon}|${(rpgState.unlockedWeapons || []).join(',')}|${hpPotCnt}|${hsPotCnt}|${rdy.label}|${tLv}|${activeTowerCnt}/${maxSlots}|${tInfo.curLevelProgress}|${tInfo.liveCpm}`;
    if (snap === prevHudSnap) return;
    prevHudSnap = snap;

    const elWave = document.getElementById('def-hud-wave');
    const elGold = document.getElementById('def-hud-gold');
    if (elWave && elWave.textContent !== waveStr) elWave.textContent = waveStr;
    const elProg = document.getElementById('def-wave-prog-fill');
    if (elProg) elProg.style.width = `${progPct}%`;
    const elNextBoss = document.getElementById('def-next-boss-pill');
    if (elNextBoss) {
      elNextBoss.textContent = nextBossTxt;
      elNextBoss.style.color = bossAlive ? '#fb7185' : '#fca5a5';
    }
    const elSyn = document.getElementById('def-synergy-pill');
    if (elSyn) {
      elSyn.textContent = synInfo.label;
      elSyn.style.color = synInfo.count >= 4 ? '#facc15' : (synInfo.count >= 2 ? '#4ade80' : '#94a3b8');
    }
    const goldTxt = `${goldVal.toLocaleString()} G`;
    if (elGold && elGold.textContent !== goldTxt) elGold.textContent = goldTxt;
    const ksCoinEl = document.getElementById('ks-coin-val');
    if (ksCoinEl && ksCoinEl.textContent !== String(goldVal)) {
      ksCoinEl.textContent = String(goldVal);
      if (coinPill) {
        coinPill.style.transform = 'scale(1.08)';
        setTimeout(() => { if (coinPill) coinPill.style.transform = 'scale(1)'; }, 120);
      }
    }
    const ksWaveTitle = document.getElementById('ks-wave-title');
    if (ksWaveTitle) {
      ksWaveTitle.textContent = combatState.mode === 'WAVE_DEFENSE'
        ? `⚔️ 적군 막기 · WAVE ${combatState.wave}`
        : `⚔️ 적군 기습 막기`;
    }
    const ksWaveRemain = document.getElementById('ks-wave-remain');
    if (ksWaveRemain) {
      ksWaveRemain.textContent = `적군 ${aliveCount}/${totalWaveCnt}`;
    }

    const elRdy = document.getElementById('def-readiness-pill');
    if (elRdy) {
      elRdy.textContent = rdy.label;
      elRdy.style.background = rdy.bg;
      elRdy.style.color = rdy.fg;
    }
    const elTyp = document.getElementById('def-typing-pill');
    if (elTyp) {
      elTyp.textContent = `⭐ Lv.${tLv}`;
    }
    const elSlots = document.getElementById('def-tower-slots-pill');
    if (elSlots) {
      elSlots.textContent = `🗼 ${activeTowerCnt}/${maxSlots}기`;
      elSlots.style.color = activeTowerCnt >= maxSlots ? '#facc15' : '#a7f3d0';
    }

    const hBar = document.getElementById('def-hero-hp-bar');
    const hTxt = document.getElementById('def-hero-hp-txt');
    if (hBar) hBar.style.width = `${hPct}%`;
    if (hTxt) hTxt.textContent = combatState.heroReviveTimer > 0 ? `부활 ${Math.ceil(combatState.heroReviveTimer)}s` : `${hCur}/${hMax}`;

    const pBar = document.getElementById('def-partner-hp-bar');
    const pTxt = document.getElementById('def-partner-hp-txt');
    if (pBar) pBar.style.width = `${pPct}%`;
    if (pTxt) pTxt.textContent = combatState.partnerReviveTimer > 0 ? `부활 ${Math.ceil(combatState.partnerReviveTimer)}s` : `${pCur}/${pMax}`;

    const bBar = document.getElementById('def-base-hp-bar');
    const bTxt = document.getElementById('def-base-hp-txt');
    if (bBar) bBar.style.width = `${bPct}%`;
    if (bTxt) bTxt.textContent = `${bCur}/${bMax}`;

    const syncSkill = (id, cd, maxCd) => {
      const el = document.getElementById(id);
      if (!el) return;
      const pct = cd > 0 ? Math.min(100, Math.max(0, (cd / maxCd) * 100)) : 0;
      el.style.setProperty('--cd-pct', `${pct.toFixed(1)}%`);
      const cdTxt = el.querySelector('.def-cd-text');
      const nextStr = cd > 0 ? `${Math.ceil(cd)}s` : '';
      if (cdTxt && cdTxt.textContent !== nextStr) cdTxt.textContent = nextStr;
      if (cd > 0) {
        el.classList.add('is-cooling');
        el.classList.remove('is-ready');
      } else {
        el.classList.remove('is-cooling');
        el.classList.add('is-ready');
      }
    };
    syncSkill('tac-btn-q', combatState.skillCdQ, 18.0);
    syncSkill('tac-btn-w', combatState.skillCdW, 15.0);
    syncSkill('tac-btn-e', combatState.skillCdE, 22.0);

    const unlockedList = Array.isArray(rpgState.unlockedWeapons) && rpgState.unlockedWeapons.length > 0
      ? rpgState.unlockedWeapons
      : ['fist'];
    const wepMap = { fist: 'tac-wep-fist', sword: 'tac-wep-sword', bow: 'tac-wep-bow', gun: 'tac-wep-gun' };
    Object.entries(wepMap).forEach(([k, id]) => {
      const el = document.getElementById(id);
      if (!el) return;
      const unlocked = unlockedList.includes(k);
      el.classList.toggle('is-equipped', rpgState.equippedWeapon === k);
      el.style.opacity = unlocked ? '1' : '0.42';
    });
    const elHpCnt = document.getElementById('tac-item-hp-cnt');
    if (elHpCnt) elHpCnt.textContent = `포션 ${hpPotCnt}`;
    const elHsCnt = document.getElementById('tac-item-haste-cnt');
    if (elHsCnt) elHsCnt.textContent = `가속 ${hsPotCnt}`;
    const btnHp = document.getElementById('tac-item-hp');
    if (btnHp) btnHp.style.opacity = hpPotCnt > 0 ? '1' : '0.45';
    const btnHs = document.getElementById('tac-item-haste');
    if (btnHs) btnHs.style.opacity = hsPotCnt > 0 ? '1' : '0.45';

    // Update Random Tower Gacha Cost, Slot Cap & Merge Ready Indicator
    const gachaCost = getRandomSummonCost();
    const elGachaLbl = document.getElementById('tac-btn-gacha-lbl');
    if (elGachaLbl) {
      elGachaLbl.textContent = activeTowerCnt >= maxSlots ? `Lv.${tLv + 1} 확장` : `랜덤 ${gachaCost}G`;
    }
    const btnGacha = document.getElementById('tac-btn-gacha');
    if (btnGacha) {
      btnGacha.style.opacity = (goldVal >= gachaCost && activeTowerCnt < maxSlots) ? '1' : '0.48';
    }

    let hasMergePair = false;
    for (let i = 0; i < buildPads.length; i++) {
      if (buildPads[i].type && findMergePartnerForPad(buildPads[i])) {
        hasMergePair = true;
        break;
      }
    }
    const btnMerge = document.getElementById('tac-btn-merge');
    const elMergeLbl = document.getElementById('tac-btn-merge-lbl');
    if (btnMerge) {
      btnMerge.classList.toggle('is-equipped', hasMergePair);
      btnMerge.style.opacity = hasMergePair ? '1' : '0.52';
    }
    if (elMergeLbl) elMergeLbl.textContent = hasMergePair ? '✨합성가능' : '타워합성';
  }

  function bakeVerticalAndCreviceAO(geo, bottomHex, topHex, midHex = null) {
    if (!geo || !geo.attributes || !geo.attributes.position) return geo;
    geo.computeBoundingBox();
    const bb = geo.boundingBox;
    const minY = bb ? bb.min.y : 0;
    const spanY = Math.max(0.001, (bb ? bb.max.y : 1) - minY);
    const pos = geo.attributes.position;
    const colArr = new Float32Array(pos.count * 3);
    const cBot = new THREE.Color(bottomHex);
    const cTop = new THREE.Color(topHex);
    const cMid = midHex !== null ? new THREE.Color(midHex) : null;
    const tmpC = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const t = Math.max(0, Math.min(1, (pos.getY(i) - minY) / spanY));
      if (cMid) {
        if (t < 0.5) tmpC.copy(cBot).lerp(cMid, t * 2.0);
        else tmpC.copy(cMid).lerp(cTop, (t - 0.5) * 2.0);
      } else {
        tmpC.copy(cBot).lerp(cTop, t);
      }
      // Subtle seam crevice darkening near bottom base contact
      const ao = 0.86 + 0.14 * Math.min(1.0, t * 2.4);
      colArr[i * 3] = tmpC.r * ao;
      colArr[i * 3 + 1] = tmpC.g * ao;
      colArr[i * 3 + 2] = tmpC.b * ao;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(colArr, 3));
    return geo;
  }

  function makeDefenseSoftVinylMat(opts = {}) {
    const sssCol = new THREE.Color(opts.sssColor ?? opts.color ?? 0xffffff);
    const rimCol = new THREE.Color(opts.rimColor ?? 0xffffff);
    const sssStr = opts.sssStrength ?? 0.20;
    const rimStr = opts.rimStrength ?? 0.18;
    const mat = new THREE.MeshStandardMaterial({
      color: opts.vertexColors ? 0xffffff : (opts.color ?? 0xf8fafc),
      roughness: opts.roughness ?? 0.62,
      metalness: opts.metalness ?? 0.0,
      envMapIntensity: opts.envMapIntensity ?? 0.25,
      vertexColors: Boolean(opts.vertexColors),
    });
    mat.customProgramCacheKey = () => 'def_softvinyl_v2';
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uDefSssColor = { value: sssCol };
      shader.uniforms.uDefSssStrength = { value: sssStr };
      shader.uniforms.uDefRimColor = { value: rimCol };
      shader.uniforms.uDefRimStrength = { value: rimStr };
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <common>',
        `#include <common>
         uniform vec3 uDefSssColor;
         uniform float uDefSssStrength;
         uniform vec3 uDefRimColor;
         uniform float uDefRimStrength;`
      );
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <tonemapping_fragment>',
        `vec3 defViewDir = normalize(vViewPosition);
         vec3 defKeyDir = normalize(vec3(0.42, 0.68, 0.60));
         float defNdl = dot(normal, defKeyDir);
         float defSss = smoothstep(-0.65, 0.35, defNdl) * (1.0 - smoothstep(0.05, 0.75, defNdl));
         gl_FragColor.rgb += uDefSssColor * (defSss * uDefSssStrength + 0.025 * uDefSssStrength);
         float defFres = pow(1.0 - clamp(dot(normal, defViewDir), 0.0, 1.0), 3.0);
         gl_FragColor.rgb += uDefRimColor * (defFres * uDefRimStrength);
         #include <tonemapping_fragment>`
      );
    };
    return mat;
  }

  function makeDefenseSatinMetalMat(opts = {}) {
    return new THREE.MeshPhysicalMaterial({
      color: opts.color ?? 0xf4c430,
      roughness: opts.roughness ?? 0.28,
      metalness: opts.metalness ?? 0.74,
      clearcoat: opts.clearcoat ?? 0.45,
      clearcoatRoughness: opts.clearcoatRoughness ?? 0.22,
      envMapIntensity: opts.envMapIntensity ?? 0.78,
      vertexColors: Boolean(opts.vertexColors),
    });
  }

  function makeDefenseCrystalMat(opts = {}) {
    return new THREE.MeshPhysicalMaterial({
      color: opts.color ?? 0x7dd3fc,
      emissive: opts.emissive ?? 0x0ea5e9,
      emissiveIntensity: opts.emissiveIntensity ?? 0.55,
      roughness: 0.12,
      metalness: 0.08,
      clearcoat: 1.0,
      clearcoatRoughness: 0.08,
      envMapIntensity: 0.95,
      transparent: true,
      opacity: opts.opacity ?? 0.88,
    });
  }

  function makeAdditiveHaloMat(colorHex, opacity = 0.55, power = 2.2) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uColor: { value: new THREE.Color(colorHex) },
        uOpacity: { value: opacity },
        uPower: { value: power },
      },
      vertexShader: `
        varying vec3 vNorm;
        varying vec3 vViewPos;
        void main() {
          vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
          vNorm = normalize(normalMatrix * normal);
          vViewPos = -mvPos.xyz;
          gl_Position = projectionMatrix * mvPos;
        }
      `,
      fragmentShader: `
        uniform vec3 uColor;
        uniform float uOpacity;
        uniform float uPower;
        varying vec3 vNorm;
        varying vec3 vViewPos;
        void main() {
          float ndv = clamp(abs(dot(normalize(vNorm), normalize(vViewPos))), 0.0, 1.0);
          float rim = pow(ndv, uPower);
          gl_FragColor = vec4(uColor, rim * uOpacity);
        }
      `,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      toneMapped: false,
      side: THREE.FrontSide,
    });
  }

  function harmonizePropGlbMaterials(root, style = 'citadel_gold') {
    if (!root) return;
    const isCitadel = style === 'citadel_gold';
    const tmpHsl = { h: 0, s: 0, l: 0 };
    root.traverse((node) => {
      if (!node.isMesh && !node.isSkinnedMesh) return;
      const list = Array.isArray(node.material) ? node.material : [node.material];
      const mapped = list.map((orig) => {
        if (!orig) return orig;
        const m = orig.clone();
        if (m.color) {
          m.color.getHSL(tmpHsl);
          m.color.setHSL(tmpHsl.h, Math.min(1.0, tmpHsl.s * 1.15 + 0.04), Math.max(isCitadel ? 0.28 : 0.20, Math.min(0.86, tmpHsl.l * 1.08 + (isCitadel ? 0.08 : 0.03))));
        }
        if (typeof m.envMapIntensity === 'number') m.envMapIntensity = 0.52;
        if (typeof m.roughness === 'number') m.roughness = Math.max(0.32, Math.min(0.60, m.roughness));
        if (typeof m.metalness === 'number') m.metalness = Math.min(0.68, Math.max(0.08, m.metalness));
        m.needsUpdate = true;
        return m;
      });
      node.material = Array.isArray(node.material) ? mapped : mapped[0];
    });
  }

  function createRoundedPillBarMesh(width, height, fillHex, hasShield = false) {
    const aspect = width / Math.max(0.01, height);
    const mat = new THREE.ShaderMaterial({
      uniforms: {
        uHpRatio: { value: 1.0 },
        uShieldRatio: { value: hasShield ? 1.0 : 0.0 },
        uHasShield: { value: hasShield ? 1.0 : 0.0 },
        uFillColor: { value: new THREE.Color(fillHex) },
        uAspect: { value: aspect },
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uHpRatio;
        uniform float uShieldRatio;
        uniform float uHasShield;
        uniform vec3 uFillColor;
        uniform float uAspect;
        varying vec2 vUv;
        float sdPill(vec2 p, vec2 b, float r) {
          vec2 q = abs(p) - b + vec2(r);
          return min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - r;
        }
        void main() {
          vec2 p = vec2((vUv.x - 0.5) * uAspect, vUv.y - 0.5);
          vec2 halfBox = vec2(uAspect * 0.5 - 0.02, 0.44);
          float r = 0.38;
          float d = sdPill(p, halfBox, r);
          if (d > 0.05) discard;
          float aa = 0.045;
          float bodyMask = 1.0 - smoothstep(-aa, aa, d);
          float innerD = sdPill(p, halfBox - vec2(0.08, 0.09), max(0.08, r - 0.08));
          float innerMask = 1.0 - smoothstep(-aa, aa, innerD);
          vec3 trackCol = vec3(0.04, 0.07, 0.14);
          vec3 borderCol = vec3(0.28, 0.36, 0.52);
          float u = clamp((vUv.x - 0.04) / 0.92, 0.0, 1.0);
          float hpOn = step(u, clamp(uHpRatio, 0.0, 1.0));
          float splitY = uHasShield > 0.5 ? 0.58 : 0.0;
          vec3 col = trackCol;
          if (vUv.y >= splitY) {
            float gBoost = 0.85 + 0.25 * smoothstep(0.5, 0.92, vUv.y);
            col = mix(trackCol, uFillColor * gBoost, hpOn);
          } else if (uHasShield > 0.5) {
            float shOn = step(u, clamp(uShieldRatio, 0.0, 1.0));
            col = mix(trackCol, vec3(0.22, 0.74, 0.98) * 1.15, shOn);
          }
          // Subtle top glossy gleam inside pill
          col += vec3(0.18) * smoothstep(0.68, 0.88, vUv.y) * innerMask;
          vec3 finalRgb = mix(borderCol, col, innerMask);
          gl_FragColor = vec4(finalRgb, bodyMask * 0.96);
        }
      `,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    mat.customProgramCacheKey = () => 'def_hp_pill_v1';
    const mesh = new THREE.Mesh(SHARED_GEO.unitPlane, mat);
    mesh.scale.set(width, height, 1);
    mesh.renderOrder = 20;
    mesh.userData.sharedGeo = true;
    return mesh;
  }

  function setPillBarValues(mesh, hpRatio, shieldRatio = 0, hasShield = null) {
    if (!mesh || !mesh.material || !mesh.material.uniforms) return;
    mesh.material.uniforms.uHpRatio.value = Math.max(0.0, Math.min(1.0, hpRatio));
    if (mesh.material.uniforms.uShieldRatio) {
      mesh.material.uniforms.uShieldRatio.value = Math.max(0.0, Math.min(1.0, shieldRatio));
    }
    if (hasShield !== null && mesh.material.uniforms.uHasShield) {
      mesh.material.uniforms.uHasShield.value = hasShield ? 1.0 : 0.0;
    }
  }

  function makeSoftVinylMat(opts) {
    return makeDefenseSoftVinylMat({
      color: opts.color,
      roughness: opts.roughness ?? 0.58,
      sssColor: opts.sssColor ?? opts.color,
      sssStrength: opts.sssStrength ?? 0.20,
      rimColor: opts.rimColor ?? 0xffffff,
      rimStrength: opts.rimStrength ?? 0.18,
      envMapIntensity: opts.envMapIntensity ?? 0.25,
      vertexColors: Boolean(opts.vertexColors),
    });
  }

  // ===========================================================================
  // 3. Soft-Vinyl Sanctuary Defense Tower + 3D Turrets (barricade, ballista, frost, arc)
  // ===========================================================================
  const defenseTowerGroup = new THREE.Group();
  defenseTowerGroup.name = 'BottomLeftDefenseBaseTower';
  defenseTowerGroup.visible = false;
  worldRoot.add(defenseTowerGroup);

  const towerVisualWrap = new THREE.Group();
  defenseTowerGroup.add(towerVisualWrap);

  let towerCrystalMesh = null;
  let towerHaloRing = null;
  let towerOuterRing = null;
  let towerRangeRingMesh = null;
  let towerShieldDomeMesh = null;
  let towerHpBar = null;
  let towerLanternHalo = null;
  let towerSquash = 0;

  let turretBarricadeGroup = null;
  let turretBallistaGroup = null;
  let turretFrostGroup = null;
  let turretArcGroup = null;
  let turretFrostCrystal = null;

  function attachGlbPropToNode(parentNode, url, targetSize = 0.65, pos = [0, 0, 0], rot = [0, 0, 0], harmonizeStyle = 'citadel_gold') {
    if (!parentNode) return;
    loadGlbTemplateCached(url).then((tpl) => {
      if (!tpl || !tpl.scene) return;
      const cloned = tpl.scene.clone(true);
      const { normWrap } = normalizeClonedGlbScene(cloned, targetSize, 0);
      if (harmonizeStyle) harmonizePropGlbMaterials(normWrap, harmonizeStyle);
      normWrap.position.set(pos[0], pos[1], pos[2]);
      normWrap.rotation.set(rot[0], rot[1], rot[2]);
      parentNode.add(normWrap);
    }).catch(() => {});
  }

  function buildBottomLeftDefenseBaseTower() {
    disposeObjectTreeChildren(towerVisualWrap);
    if (towerHpBar) {
      defenseTowerGroup.remove(towerHpBar);
      towerHpBar.material?.dispose?.();
      towerHpBar = null;
    }

    const towerShadow = new THREE.Mesh(SHARED_GEO.shadowDisc, SHARED_MAT.softContactShadow);
    towerShadow.rotation.x = -Math.PI * 0.35;
    towerShadow.position.y = 0.002;
    towerShadow.scale.setScalar(3.3);
    towerShadow.renderOrder = 1;
    towerShadow.userData.sharedGeo = true;
    towerShadow.userData.sharedMat = true;
    towerVisualWrap.add(towerShadow);

    const stoneMat = new THREE.MeshLambertMaterial({ color: 0xd6d3d1 });
    const stoneDarkMat = new THREE.MeshLambertMaterial({ color: 0x94a3b8 });
    const timberMat = new THREE.MeshLambertMaterial({ color: 0x78350f });
    const wallPlasterMat = new THREE.MeshLambertMaterial({ color: 0xf5ebe0 });
    const royalBlueRoofMat = new THREE.MeshLambertMaterial({ color: 0x1d6bf3 });
    const blueRoofDarkMat = new THREE.MeshLambertMaterial({ color: 0x1e40af });
    const goldMat = makeDefenseSatinMetalMat({ color: 0xfacc15, roughness: 0.24, metalness: 0.78, clearcoat: 0.48 });

    const basePlinth = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.42, 2.7), stoneDarkMat);
    basePlinth.position.y = 0.21;
    towerVisualWrap.add(basePlinth);

    const fenceBack = new THREE.Mesh(new THREE.BoxGeometry(3.15, 0.56, 0.22), stoneMat);
    fenceBack.position.set(0, 0.62, -1.24);
    const fenceL = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.56, 2.4), stoneMat);
    fenceL.position.set(-1.46, 0.62, -0.04);
    const fenceR = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.56, 2.4), stoneMat);
    fenceR.position.set(1.46, 0.62, -0.04);
    towerVisualWrap.add(fenceBack, fenceL, fenceR);

    for (const sx of [-1, 1]) {
      const gp = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.78, 0.36), stoneMat);
      gp.position.set(sx * 1.42, 0.64, 1.18);
      towerVisualWrap.add(gp);
    }

    const hallBody = new THREE.Mesh(new THREE.BoxGeometry(2.15, 1.25, 1.75), wallPlasterMat);
    hallBody.position.set(0, 1.04, -0.10);
    const hallTrim = new THREE.Mesh(new THREE.BoxGeometry(2.24, 0.14, 1.84), timberMat);
    hallTrim.position.set(0, 1.62, -0.10);
    towerVisualWrap.add(hallBody, hallTrim);

    for (const bx of [-0.75, 0.75]) {
      const beam = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.18, 1.80), timberMat);
      beam.position.set(bx, 1.02, -0.10);
      towerVisualWrap.add(beam);
    }

    const mainRoof = new THREE.Mesh(new THREE.ConeGeometry(1.78, 1.22, 4), royalBlueRoofMat);
    mainRoof.rotation.y = Math.PI * 0.25;
    mainRoof.position.set(0, 2.24, -0.10);
    const roofEave = new THREE.Mesh(new THREE.BoxGeometry(2.48, 0.14, 2.08), blueRoofDarkMat);
    roofEave.position.set(0, 1.72, -0.10);
    const ridgeGold = new THREE.Mesh(new THREE.SphereGeometry(0.14, 10, 8), goldMat);
    ridgeGold.position.set(0, 2.86, -0.10);
    towerVisualWrap.add(mainRoof, roofEave, ridgeGold);

    const porchBody = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.76, 0.78), stoneMat);
    porchBody.position.set(0, 0.80, 0.92);
    const porchRoof = new THREE.Mesh(new THREE.ConeGeometry(0.88, 0.56, 4), royalBlueRoofMat);
    porchRoof.rotation.y = Math.PI * 0.25;
    porchRoof.position.set(0, 1.44, 0.92);
    const frontDoor = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.58, 0.10), timberMat);
    frontDoor.position.set(0, 0.72, 1.30);
    const doorStep = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.20, 0.42), stoneDarkMat);
    doorStep.position.set(0, 0.34, 1.46);
    towerVisualWrap.add(porchBody, porchRoof, frontDoor, doorStep);

    const crestBalcony = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.38, 0.36), goldMat);
    crestBalcony.position.set(0, 1.88, 0.68);
    towerVisualWrap.add(crestBalcony);

    towerCrystalMesh = null;
    towerHaloRing = null;
    towerOuterRing = null;
    towerLanternHalo = null;
    towerRangeRingMesh = null;

    const domeMat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 },
        uColor: { value: new THREE.Color(0x38bdf8) },
      },
      vertexShader: `
        varying vec3 vNormal;
        varying vec3 vViewPos;
        varying vec3 vLocalPos;
        void main() {
          vLocalPos = position;
          vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
          vNormal = normalize(normalMatrix * normal);
          vViewPos = -mvPos.xyz;
          gl_Position = projectionMatrix * mvPos;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uColor;
        varying vec3 vNormal;
        varying vec3 vViewPos;
        varying vec3 vLocalPos;
        void main() {
          float fres = pow(1.0 - clamp(abs(dot(normalize(vNormal), normalize(vViewPos))), 0.0, 1.0), 2.2);
          float ripple = 0.5 + 0.5 * sin(vLocalPos.y * 10.0 - uTime * 4.5 + vLocalPos.x * 6.0);
          float a = clamp(fres * 0.75 + ripple * fres * 0.35 + 0.06, 0.0, 0.85);
          gl_FragColor = vec4(mix(uColor, vec3(1.0), fres * 0.45), a);
        }
      `,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
    towerShieldDomeMesh = new THREE.Mesh(new THREE.SphereGeometry(2.15, 22, 16), domeMat);
    towerShieldDomeMesh.position.y = 1.25;
    towerShieldDomeMesh.visible = false;
    towerVisualWrap.add(towerShieldDomeMesh);

    turretBarricadeGroup = new THREE.Group();
    turretBarricadeGroup.visible = false;
    towerVisualWrap.add(turretBarricadeGroup);
    turretBallistaGroup = new THREE.Group();
    turretBallistaGroup.visible = false;
    turretFrostGroup = new THREE.Group();
    turretFrostGroup.visible = false;
    turretArcGroup = new THREE.Group();
    turretArcGroup.visible = false;

    towerHpBar = createRoundedPillBarMesh(1.92, 0.24, 0x38bdf8, false);
    towerHpBar.position.set(0, 3.28, 0.06);
    defenseTowerGroup.add(towerHpBar);
    towerVisualWrap.rotation.set(0.32, -0.42, 0);
  }
  let defenseTowerBuilt = false;
  function ensureDefenseTowerBuilt() {
    if (!defenseTowerBuilt) {
      buildBottomLeftDefenseBaseTower();
      defenseTowerBuilt = true;
    }
  }

  function refreshTurretMeshesVisibility() {
    if (defenseTowerBuilt) {
      const t = rpgState.turrets || {};
      if (turretBarricadeGroup) turretBarricadeGroup.visible = (t.barricade || 0) > 0;
      if (turretBallistaGroup) turretBallistaGroup.visible = false;
      if (turretFrostGroup) turretFrostGroup.visible = false;
      if (turretArcGroup) turretArcGroup.visible = false;
      if (towerRangeRingMesh) towerRangeRingMesh.visible = true;
    }
    syncBuildPadsToRpgState();
  }

  // ===========================================================================
  // 3B. Desktop 5-Pad Build Grid, 5 Tower Archetypes (Lv.1~5), Popover & Coaching
  // ===========================================================================
  const buildPads = [];
  let buildPadsInitialized = false;
  let partnerStaffOrb = null;
  let partnerAuraRing = null;
  let synchroBeamMesh = null;

  function disposeObjectTreeChildren(group) {
    if (!group) return;
    while (group.children.length > 0) {
      const ch = group.children[0];
      group.remove(ch);
      ch.traverse((node) => {
        if (node.geometry && !node.userData?.sharedGeo && typeof node.geometry.dispose === 'function') {
          node.geometry.dispose();
        }
        if (node.material && !node.userData?.sharedMat) {
          if (Array.isArray(node.material)) node.material.forEach((m) => m?.dispose?.());
          else node.material.dispose?.();
        }
      });
    }
  }

  function getTypingLevelInfo() {
    const ts = rpgState.typingStats || {};
    const petLv = Math.max(1, Number(rpgState.petLevel ?? 1) || 1);
    const tsLv = Math.max(1, Number(ts.level ?? ts.typingLevel ?? 1) || 1);
    const level = Math.max(petLv, tsLv);
    const curLevelProgress = Math.max(0, Number(ts.curLevelProgress ?? ts.progressInLevel ?? 0) || 0);
    const curLevelReq = Math.max(1, Number(ts.curLevelReq ?? ts.nextLevelReq ?? 10000) || 10000);
    const liveCpm = Number(ts.liveCpm ?? ts.currentCpm ?? 0) || 0;
    const cpmHasteMult = liveCpm >= 60 ? (1.0 + Math.min(0.18, (liveCpm - 60) * 0.0012)) : 1.0;
    return {
      level,
      curLevelProgress,
      curLevelReq,
      liveCpm,
      cpmHasteMult,
      feverActive: Boolean(ts.feverActive),
      critChance: Number(ts.critChance ?? Math.min(0.55, 0.14 + 0.025 * (level - 1))) || 0.16,
      critMult: Number(ts.critMult ?? (level >= 6 ? 1.65 : 1.35)) || 1.35,
      waveStartGoldBonus: Number(ts.waveStartGoldBonus ?? (level >= 2 ? 60 : 0)) || 0,
      atkMult: Number(ts.atkMult ?? (1.0 + 0.08 * (level - 1))) || 1.0,
      towerDmgMult: Number(ts.towerDmgMult ?? (1.0 + 0.05 * (level - 1))) || 1.0,
      towerSpdMult: (Number(ts.towerSpdMult ?? (1.0 + 0.02 * Math.min(15, level - 1))) || 1.0) * cpmHasteMult,
      upgradeDiscount: Number(ts.upgradeDiscount ?? (level >= 4 ? 0.08 : 0.0)) || 0.0,
      skillCdMult: Number(ts.skillCdMult ?? (level >= 2 ? 0.94 : 1.0)) || 1.0,
      armorPenBonus: Number(ts.armorPenBonus ?? (level >= 7 ? 0.10 : 0.0)) || 0.0,
    };
  }

  function getMaxTowerSlots() {
    const petLv = Math.max(1, Number(rpgState.petLevel || getTypingLevelInfo().level || 1) || 1);
    const computed = getMaxTowerSlotsForLevel(petLv);
    rpgState.maxTowerSlots = computed;
    return computed;
  }

  function calcCombatLevelFromXp(xp) {
    let rem = Math.max(0, Number(xp) || 0);
    let lv = 1;
    while (lv < 99) {
      const req = Math.round(90 * Math.pow(lv, 1.35));
      if (rem < req) break;
      rem -= req;
      lv += 1;
    }
    return lv;
  }

  function addInCombatPetXp(xpGain) {
    const gain = Math.max(0, Math.round(Number(xpGain) || 0));
    if (gain <= 0) return false;
    rpgState.petCombatXp = (Number(rpgState.petCombatXp) || 0) + gain;
    const prevLv = Math.max(1, Number(rpgState.petLevel) || 1);
    const nextCombatLv = calcCombatLevelFromXp(rpgState.petCombatXp);
    if (nextCombatLv > prevLv) {
      rpgState.petLevel = nextCombatLv;
      if (rpgState.typingStats) rpgState.typingStats.level = nextCombatLv;
      const newSlots = getMaxTowerSlots();
      syncBuildPadsToRpgState();
      syncStatsFromRpgState();
      spawnShockwaveRing(stageGroup.position, 0xfacc15, 2.2);
      spawnFloatText(`🎉 Lv.${nextCombatLv} 달성! 타워 슬롯 ${newSlots}개!`, stageGroup.position, '#facc15', 1.25);
      showLiveCoachingToast(`⭐ 캐릭터 Lv.${nextCombatLv} 레벨업! 타워 최대 배치 수량이 ${newSlots}개로 증가했습니다!`);
      updateTacticalHudVisibility(combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE');
      return true;
    }
    return false;
  }

  function getEffectiveTowerRange(typeKey, level = 1, padObj = null) {
    const normType = normalizeTowerTypeKey(typeKey) || 'ballista';
    const spec = getTowerDef(normType);
    if (!spec) return 6.5;
    let r = normType === 'arc'
      ? (8.4 + Math.max(0, Math.min(4, (level || 1) - 1)) * 0.95)
      : spec.range * (1.0 + Math.max(0, (level || 1) - 1) * 0.08);
    if (padObj) padObj.hasHighGroundBuff = false;
    if (padObj && padObj.group) {
      for (let i = 0; i < desktopIconBarricades.length; i++) {
        const b = desktopIconBarricades[i];
        if (!b.destroyed && (b.kind === 'folder' || b.kind === 'pc') && Math.hypot(b.wx - padObj.group.position.x, b.wy - padObj.group.position.y) <= 2.35) {
          r *= 1.18; // +18% High-Ground Folder Barricade Range Aura
          padObj.hasHighGroundBuff = true;
          break;
        }
      }
    }
    return r;
  }

  function getTowerBuildDiscountedCost(baseGoldCost) {
    const disc = getTypingLevelInfo().upgradeDiscount;
    return disc > 0 ? Math.max(10, Math.round(baseGoldCost * (1.0 - disc))) : baseGoldCost;
  }

  let hoveredPadId = null;
  let towerPool = null;

  function getTowerAssetPool() {
    if (towerPool) return towerPool;

    const makeLimbGeo = (sign) => {
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.06, 0.0, sign * 0.04),
        new THREE.Vector3(0.14, 0.02, sign * 0.24),
        new THREE.Vector3(-0.04, 0.03, sign * 0.42),
        new THREE.Vector3(-0.18, 0.02, sign * 0.48),
      ]);
      return new THREE.TubeGeometry(curve, 16, 0.034, 8, false);
    };

    const pedPts = [
      new THREE.Vector2(0.0, 0.0),
      new THREE.Vector2(0.41, 0.0),
      new THREE.Vector2(0.42, 0.06),
      new THREE.Vector2(0.36, 0.16),
      new THREE.Vector2(0.32, 0.24),
      new THREE.Vector2(0.35, 0.28),
      new THREE.Vector2(0.0, 0.28),
    ];
    const cannonPts = [
      new THREE.Vector2(0.0, -0.22),
      new THREE.Vector2(0.15, -0.20),
      new THREE.Vector2(0.17, -0.05),
      new THREE.Vector2(0.12, 0.24),
      new THREE.Vector2(0.165, 0.34),
      new THREE.Vector2(0.135, 0.36),
      new THREE.Vector2(0.08, 0.30),
      new THREE.Vector2(0.0, 0.20),
    ];
    const cannonBarrelGeo = bakeVerticalAndCreviceAO(new THREE.LatheGeometry(cannonPts, 20), 0x3b4460, 0x5d698f);
    cannonBarrelGeo.rotateZ(-Math.PI / 2);

    const arcPts = [
      new THREE.Vector2(0.0, 0.24),
      new THREE.Vector2(0.24, 0.24),
      new THREE.Vector2(0.18, 0.38),
      new THREE.Vector2(0.22, 0.44),
      new THREE.Vector2(0.15, 0.56),
      new THREE.Vector2(0.19, 0.62),
      new THREE.Vector2(0.12, 0.74),
      new THREE.Vector2(0.0, 0.74),
    ];
    const sniperPts = [
      new THREE.Vector2(0.0, 0.24),
      new THREE.Vector2(0.22, 0.24),
      new THREE.Vector2(0.14, 0.58),
      new THREE.Vector2(0.18, 0.74),
      new THREE.Vector2(0.0, 0.74),
    ];
    const sniperRailGeo = new THREE.CapsuleGeometry(0.036, 0.66, 6, 12);
    sniperRailGeo.rotateZ(Math.PI / 2);

    const balStockGeo = new THREE.CapsuleGeometry(0.055, 0.44, 6, 12);
    balStockGeo.rotateZ(Math.PI / 2);

    const padPlinthPts = [
      new THREE.Vector2(0.0, 0.0),
      new THREE.Vector2(0.45, 0.0),
      new THREE.Vector2(0.46, 0.045),
      new THREE.Vector2(0.40, 0.09),
      new THREE.Vector2(0.32, 0.07),
      new THREE.Vector2(0.0, 0.07),
    ];
    const frostPetalGeo = new THREE.CapsuleGeometry(0.065, 0.26, 6, 10);

    towerPool = {
      geo: {
        padPlinth: bakeVerticalAndCreviceAO(new THREE.LatheGeometry(padPlinthPts, 24), 0xcbc0ae, 0xf2eae0),
        pedestal: bakeVerticalAndCreviceAO(new THREE.LatheGeometry(pedPts, 20), 0xc8bba8, 0xf2eae0),
        collar: new THREE.TorusGeometry(0.33, 0.036, 10, 24),
        waistRing: new THREE.TorusGeometry(0.38, 0.028, 10, 24),
        beaconCry: new THREE.OctahedronGeometry(0.095, 0),
        beaconHalo: new THREE.SphereGeometry(0.19, 12, 10),
        pipGem: new THREE.OctahedronGeometry(0.042, 0),
        crownHalo: new THREE.TorusGeometry(0.36, 0.024, 8, 28),
        auraDisc: new THREE.PlaneGeometry(1.18, 1.18),
        rangeDisc: new THREE.PlaneGeometry(2.0, 2.0),
        padRuneQuad: new THREE.PlaneGeometry(1.08, 1.08),
        balTurntable: bakeVerticalAndCreviceAO(new THREE.CylinderGeometry(0.20, 0.24, 0.14, 18), 0x8f5025, 0xd4854a),
        balStock: balStockGeo,
        balLimbL: makeLimbGeo(1),
        balLimbR: makeLimbGeo(-1),
        balLimbCap: new THREE.SphereGeometry(0.045, 10, 8),
        balString: new THREE.CylinderGeometry(0.010, 0.010, 0.92, 6),
        balBolt: new THREE.ConeGeometry(0.048, 0.42, 8),
        cannonDrum: bakeVerticalAndCreviceAO(new THREE.CylinderGeometry(0.28, 0.32, 0.22, 18), 0x8c4e24, 0xc27038),
        cannonBarrel: cannonBarrelGeo,
        cannonRing: new THREE.TorusGeometry(0.14, 0.026, 8, 20),
        cannonCore: new THREE.SphereGeometry(0.11, 10, 10),
        cannonCheek: new THREE.CapsuleGeometry(0.07, 0.16, 6, 10),
        frostPetal: frostPetalGeo,
        frostCrystal: new THREE.OctahedronGeometry(0.24, 0),
        frostCore: new THREE.OctahedronGeometry(0.11, 0),
        frostShard: new THREE.OctahedronGeometry(0.075, 0),
        frostHalo: new THREE.SphereGeometry(0.40, 14, 12),
        arcSpire: bakeVerticalAndCreviceAO(new THREE.LatheGeometry(arcPts, 20), 0xd4cbbe, 0xf6f1e8),
        arcCoil: new THREE.TorusGeometry(0.24, 0.030, 8, 24),
        arcProng: new THREE.CapsuleGeometry(0.026, 0.22, 5, 8),
        arcOrb: new THREE.SphereGeometry(0.12, 14, 12),
        arcOrbHalo: new THREE.SphereGeometry(0.26, 14, 12),
        sniperMast: bakeVerticalAndCreviceAO(new THREE.LatheGeometry(sniperPts, 20), 0xd6cab9, 0xf5efe6),
        sniperGimbal: new THREE.TorusGeometry(0.19, 0.026, 8, 24),
        sniperRail: sniperRailGeo,
        sniperScope: new THREE.CylinderGeometry(0.065, 0.055, 0.28, 14),
        sniperLens: new THREE.SphereGeometry(0.072, 12, 10),
        sniperLensHalo: new THREE.SphereGeometry(0.16, 12, 10),
        sniperWing: new THREE.CapsuleGeometry(0.026, 0.22, 5, 8),
      },
      mat: {
        stone: makeDefenseSoftVinylMat({ vertexColors: true, roughness: 0.62, sssColor: 0xffe4c4, rimColor: 0xffffff, rimStrength: 0.16 }),
        wood: makeDefenseSoftVinylMat({ vertexColors: true, roughness: 0.56, sssColor: 0xe69f66, rimColor: 0xfef3c7, rimStrength: 0.16 }),
        gold: makeDefenseSatinMetalMat({ color: 0xf4c430, roughness: 0.26, metalness: 0.78, clearcoat: 0.45 }),
        copper: makeDefenseSatinMetalMat({ color: 0xf59e0b, roughness: 0.28, metalness: 0.74, clearcoat: 0.42 }),
        gunmetal: makeDefenseSatinMetalMat({ color: 0x3b4460, roughness: 0.34, metalness: 0.58, clearcoat: 0.35 }),
        frostBody: makeDefenseSoftVinylMat({ color: 0xe6f2f9, roughness: 0.46, sssColor: 0xbae6fd, rimColor: 0xffffff, rimStrength: 0.22 }),
        frostCry: makeDefenseCrystalMat({ color: 0x7dd3fc, emissive: 0x0ea5e9, emissiveIntensity: 0.60, opacity: 0.90 }),
        arcIndigo: makeDefenseSoftVinylMat({ color: 0x4338ca, roughness: 0.48, sssColor: 0x818cf8, rimColor: 0x38bdf8, rimStrength: 0.24 }),
        sniperPlum: makeDefenseSoftVinylMat({ color: 0x6d28d9, roughness: 0.46, sssColor: 0xc084fc, rimColor: 0xfde047, rimStrength: 0.24 }),
        whiteHot: new THREE.MeshBasicMaterial({ color: 0xf8fafc, toneMapped: false }),
        pipGold: new THREE.MeshBasicMaterial({ color: 0xfde047, toneMapped: false }),
        emberHalo: makeAdditiveHaloMat(0xf97316, 0.62, 2.2),
        frostHalo: makeAdditiveHaloMat(0x38bdf8, 0.52, 2.3),
        arcHalo: makeAdditiveHaloMat(0x38bdf8, 0.58, 2.1),
        sniperHalo: makeAdditiveHaloMat(0xe879f9, 0.62, 2.1),
        goldHalo: makeAdditiveHaloMat(0xfde047, 0.54, 2.3),
      },
    };
    towerPool.geo.balBolt.rotateZ(-Math.PI / 2);
    towerPool.geo.sniperScope.rotateZ(Math.PI / 2);
    towerPool.geo.collar.rotateX(Math.PI / 2);
    towerPool.geo.waistRing.rotateX(Math.PI / 2);
    towerPool.geo.arcCoil.rotateX(Math.PI / 2);
    towerPool.geo.crownHalo.rotateX(Math.PI / 2);
    return towerPool;
  }

  function makeSharedMesh(geo, mat) {
    const m = new THREE.Mesh(geo, mat);
    m.userData.sharedGeo = true;
    m.userData.sharedMat = true;
    return m;
  }

  function buildTowerMeshForPad(padObj, rawTypeKey, level) {
    disposeObjectTreeChildren(padObj.turretRoot);
    padObj.turretHead = null;
    padObj.pitchGroup = null;
    padObj.barrelMesh = null;
    padObj.orbMesh = null;
    padObj.orbitGroup = null;
    padObj.crownGroup = null;
    padObj.animParts = null;
    padObj.recoil = 0;

    const normType = normalizeTowerTypeKey(rawTypeKey);
    padObj.type = normType || null;
    padObj.level = normType ? Math.max(1, Math.min(5, parseInt(level, 10) || 1)) : 0;

    const pool = getTowerAssetPool();

    if (!normType || padObj.level <= 0 || !TOWER_DEFS[normType]) {
      padObj.runeMat.uniforms.uColor.value.setHex(0xfde047);
      padObj.runeMat.uniforms.uOccupied.value = 0.0;
      padObj.beaconGroup.visible = !padObj.isLocked;
      if (padObj.plotPlate) padObj.plotPlate.visible = !padObj.isLocked;
      if (padObj.plinthMesh) padObj.plinthMesh.visible = false;
      padObj.rangeField.visible = false;
      padObj.walkBuildProgress = 0;
      return;
    }

    const spec = TOWER_DEFS[normType];
    const lv = padObj.level;
    padObj.beaconGroup.visible = false;
    if (padObj.plotPlate) padObj.plotPlate.visible = false;
    if (padObj.plinthMesh) padObj.plinthMesh.visible = false;
    if (padObj.walkRingMesh) padObj.walkRingMesh.visible = false;
    padObj.walkBuildProgress = 0;
    padObj.runeMat.uniforms.uColor.value.setHex(spec.accentHex);
    padObj.runeMat.uniforms.uOccupied.value = 1.0;
    padObj.rangeField.scale.setScalar(getEffectiveTowerRange(normType, lv, padObj));
    padObj.rangeFieldMat.uniforms.uColor.value.setHex(spec.accentHex);

    const matHelpers = {
      makeSoftVinylMat,
      makeDefenseSatinMetalMat,
      makeDefenseCrystalMat,
      makeAdditiveHaloMat,
    };
    const built = buildOfficeTower3D(THREE, matHelpers, normType, lv);
    padObj.turretHead = built.turretHead || null;
    padObj.pitchGroup = built.pitchGroup || null;
    padObj.animParts = built.animParts || null;
    padObj.turretRoot.add(built.root);
    padObj.turretRoot.rotation.x = 0.32;

    if (lv >= 4) {
      const auraDisc = makeSharedMesh(pool.geo.auraDisc, pool.mat.goldHalo);
      auraDisc.rotation.x = -Math.PI * 0.36;
      auraDisc.position.y = 0.03;
      padObj.turretRoot.add(auraDisc);
    }

    const lvScale = 1.82 + lv * 0.11 + (lv >= 5 ? 0.08 : 0);
    padObj.baseScale = lvScale;
    padObj.turretRoot.scale.setScalar(lvScale);
  }

  // ===========================================================================
  // 3C. Desktop Icon / Folder / Document 3D Barricade Maze & Random Merge Tower System
  // ===========================================================================
  const desktopIconMazeGroup = new THREE.Group();
  desktopIconMazeGroup.name = 'DesktopIconBarricadeMaze';
  desktopIconMazeGroup.visible = false;
  worldRoot.add(desktopIconMazeGroup);

  const desktopIconBarricades = [];
  const desktopWallLinks = [];
  let desktopIconMazeBuilt = false;
  let extraFolderSeq = 0;
  let freeTowerSeq = 0;
  let lastDragPathRebuildAt = 0;

  const ksPlotTexCache = new Map();
  function getKingshotPlotTexture(costNum) {
    const key = `ks_plot_${costNum}`;
    if (ksPlotTexCache.has(key)) return ksPlotTexCache.get(key);
    const c = document.createElement('canvas');
    c.width = 256;
    c.height = 176;
    const ctx = c.getContext('2d');
    ctx.clearRect(0, 0, c.width, c.height);

    ctx.fillStyle = 'rgba(20, 120, 48, 0.36)';
    ctx.beginPath();
    ctx.roundRect(14, 14, c.width - 28, c.height - 28, 14);
    ctx.fill();

    ctx.save();
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 7;
    ctx.setLineDash([20, 13]);
    ctx.beginPath();
    ctx.roundRect(14, 14, c.width - 28, c.height - 28, 12);
    ctx.stroke();
    ctx.restore();

    ctx.font = '900 58px "Pretendard", "Segoe UI", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.lineWidth = 8;
    ctx.strokeStyle = 'rgba(15, 23, 42, 0.65)';
    ctx.strokeText(String(costNum), c.width * 0.5, 68);
    ctx.fillStyle = '#ffffff';
    ctx.fillText(String(costNum), c.width * 0.5, 68);

    const cx = c.width * 0.5;
    const cy = 128;
    ctx.fillStyle = '#fbbf24';
    ctx.beginPath();
    ctx.arc(cx, cy, 22, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = '#78350f';
    ctx.stroke();
    ctx.fillStyle = '#fef08a';
    ctx.beginPath();
    ctx.moveTo(cx - 10, cy + 7);
    ctx.lineTo(cx - 8, cy - 6);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx + 8, cy - 6);
    ctx.lineTo(cx + 10, cy + 7);
    ctx.closePath();
    ctx.fill();

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    ksPlotTexCache.set(key, tex);
    return tex;
  }

  function createSinglePadObject(slot) {
    const pool = getTowerAssetPool();
    const group = new THREE.Group();
    group.name = `BuildPad_${slot.id}`;
    const plotCost = slot.plotCost || 20;

    const padShadow = makeSharedMesh(SHARED_GEO.shadowDisc, SHARED_MAT.softContactShadow);
    padShadow.rotation.x = -Math.PI * 0.36;
    padShadow.scale.setScalar(1.55);
    padShadow.position.y = -0.02;
    padShadow.renderOrder = 2;

    const plinthMesh = makeSharedMesh(pool.geo.padPlinth, pool.mat.stone);
    plinthMesh.rotation.x = 0.24;
    plinthMesh.scale.setScalar(1.36);
    plinthMesh.visible = false;

    const runeMat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 },
        uColor: { value: new THREE.Color(0xfde047) },
        uOccupied: { value: 0.0 },
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uColor;
        uniform float uOccupied;
        varying vec2 vUv;
        void main() {
          vec2 p = vUv * 2.0 - 1.0;
          float r = length(p);
          if (r > 1.0) discard;
          float outer = smoothstep(0.055, 0.0, abs(r - 0.86));
          gl_FragColor = vec4(uColor, outer * (uOccupied > 0.5 ? 0.35 : 0.0));
        }
      `,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
    const runeMesh = new THREE.Mesh(pool.geo.padRuneQuad, runeMat);
    runeMesh.rotation.x = -Math.PI * 0.36;
    runeMesh.position.y = 0.03;
    runeMesh.scale.setScalar(1.36);
    runeMesh.renderOrder = 3;

    const plotTex = getKingshotPlotTexture(plotCost);
    const plotMat = new THREE.MeshBasicMaterial({
      map: plotTex,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
    const plotPlate = new THREE.Mesh(new THREE.PlaneGeometry(2.10, 1.44), plotMat);
    plotPlate.position.set(0, 0, -0.09);
    plotPlate.rotation.z = -0.10;
    plotPlate.renderOrder = 3;

    const walkRingMat = new THREE.MeshBasicMaterial({
      color: 0x4ade80,
      transparent: true,
      opacity: 0.88,
      side: THREE.DoubleSide,
      depthWrite: false,
      toneMapped: false,
    });
    const walkRingMesh = new THREE.Mesh(new THREE.RingGeometry(0.88, 1.08, 28), walkRingMat);
    walkRingMesh.position.set(0, 0, -0.06);
    walkRingMesh.visible = false;
    walkRingMesh.renderOrder = 4;

    const beaconGroup = new THREE.Group();
    beaconGroup.visible = false;

    const rangeFieldMat = new THREE.ShaderMaterial({
      uniforms: {
        uColor: { value: new THREE.Color(0x38bdf8) },
        uAlpha: { value: 0.0 },
        uTime: { value: 0.0 },
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uColor;
        uniform float uAlpha;
        uniform float uTime;
        varying vec2 vUv;
        void main() {
          if (uAlpha <= 0.01) discard;
          vec2 p = vUv * 2.0 - 1.0;
          float r = length(p);
          if (r > 1.0) discard;
          float ang = atan(p.y, p.x);
          float dash = step(-0.2, sin((ang + uTime * 0.25) * 18.0));
          float rim = smoothstep(0.028, 0.0, abs(r - 0.97)) * (0.45 + 0.55 * dash);
          float fill = (1.0 - smoothstep(0.88, 1.0, r)) * 0.09;
          gl_FragColor = vec4(uColor, (rim * 0.62 + fill) * uAlpha);
        }
      `,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
    const rangeField = new THREE.Mesh(pool.geo.rangeDisc, rangeFieldMat);
    rangeField.rotation.x = 0.0;
    rangeField.position.y = 0.01;
    rangeField.visible = false;
    rangeField.renderOrder = 2;

    const turretRoot = new THREE.Group();
    group.add(padShadow, plinthMesh, runeMesh, plotPlate, walkRingMesh, beaconGroup, rangeField, turretRoot);
    padTowersGroup.add(group);

    const padEntry = {
      id: slot.id,
      slotIndex: typeof slot.slotIndex === 'number' ? slot.slotIndex : buildPads.length,
      nx: slot.nx,
      ny: slot.ny,
      plotCost,
      walkBuildProgress: 0,
      isFreePad: Boolean(slot.isFreePad),
      isLocked: false,
      label: slot.label || '왕국 방어 부지',
      group,
      ringMesh: runeMesh,
      runeMat,
      plinthMesh,
      plotPlate,
      walkRingMesh,
      beaconGroup,
      rangeField,
      rangeFieldMat,
      turretRoot,
      turretHead: null,
      pitchGroup: null,
      animParts: null,
      orbMesh: null,
      orbitGroup: null,
      crownGroup: null,
      baseScale: 1.15,
      recoil: 0,
      rangeAlpha: 0,
      previewRange: 0,
      evolvePity: 0,
      targetMode: 'first',
      type: null,
      level: 0,
      cooldown: 0,
    };
    buildPads.push(padEntry);
    return padEntry;
  }

  let dynamicCorridorWaypoints = [...MAZE_CORRIDOR_WAYPOINTS];
  let lastBuiltDesktopIconsSig = '';

  function computeDynamicDesktopCorridorWaypoints() {
    const GW = 48;
    const GH = 30;
    const nxMin = 0.08, nxMax = 0.90;
    const nyMin = 0.10, nyMax = 0.88;
    const cellToNorm = (gx, gy) => ({
      nx: nxMin + (gx / (GW - 1)) * (nxMax - nxMin),
      ny: nyMin + (gy / (GH - 1)) * (nyMax - nyMin),
    });
    const normToCell = (nx, ny) => ({
      gx: Math.max(0, Math.min(GW - 1, Math.round(((nx - nxMin) / (nxMax - nxMin)) * (GW - 1)))),
      gy: Math.max(0, Math.min(GH - 1, Math.round(((ny - nyMin) / (nyMax - nyMin)) * (GH - 1)))),
    });

    const startC = normToCell(0.86, 0.82);
    const goalC = normToCell(0.14, 0.16);
    const intactBars = desktopIconBarricades.filter((b) => !b.destroyed && (b.hp === undefined || b.hp > 0));
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const startWorld = { x: xMin + width * 0.86, y: yMin + height * 0.82 };
    const activeLinks = computeTacticalWallLinks(intactBars, startWorld);

    // Fine-grained world-space wall cost matching actual icon size (radius ~0.40) + connected links
    const pointPenalty = (wx, wy) => {
      let pen = 0;
      for (let i = 0; i < intactBars.length; i++) {
        const b = intactBars[i];
        const r = b.radius || 0.40;
        const dWorld = Math.hypot(wx - b.wx, wy - b.wy);
        if (dWorld < r + 0.16) {
          pen += 220.0;
        } else if (dWorld < r + 0.34) {
          pen += (r + 0.34 - dWorld) * 90.0;
        }
      }
      for (let li = 0; li < activeLinks.length; li++) {
        const { a, b } = activeLinks[li];
        const dSeg = distToSegment2D(wx, wy, a.wx, a.wy, b.wx, b.wy);
        if (dSeg < 0.28) {
          pen += 210.0;
        } else if (dSeg < 0.44) {
          pen += (0.44 - dSeg) * 85.0;
        }
      }
      return pen;
    };

    const cellPenalty = new Float32Array(GW * GH);
    for (let gy = 0; gy < GH; gy++) {
      for (let gx = 0; gx < GW; gx++) {
        const { nx, ny } = cellToNorm(gx, gy);
        cellPenalty[gy * GW + gx] = pointPenalty(xMin + width * nx, yMin + height * ny);
      }
    }

    const dist = new Float32Array(GW * GH).fill(1e9);
    const prev = new Int32Array(GW * GH).fill(-1);
    const visited = new Uint8Array(GW * GH);
    const sIdx = startC.gy * GW + startC.gx;
    const gIdx = goalC.gy * GW + goalC.gx;
    dist[sIdx] = 0;

    const dirs = [
      [1, 0, 1.0], [-1, 0, 1.0], [0, 1, 1.0], [0, -1, 1.0],
      [1, 1, 1.414], [-1, 1, 1.414], [1, -1, 1.414], [-1, -1, 1.414],
    ];

    for (let step = 0; step < GW * GH; step++) {
      let u = -1;
      let bestD = 1e9;
      for (let idx = 0; idx < GW * GH; idx++) {
        if (!visited[idx] && dist[idx] < bestD) {
          bestD = dist[idx];
          u = idx;
        }
      }
      if (u === -1 || u === gIdx) break;
      visited[u] = 1;
      const ux = u % GW;
      const uy = Math.floor(u / GW);
      for (let di = 0; di < dirs.length; di++) {
        const vx = ux + dirs[di][0];
        const vy = uy + dirs[di][1];
        if (vx < 0 || vx >= GW || vy < 0 || vy >= GH) continue;
        const v = vy * GW + vx;
        if (visited[v]) continue;
        const stepCost = dirs[di][2] + cellPenalty[v];
        if (dist[u] + stepCost < dist[v]) {
          dist[v] = dist[u] + stepCost;
          prev[v] = u;
        }
      }
    }

    const rawCells = [];
    let cur = gIdx;
    while (cur !== -1) {
      const cx = cur % GW;
      const cy = Math.floor(cur / GW);
      rawCells.push(cellToNorm(cx, cy));
      if (cur === sIdx) break;
      cur = prev[cur];
    }
    rawCells.reverse();
    if (rawCells.length < 2) {
      return [...MAZE_CORRIDOR_WAYPOINTS];
    }

    // Line-of-sight string-pulling to eliminate coarse grid staircases between open gaps
    const hasLineOfSight = (pA, pB) => {
      const ax = xMin + width * pA.nx;
      const ay = yMin + height * pA.ny;
      const bx = xMin + width * pB.nx;
      const by = yMin + height * pB.ny;
      const segD = Math.hypot(bx - ax, by - ay);
      const samples = Math.max(3, Math.ceil(segD / 0.25));
      for (let s = 1; s < samples; s++) {
        const f = s / samples;
        if (pointPenalty(ax + (bx - ax) * f, ay + (by - ay) * f) >= 40.0) {
          return false;
        }
      }
      return true;
    };

    const pulled = [rawCells[0]];
    let anchorIdx = 0;
    while (anchorIdx < rawCells.length - 1) {
      let farthest = anchorIdx + 1;
      for (let cand = rawCells.length - 1; cand > anchorIdx + 1; cand--) {
        if (hasLineOfSight(rawCells[anchorIdx], rawCells[cand])) {
          farthest = cand;
          break;
        }
      }
      pulled.push(rawCells[farthest]);
      anchorIdx = farthest;
    }

    // Ensure evenly-spaced control points for smooth Catmull-Rom corridor curves & waypoint tracking
    const spaced = [pulled[0]];
    for (let i = 0; i < pulled.length - 1; i++) {
      const pA = pulled[i];
      const pB = pulled[i + 1];
      const span = Math.hypot(pB.nx - pA.nx, pB.ny - pA.ny);
      const subSteps = Math.max(1, Math.ceil(span / 0.22));
      for (let s = 1; s <= subSteps; s++) {
        const f = s / subSteps;
        spaced.push({
          nx: pA.nx + (pB.nx - pA.nx) * f,
          ny: pA.ny + (pB.ny - pA.ny) * f,
        });
      }
    }
    return spaced;
  }

  function rebuildDynamicDesktopPath() {
    const bounds = getDesktopWorldBounds();
    const { xMin, yMin, width, height, baseX, baseY } = bounds;
    dynamicCorridorWaypoints = [...MAZE_CORRIDOR_WAYPOINTS];
    for (let z = 0; z < LANE_WAYPOINTS.length; z++) {
      LANE_WAYPOINTS[z] = dynamicCorridorWaypoints;
    }

    const pts = [
      ...dynamicCorridorWaypoints.map((wp) => ({ x: xMin + width * wp.nx, y: yMin + height * wp.ny })),
      { x: baseX, y: baseY + 0.15 },
    ];

    for (let i = desktopIconMazeGroup.children.length - 1; i >= 0; i--) {
      const ch = desktopIconMazeGroup.children[i];
      if (ch.userData && ch.userData.isPathDot) {
        desktopIconMazeGroup.remove(ch);
      }
    }

    rebuildTacticalPathAndWallVisuals(THREE, desktopIconMazeGroup, {
      pts,
      intactBars: [],
      breachBarIds: new Set(),
      wallLinksOut: desktopWallLinks,
      bounds,
      opaqueTerrain: combatState.opaqueTerrain !== false,
      kingshotMode: true,
    });

    for (let pi = 0; pi < buildPads.length; pi++) {
      const p = buildPads[pi];
      if (p && p.type && p.rangeField) {
        p.rangeField.scale.setScalar(getEffectiveTowerRange(p.type, p.level || 1, p));
      }
    }

    // Snap moving enemies to the nearest forward waypoint along the new corridor
    for (let ei = 0; ei < activeEnemies.length; ei++) {
      const en = activeEnemies[ei];
      if (!en || en.dyingTimer >= 0 || !en.mesh) continue;
      let bestIdx = 0;
      let bestD = 1e9;
      for (let wi = 0; wi < dynamicCorridorWaypoints.length; wi++) {
        const wpx = xMin + width * dynamicCorridorWaypoints[wi].nx;
        const wpy = yMin + height * dynamicCorridorWaypoints[wi].ny;
        const d = Math.hypot(wpx - en.mesh.position.x, wpy - en.mesh.position.y);
        if (d < bestD) {
          bestD = d;
          bestIdx = wi;
        }
      }
      en.waypointIdx = Math.min(dynamicCorridorWaypoints.length - 1, bestIdx + (bestD < 0.75 ? 1 : 0));
      en.waypointReached = false;
    }
  }

  function damageDesktopIconBarricade(bar, dmg, attackerEnemy = null) {
    if (!bar || bar.destroyed || bar.hp <= 0) return false;
    bar.hp = Math.max(0, bar.hp - Math.max(1, dmg));
    bar.hitFlashTimer = 0.26;
    if (bar.hpBarMesh) {
      setPillBarValues(bar.hpBarMesh, bar.hp / Math.max(1, bar.maxHp), 0, false);
    }
    spawnParticleBurst({ x: bar.wx, y: bar.wy + 0.45 }, bar.kind === 'folder' ? 0xfbbf24 : 0x38bdf8, 6, 1.05);

    if (bar.hp <= 0) {
      bar.destroyed = true;
      if (bar.mesh) {
        bar.mesh.scale.setScalar(0.20);
        bar.mesh.position.z = -0.18;
      }
      if (bar.hpBarMesh) bar.hpBarMesh.visible = false;
      spawnShockwaveRing({ x: bar.wx, y: bar.wy }, 0xef4444, 1.85);
      spawnFloatText(`💥 [방어막 돌파!] ${bar.label} 무너짐!`, { x: bar.wx, y: bar.wy }, '#f87171', 1.12);
      rebuildDynamicDesktopPath();
      return true;
    } else {
      const hitter = attackerEnemy && attackerEnemy.officeSpec ? attackerEnemy.officeSpec.nameKr : '적군';
      spawnFloatText(`🔨 ${bar.label} 타격! (${bar.hp}/${bar.maxHp})`, { x: bar.wx, y: bar.wy }, '#fde047', 0.92);
      return false;
    }
  }

  function restoreAllDesktopIconBarricades() {
    for (let i = 0; i < desktopIconBarricades.length; i++) {
      const b = desktopIconBarricades[i];
      b.destroyed = true;
      b.hp = b.maxHp || 6;
      b.hitFlashTimer = 0;
      if (b.mesh) b.mesh.visible = false;
      if (b.hpBarMesh) b.hpBarMesh.visible = false;
    }
  }

  function ensureDesktopIconMazeBuilt(forceRebuild = false) {
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const userIcons = Array.isArray(rpgState.desktopIcons) && rpgState.desktopIcons.length > 0
      ? rpgState.desktopIcons
      : DEFAULT_DESKTOP_ICON_BARRICADES;
    const iconsSig = `${Math.round(width * 10)}x${Math.round(height * 10)}|` + userIcons.map((u) => `${u.label || ''}:${u.nx}:${u.ny}`).join('|');

    if (!desktopIconMazeBuilt || forceRebuild || iconsSig !== lastBuiltDesktopIconsSig) {
      desktopIconMazeBuilt = true;
      lastBuiltDesktopIconsSig = iconsSig;
      disposeObjectTreeChildren(desktopIconMazeGroup);
      desktopIconBarricades.length = 0;

      const matHelpers = { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat };
      const customPosMap = rpgState.customIconPositions || {};

      userIcons.forEach((rawSpec, idx) => {
        const key = rawSpec.fileKey || rawSpec.id || `ico_${idx}`;
        const savedPos = customPosMap[key];
        const nx = savedPos ? savedPos.nx : (Number.isFinite(rawSpec.nx) ? rawSpec.nx : 0.50);
        const ny = savedPos ? savedPos.ny : (Number.isFinite(rawSpec.ny) ? rawSpec.ny : 0.50);
        const maxHp = rawSpec.maxHp || (rawSpec.kind === 'folder' ? 7 : (rawSpec.kind === 'trash' || rawSpec.kind === 'pc' ? 8 : 5));
        const spec = {
          ...rawSpec,
          id: rawSpec.id || `real_ico_${idx}`,
          fileKey: key,
          nx,
          ny,
          maxHp,
          hp: maxHp,
          destroyed: false,
          hitFlashTimer: 0,
        };
        const mesh = buildDesktopIconBarricade3D(THREE, matHelpers, spec);
        mesh.scale.setScalar(0.50);
        mesh.visible = false;
        const hpBarMesh = createRoundedPillBarMesh(
          0.95,
          0.14,
          spec.kind === 'folder' ? 0xfbbf24 : (spec.kind === 'xlsx' ? 0x4ade80 : 0x38bdf8),
          false
        );
        hpBarMesh.position.set(0, 1.38, 0.08);
        mesh.add(hpBarMesh);
        desktopIconMazeGroup.add(mesh);
        desktopIconBarricades.push({
          ...spec,
          mesh,
          hpBarMesh,
          destroyed: true,
          wx: xMin + width * nx,
          wy: yMin + height * ny,
          radius: 0.40,
        });
      });

      rebuildDynamicDesktopPath();
    }

    // Keep legacy desktop icon barricades hidden in Kingshot diorama mode
    for (let i = 0; i < desktopIconBarricades.length; i++) {
      const b = desktopIconBarricades[i];
      b.wx = xMin + width * b.nx;
      b.wy = yMin + height * b.ny;
      if (b.mesh) b.mesh.visible = false;
    }
  }

  function ensureBuildPadsInitialized() {
    if (buildPadsInitialized) return;
    buildPadsInitialized = true;
    const pool = getTowerAssetPool();

    PAD_SLOT_SPECS.forEach((slot) => {
      createSinglePadObject(slot);
    });

    // Ensure Partner Plump 5-Point Beveled Golden Star-Orb + Starlight Ring + Gaussian Synchro Tether
    if (partnerStageGroup && !partnerStaffOrb) {
      partnerStaffOrb = new THREE.Group();
      const orbCore = makeSharedMesh(SHARED_GEO.starOrb, pool.mat.pipGold);
      const orbHalo = makeSharedMesh(pool.geo.frostHalo, pool.mat.goldHalo);
      orbHalo.scale.setScalar(0.85);
      const orbRing = makeSharedMesh(new THREE.TorusGeometry(0.32, 0.028, 10, 26), pool.mat.gold);
      partnerStaffOrb.add(orbCore, orbHalo, orbRing);
      partnerStaffOrb.position.set(0.68, 1.48, 0.25);
      partnerStaffOrb.visible = false;
      partnerStageGroup.add(partnerStaffOrb);

      const auraMat = new THREE.ShaderMaterial({
        uniforms: {
          uTime: { value: 0 },
          uColor: { value: new THREE.Color(0x4ade80) },
          uGold: { value: new THREE.Color(0xfde047) },
        },
        vertexShader: `
          varying vec2 vUv;
          void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
        `,
        fragmentShader: `
          uniform float uTime;
          uniform vec3 uColor;
          uniform vec3 uGold;
          varying vec2 vUv;
          void main() {
            vec2 p = vUv * 2.0 - 1.0;
            float r = length(p);
            if (r > 1.0) discard;
            float ang = atan(p.y, p.x);
            float ring = smoothstep(0.06, 0.0, abs(r - 0.84));
            float petals = pow(max(0.0, cos((ang - uTime * 0.8) * 6.0)), 4.0) * smoothstep(0.09, 0.0, abs(r - 0.78));
            vec3 col = mix(uColor, uGold, petals * 0.75);
            gl_FragColor = vec4(col, clamp(ring * 0.48 + petals * 0.42, 0.0, 0.75));
          }
        `,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        side: THREE.DoubleSide,
        toneMapped: false,
      });
      partnerAuraRing = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 2.2), auraMat);
      partnerAuraRing.rotation.x = -Math.PI * 0.36;
      partnerAuraRing.position.y = 0.02;
      partnerAuraRing.visible = false;
      partnerStageGroup.add(partnerAuraRing);
    }

    if (!synchroBeamMesh) {
      const syncMat = new THREE.ShaderMaterial({
        uniforms: {
          uColor: { value: new THREE.Color(0xfde047) },
          uOpacity: { value: 0.90 },
        },
        vertexShader: `
          varying vec2 vUv;
          void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
        `,
        fragmentShader: `
          uniform vec3 uColor;
          uniform float uOpacity;
          varying vec2 vUv;
          void main() {
            float y = abs(vUv.x - 0.5) * 2.0;
            float core = exp(-y * y * 14.0);
            float halo = exp(-y * y * 3.2);
            vec3 col = mix(uColor, vec3(1.0), core * 0.85);
            gl_FragColor = vec4(col, clamp(halo * 0.78 + core, 0.0, 1.0) * uOpacity);
          }
        `,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        side: THREE.DoubleSide,
        toneMapped: false,
      });
      synchroBeamMesh = new THREE.Mesh(SHARED_GEO.ribbonQuad, syncMat);
      synchroBeamMesh.visible = false;
      synchroBeamMesh.renderOrder = 16;
      worldRoot.add(synchroBeamMesh);
    }
  }

  function syncBuildPadsToRpgState() {
    ensureBuildPadsInitialized();
    ensureDesktopIconMazeBuilt();
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const maxSlots = getMaxTowerSlots();
    const statePads = rpgState.towerPads || {};

    // Respect Character-Level Tower Limit: enforce active towers <= maxSlots
    let activeAssigned = 0;
    buildPads.forEach((pad, idx) => {
      pad.group.position.set(xMin + width * pad.nx, yMin + height * pad.ny, -0.05);
      const info = statePads[pad.id] || { type: pad.type || null, level: pad.level || 0 };
      let wantType = normalizeTowerTypeKey(info.type) || null;
      let wantLv = wantType ? Math.max(1, Math.min(5, parseInt(info.level || 1, 10) || 1)) : 0;

      if (wantType && wantLv > 0) {
        if (activeAssigned < maxSlots) {
          activeAssigned += 1;
        } else {
          // Excess saved pads above current Character Level remain locked/hidden until leveled up
          wantType = null;
          wantLv = 0;
        }
      }

      if (!pad.isFreePad) {
        pad.isLocked = (idx >= maxSlots);
        pad.group.visible = !pad.isLocked || Boolean(wantType);
      } else {
        pad.isLocked = false;
        pad.group.visible = Boolean(wantType);
      }

      if (pad.type !== wantType || pad.level !== wantLv) {
        buildTowerMeshForPad(pad, wantType, wantLv);
      } else if (!pad.type) {
        pad.beaconGroup.visible = !pad.isLocked;
      }
    });
  }

  // Distance from point (px, py) to segment (ax, ay)-(bx, by)
  function distToSegment2D(px, py, ax, ay, bx, by) {
    const dx = bx - ax;
    const dy = by - ay;
    const len2 = dx * dx + dy * dy;
    if (len2 <= 1e-6) return Math.hypot(px - ax, py - ay);
    const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
    return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
  }

  function isWorldPointOnCorridorCenterline(wx, wy, minClearance = 0.72) {
    const { xMin, yMin, width, height, baseX, baseY } = getDesktopWorldBounds();
    const wps = (dynamicCorridorWaypoints && dynamicCorridorWaypoints.length > 0) ? dynamicCorridorWaypoints : MAZE_CORRIDOR_WAYPOINTS;
    const pts = [
      ...wps.map((wp) => ({ x: xMin + width * wp.nx, y: yMin + height * wp.ny })),
      { x: baseX + 0.85, y: baseY + 0.45 },
    ];
    for (let i = 0; i < pts.length - 1; i++) {
      if (distToSegment2D(wx, wy, pts[i].x, pts[i].y, pts[i + 1].x, pts[i + 1].y) < minClearance) {
        return true;
      }
    }
    return false;
  }

  function canPlaceFreeTowerAtWorld(wx, wy) {
    if (getActiveTowerCount() >= getMaxTowerSlots()) return false;
    const { xMin, xMax, yMin, yMax, baseX, baseY } = getDesktopWorldBounds();
    if (wx < xMin + 0.9 || wx > xMax - 0.9 || wy < yMin + 0.9 || wy > yMax - 0.9) return false;
    if (Math.hypot(wx - baseX, wy - baseY) < 2.2) return false;
    for (let i = 0; i < buildPads.length; i++) {
      const p = buildPads[i];
      if (p.type && Math.hypot(p.group.position.x - wx, p.group.position.y - wy) < 1.02) return false;
    }
    for (let i = 0; i < desktopIconBarricades.length; i++) {
      const b = desktopIconBarricades[i];
      if (!b.destroyed && Math.hypot(b.wx - wx, b.wy - wy) < 0.78) return false;
    }
    if (isWorldPointOnCorridorCenterline(wx, wy, 0.65)) return false;
    return true;
  }

  const STAR_TIER_NAMES = {
    1: 'LV.1 기초형',
    2: 'LV.2 강화형',
    3: 'LV.3 숙련형',
    4: 'LV.4 정예형',
    5: 'LV.5 최종형(MAX)',
  };

  function getActiveTowerCount() {
    return buildPads.filter((p) => Boolean(p.type && p.level > 0)).length;
  }

  function getRandomSummonCost() {
    return getTowerBuildDiscountedCost(48 + getActiveTowerCount() * 14);
  }

  function rollRandomTowerType(excludeType = null) {
    const keys = OFFICE_TOWER_KEYS.filter((k) => k !== normalizeTowerTypeKey(excludeType));
    return keys[Math.floor(Math.random() * keys.length)] || 'ballista';
  }

  function rollRandomTowerStar() {
    // High-difficulty progression: summon yields LV.1 (88%) or LV.2 (12%); LV.3~LV.5 require risky evolution!
    return Math.random() < 0.12 ? 2 : 1;
  }

  function triggerTowerJackpotFanfare(pad, starLv, spec, prefix = '🎲 랜덤 소환') {
    const stInfo = getTowerStageSpec(spec.key, starLv);
    if (starLv >= 4) {
      triggerCameraShake(0.22);
      const skyPos = { x: pad.group.position.x, y: pad.group.position.y + 4.2 };
      spawnRibbonSegment(skyPos, pad.group.position, 0xfacc15, 0.52, 0.45, true);
      spawnShockwaveRing(pad.group.position, 0xfacc15, 2.6);
      spawnParticleBurst(pad.group.position, 0xfde047, 16, 1.6);
      combatState.hasteBuffTimer = Math.max(combatState.hasteBuffTimer || 0, 5.0);
      showDefenseStoryBanner(
        starLv >= 5 ? '👑 LV.5 최종형(MAX) 타워 진화 강림!' : '🔥 LV.4 정예형 타워 진화 성공!',
        `${spec.icon} ${stInfo.name} (${STAR_TIER_NAMES[starLv]})`,
        stInfo.desc,
        '#facc15',
        3600
      );
      spawnFloatText(`👑 ${stInfo.name}!!`, pad.group.position, '#facc15', 1.30);
    } else if (starLv === 3) {
      spawnShockwaveRing(pad.group.position, 0x38bdf8, 2.0);
      spawnParticleBurst(pad.group.position, 0x7dd3fc, 12, 1.35);
      spawnFloatText(`✨ LV.3 ${spec.icon}${stInfo.name}!`, pad.group.position, '#38bdf8', 1.18);
    } else {
      spawnShockwaveRing(pad.group.position, spec.accentHex, 1.35);
      spawnFloatText(`${prefix}: ${STAR_TIER_NAMES[starLv]} ${spec.icon}${stInfo.name}`, pad.group.position, starLv === 2 ? '#38bdf8' : spec.accentCss, 1.05);
    }
  }

  function summonRandomTowerAtPad(padId, freeSummon = false) {
    const pad = buildPads.find((p) => p.id === padId);
    if (!pad || pad.type) return false;
    const maxSlots = getMaxTowerSlots();
    if (pad.isLocked || getActiveTowerCount() >= maxSlots) {
      const charLv = Math.max(1, Number(rpgState.petLevel || 1));
      showLiveCoachingToast(`🔒 캐릭터 Lv.${charLv} 타워 배치 한도 (${getActiveTowerCount()}/${maxSlots}기)! 적 처치로 레벨업 시 슬롯이 늘어납니다.`);
      return false;
    }
    const cost = freeSummon ? 0 : getRandomSummonCost();
    if ((rpgState.gold || 0) < cost) {
      showLiveCoachingToast(`⚠️ 골드 부족! 랜덤 타워 소환에 ${cost}G가 필요합니다.`);
      return false;
    }
    const rType = rollRandomTowerType();
    const rStar = rollRandomTowerStar();
    const spec = getTowerDef(rType);
    rpgState.gold -= cost;
    if (!rpgState.towerPads) rpgState.towerPads = {};
    rpgState.towerPads[pad.id] = { type: rType, level: rStar };
    pad.evolvePity = 0;
    pad.investedGold = cost;
    buildTowerMeshForPad(pad, rType, rStar);
    triggerTowerJackpotFanfare(pad, rStar, spec, '🎲 랜덤 소환');
    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({
        type: 'tower_pad_action',
        action: 'random_summon',
        padId: pad.id,
        towerType: rType,
        level: rStar,
        cost,
        goldDelta: -cost,
      });
    }
    hideBuildPadPopover();
    updateTacticalHudVisibility(true);
    return true;
  }

  function summonRandomTowerAtWorld(wx, wy) {
    const maxSlots = getMaxTowerSlots();
    const curCount = getActiveTowerCount();
    if (curCount >= maxSlots) {
      const charLv = Math.max(1, Number(rpgState.petLevel || 1));
      showLiveCoachingToast(`🔒 캐릭터 Lv.${charLv} 타워 한도 (${curCount}/${maxSlots}기)! 적 처치 레벨업 시 슬롯이 확장됩니다.`);
      return false;
    }
    const cost = getRandomSummonCost();
    if ((rpgState.gold || 0) < cost) {
      showLiveCoachingToast(`⚠️ 골드 부족! 랜덤 타워 소환에 ${cost}G가 필요합니다.`);
      return false;
    }
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const nx = THREE.MathUtils.clamp((wx - xMin) / Math.max(1, width), 0.08, 0.92);
    const ny = THREE.MathUtils.clamp((wy - yMin) / Math.max(1, height), 0.12, 0.88);
    let pad = buildPads.find((p) => !p.isLocked && !p.type && p.isFreePad);
    if (pad) {
      pad.nx = nx;
      pad.ny = ny;
      pad.group.visible = true;
      pad.group.position.set(wx, wy, -0.05);
    } else {
      freeTowerSeq += 1;
      pad = createSinglePadObject({
        id: `free_${freeTowerSeq}`,
        slotIndex: 90 + freeTowerSeq,
        nx,
        ny,
        isFreePad: true,
        label: `자유 거점 #${freeTowerSeq}`,
      });
      pad.group.position.set(wx, wy, -0.05);
    }
    return summonRandomTowerAtPad(pad.id, false);
  }

  // Prime candidate normalized spots around the S-Curve Desktop Icon Maze Corridor
  const AUTO_MAZE_FLANK_SPOTS = [
    { nx: 0.78, ny: 0.56 }, { nx: 0.65, ny: 0.52 }, { nx: 0.66, ny: 0.66 },
    { nx: 0.54, ny: 0.34 }, { nx: 0.42, ny: 0.36 }, { nx: 0.42, ny: 0.56 },
    { nx: 0.31, ny: 0.42 }, { nx: 0.31, ny: 0.78 }, { nx: 0.18, ny: 0.42 },
    { nx: 0.79, ny: 0.70 }, { nx: 0.54, ny: 0.82 }, { nx: 0.24, ny: 0.24 },
  ];

  function summonRandomTowerAuto() {
    ensureBuildPadsInitialized();
    ensureDesktopIconMazeBuilt();
    const maxSlots = getMaxTowerSlots();
    const curCount = getActiveTowerCount();
    if (curCount >= maxSlots) {
      const charLv = Math.max(1, Number(rpgState.petLevel || 1));
      showLiveCoachingToast(`🔒 캐릭터 Lv.${charLv} 타워 배치 수량 (${curCount}/${maxSlots}기) 가득 참! 레벨업 시 배치 수량이 늘어납니다.`);
      return false;
    }
    // 1. Check unlocked empty starter pads first
    const emptyStarter = buildPads.find((p) => !p.isLocked && !p.type);
    if (emptyStarter) {
      return summonRandomTowerAtPad(emptyStarter.id, false);
    }
    // 2. Otherwise pick the best available flank spot along the S-Curve Icon Maze
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    for (let i = 0; i < AUTO_MAZE_FLANK_SPOTS.length; i++) {
      const sp = AUTO_MAZE_FLANK_SPOTS[i];
      const wx = xMin + width * sp.nx;
      const wy = yMin + height * sp.ny;
      if (canPlaceFreeTowerAtWorld(wx, wy)) {
        return summonRandomTowerAtWorld(wx, wy);
      }
    }
    showLiveCoachingToast('💡 빈 공간이 부족합니다! 기존 타워를 클릭해 진화하거나 합성하세요!');
    return false;
  }

  function findMergePartnerForPad(pad) {
    if (!pad || !pad.type || (pad.level || 0) <= 0 || (pad.level || 0) >= 5) return null;
    if (combatState.manualPointerDown) {
      const { xMin, xMax, yMin, yMax } = getDesktopWorldBounds();
      combatState.manualMoveTarget = {
        x: THREE.MathUtils.clamp(rayHitPoint.x, xMin + 0.8, xMax - 0.8),
        y: THREE.MathUtils.clamp(rayHitPoint.y, yMin + 0.6, yMax - 0.9),
      };
      combatState.manualMoveClearCd = 4.0;
    }
    let best = null;
    let bestD = 9999;
    for (let i = 0; i < buildPads.length; i++) {
      const other = buildPads[i];
      if (other === pad || other.type !== pad.type || other.level !== pad.level) continue;
      const d = Math.hypot(other.group.position.x - pad.group.position.x, other.group.position.y - pad.group.position.y);
      if (d < bestD) {
        bestD = d;
        best = other;
      }
    }
    return best;
  }

  function mergeMatchingTowerForPad(padId) {
    const pad = buildPads.find((p) => p.id === padId);
    const partner = findMergePartnerForPad(pad);
    if (!pad || !partner) {
      showLiveCoachingToast('⚠️ 필드에 같은 종류·같은 레벨의 파트너 타워가 없습니다!');
      return false;
    }
    const curLv = pad.level || 1;
    if (curLv >= 5) return false;
    const evo = getTowerEvolutionChanceInfo(curLv, 'merge', pad.evolvePity || 0);
    const cost = getTowerBuildDiscountedCost(evo.cost);
    if ((rpgState.gold || 0) < cost) {
      showLiveCoachingToast(`⚠️ 골드 부족! 합성 진화에 ${cost}G가 필요합니다.`);
      return false;
    }

    rpgState.gold -= cost;
    spawnRibbonSegment(partner.group.position, pad.group.position, 0xc084fc, 0.36, 0.34, true);
    spawnShockwaveRing(partner.group.position, 0xc084fc, 1.3);

    if (!rpgState.towerPads) rpgState.towerPads = {};
    const sameType = pad.type;
    const spec = getTowerDef(sameType);
    const succeeded = Math.random() <= evo.finalChance;

    if (succeeded) {
      const mergedInvested = (pad.investedGold || 0) + (partner.investedGold || 0) + cost;
      rpgState.towerPads[partner.id] = { type: null, level: 0 };
      partner.evolvePity = 0;
      partner.investedGold = 0;
      buildTowerMeshForPad(partner, null, 0);

      pad.evolvePity = 0;
      pad.investedGold = mergedInvested;
      const nextLv = evo.nextLv;
      rpgState.towerPads[pad.id] = { type: sameType, level: nextLv };
      buildTowerMeshForPad(pad, sameType, nextLv);
      triggerTowerJackpotFanfare(pad, nextLv, spec, `✨ 합성 진화 성공(${Math.round(evo.finalChance * 100)}%)`);
      if (typeof window.emitPpongSync === 'function') {
        window.emitPpongSync({
          type: 'tower_pad_action',
          action: 'merge',
          padId: pad.id,
          partnerPadId: partner.id,
          towerType: sameType,
          level: nextLv,
          cost,
          goldDelta: -cost,
        });
      }
      hideBuildPadPopover();
    } else {
      // Keep partner intact on merge failure so players only risk gold + accumulate pity
      pad.investedGold = (pad.investedGold || 0) + cost;
      pad.evolvePity = Math.min(0.95, (pad.evolvePity || 0) + evo.pityGain);
      const nextChance = Math.round(getTowerEvolutionChanceInfo(curLv, 'merge', pad.evolvePity).finalChance * 100);
      triggerCameraShake(0.14);
      spawnShockwaveRing(pad.group.position, 0xf43f5e, 1.65);
      spawnFloatText(`💥 진화 실패! 보정 +${Math.round(evo.pityGain * 100)}% (파트너 유지·다음 ${nextChance}%)`, pad.group.position, '#fb7185', 1.08);
      showLiveCoachingToast(`💥 [${spec.name}] LV.${evo.nextLv} 합성 진화 실패! 파트너 보존 & 보정 +${Math.round(evo.pityGain * 100)}% 누적!`);
      if (typeof window.emitPpongSync === 'function') {
        window.emitPpongSync({
          type: 'tower_pad_action',
          action: 'merge_fail',
          padId: pad.id,
          partnerPadId: partner.id,
          towerType: sameType,
          level: curLv,
          cost,
          goldDelta: -cost,
        });
      }
      openBuildPadPopover(pad.id);
    }

    updateTacticalHudVisibility(true);
    return true;
  }

  function autoMergeBestMatchingTowers() {
    let bestPad = null;
    let bestLv = 0;
    for (let i = 0; i < buildPads.length; i++) {
      const p = buildPads[i];
      if (p.type && p.level > bestLv && findMergePartnerForPad(p)) {
        bestLv = p.level;
        bestPad = p;
      }
    }
    if (!bestPad) {
      showLiveCoachingToast('💡 합성 가능한 동일 종류·동일 레벨 타워 2기가 없습니다! (단독 진화 돌파를 이용해 보세요)');
      return false;
    }
    return mergeMatchingTowerForPad(bestPad.id);
  }

  function rerollTowerAtPad(padId) {
    const pad = buildPads.find((p) => p.id === padId);
    if (!pad || !pad.type) return false;
    const lv = pad.level || 1;
    const cost = getTowerBuildDiscountedCost(18 * lv);
    if ((rpgState.gold || 0) < cost) {
      showLiveCoachingToast(`⚠️ 골드 부족! 타워 교체 리롤에 ${cost}G가 필요합니다.`);
      return false;
    }
    rpgState.gold -= cost;
    const newType = rollRandomTowerType(pad.type);
    const newSpec = getTowerDef(newType);

    if (!rpgState.towerPads) rpgState.towerPads = {};
    rpgState.towerPads[pad.id] = { type: newType, level: lv };
    buildTowerMeshForPad(pad, newType, lv);
    triggerTowerJackpotFanfare(pad, lv, newSpec, '🎲 타워 교체');

    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({
        type: 'tower_pad_action',
        action: 'reroll',
        padId: pad.id,
        towerType: newType,
        level: lv,
        cost,
        goldDelta: -cost,
      });
    }
    openBuildPadPopover(pad.id);
    updateTacticalHudVisibility(true);
    return true;
  }

  function deployExtraFolderBarricade(customX = null, customY = null) {
    ensureDesktopIconMazeBuilt();
    const cost = 45;
    if ((rpgState.gold || 0) < cost) {
      showLiveCoachingToast(`⚠️ 골드 부족! 📁 새 폴더 방어막 설치에 ${cost}G가 필요합니다.`);
      return false;
    }
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const candidateSpots = [
      { nx: 0.72, ny: 0.25 },
      { nx: 0.48, ny: 0.74 },
      { nx: 0.25, ny: 0.25 },
      { nx: 0.84, ny: 0.52 },
      { nx: 0.60, ny: 0.50 },
      { nx: 0.36, ny: 0.50 },
    ];
    let targetNx = null;
    let targetNy = null;
    if (customX !== null && customY !== null) {
      targetNx = THREE.MathUtils.clamp((customX - xMin) / Math.max(1, width), 0.12, 0.88);
      targetNy = THREE.MathUtils.clamp((customY - yMin) / Math.max(1, height), 0.14, 0.86);
    } else {
      const spot = candidateSpots[extraFolderSeq % candidateSpots.length];
      targetNx = spot.nx;
      targetNy = spot.ny;
    }
    extraFolderSeq += 1;
    rpgState.gold -= cost;
    const spec = {
      id: `extra_folder_${extraFolderSeq}`,
      nx: targetNx,
      ny: targetNy,
      kind: 'folder',
      label: `📁 새 폴더 (${extraFolderSeq})`,
      aura: 'range',
      maxHp: 7,
      hp: 7,
      destroyed: false,
      hitFlashTimer: 0,
    };
    const matHelpers = { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat };
    const mesh = buildDesktopIconBarricade3D(THREE, matHelpers, spec);
    mesh.scale.setScalar(0.50);
    const hpBarMesh = createRoundedPillBarMesh(0.95, 0.14, 0xfbbf24, false);
    hpBarMesh.position.set(0, 1.38, 0.08);
    mesh.add(hpBarMesh);
    const wx = xMin + width * targetNx;
    const wy = yMin + height * targetNy;
    mesh.position.set(wx, wy, -0.02);
    desktopIconMazeGroup.add(mesh);
    desktopIconBarricades.push({ ...spec, mesh, hpBarMesh, wx, wy, radius: 0.40 });
    rebuildDynamicDesktopPath();

    spawnShockwaveRing({ x: wx, y: wy }, 0xfbbf24, 1.5);
    spawnFloatText(`📁 새 폴더 방어막 설치! (내구도 7타 · 사거리+18%)`, { x: wx, y: wy }, '#fde047', 1.08);
    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({ type: 'tower_pad_action', action: 'folder_wall', padId: spec.id, cost, goldDelta: -cost });
    }
    updateTacticalHudVisibility(true);
    return true;
  }

  function randomizeRealDesktopIconsLayout() {
    ensureDesktopIconMazeBuilt();
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    if (!rpgState.customIconPositions) rpgState.customIconPositions = {};
    const placed = [];
    for (let i = 0; i < desktopIconBarricades.length; i++) {
      const b = desktopIconBarricades[i];
      let nx = 0.22 + Math.random() * 0.62;
      let ny = 0.19 + Math.random() * 0.64;
      for (let att = 0; att < 10; att++) {
        const tooClose = placed.some((p) => Math.hypot(nx - p.nx, ny - p.ny) < 0.115);
        if (!tooClose && !(nx < 0.22 && ny < 0.26) && !(nx > 0.78 && ny > 0.74)) break;
        nx = 0.22 + Math.random() * 0.62;
        ny = 0.19 + Math.random() * 0.64;
      }
      placed.push({ nx, ny });
      b.nx = Number(nx.toFixed(4));
      b.ny = Number(ny.toFixed(4));
      b.wx = xMin + width * b.nx;
      b.wy = yMin + height * b.ny;
      b.destroyed = false;
      b.hp = b.maxHp || 6;
      if (b.mesh) {
        b.mesh.visible = true;
        b.mesh.scale.setScalar(0.50);
        b.mesh.position.set(b.wx, b.wy, -0.02);
      }
      if (b.hpBarMesh) {
        b.hpBarMesh.visible = true;
        setPillBarValues(b.hpBarMesh, 1.0, 0, false);
      }
      if (b.fileKey) {
        rpgState.customIconPositions[b.fileKey] = { nx: b.nx, ny: b.ny };
      }
    }
    rebuildDynamicDesktopPath();
    showLiveCoachingToast('🔀 바탕화면 폴더·파일 방어막 배치가 새롭게 갱신되고 디펜스 길이 재탐색되었습니다!');
    return desktopIconBarricades.length;
  }

  function getDesktopBuildPads() {
    syncBuildPadsToRpgState();
    return buildPads.map((p) => ({
      id: p.id,
      label: p.label,
      type: p.type,
      level: p.level,
      x: p.group.position.x,
      y: p.group.position.y,
    }));
  }

  function hideBuildPadPopover() {
    if (combatState.selectedPadId) {
      const p = buildPads.find((x) => x.id === combatState.selectedPadId);
      if (p) p.previewRange = 0;
    }
    combatState.selectedPadId = null;
    if (typeof document !== 'undefined') {
      const pop = document.getElementById('defense-pad-popover');
      if (pop) pop.style.display = 'none';
    }
  }

  function updateBuildPadHover(nx, ny) {
    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') {
      hoveredPadId = null;
      draggingDesktopBarricade = null;
      return null;
    }
    ndcVec.set(nx, ny);
    raycaster.setFromCamera(ndcVec, camera);
    const hasHit = raycaster.ray.intersectPlane(screenPlaneMath, rayHitPoint);
    if (!hasHit) {
      hoveredPadId = null;
      return null;
    }
    if (draggingDesktopBarricade && !draggingDesktopBarricade.destroyed) {
      const { xMin, yMin, width, height } = getDesktopWorldBounds();
      const newNx = THREE.MathUtils.clamp((rayHitPoint.x - xMin) / Math.max(1, width), 0.16, 0.86);
      const newNy = THREE.MathUtils.clamp((rayHitPoint.y - yMin) / Math.max(1, height), 0.16, 0.86);
      draggingDesktopBarricade.nx = Number(newNx.toFixed(4));
      draggingDesktopBarricade.ny = Number(newNy.toFixed(4));
      draggingDesktopBarricade.wx = xMin + width * draggingDesktopBarricade.nx;
      draggingDesktopBarricade.wy = yMin + height * draggingDesktopBarricade.ny;
      if (draggingDesktopBarricade.mesh) {
        draggingDesktopBarricade.mesh.position.set(draggingDesktopBarricade.wx, draggingDesktopBarricade.wy, 0.05);
      }
      if (!rpgState.customIconPositions) rpgState.customIconPositions = {};
      if (draggingDesktopBarricade.fileKey) {
        rpgState.customIconPositions[draggingDesktopBarricade.fileKey] = {
          nx: draggingDesktopBarricade.nx,
          ny: draggingDesktopBarricade.ny,
        };
      }
      const nowDrag = Date.now();
      if (nowDrag - lastDragPathRebuildAt >= 90) {
        lastDragPathRebuildAt = nowDrag;
        rebuildDynamicDesktopPath();
      }
      return null;
    }
    if (combatState.manualPointerDown) {
      const { xMin, xMax, yMin, yMax } = getDesktopWorldBounds();
      combatState.manualMoveTarget = {
        x: THREE.MathUtils.clamp(rayHitPoint.x, xMin + 0.8, xMax - 0.8),
        y: THREE.MathUtils.clamp(rayHitPoint.y, yMin + 0.6, yMax - 0.9),
      };
      combatState.manualMoveClearCd = 4.0;
    }
    let best = null;
    let bestD = 1.28;
    for (let i = 0; i < buildPads.length; i++) {
      const p = buildPads[i];
      const d = Math.hypot(p.group.position.x - rayHitPoint.x, p.group.position.y - rayHitPoint.y);
      if (d <= bestD) {
        bestD = d;
        best = p;
      }
    }
    hoveredPadId = best ? best.id : null;
    return hoveredPadId;
  }

  function applyPadTowerAction(action, padId, towerType = null) {
    const pad = buildPads.find((p) => p.id === padId);
    if (!pad) return false;
    if (!rpgState.towerPads) rpgState.towerPads = {};
    const cur = rpgState.towerPads[padId] || { type: pad.type || null, level: pad.level || 0 };
    const normCurType = normalizeTowerTypeKey(cur.type);

    if (action === 'random_summon') {
      return summonRandomTowerAtPad(padId, false);
    }
    if (action === 'merge') {
      return mergeMatchingTowerForPad(padId);
    }
    if (action === 'reroll') {
      return rerollTowerAtPad(padId);
    }

    if (action === 'build') {
      const normReqType = normalizeTowerTypeKey(towerType);
      const spec = getTowerDef(normReqType);
      if (!spec || normCurType) return false;
      const maxSlots = getMaxTowerSlots();
      if (pad.isLocked || getActiveTowerCount() >= maxSlots) {
        const charLv = Math.max(1, Number(rpgState.petLevel || 1));
        showLiveCoachingToast(`🔒 캐릭터 Lv.${charLv} 타워 배치 한도 (${getActiveTowerCount()}/${maxSlots}기)! 레벨업 시 배치가 증가합니다.`);
        return false;
      }
      const cost = getTowerBuildDiscountedCost(spec.costs[0]);
      if ((rpgState.gold || 0) < cost) {
        showLiveCoachingToast(`⚠️ 골드 부족! ${spec.name} 건설에 ${cost}G 필요`);
        return false;
      }
      rpgState.gold -= cost;
      pad.evolvePity = 0;
      pad.investedGold = cost;
      rpgState.towerPads[padId] = { type: normReqType, level: 1 };
      buildTowerMeshForPad(pad, normReqType, 1);
      const st1 = getTowerStageSpec(normReqType, 1);
      spawnShockwaveRing(pad.group.position, spec.accentHex, 1.35);
      spawnFloatText(`${spec.icon} ${st1.name} (LV.1) 건설!`, pad.group.position, spec.accentCss, 1.05);
      if (typeof window.emitPpongSync === 'function') {
        window.emitPpongSync({ type: 'tower_pad_action', action: 'build', padId, towerType: normReqType, level: 1, cost, goldDelta: -cost });
      }
      hideBuildPadPopover();
      updateTacticalHudVisibility(true);
      return true;
    }

    if (action === 'upgrade') {
      const spec = getTowerDef(normCurType);
      const curLv = Math.max(1, Math.min(5, cur.level || 1));
      if (!spec || curLv >= 5) return false;
      const evo = getTowerEvolutionChanceInfo(curLv, 'solo', pad.evolvePity || 0);
      const cost = getTowerBuildDiscountedCost(evo.cost);
      if ((rpgState.gold || 0) < cost) {
        showLiveCoachingToast(`⚠️ 골드 부족! LV.${evo.nextLv} 진화 도전에 ${cost}G 필요`);
        return false;
      }
      rpgState.gold -= cost;
      pad.investedGold = (pad.investedGold || spec.costs[curLv - 1] || 60) + cost;
      const succeeded = Math.random() <= evo.finalChance;
      if (succeeded) {
        pad.evolvePity = 0;
        const nextLv = evo.nextLv;
        rpgState.towerPads[padId] = { type: normCurType, level: nextLv };
        buildTowerMeshForPad(pad, normCurType, nextLv);
        triggerTowerJackpotFanfare(pad, nextLv, spec, `⬆️ 진화 성공(${Math.round(evo.finalChance * 100)}%)`);
        if (typeof window.emitPpongSync === 'function') {
          window.emitPpongSync({ type: 'tower_pad_action', action: 'upgrade', padId, towerType: normCurType, level: nextLv, cost, goldDelta: -cost });
        }
        if (nextLv >= 5) hideBuildPadPopover();
        else openBuildPadPopover(padId);
      } else {
        pad.evolvePity = Math.min(0.95, (pad.evolvePity || 0) + evo.pityGain);
        const nextChance = Math.round(getTowerEvolutionChanceInfo(curLv, 'solo', pad.evolvePity).finalChance * 100);
        triggerCameraShake(0.14);
        spawnShockwaveRing(pad.group.position, 0xf43f5e, 1.5);
        spawnFloatText(`💥 진화 실패! 보정 +${Math.round(evo.pityGain * 100)}% (다음 ${nextChance}%)`, pad.group.position, '#fb7185', 1.05);
        showLiveCoachingToast(`💥 [${spec.name}] LV.${evo.nextLv} 진화 실패! 실패 보정 +${Math.round(evo.pityGain * 100)}% 누적!`);
        if (typeof window.emitPpongSync === 'function') {
          window.emitPpongSync({ type: 'tower_pad_action', action: 'upgrade_fail', padId, towerType: normCurType, level: curLv, cost, goldDelta: -cost });
        }
        openBuildPadPopover(padId);
      }
      updateTacticalHudVisibility(true);
      return true;
    }

    if (action === 'sell') {
      const spec = getTowerDef(normCurType);
      if (!spec) return false;
      let fallbackSpent = 0;
      for (let i = 0; i < (cur.level || 1); i++) fallbackSpent += spec.costs[i] || 100;
      const invested = (pad.investedGold || 0) > 0 ? Math.min(fallbackSpent, pad.investedGold) : fallbackSpent;
      const refund = Math.round(invested * 0.70);
      rpgState.gold += refund;
      pad.evolvePity = 0;
      pad.investedGold = 0;
      rpgState.towerPads[padId] = { type: null, level: 0 };
      buildTowerMeshForPad(pad, null, 0);
      spawnFloatText(`💰 +${refund}G 회수`, pad.group.position, '#fbbf24', 1.0);
      if (typeof window.emitPpongSync === 'function') {
        window.emitPpongSync({ type: 'tower_pad_action', action: 'sell', padId, towerType: null, level: 0, refund, goldDelta: refund });
      }
      hideBuildPadPopover();
      updateTacticalHudVisibility(true);
      return true;
    }
    return false;
  }

  function openBuildPadPopover(padId) {
    if (typeof document === 'undefined') return false;
    const pad = buildPads.find((p) => p.id === padId);
    const pop = document.getElementById('defense-pad-popover');
    if (!pad || !pop) return false;
    combatState.selectedPadId = padId;

    const proj = pad.group.position.clone().project(camera);
    const sx = (proj.x * 0.5 + 0.5) * (window.innerWidth || 1920);
    const sy = (-proj.y * 0.5 + 0.5) * (window.innerHeight || 1080);
    const left = Math.max(16, Math.min((window.innerWidth || 1920) - 328, sx + 18));
    const top = Math.max(16, Math.min((window.innerHeight || 1080) - 430, sy - 135));

    const gold = Math.floor(rpgState.gold || 0);
    lastPopoverGold = gold;
    const tInfo = getTypingLevelInfo();
    const tDiscountBadge = tInfo.upgradeDiscount > 0 ? ' <span style="color:#4ade80;font-size:10px;">(-8% 할인)</span>' : '';
    const TARGET_LABELS = { first: '🎯 선두 우선', strong: '💪 고체력 우선', support: '🚩 주술·원거리', shield: '🛡️ 방패병 우선' };
    const maxSlots = getMaxTowerSlots();
    const curSlots = getActiveTowerCount();

    if (!pad.type) {
      pad.previewRange = TOWER_DEFS.ballista.range;
      if (pad.rangeField) pad.rangeField.scale.setScalar(pad.previewRange);
      if (pad.rangeFieldMat?.uniforms?.uColor) pad.rangeFieldMat.uniforms.uColor.value.setHex(TOWER_DEFS.ballista.accentHex);

      const gachaCost = getRandomSummonCost();
      const slotFull = pad.isLocked || curSlots >= maxSlots;
      const gachaDis = (gold < gachaCost || slotFull) ? 'disabled' : '';
      let btnsHtml = `<button class="def-pad-btn" data-act="random_summon" style="grid-column:1 / -1;background:linear-gradient(165deg,rgba(124,58,237,0.52),rgba(30,41,59,0.9));border-color:rgba(250,204,21,0.65);" ${gachaDis}>`
        + `<span style="color:#fef08a;font-size:12px;">🎲 오피스 랜덤 타워 소환 (LV.1~LV.2)</span>`
        + `<span style="color:${slotFull ? '#f87171' : (gold >= gachaCost ? '#4ade80' : '#f87171')};font-size:10.5px;">${slotFull ? `🔒 캐릭 Lv.${tInfo.level} 한도 (${curSlots}/${maxSlots}기)` : `${gachaCost}G · 배치 가능 (${curSlots}/${maxSlots}기)`}</span>`
        + `</button>`;

      OFFICE_TOWER_KEYS.forEach((tk) => {
        const spec = TOWER_DEFS[tk];
        const st1 = getTowerStageSpec(tk, 1);
        const cost = getTowerBuildDiscountedCost(spec.costs[0]);
        const disabled = (gold < cost || slotFull) ? 'disabled' : '';
        btnsHtml += `<button class="def-pad-btn" data-act="build" data-type="${spec.key}" ${disabled}>`
          + `<span>${spec.icon} ${spec.name}</span>`
          + `<span style="color:${gold >= cost && !slotFull ? '#fbbf24' : '#f87171'};font-size:10px;">${cost}G · LV.1 ${st1.name.slice(0, 10)}</span>`
          + `</button>`;
      });
      pop.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;">`
        + `<span style="font-size:12.5px;font-weight:900;color:#fde047;">🗼 ${pad.label} (${curSlots}/${maxSlots}기)${tDiscountBadge}</span>`
        + `<button id="pad-pop-close" style="background:none;border:none;color:#94a3b8;font-size:14px;cursor:pointer;">✕</button></div>`
        + `<div style="font-size:10.5px;color:#cbd5e1;margin-top:2px;">캐릭터 레벨 상승 시 최대 타워 수량 확장 (현재 Lv.${tInfo.level} = ${maxSlots}기)</div>`
        + `<div class="def-pad-grid">${btnsHtml}</div>`;
    } else {
      pad.previewRange = 0;
      const spec = getTowerDef(pad.type);
      const lv = pad.level || 1;
      const stInfo = getTowerStageSpec(spec.key, lv);
      const nextStInfo = lv < 5 ? getTowerStageSpec(spec.key, lv + 1) : null;
      const effRange = getEffectiveTowerRange(spec.key, lv, pad);
      if (pad.rangeField) pad.rangeField.scale.setScalar(effRange);
      const dmg = Math.round(combatState.heroAtk * spec.dmgMult[lv - 1] * (tInfo.towerDmgMult || 1.0));
      const soloEvo = lv < 5 ? getTowerEvolutionChanceInfo(lv, 'solo', pad.evolvePity || 0) : null;
      const mergeEvo = lv < 5 ? getTowerEvolutionChanceInfo(lv, 'merge', pad.evolvePity || 0) : null;
      const upCost = soloEvo ? getTowerBuildDiscountedCost(soloEvo.cost) : 0;
      const mergeCost = mergeEvo ? getTowerBuildDiscountedCost(mergeEvo.cost) : 0;
      const rerollCost = getTowerBuildDiscountedCost(18 * lv);
      const mergePartner = findMergePartnerForPad(pad);
      let totalSpent = 0;
      for (let i = 0; i < lv; i++) totalSpent += spec.costs[i] || 100;
      const refund = Math.round(totalSpent * 0.70);
      const curMode = pad.targetMode || 'first';
      const starBadge = STAR_TIER_NAMES[lv] || `LV.${lv}`;
      const pityTxt = (pad.evolvePity || 0) > 0 ? ` <span style="color:#4ade80;">(보정+${Math.round(pad.evolvePity * 100)}%)</span>` : '';

      pop.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;">`
        + `<span style="font-size:12.5px;font-weight:900;color:${spec.accentCss};">${spec.icon} ${spec.name} [${starBadge}]${tDiscountBadge}</span>`
        + `<button id="pad-pop-close" style="background:none;border:none;color:#94a3b8;font-size:14px;cursor:pointer;">✕</button></div>`
        + `<div style="font-size:11px;font-weight:700;color:#fef08a;margin-top:2px;">${stInfo.name}${pityTxt}</div>`
        + `<div style="font-size:10px;color:#cbd5e1;margin:3px 0 5px;">공격 ${dmg} · 공속 ${spec.rate[lv - 1].toFixed(2)}/s · 사거리 ${effRange.toFixed(1)} · ${stInfo.desc}</div>`
        + `<button id="pad-target-cycle" class="def-pad-btn" style="width:100%;margin-bottom:6px;flex-direction:row;justify-content:space-between;align-items:center;">`
        + `<span style="font-size:10.5px;color:#93c5fd;">조준 우선순위</span><span style="font-size:10.5px;font-weight:800;color:#f8fafc;">${TARGET_LABELS[curMode] || TARGET_LABELS.first} ↻</span></button>`
        + `<div class="def-pad-grid">`
        + `<button class="def-pad-btn" data-act="merge" style="border-color:rgba(192,132,252,0.55);background:rgba(88,28,135,0.45);" ${(!mergePartner || !mergeEvo || gold < mergeCost) ? 'disabled' : ''}>`
        + `<span style="color:#e9d5ff;">✨ 합성 진화 (${mergeEvo ? `${Math.round(mergeEvo.finalChance * 100)}%` : 'MAX'})</span>`
        + `<span style="color:${mergePartner && gold >= mergeCost ? '#4ade80' : '#94a3b8'};font-size:10px;">${mergePartner && mergeEvo ? `${mergeCost}G → LV.${mergeEvo.nextLv} 진화` : (lv >= 5 ? '최고 진화 완료' : '동일 LV 타워 1기 필요')}</span></button>`
        + `<button class="def-pad-btn" data-act="upgrade" style="border-color:rgba(250,204,21,0.55);" ${(!soloEvo || gold < upCost) ? 'disabled' : ''}>`
        + `<span style="color:#fef08a;">🔥 ${soloEvo ? `LV.${soloEvo.nextLv} 단독 진화 (${Math.round(soloEvo.finalChance * 100)}%)` : '👑 MAX 진화'}</span>`
        + `<span style="color:${soloEvo ? (gold >= upCost ? '#fbbf24' : '#f87171') : '#fde047'};font-size:10px;">${soloEvo ? `${upCost}G → ${nextStInfo ? nextStInfo.name : ''}` : 'LV.5 최종형 달성!'}</span></button>`
        + `<button class="def-pad-btn" data-act="reroll" style="border-color:rgba(56,189,248,0.45);" ${gold < rerollCost ? 'disabled' : ''}>`
        + `<span style="color:#bae6fd;">🎲 타워 종류 교체</span>`
        + `<span style="color:${gold >= rerollCost ? '#38bdf8' : '#f87171'};font-size:10px;">${rerollCost}G (동일 LV 유지)</span></button>`
        + `<button class="def-pad-btn" data-act="sell"><span>💥 철거 판매</span><span style="color:#4ade80;font-size:10px;">+${refund}G</span></button>`
        + `</div>`;
    }

    pop.style.left = `${Math.round(left)}px`;
    pop.style.top = `${Math.round(top)}px`;
    pop.style.display = 'block';

    const bindPopAct = (el, fn) => {
      if (!el) return;
      let lastTs = 0;
      const run = (ev) => {
        if (ev) ev.stopPropagation();
        if (el.disabled) return;
        const now = Date.now();
        if (now - lastTs < 180) return;
        lastTs = now;
        fn();
      };
      el.onpointerdown = run;
      el.onclick = run;
    };
    bindPopAct(pop.querySelector('#pad-pop-close'), () => hideBuildPadPopover());
    bindPopAct(pop.querySelector('#pad-target-cycle'), () => {
      const order = ['first', 'strong', 'support', 'shield'];
      pad.targetMode = order[(order.indexOf(pad.targetMode || 'first') + 1) % order.length];
      openBuildPadPopover(padId);
    });
    pop.querySelectorAll('.def-pad-btn[data-act]').forEach((btn) => {
      const act = btn.getAttribute('data-act');
      const tp = btn.getAttribute('data-type');
      if (act === 'build' && tp && TOWER_DEFS[tp]) {
        btn.onpointerenter = () => {
          const r = getEffectiveTowerRange(tp, 1);
          pad.previewRange = r;
          if (pad.rangeField) pad.rangeField.scale.setScalar(r);
          if (pad.rangeFieldMat?.uniforms?.uColor) pad.rangeFieldMat.uniforms.uColor.value.setHex(TOWER_DEFS[tp].accentHex);
        };
      }
      bindPopAct(btn, () => {
        applyPadTowerAction(act, padId, tp);
      });
    });
    return true;
  }

  function showLiveCoachingToast(text) {
    if (typeof document === 'undefined') return;
    const toast = document.getElementById('def-live-coach-toast');
    if (!toast) return;
    toast.textContent = text;
    toast.classList.add('visible');
    if (coachToastTimer) clearTimeout(coachToastTimer);
    coachToastTimer = setTimeout(() => {
      if (toast) toast.classList.remove('visible');
    }, 4500);
  }

  function computeDefenseReadiness() {
    const w = Math.max(1, combatState.wave || rpgState.highestWave || 1);
    const tInfo = getTypingLevelInfo();
    const pads = Object.values(rpgState.towerPads || {});
    let towerPower = 0;
    pads.forEach((p) => {
      const def = p && p.type ? getTowerDef(p.type) : null;
      if (p && def) {
        const lv = Math.max(1, Math.min(5, p.level || 1));
        towerPower += combatState.heroAtk * (tInfo.towerDmgMult || 1.0) * def.dmgMult[lv - 1] * def.rate[lv - 1] * 0.85;
      }
    });
    const barBonus = (rpgState.turrets?.barricade || 0) * 18;
    const playerPower = Math.round((combatState.heroAtk * combatState.heroAps * 1.45) + ((combatState.partnerAtk || 18) * 1.25) + towerPower + barBonus);
    const waveNeed = Math.round(90 + 42 * w + 10 * Math.pow(w, 1.48));
    const ratio = playerPower / Math.max(1, waveNeed);
    if (ratio >= 1.12) return { label: '🟢 우세', ratio, playerPower, waveNeed, bg: 'rgba(22,163,74,0.28)', fg: '#86efac' };
    if (ratio >= 0.80) return { label: '🟡 박빙', ratio, playerPower, waveNeed, bg: 'rgba(217,119,6,0.28)', fg: '#fde047' };
    return { label: '🔴 열세', ratio, playerPower, waveNeed, bg: 'rgba(225,29,72,0.32)', fg: '#fda4af' };
  }

  function buildDefeatDiagnosis() {
    const tel = combatState.telemetry || {};
    const dmgSrc = tel.dmgBySource || {};
    const takenSrc = tel.damageTakenBySource || {};
    const w = Math.max(1, combatState.wave || 1);
    const maxSlots = getMaxTowerSlots();
    const activeTowers = getActiveTowerCount();
    const emptyPads = Math.max(0, maxSlots - activeTowers);
    const enh = Math.max(0, rpgState.weaponEnhance || 0);
    const gold = Math.floor(rpgState.gold || 0);
    const diag = [];

    if (emptyPads >= 1 && gold >= 80) {
      diag.push({
        severity: 95,
        title: `빈 타워 슬롯 방치 (${activeTowers}/${maxSlots}기 배치)`,
        detail: `보유 ${gold.toLocaleString()}G로 랜덤 소환 또는 타워 진화를 진행할 수 있습니다.`,
        badge: '🗼 타워 배치 확장',
        ctaLabel: '🗼 포탑 관리',
        action: 'towers',
      });
    }
    if (enh < w * 1.2) {
      diag.push({
        severity: 90,
        title: `주력 무기 강화 부족 (+${enh}강 / 권장 +${Math.ceil(w * 1.2)}강+)`,
        detail: `현재 영웅 공격력(${combatState.heroAtk})이 Stage ${w} 적 방어력 대비 부족합니다.`,
        badge: '⚒️ 무기 강화 필요',
        ctaLabel: '⚒️ 대장간 강화',
        action: 'forge',
      });
    }
    if ((rpgState.turrets?.barricade || 0) <= 1 && (tel.baseDmgTaken || 0) >= combatState.baseMaxHp * 0.4) {
      diag.push({
        severity: 86,
        title: '성소 바리케이드 방어력 부족',
        detail: `성소 누적 피해 ${Math.round(tel.baseDmgTaken || 0)}. 바리케이드 강화 시 피해 감소율이 크게 오릅니다.`,
        badge: '🛡️ 바리케이드 강화',
        ctaLabel: '🗼 포탑 관리',
        action: 'towers',
      });
    }
    const frostBuilt = buildPads.some((p) => p && p.type === 'frost');
    if (!frostBuilt && ((takenSrc.vanguard || 0) > 120 || (takenSrc.support_shaman || 0) > 40)) {
      diag.push({
        severity: 80,
        title: '칼퇴 알람탑(감속·치유저지) 미배치',
        detail: '러시 및 회복을 끊는 ⏰ 칼퇴 알람탑 건설·진화가 효과적입니다.',
        badge: '⏰ 알람탑 추천',
        ctaLabel: '🗼 포탑 관리',
        action: 'towers',
      });
    }
    const pierceBuilt = buildPads.some((p) => p && (p.type === 'arc' || p.type === 'cannon'));
    if (!pierceBuilt && ((takenSrc.shield_tank || 0) > 90 || (takenSrc.boss || 0) > 120)) {
      diag.push({
        severity: 78,
        title: '중장갑/보스 관통·폭발 화력 부족',
        detail: '방패병·보스 상대로는 📩 사직서 박격포 및 🚌 칼퇴 셔틀버스 진화가 핵심입니다.',
        badge: '📩/🚌 타워 진화',
        ctaLabel: '🗼 포탑 관리',
        action: 'towers',
      });
    }
    const skTot = (tel.skillsUsed?.Q || 0) + (tel.skillsUsed?.W || 0) + (tel.skillsUsed?.E || 0);
    if (skTot === 0) {
      diag.push({
        severity: 74,
        title: '전술 스킬 [Q/W/E] 미사용',
        detail: '위기 시 [Q] 유성우, [W] 성소 보호막+수리, [E] 거대화로 적 웨이브를 끊으세요.',
        badge: '☄️ 스킬 적극 활용',
        ctaLabel: '🔄 즉시 재도전',
        action: 'retry',
      });
    }
    const totBentos = Object.values(rpgState.bentos || {}).reduce((a, b) => a + (b || 0), 0);
    if (totBentos === 0 && (rpgState.consumables?.hp_potion || 0) <= 0) {
      diag.push({
        severity: 70,
        title: '전투 도시락·생명 포션 고갈',
        detail: '농장 수확·낚시 요리로 도시락을 비축하면 체력 45% 이하에서 자동 섭취합니다.',
        badge: '🍳 도시락 보충',
        ctaLabel: '🍳 주방/농장',
        action: 'kitchen',
      });
    }
    if (getTypingLevelInfo().level <= 1 && w >= 3) {
      diag.push({
        severity: 66,
        title: '타이핑 각성 레벨 Lv.1 (영구 보너스 0%)',
        detail: `키보드 10,000타 달성 시 Lv.2 각성! 영웅·파트너·성소 영구 버프를 획득합니다.`,
        badge: '⌨️ 타이핑 성장',
        ctaLabel: '🔄 즉시 재도전',
        action: 'retry',
      });
    }

    if (diag.length < 3 && activeTowers < maxSlots) {
      diag.push({
        severity: 62,
        title: `빈 방어 패드 활용 (${activeTowers}/${maxSlots}기 배치됨)`,
        detail: '빈 패드를 클릭하거나 [R] 랜덤 소환으로 ☕에스프레소·⏰알람탑·📩박격포·🚌셔틀 4종 시너지를 완성하세요.',
        badge: '🗼 포탑 확장',
        ctaLabel: '🗼 포탑 관리',
        action: 'towers',
      });
    }
    if (diag.length < 3) {
      diag.push({
        severity: 58,
        title: `타이핑 각성 Lv.${getTypingLevelInfo().level} → Lv.${getTypingLevelInfo().level + 1} 성장 목표`,
        detail: `다음 타이핑 레벨 달성 시 영웅·${PARTNER_NAME_KR}·포탑 공격력이 영구 상승합니다.`,
        badge: '✨ 타자 성장',
        ctaLabel: '🔄 즉시 재도전',
        action: 'retry',
      });
    }
    if (diag.length < 3) {
      diag.push({
        severity: 55,
        title: '보스 패턴 [클릭 차단] & 전술 소모품 활용',
        detail: '붉은 보스 장판이 뜰 때 화면을 2회 클릭해 기절시키거나 물약·비약을 활용하세요.',
        badge: '🎯 패턴 파훼',
        ctaLabel: '🍳 주방/농장',
        action: 'kitchen',
      });
    }

    diag.sort((a, b) => b.severity - a.severity);
    const heroDmg = dmgSrc.hero || 0;
    const partnerDmg = dmgSrc.partner || 0;
    const towerDmg = (dmgSrc.ballista || 0) + (dmgSrc.cannon || 0) + (dmgSrc.frost || 0) + (dmgSrc.arc || 0) + (dmgSrc.sniper || 0);
    const skillDmg = dmgSrc.skill || 0;
    const sumBuckets = heroDmg + partnerDmg + towerDmg + skillDmg;
    const totalDmg = Math.max(1, sumBuckets || tel.totalDamageDealt || 1);
    const pctVal = (v) => Math.round((v / totalDmg) * 100);
    const durationSec = Math.max(1, Math.round(((Date.now() - (tel.waveStartMs || Date.now())) / 1000)));
    const rdy = computeDefenseReadiness();
    const topCauses = diag.slice(0, 3);
    return {
      wave: w,
      durationSec,
      totalDmg: Math.round(sumBuckets || tel.totalDamageDealt || 0),
      actualDps: Math.round((sumBuckets || tel.totalDamageDealt || 0) / durationSec),
      reqDps: rdy.waveNeed,
      heroPct: pctVal(heroDmg),
      partnerPct: pctVal(partnerDmg),
      towerPct: pctVal(towerDmg),
      skillPct: pctVal(skillDmg),
      breaches: (tel.baseBreaches || []).slice(-4),
      damageTakenBySource: takenSrc,
      topCauses,
      recommendations: topCauses.map((c) => ({ text: `${c.title} — ${c.badge}`, action: c.action })),
    };
  }

  function hideDefenseDefeatReport() {
    if (typeof document === 'undefined') return;
    const rep = document.getElementById('defense-defeat-report');
    if (rep) rep.style.display = 'none';
  }

  function openDefenseDefeatReport(diag) {
    if (typeof document === 'undefined' || !diag) return;
    const rep = document.getElementById('defense-defeat-report');
    if (!rep) return;

    const causeCards = (diag.topCauses || []).map((c, idx) => (
      `<div class="def-diag-card">`
      + `<div style="flex:1;"><div style="font-size:12px;font-weight:900;color:#fef08a;">#${idx + 1} ${c.title}</div>`
      + `<div style="font-size:11px;color:#cbd5e1;margin-top:2px;line-height:1.35;">${c.detail}</div></div>`
      + `<button class="def-diag-cta" data-defeat-act="${c.action}">${c.ctaLabel}</button>`
      + `</div>`
    )).join('');

    const takenEntries = Object.entries(diag.damageTakenBySource || {})
      .filter(([, v]) => v > 0)
      .sort((a, b) => b[1] - a[1]);
    const roleLabel = { vanguard: '⚔️돌격병', shield_tank: '🛡️방패병', arcane_ranger: '🔮마도사', support_shaman: '🚩주술사', boss: '👑보스' };
    const breachChips = takenEntries.length > 0
      ? takenEntries.map(([k, v]) => `<span style="padding:2px 8px;border-radius:99px;background:rgba(244,63,94,0.22);border:1px solid rgba(244,63,94,0.45);font-size:10.5px;color:#fecdd3;">${roleLabel[k] || k} -${Math.round(v)}</span>`).join(' ')
      : '<span style="font-size:10.5px;color:#94a3b8;">집계된 피해 없음</span>';

    rep.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;">`
      + `<div><div style="font-size:11px;font-weight:800;color:#fb7185;letter-spacing:0.6px;">BATTLE AUTOPSY · STAGE ${diag.wave}</div>`
      + `<div style="font-size:16px;font-weight:900;color:#fde047;">💥 성소 방어선 분석 리포트 (${diag.durationSec}초 생존)</div></div>`
      + `<button id="def-rep-close" style="background:none;border:none;color:#94a3b8;font-size:17px;cursor:pointer;">✕</button></div>`
      + `<div style="margin-top:10px;padding:8px 10px;border-radius:10px;background:rgba(2,6,23,0.65);border:1px solid rgba(148,163,184,0.2);">`
      + `<div style="font-size:11px;font-weight:800;color:#e2e8f0;margin-bottom:4px;">총 피해량 ${diag.totalDmg.toLocaleString()} 기여도 · 퐁퐁 ${diag.heroPct}% | ${PARTNER_NAME_KR} ${diag.partnerPct}% | 포탑 ${diag.towerPct}% | 스킬 ${diag.skillPct}%</div>`
      + `<div style="display:flex;height:8px;border-radius:99px;overflow:hidden;background:#0f172a;">`
      + `<div style="width:${diag.heroPct}%;background:#4ade80;"></div>`
      + `<div style="width:${diag.partnerPct}%;background:#facc15;"></div>`
      + `<div style="width:${diag.towerPct}%;background:#38bdf8;"></div>`
      + `<div style="width:${diag.skillPct}%;background:#f97316;"></div>`
      + `</div></div>`
      + `<div style="margin-top:8px;display:flex;flex-wrap:wrap;align-items:center;gap:6px;"><span style="font-size:11px;font-weight:800;color:#fda4af;">주요 돌파 적군:</span>${breachChips}</div>`
      + `<div style="margin-top:10px;font-size:11.5px;font-weight:900;color:#f8fafc;">🎯 부족 요소 TOP 3 & 즉시 보완 행동</div>`
      + `${causeCards}`
      + `<div style="display:flex;justify-content:flex-end;gap:8px;margin-top:12px;">`
      + `<button id="def-rep-retry" class="def-diag-cta" style="background:linear-gradient(180deg,#0284c7,#0369a1);border-color:#7dd3fc;color:#e0f2fe;">🔄 Stage ${diag.wave} 재도전</button>`
      + `<button id="def-rep-dismiss" class="def-diag-cta" style="background:rgba(51,65,85,0.9);border-color:#64748b;color:#e2e8f0;">닫기</button>`
      + `</div>`;

    rep.style.display = 'block';
    const handleAct = (act) => {
      hideDefenseDefeatReport();
      if (act === 'retry') {
        startWaveDefense(diag.wave);
        if (typeof window.emitPpongSync === 'function') {
          window.emitPpongSync({ type: 'defeat_action', action: 'retry_wave', wave: diag.wave });
        }
      } else {
        stopCombatAndDefense();
        if (typeof window.emitPpongSync === 'function') {
          window.emitPpongSync({ type: 'defeat_action', action: act, wave: diag.wave });
        }
      }
    };
    const bindRepBtn = (el, actName) => {
      if (!el) return;
      let lastTs = 0;
      const run = (ev) => {
        if (ev) ev.stopPropagation();
        const now = Date.now();
        if (now - lastTs < 180) return;
        lastTs = now;
        handleAct(actName);
      };
      el.onpointerdown = run;
      el.onclick = run;
    };
    bindRepBtn(rep.querySelector('#def-rep-close'), 'close');
    bindRepBtn(rep.querySelector('#def-rep-dismiss'), 'close');
    bindRepBtn(rep.querySelector('#def-rep-retry'), 'retry');
    rep.querySelectorAll('[data-defeat-act]').forEach((b) => {
      bindRepBtn(b, b.getAttribute('data-defeat-act'));
    });
  }

  // ===========================================================================
  // 4. CC0 Professional 3D .glb Character/Weapon Asset Pipeline & Skeletal FSM
  // ===========================================================================
  const gltfLoader = GLTFLoader ? new GLTFLoader() : null;
  // Note: All 37 CC0 .glb and 5 fallback .glb assets are uncompressed glTF 2.0 binaries.
  if (gltfLoader && DRACOLoader && false) {
    const dracoLoader = new DRACOLoader();
    gltfLoader.setDRACOLoader(dracoLoader);
  }

  const GLB_TEMPLATE_CACHE = new Map();
  const GLB_RESOLVED_CACHE = new Map();

  const ENEMY_ANIM_PACK_URLS = {
    rig_medium_move: './assets/enemies/anim_rig_medium_move.glb',
    rig_medium_melee: './assets/enemies/anim_rig_medium_melee.glb',
    rig_medium_ranged: './assets/enemies/anim_rig_medium_ranged.glb',
    rig_medium_general: './assets/enemies/anim_rig_medium_general.glb',
    rig_large_move: './assets/enemies/anim_rig_large_move.glb',
    rig_large_melee: './assets/enemies/anim_rig_large_melee.glb',
    rig_large_general: './assets/enemies/anim_rig_large_general.glb',
  };

  const HERO_WEAPON_GLB_URLS = {
    sword_t1: './assets/weapons/hero_sword_tier1.glb',
    sword_t2: './assets/weapons/hero_sword_tier2.glb',
    sword_t3: './assets/weapons/hero_sword_tier3.glb',
    sword_katana: './assets/weapons/hero_sword_katana.glb',
    gun_t1: './assets/weapons/hero_gun_tier1.glb',
    gun_t2: './assets/weapons/hero_gun_tier2.glb',
    gun_t3: './assets/weapons/hero_gun_tier3.glb',
    bow_golden: './assets/weapons/hero_bow_golden.glb',
    arrow_golden: './assets/weapons/hero_arrow_golden.glb',
  };

  const ENEMY_GEAR_PROP_URLS = {
    sword: './assets/enemies/gear_sword_golden.glb',
    shield_heater: './assets/enemies/gear_shield_heater.glb',
    shield_celtic: './assets/enemies/gear_shield_celtic.glb',
    spear: './assets/enemies/gear_spear.glb',
    hammer: './assets/enemies/gear_hammer_double.glb',
    bow: './assets/enemies/gear_bow_evil.glb',
    scythe: './assets/enemies/gear_scythe.glb',
  };

  const ENEMY_BRACKET_ROLE_MODELS = {
    0: {
      vanguard: [
        { url: './assets/enemies/b0_vanguard_werewolf.glb', fallbackUrl: './assets/models/Fox.glb', rigFamily: 'Rig_Medium', targetHeight: 1.48, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.42 },
        { url: './assets/enemies/b0_vanguard_wolf.glb', fallbackUrl: './assets/models/Fox.glb', rigFamily: 'Self', targetHeight: 1.36, facingYawOffset: 0, isQuadruped: true, hitFrameRatio: 0.42 },
      ],
      shield_tank: [
        { url: './assets/enemies/b0_tank_orc_raider.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Rig_Medium', targetHeight: 1.60, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
        { url: './assets/enemies/b0_tank_spider.glb', fallbackUrl: './assets/models/Fox.glb', rigFamily: 'Self', targetHeight: 1.36, facingYawOffset: 0, isQuadruped: true, hitFrameRatio: 0.45 },
      ],
      arcane_ranger: [
        { url: './assets/enemies/b0_ranger_plant.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.48, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      support_shaman: [
        { url: './assets/enemies/b0_shaman_witch.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.50, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      boss: [
        { url: './assets/enemies/b0_boss_orc_brute.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Rig_Large', targetHeight: 2.52, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
      ],
    },
    1: {
      vanguard: [
        { url: './assets/enemies/b1_vanguard_robot.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Rig_Medium', targetHeight: 1.50, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.42 },
      ],
      shield_tank: [
        { url: './assets/enemies/b1_tank_combat_mech.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Rig_Medium', targetHeight: 1.66, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
      ],
      arcane_ranger: [
        { url: './assets/enemies/b1_ranger_drone.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Self', targetHeight: 1.48, facingYawOffset: 0, isQuadruped: true, hitFrameRatio: 0.48 },
      ],
      support_shaman: [
        { url: './assets/enemies/b1_shaman_mecha_large.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Self', targetHeight: 1.62, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      boss: [
        { url: './assets/enemies/b1_boss_clanker.glb', fallbackUrl: './assets/models/RobotExpressive.glb', rigFamily: 'Rig_Large', targetHeight: 2.58, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
      ],
    },
    2: {
      vanguard: [
        { url: './assets/enemies/b2_vanguard_skel_rogue.glb', fallbackUrl: './assets/models/Soldier.glb', rigFamily: 'Rig_Medium', targetHeight: 1.52, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.42 },
      ],
      shield_tank: [
        { url: './assets/enemies/b2_tank_skel_warrior.glb', fallbackUrl: './assets/models/Soldier.glb', rigFamily: 'Rig_Medium', targetHeight: 1.62, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
      ],
      arcane_ranger: [
        { url: './assets/enemies/b2_ranger_skel_mage.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.52, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      support_shaman: [
        { url: './assets/enemies/b2_shaman_necromancer.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.55, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      boss: [
        { url: './assets/enemies/b2_boss_skel_golem.glb', fallbackUrl: './assets/models/Soldier.glb', rigFamily: 'Rig_Large', targetHeight: 2.60, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
      ],
    },
    3: {
      vanguard: [
        { url: './assets/enemies/b3_vanguard_tiefling.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.54, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.42 },
      ],
      shield_tank: [
        { url: './assets/enemies/b3_tank_black_knight.glb', fallbackUrl: './assets/models/Soldier.glb', rigFamily: 'Rig_Large', targetHeight: 1.78, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
      ],
      arcane_ranger: [
        { url: './assets/enemies/b3_ranger_vampire.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.52, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      support_shaman: [
        { url: './assets/enemies/b3_shaman_lorekeeper.glb', fallbackUrl: './assets/models/Xbot.glb', rigFamily: 'Rig_Medium', targetHeight: 1.56, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.50 },
      ],
      boss: [
        { url: './assets/enemies/b3_boss_frost_golem.glb', fallbackUrl: './assets/models/BrainStem.glb', rigFamily: 'Rig_Large', targetHeight: 2.65, facingYawOffset: 0, isQuadruped: false, hitFrameRatio: 0.48 },
        { url: './assets/enemies/b3_boss_apex_trex.glb', fallbackUrl: './assets/models/Fox.glb', rigFamily: 'Self', targetHeight: 2.48, facingYawOffset: 0, isQuadruped: true, hitFrameRatio: 0.46 },
      ],
    },
  };

  function loadGlbTemplateCached(url) {
    if (!gltfLoader || !url) return Promise.resolve(null);
    if (GLB_RESOLVED_CACHE.has(url)) return Promise.resolve(GLB_RESOLVED_CACHE.get(url));
    if (GLB_TEMPLATE_CACHE.has(url)) return GLB_TEMPLATE_CACHE.get(url);

    const p = gltfLoader.loadAsync(url).then((gltf) => {
      const entry = { scene: gltf.scene, animations: gltf.animations || [] };
      GLB_RESOLVED_CACHE.set(url, entry);
      return entry;
    }).catch((err) => {
      GLB_TEMPLATE_CACHE.delete(url);
      console.warn('[WorldRPGDefense] GLB load failed:', url, err);
      return null;
    });
    GLB_TEMPLATE_CACHE.set(url, p);
    return p;
  }

  let preloadedAllOnce = false;
  const preloadedBracketPromises = new Map();

  function getBracketRequiredUrls(bracketIdx) {
    const brIdx = Math.max(0, Math.min(3, parseInt(bracketIdx, 10) || 0));
    const roleMap = ENEMY_BRACKET_ROLE_MODELS[brIdx] || ENEMY_BRACKET_ROLE_MODELS[0];
    const urls = new Set([
      ...Object.values(HERO_WEAPON_GLB_URLS),
      ...Object.values(ENEMY_GEAR_PROP_URLS),
    ]);
    let needMed = false;
    let needLarge = false;
    Object.values(roleMap).forEach((list) => {
      list.forEach((entry) => {
        urls.add(entry.url);
        if (entry.rigFamily === 'Rig_Medium') needMed = true;
        if (entry.rigFamily === 'Rig_Large') needLarge = true;
      });
    });
    if (needMed) {
      urls.add(ENEMY_ANIM_PACK_URLS.rig_medium_move);
      urls.add(ENEMY_ANIM_PACK_URLS.rig_medium_melee);
      urls.add(ENEMY_ANIM_PACK_URLS.rig_medium_ranged);
      urls.add(ENEMY_ANIM_PACK_URLS.rig_medium_general);
    }
    if (needLarge) {
      urls.add(ENEMY_ANIM_PACK_URLS.rig_large_move);
      urls.add(ENEMY_ANIM_PACK_URLS.rig_large_melee);
      urls.add(ENEMY_ANIM_PACK_URLS.rig_large_general);
    }
    return Array.from(urls);
  }

  function preloadBracketEnemyAssets(bracketIdx = 0) {
    if (!gltfLoader) return Promise.resolve();
    const brIdx = Math.max(0, Math.min(3, parseInt(bracketIdx, 10) || 0));
    if (preloadedBracketPromises.has(brIdx)) return preloadedBracketPromises.get(brIdx);
    const p = Promise.all(getBracketRequiredUrls(brIdx).map((u) => loadGlbTemplateCached(u)));
    preloadedBracketPromises.set(brIdx, p);
    return p;
  }

  function preloadAllEnemyGlbAssets() {
    if (preloadedAllOnce || !gltfLoader) return Promise.resolve();
    preloadedAllOnce = true;
    const urls = new Set([
      ...Object.values(HERO_WEAPON_GLB_URLS),
      ...Object.values(ENEMY_ANIM_PACK_URLS),
      ...Object.values(ENEMY_GEAR_PROP_URLS),
      './assets/models/RobotExpressive.glb',
      './assets/models/Fox.glb',
      './assets/models/Soldier.glb',
      './assets/models/Xbot.glb',
      './assets/models/BrainStem.glb',
    ]);
    Object.values(ENEMY_BRACKET_ROLE_MODELS).forEach((roleMap) => {
      Object.values(roleMap).forEach((list) => {
        list.forEach((entry) => urls.add(entry.url));
      });
    });
    return Promise.all(Array.from(urls).map((u) => loadGlbTemplateCached(u)));
  }
  // Lazy-loaded by active bracket on Defense/Skirmish start so Wave 1 meshes load immediately without bandwidth contention!

  function pickEnemyTacticalRole(stageNum, spawnSeq) {
    const roll = ((spawnSeq * 37) % 100) / 100;
    if (stageNum <= 1) return roll < 0.78 ? 'vanguard' : 'shield_tank';
    if (stageNum === 2) {
      if (roll < 0.55) return 'vanguard';
      if (roll < 0.80) return 'shield_tank';
      return 'arcane_ranger';
    }
    if (roll < 0.44) return 'vanguard';
    if (roll < 0.69) return 'shield_tank';
    if (roll < 0.87) return 'arcane_ranger';
    return 'support_shaman';
  }

  function pickEnemyAssetProfile(bracketIdx, roleKey, isBoss, spawnSeq) {
    const br = ENEMY_BRACKET_ROLE_MODELS[bracketIdx] || ENEMY_BRACKET_ROLE_MODELS[0];
    const pool = isBoss ? br.boss : (br[roleKey] || br.vanguard);
    return pool[spawnSeq % pool.length];
  }

  function discoverEnemySkeletonBones(rootObj) {
    const bones = [];
    const skinnedMeshes = [];
    rootObj.traverse((node) => {
      if (node.isSkinnedMesh) {
        node.frustumCulled = false;
        skinnedMeshes.push(node);
      }
      if (node.isBone || node.type === 'Bone') {
        bones.push(node);
      }
    });
    if (skinnedMeshes.length > 0 && skinnedMeshes[0].skeleton) {
      for (const sb of skinnedMeshes[0].skeleton.bones) {
        if (!bones.includes(sb)) bones.push(sb);
      }
    }

    const pick = (rx, exclude = null) => {
      for (let i = 0; i < bones.length; i++) {
        const b = bones[i];
        if (exclude && exclude.test(b.name)) continue;
        if (rx.test(b.name)) return b;
      }
      let hit = null;
      rootObj.traverse((n) => {
        if (hit || !n.name || n.isMesh || n.isSkinnedMesh) return;
        if (exclude && exclude.test(n.name)) return;
        if (rx.test(n.name)) hit = n;
      });
      return hit;
    };

    const rigBones = {
      hips: pick(/^(hips|pelvis|b_hip|torso_joint_1|mixamorighips|b_hip_\d+)$/i, /end/i) || pick(/hips|pelvis|b_hip|^root$/i, /end/i) || bones[0] || null,
      spine: pick(/^(spine|spine01|spine1|abdomen|torso|mixamorigspine|b_spine01_\d+)$/i, /end/i) || pick(/spine|abdomen|torso/i, /end/i),
      chest: pick(/^(chest|spine02|spine2|torso2|shoulders|mixamorigspine2|b_spine02_\d+)$/i, /end/i) || pick(/chest|spine0?2|torso2|shoulders/i, /end/i),
      neck: pick(/^(neck|neck1|mixamorigneck|b_neck_\d+)$/i, /end/i) || pick(/neck/i, /end/i),
      head: pick(/^(head|mixamorighead|b_head_\d+)$/i, /end|top|eye/i) || pick(/head/i, /end|top|eye/i),
      leftArm: pick(/^(upperarm\.?l|leftarm|leftupperarm|mixamorigleftarm|b_leftupperarm(_\d+)?|frontupperleg\.?l|frontleg\.?l)$/i) || pick(/(^|_|mixamorig|b_)left.*(upperarm|arm)|upperarm\.?l/i, /fore|lower|hand|shoulder|thumb|index|end/i),
      rightArm: pick(/^(upperarm\.?r|rightarm|rightupperarm|mixamorigrightarm|b_rightupperarm(_\d+)?|frontupperleg\.?r|frontleg\.?r)$/i) || pick(/(^|_|mixamorig|b_)right.*(upperarm|arm)|upperarm\.?r/i, /fore|lower|hand|shoulder|thumb|index|end/i),
      leftForeArm: pick(/^(lowerarm\.?l|leftforearm|mixamorigleftforearm|b_leftforearm(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)left.*(forearm|lowerarm)|lowerarm\.?l/i, /hand|end/i),
      rightForeArm: pick(/^(lowerarm\.?r|rightforearm|mixamorigrightforearm|b_rightforearm(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)right.*(forearm|lowerarm)|lowerarm\.?r/i, /hand|end/i),
      leftHand: pick(/^(hand\.?l|lefthand|mixamoriglefthand|b_lefthand(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)left.*hand|hand\.?l$/i, /slot|thumb|index|middle|ring|pinky|end/i),
      rightHand: pick(/^(hand\.?r|righthand|mixamorigrighthand|b_righthand(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)right.*hand|hand\.?r$/i, /slot|thumb|index|middle|ring|pinky|end/i),
      handSlotL: pick(/^(handslot\.?l|lefthand|mixamoriglefthand)$/i) || pick(/handslot\.?l/i) || null,
      handSlotR: pick(/^(handslot\.?r|righthand|mixamorigrighthand)$/i) || pick(/handslot\.?r/i) || null,
      leftUpLeg: pick(/^(upperleg\.?l|leftupleg|mixamorigleftupleg|backupperleg\.?l|backupleg\.?l|b_leftleg01(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)left.*(upleg|thigh|upperleg|leg01)|upperleg\.?l/i, /end/i),
      rightUpLeg: pick(/^(upperleg\.?r|rightupleg|mixamorigrightupleg|backupperleg\.?r|backupleg\.?r|b_rightleg01(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)right.*(upleg|thigh|upperleg|leg01)|upperleg\.?r/i, /end/i),
      leftLeg: pick(/^(lowerleg\.?l|leftleg|mixamorigleftleg|backlowerleg\.?l|backlowleg\.?l|b_leftleg02(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)left.*(lowerleg|leg$|calf|shin|leg02)|lowerleg\.?l/i, /up|foot|end/i),
      rightLeg: pick(/^(lowerleg\.?r|rightleg|mixamorigrightleg|backlowerleg\.?r|backlowleg\.?r|b_rightleg02(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)right.*(lowerleg|leg$|calf|shin|leg02)|lowerleg\.?r/i, /up|foot|end/i),
      leftFoot: pick(/^(foot\.?l|leftfoot|mixamorigleftfoot|frontfoot\.?l|backfoot\.?l|b_leftfoot01(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)left.*foot|foot\.?l$/i, /toe|end/i),
      rightFoot: pick(/^(foot\.?r|rightfoot|mixamorigrightfoot|frontfoot\.?r|backfoot\.?r|b_rightfoot01(_\d+)?)$/i) || pick(/(^|_|mixamorig|b_)right.*foot|foot\.?r$/i, /toe|end/i),
      tailBase: pick(/tail/i, /end/i),
    };
    if (!rigBones.chest && rigBones.spine) rigBones.chest = rigBones.spine;
    if (!rigBones.handSlotL) rigBones.handSlotL = rigBones.leftHand;
    if (!rigBones.handSlotR) rigBones.handSlotR = rigBones.rightHand;

    for (let i = 0; i < bones.length; i++) {
      const b = bones[i];
      b.userData.restPos = b.position.clone();
      b.userData.restQuat = b.quaternion.clone();
      b.userData.restScale = b.scale.clone();
      b.userData.postMixerPos = b.position.clone();
      b.userData.postMixerQuat = b.quaternion.clone();
      b.userData.postMixerScale = b.scale.clone();
      b.userData.hasPostMixerSnap = false;
    }

    return { rigBones, allBones: bones, skinnedMeshes };
  }

  function normalizeClonedGlbScene(clonedRoot, targetHeight = 1.55, facingYawOffset = 0) {
    clonedRoot.position.set(0, 0, 0);
    clonedRoot.rotation.set(0, facingYawOffset, 0);
    clonedRoot.scale.setScalar(1.0);
    clonedRoot.traverse((node) => {
      if (node.isLight || node.isCamera) {
        node.visible = false;
        if (typeof node.intensity === 'number') node.intensity = 0;
      }
      if (node.isMesh || node.isSkinnedMesh) {
        node.frustumCulled = false;
        node.castShadow = false;
        node.receiveShadow = false;
        node.userData.sharedGeo = true;
      }
    });
    clonedRoot.updateMatrixWorld(true);

    const box = new THREE.Box3();
    clonedRoot.traverse((node) => {
      if ((node.isMesh || node.isSkinnedMesh) && node.geometry) {
        if (!node.geometry.boundingBox) node.geometry.computeBoundingBox();
        const mBox = node.geometry.boundingBox.clone();
        mBox.applyMatrix4(node.matrixWorld);
        box.union(mBox);
      }
    });

    const normWrap = new THREE.Group();
    if (box.isEmpty()) {
      normWrap.add(clonedRoot);
      return { normWrap, actualHeight: targetHeight, normScale: 1.0 };
    }

    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);

    const rawH = Math.max(0.001, size.y);
    const normScale = targetHeight / rawH;
    clonedRoot.scale.setScalar(normScale);
    clonedRoot.position.set(
      -center.x * normScale,
      -box.min.y * normScale,
      -center.z * normScale
    );
    normWrap.add(clonedRoot);
    return { normWrap, actualHeight: targetHeight, normScale };
  }

  function upgradeGlbMaterialsForDefense(clonedRoot, spec, roleKey, isBoss) {
    const instanceMats = [];
    const roleColorHex = isBoss
      ? 0xf43f5e
      : ((typeof TACTICAL_ROLE_SPECS !== 'undefined' && TACTICAL_ROLE_SPECS[roleKey]?.hpBarColor) || spec.rimHex);
    const rimCol = new THREE.Color(spec.rimHex).lerp(new THREE.Color(roleColorHex), isBoss ? 0.72 : 0.38);
    const sssCol = new THREE.Color(spec.sssHex);
    const tintCol = new THREE.Color(spec.bodyHex);
    const rimStrength = isBoss ? 0.48 : 0.28;

    clonedRoot.traverse((node) => {
      if (!node.isMesh && !node.isSkinnedMesh) return;
      const srcList = Array.isArray(node.material) ? node.material : [node.material];
      const outList = srcList.map((origMat) => {
        if (!origMat) return makeSoftVinylMat({ color: spec.bodyHex });
        let mat;
        if (origMat.isMeshBasicMaterial) {
          mat = new THREE.MeshStandardMaterial({
            color: origMat.color ? origMat.color.clone() : new THREE.Color(0xffffff),
            map: origMat.map || null,
            vertexColors: Boolean(origMat.vertexColors),
            roughness: 0.48,
            metalness: 0.10,
          });
        } else {
          mat = origMat.clone();
          const curMetal = typeof mat.metalness === 'number' ? mat.metalness : 0.12;
          mat.metalness = Math.min(0.72, Math.max(0.04, curMetal));
          const isMetallic = mat.metalness >= 0.38;
          if (typeof mat.roughness === 'number') {
            mat.roughness = Math.min(0.72, Math.max(isMetallic ? 0.30 : 0.42, mat.roughness));
          } else {
            mat.roughness = isMetallic ? 0.36 : 0.50;
          }
          if (typeof mat.envMapIntensity === 'number') {
            mat.envMapIntensity = isMetallic ? 0.58 : 0.28;
          }
        }

        if (mat.color) {
          mat.color.offsetHSL(0, 0.12, -0.03);
          mat.color.lerp(tintCol, mat.map ? 0.08 : 0.22);
        }
        mat.emissive = new THREE.Color(isBoss ? 0xf43f5e : spec.rimHex);
        mat.emissiveIntensity = isBoss ? 0.10 : 0.0;
        const cacheFlags = `${Boolean(mat.map)}_${Boolean(mat.vertexColors)}`;
        mat.customProgramCacheKey = () => `def_enemy_vinyl_v2_${cacheFlags}`;

        mat.onBeforeCompile = (shader) => {
          shader.uniforms.uSssColor = { value: sssCol };
          shader.uniforms.uSssStrength = { value: 0.22 };
          shader.uniforms.uRimColor = { value: rimCol };
          shader.uniforms.uRimStrength = { value: rimStrength };

          shader.fragmentShader = shader.fragmentShader.replace(
            '#include <common>',
            `#include <common>
             uniform vec3 uSssColor;
             uniform float uSssStrength;
             uniform vec3 uRimColor;
             uniform float uRimStrength;`
          );
          shader.fragmentShader = shader.fragmentShader.replace(
            '#include <tonemapping_fragment>',
            `
            vec3 viewDirNorm = normalize(vViewPosition);
            vec3 keyDirView = normalize(vec3(0.42, 0.68, 0.60));
            float ndl = dot(normal, keyDirView);
            float sssBand = smoothstep(-0.65, 0.35, ndl) * (1.0 - smoothstep(0.05, 0.75, ndl));
            gl_FragColor.rgb += uSssColor * (sssBand * uSssStrength);
            float fresnel = pow(1.0 - clamp(dot(normal, viewDirNorm), 0.0, 1.0), 2.8);
            gl_FragColor.rgb += uRimColor * (fresnel * uRimStrength);
            #include <tonemapping_fragment>
            `
          );
        };
        mat.needsUpdate = true;
        instanceMats.push(mat);
        return mat;
      });
      node.material = Array.isArray(node.material) ? outList : outList[0];
    });

    return instanceMats;
  }

  function normalizePropGlb(templateScene, targetSize = 0.85, localEulerRot = [Math.PI * 0.48, 0, 0]) {
    const clone = templateScene.clone(true);
    clone.traverse((n) => {
      if (n.isMesh) n.userData.sharedGeo = true;
    });
    clone.position.set(0, 0, 0);
    clone.rotation.set(0, 0, 0);
    clone.scale.setScalar(1.0);
    clone.updateMatrixWorld(true);

    const box = new THREE.Box3().setFromObject(clone);
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);

    const maxDim = Math.max(0.001, size.x, size.y, size.z);
    const s = targetSize / maxDim;
    clone.scale.setScalar(s);
    clone.position.set(-center.x * s, -box.min.y * s - size.y * s * 0.18, -center.z * s);

    const propWrap = new THREE.Group();
    const rotInner = new THREE.Group();
    rotInner.rotation.set(localEulerRot[0], localEulerRot[1], localEulerRot[2]);
    rotInner.add(clone);
    propWrap.add(rotInner);
    return propWrap;
  }

  function attachRoleGearPropsToEnemy(e, profile, spec, roleKey, isBoss) {
    if (!e || !e.actionWrap) return;
    const propsWrap = e.propsWrap || new THREE.Group();
    if (!e.propsWrap) {
      e.propsWrap = propsWrap;
      e.actionWrap.add(propsWrap);
    }
    while (propsWrap.children.length > 0) propsWrap.remove(propsWrap.children[0]);
    e.propBindings = [];
    e.shieldMesh = null;

    const rigB = e.rigBones || {};
    const bindPropToBone = (propObj, bone) => {
      if (!propObj || !bone) return null;
      harmonizePropGlbMaterials(propObj, 'enemy_gear');
      propObj.traverse((node) => {
        if (node.material) {
          const ms = Array.isArray(node.material) ? node.material : [node.material];
          ms.forEach((m) => { if (m) e.ownedPropMats.push(m); });
        }
      });
      propsWrap.add(propObj);
      e.propBindings.push({ propMesh: propObj, bone });
      return propObj;
    };

    const handR = rigB.handSlotR || rigB.rightHand;
    const handL = rigB.handSlotL || rigB.leftHand;

    if (!profile.isQuadruped) {
      if (isBoss) {
        const swordTpl = GLB_RESOLVED_CACHE.get(ENEMY_GEAR_PROP_URLS.sword);
        if (swordTpl && handR) {
          bindPropToBone(normalizePropGlb(swordTpl.scene, 1.38, [Math.PI * 0.45, 0, 0]), handR);
        }
        const shTpl = GLB_RESOLVED_CACHE.get(ENEMY_GEAR_PROP_URLS.shield_celtic);
        if (shTpl && handL) {
          e.shieldMesh = bindPropToBone(normalizePropGlb(shTpl.scene, 1.05, [0, -Math.PI * 0.45, 0]), handL);
        }
      } else if (roleKey === 'shield_tank') {
        const hamTpl = GLB_RESOLVED_CACHE.get(ENEMY_GEAR_PROP_URLS.hammer);
        if (hamTpl && handR) {
          bindPropToBone(normalizePropGlb(hamTpl.scene, 0.96, [Math.PI * 0.45, 0, 0]), handR);
        }
        const shTpl = GLB_RESOLVED_CACHE.get(ENEMY_GEAR_PROP_URLS.shield_heater);
        if (shTpl && handL) {
          e.shieldMesh = bindPropToBone(normalizePropGlb(shTpl.scene, 0.86, [0, -Math.PI * 0.45, 0]), handL);
        }
      } else if (roleKey === 'vanguard') {
        const brk = spec && typeof spec.bracket === 'number' ? spec.bracket : e.bracketIdx;
        const spearUrl = brk === 0 || brk === 3 ? ENEMY_GEAR_PROP_URLS.spear : ENEMY_GEAR_PROP_URLS.sword;
        const wepTpl = GLB_RESOLVED_CACHE.get(spearUrl);
        if (wepTpl && handR) {
          bindPropToBone(normalizePropGlb(wepTpl.scene, spearUrl === ENEMY_GEAR_PROP_URLS.spear ? 1.18 : 0.88, [Math.PI * 0.48, 0, 0]), handR);
        }
      } else if (roleKey === 'arcane_ranger') {
        const bowTpl = GLB_RESOLVED_CACHE.get(ENEMY_GEAR_PROP_URLS.bow);
        if (bowTpl && handR) {
          bindPropToBone(normalizePropGlb(bowTpl.scene, 0.92, [0, Math.PI * 0.5, Math.PI * 0.15]), handR);
        }
      } else if (roleKey === 'support_shaman') {
        const scTpl = GLB_RESOLVED_CACHE.get(ENEMY_GEAR_PROP_URLS.scythe);
        if (scTpl && handR) {
          bindPropToBone(normalizePropGlb(scTpl.scene, 1.08, [Math.PI * 0.45, 0, 0]), handR);
        }
      }
    }

    if ((roleKey === 'shield_tank' || isBoss) && !e.shieldMesh) {
      const aegisMat = makeDefenseCrystalMat({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.45, opacity: 0.46 });
      aegisMat.depthWrite = false;
      const aegis = new THREE.Mesh(SHARED_GEO.orb, aegisMat);
      aegis.scale.set(2.2, 2.5, 2.2);
      aegis.position.set(0, (e.height || 1.4) * 0.48, 0.42);
      aegis.userData.sharedGeo = true;
      propsWrap.add(aegis);
      e.shieldMesh = aegis;
      e.ownedPropMats.push(aegisMat);
    }
    if (e.shieldMesh && typeof e.shieldHp === 'number' && e.shieldHp <= 0) {
      e.shieldMesh.visible = false;
    }

    if (roleKey === 'arcane_ranger') {
      const orbMat = makeDefenseCrystalMat({ color: 0xe879f9, emissive: 0xa855f7, emissiveIntensity: 0.72, opacity: 0.92 });
      const orbHaloMat = makeAdditiveHaloMat(0xc084fc, 0.52, 2.0);
      const orb = new THREE.Mesh(SHARED_GEO.orb, orbMat);
      orb.scale.setScalar(0.96);
      orb.userData.sharedGeo = true;
      const orbHalo = new THREE.Mesh(SHARED_GEO.orb, orbHaloMat);
      orbHalo.scale.setScalar(1.52);
      orbHalo.userData.sharedGeo = true;
      orb.add(orbHalo);
      propsWrap.add(orb);
      e.floatingOrb = orb;
      e.ownedPropMats.push(orbMat, orbHaloMat);
    }

    if (roleKey === 'support_shaman') {
      const totemMat = makeDefenseCrystalMat({ color: 0x4ade80, emissive: 0x16a34a, emissiveIntensity: 0.65, opacity: 0.88 });
      const totem = new THREE.Mesh(SHARED_GEO.orbRing, totemMat);
      totem.rotation.x = Math.PI * 0.36;
      totem.userData.sharedGeo = true;
      propsWrap.add(totem);
      e.shamanTotem = totem;
      e.ownedPropMats.push(totemMat);
    }
  }

  function resolveKayKitClips(rigFamily, roleKey, isBoss) {
    const out = { IDLE: null, WALK: null, RUN: null, ATTACK: null, HIT: null, DEATH: null };
    const findByName = (packUrl, names) => {
      const tpl = GLB_RESOLVED_CACHE.get(packUrl);
      if (!tpl || !tpl.animations) return null;
      for (const nm of names) {
        const hit = tpl.animations.find((c) => c.name === nm || c.name.includes(nm));
        if (hit) return hit;
      }
      return null;
    };

    if (rigFamily === 'Rig_Large') {
      out.IDLE = findByName(ENEMY_ANIM_PACK_URLS.rig_large_general, ['Idle_A', 'Idle_B']);
      out.WALK = findByName(ENEMY_ANIM_PACK_URLS.rig_large_move, ['Walking_A']);
      out.RUN = findByName(ENEMY_ANIM_PACK_URLS.rig_large_move, ['Running_A']) || out.WALK;
      const atkNames = isBoss
        ? ['Melee_2H_Slam', 'Melee_Dualwield_SlashCombo', 'Melee_2H_Attack']
        : (roleKey === 'shield_tank' ? ['Melee_Block_Attack', 'Melee_2H_Attack', 'Melee_1H_Slash'] : ['Melee_1H_Slash', 'Melee_Unarmed_Smash']);
      out.ATTACK = findByName(ENEMY_ANIM_PACK_URLS.rig_large_melee, atkNames);
      out.HIT = findByName(ENEMY_ANIM_PACK_URLS.rig_large_general, ['Hit_A']);
      out.DEATH = findByName(ENEMY_ANIM_PACK_URLS.rig_large_general, ['Death_A']);
    } else {
      out.IDLE = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_general, ['Idle_A', 'Idle_B']);
      out.WALK = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_move, ['Walking_A', 'Walking_B', 'Walking_C']);
      out.RUN = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_move, ['Running_A', 'Running_B']) || out.WALK;
      if (roleKey === 'arcane_ranger') {
        out.ATTACK = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_ranged, ['Ranged_Bow_Release', 'Ranged_Magic_Shoot', 'Ranged_1H_Shoot']);
      } else if (roleKey === 'support_shaman') {
        out.ATTACK = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_ranged, ['Ranged_Magic_Spellcasting', 'Ranged_Magic_Summon', 'Ranged_Magic_Raise']);
      } else if (roleKey === 'shield_tank' || isBoss) {
        out.ATTACK = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_melee, ['Melee_Block_Attack', 'Melee_2H_Attack_Chop', 'Melee_1H_Attack_Chop']);
      } else {
        out.ATTACK = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_melee, ['Melee_1H_Attack_Chop', 'Melee_1H_Attack_Jump_Chop', 'Melee_1H_Attack_Slice_Diagonal']);
      }
      out.HIT = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_general, ['Hit_A', 'Hit_B']);
      out.DEATH = findByName(ENEMY_ANIM_PACK_URLS.rig_medium_general, ['Death_A', 'Death_B']);
    }
    return out;
  }

  function classifyEmbeddedGlbClips(clips = []) {
    const pick = (rxList) => {
      for (const rx of rxList) {
        const hit = clips.find((c) => rx.test(c.name));
        if (hit) return hit;
      }
      return null;
    };
    const walk = pick([/\|walk$/i, /walking/i, /walk/i, /flying/i, /anim_0/i]) || clips[0] || null;
    const run = pick([/\|run$/i, /running/i, /gallop$/i, /gallop/i, /run/i]) || walk;
    const idle = pick([/\|idle$/i, /idle$/i, /survey/i, /standing/i, /idle/i]) || walk;
    const attack = pick([/bite_front/i, /attack/i, /shoot/i, /punch/i, /slash/i, /bite/i, /jump/i]);
    const hit = pick([/hitrecieve/i, /hitreact/i, /no$/i, /headshake/i]);
    const death = pick([/death/i, /dead/i, /die/i]);
    return { IDLE: idle, WALK: walk, RUN: run, ATTACK: attack, HIT: hit, DEATH: death };
  }

  function makeRelativeQuatTrack(bone, times, eulerDeltas) {
    const values = [];
    const restQ = (bone.userData && bone.userData.restQuat) ? bone.userData.restQuat : bone.quaternion.clone();
    const eul = new THREE.Euler();
    const qD = new THREE.Quaternion();
    let prev = null;
    for (let i = 0; i < eulerDeltas.length; i++) {
      const [rx, ry, rz] = eulerDeltas[i];
      eul.set(rx, ry, rz, 'ZYX');
      qD.setFromEuler(eul);
      const q = restQ.clone().multiply(qD);
      if (prev && prev.dot(q) < 0) q.set(-q.x, -q.y, -q.z, -q.w);
      prev = q.clone();
      values.push(q.x, q.y, q.z, q.w);
    }
    return new THREE.QuaternionKeyframeTrack(`${bone.name}.quaternion`, times, values);
  }

  function synthesizeMissingEnemyClip(stateKey, rigBones, isQuadruped) {
    const b = rigBones || {};
    const tracks = [];
    if (stateKey === 'HIT') {
      const times = [0, 0.08, 0.20, 0.36];
      if (b.spine) tracks.push(makeRelativeQuatTrack(b.spine, times, [[0, 0, 0], [-0.36, 0, 0.14], [-0.15, 0, -0.06], [0, 0, 0]]));
      if (b.head) tracks.push(makeRelativeQuatTrack(b.head, times, [[0, 0, 0], [-0.42, 0.18, 0], [-0.14, -0.08, 0], [0, 0, 0]]));
      return new THREE.AnimationClip('Synth_HIT', 0.36, tracks);
    }
    if (stateKey === 'DEATH') {
      const times = [0, 0.18, 0.52, 0.78];
      if (b.hips) tracks.push(makeRelativeQuatTrack(b.hips, times, [[0, 0, 0], [-0.28, 0, 0.16], [-1.25, 0.25, 0.45], [-1.45, 0.25, 0.52]]));
      if (b.spine) tracks.push(makeRelativeQuatTrack(b.spine, times, [[0, 0, 0], [-0.35, 0, 0], [0.22, 0, 0], [0.26, 0, 0]]));
      if (b.head) tracks.push(makeRelativeQuatTrack(b.head, times, [[0, 0, 0], [-0.45, 0, 0], [0.35, 0.2, 0], [0.40, 0.2, 0]]));
      return new THREE.AnimationClip('Synth_DEATH', 0.78, tracks);
    }
    const times = [0, 0.22, 0.44, 0.72];
    if (isQuadruped) {
      if (b.spine) tracks.push(makeRelativeQuatTrack(b.spine, times, [[0, 0, 0], [-0.24, 0, 0], [0.32, 0, 0], [0, 0, 0]]));
      if (b.head) tracks.push(makeRelativeQuatTrack(b.head, times, [[0, 0, 0], [-0.28, 0, 0], [0.46, 0, 0], [0, 0, 0]]));
    } else {
      if (b.spine) tracks.push(makeRelativeQuatTrack(b.spine, times, [[0, 0, 0], [-0.22, -0.45, 0], [0.34, 0.55, 0], [0, 0, 0]]));
      if (b.rightArm) tracks.push(makeRelativeQuatTrack(b.rightArm, times, [[0, 0, 0], [-1.55, 0, -0.35], [0.65, 0, 0.20], [0, 0, 0]]));
    }
    return new THREE.AnimationClip('Synth_ATTACK', 0.72, tracks);
  }

  function setEnemyAnimState(e, nextState, fadeDuration = 0.18) {
    const fsm = e.animFsm;
    if (!fsm || !fsm.mixer) return;
    if (fsm.state === 'DEATH' && nextState !== 'DEATH') return;
    if (fsm.state === nextState && nextState !== 'ATTACK' && nextState !== 'HIT') return;

    const nextAction = fsm.actions[nextState] || fsm.actions.IDLE || fsm.actions.WALK;
    if (!nextAction) return;

    const prevState = fsm.state;
    const prevAction = fsm.currentAction;
    fsm.state = nextState;

    nextAction.enabled = true;
    nextAction.setEffectiveWeight(1.0);
    if (nextState === 'ATTACK' || nextState === 'HIT' || nextState === 'DEATH') {
      nextAction.reset();
      nextAction.setLoop(THREE.LoopOnce, 1);
      nextAction.clampWhenFinished = true;
    } else {
      nextAction.setLoop(THREE.LoopRepeat, Infinity);
      nextAction.clampWhenFinished = false;
      if (prevAction !== nextAction) nextAction.reset();
    }

    nextAction.play();
    if (prevAction && prevAction !== nextAction) {
      const warp = (prevState === 'WALK' && nextState === 'RUN') || (prevState === 'RUN' && nextState === 'WALK');
      prevAction.crossFadeTo(nextAction, fadeDuration, warp);
    }
    fsm.currentAction = nextAction;
  }

  function bindEnemyAnimationFSM(e, clonedRoot, modelClips, profile, roleKey, isBoss) {
    const mixer = new THREE.AnimationMixer(clonedRoot);
    let clipMap;
    if (profile.rigFamily === 'Rig_Medium' || profile.rigFamily === 'Rig_Large') {
      clipMap = resolveKayKitClips(profile.rigFamily, roleKey, isBoss);
      const emb = classifyEmbeddedGlbClips(modelClips);
      for (const st of ['IDLE', 'WALK', 'RUN', 'ATTACK', 'HIT', 'DEATH']) {
        if (!clipMap[st]) clipMap[st] = emb[st];
      }
    } else {
      clipMap = classifyEmbeddedGlbClips(modelClips);
    }

    for (const st of ['ATTACK', 'HIT', 'DEATH']) {
      if (!clipMap[st]) {
        clipMap[st] = synthesizeMissingEnemyClip(st, e.rigBones, profile.isQuadruped);
      }
    }
    if (!clipMap.WALK && clipMap.IDLE) clipMap.WALK = clipMap.IDLE;
    if (!clipMap.RUN && clipMap.WALK) clipMap.RUN = clipMap.WALK;
    if (!clipMap.IDLE && clipMap.WALK) clipMap.IDLE = clipMap.WALK;

    const actions = {};
    Object.entries(clipMap).forEach(([k, clip]) => {
      if (clip) actions[k] = mixer.clipAction(clip);
    });

    const fsm = { mixer, actions, state: 'NONE', currentAction: null };
    mixer.addEventListener('finished', (ev) => {
      if (e.dyingTimer >= 0) return;
      if (ev.action === actions.ATTACK || ev.action === actions.HIT) {
        if (e.pendingAttackHit && ev.action === actions.ATTACK && typeof e.onAttackHitCallback === 'function') {
          e.pendingAttackHit = false;
          e.onAttackHitCallback();
        }
        fsm.state = 'NONE';
        setEnemyAnimState(e, 'IDLE', 0.16);
      }
    });

    e.animFsm = fsm;
    const initState = e.dyingTimer >= 0 ? 'DEATH' : (e.stunTimer > 0 ? 'HIT' : 'WALK');
    setEnemyAnimState(e, initState, 0.05);
  }

  const tmpDeltaEuler = new THREE.Euler();
  const tmpDeltaQuat = new THREE.Quaternion();
  const tmpBonePos = new THREE.Vector3();
  const tmpBoneQuat = new THREE.Quaternion();
  const tmpScaleOne = new THREE.Vector3(1, 1, 1);
  const tmpScaleDummy = new THREE.Vector3(1, 1, 1);
  const tmpInvParentMat = new THREE.Matrix4();
  const tmpWorldMat = new THREE.Matrix4();

  function applyEnemyBoneEulerDelta(bone, rx, ry, rz) {
    if (!bone) return;
    tmpDeltaEuler.set(rx, ry, rz, 'ZYX');
    tmpDeltaQuat.setFromEuler(tmpDeltaEuler);
    bone.quaternion.multiply(tmpDeltaQuat);
  }

  function syncEnemyAttachedProps(e, elapsed) {
    if (!e || !e.actionWrap) return;
    if (e.propBindings && e.propBindings.length > 0) {
      e.actionWrap.updateMatrixWorld(true);
      tmpInvParentMat.copy(e.actionWrap.matrixWorld).invert();
      for (let i = 0; i < e.propBindings.length; i++) {
        const pb = e.propBindings[i];
        if (!pb.bone || !pb.propMesh || !pb.propMesh.visible) continue;
        pb.bone.getWorldPosition(tmpBonePos);
        pb.bone.getWorldQuaternion(tmpBoneQuat);
        tmpWorldMat.compose(tmpBonePos, tmpBoneQuat, tmpScaleOne);
        tmpWorldMat.premultiply(tmpInvParentMat);
        tmpWorldMat.decompose(pb.propMesh.position, pb.propMesh.quaternion, tmpScaleDummy);
      }
    }
    if (e.floatingOrb) {
      const h = e.height || 1.45;
      e.floatingOrb.position.set(0.42, h * 0.65 + Math.sin(elapsed * 5.2 + e.stridePhase) * 0.09, 0.25);
      e.floatingOrb.rotation.y += 0.06;
    }
    if (e.shamanTotem) {
      e.shamanTotem.position.set(0, 0.06, 0);
      e.shamanTotem.rotation.z += 0.04;
      const pulse = 2.8 + Math.sin(elapsed * 4.5 + e.stridePhase) * 0.35;
      e.shamanTotem.scale.setScalar(pulse);
    }
  }

  function updateEnemyAnimationSystem(e, dt, elapsed, isMoving, spdMult, lookDx, lookDy, lookDist) {
    if (e && e.isOfficeEnemy && e.officeRig) {
      updateSecretOfficeEnemyAnimation(e, dt, elapsed, isMoving, spdMult, lookDx, lookDy, lookDist);
      return;
    }
    const fsm = e.animFsm;
    if (!fsm || !fsm.mixer) {
      if (e.portalPlaceholder) {
        e.portalPlaceholder.rotation.z += dt * 4.5;
        e.portalPlaceholder.scale.setScalar(0.95 + Math.sin(elapsed * 8.0) * 0.14);
      }
      if (e.pendingAttackHit) {
        e.attackFallbackTimer -= dt;
        if (e.attackFallbackTimer <= 0 && typeof e.onAttackHitCallback === 'function') {
          e.pendingAttackHit = false;
          e.onAttackHitCallback();
        }
      }
      return;
    }

    const b = e.rigBones || {};
    const allBones = e.allBones || [];

    for (let i = 0; i < allBones.length; i++) {
      const bone = allBones[i];
      if (bone.userData && bone.userData.hasPostMixerSnap) {
        bone.position.copy(bone.userData.postMixerPos);
        bone.quaternion.copy(bone.userData.postMixerQuat);
        bone.scale.copy(bone.userData.postMixerScale);
      }
    }

    if (e.dyingTimer >= 0) {
      if (fsm.state !== 'DEATH') setEnemyAnimState(e, 'DEATH', 0.08);
      if (fsm.currentAction) fsm.currentAction.setEffectiveTimeScale(1.0);
    } else if (e.stunTimer > 0) {
      if (fsm.state !== 'HIT') setEnemyAnimState(e, 'HIT', 0.06);
      if (fsm.currentAction) fsm.currentAction.setEffectiveTimeScale(0.35);
    } else if (fsm.state !== 'ATTACK' && fsm.state !== 'HIT') {
      if (isMoving) {
        const useRun = (e.roleKey === 'vanguard' || e.phase2Triggered) && e.slowTimer <= 0;
        const targetLoco = useRun && fsm.actions.RUN ? 'RUN' : 'WALK';
        setEnemyAnimState(e, targetLoco, 0.20);
        const refSpeed = targetLoco === 'RUN' ? 2.05 : 1.15;
        const worldSpd = (e.speed || 1.2) * spdMult;
        const locoScale = THREE.MathUtils.clamp(worldSpd / (refSpeed * Math.max(0.75, (e.height || 1.5) / 1.5)), 0.45, 2.35);
        if (fsm.currentAction) fsm.currentAction.setEffectiveTimeScale(locoScale);
      } else {
        setEnemyAnimState(e, 'IDLE', 0.20);
        if (fsm.currentAction) fsm.currentAction.setEffectiveTimeScale(1.0);
      }
    }

    fsm.mixer.update(dt);

    if (e.pendingAttackHit) {
      if (fsm.state === 'ATTACK' && fsm.currentAction) {
        const clipDur = Math.max(0.05, fsm.currentAction.getClip().duration);
        const u = fsm.currentAction.time / clipDur;
        if (u >= (e.hitFrameRatio || 0.45)) {
          e.pendingAttackHit = false;
          if (typeof e.onAttackHitCallback === 'function') e.onAttackHitCallback();
        }
      } else {
        e.attackFallbackTimer -= dt;
        if (e.attackFallbackTimer <= 0 && typeof e.onAttackHitCallback === 'function') {
          e.pendingAttackHit = false;
          e.onAttackHitCallback();
        }
      }
    }

    for (let i = 0; i < allBones.length; i++) {
      const bone = allBones[i];
      bone.userData.postMixerPos.copy(bone.position);
      bone.userData.postMixerQuat.copy(bone.quaternion);
      bone.userData.postMixerScale.copy(bone.scale);
      bone.userData.hasPostMixerSnap = true;
    }

    if (e.dyingTimer >= 0) {
      syncEnemyAttachedProps(e, elapsed);
      return;
    }

    const desiredYaw = THREE.MathUtils.clamp(Math.atan2(lookDx, 0.85) - e.modelHolder.rotation.y, -0.62, 0.62);
    const desiredPitch = THREE.MathUtils.clamp((lookDy / Math.max(0.8, lookDist)) * 0.28, -0.28, 0.28);
    const lookAlpha = 1.0 - Math.exp(-9.0 * dt);
    e.lookYawSmoothed = (e.lookYawSmoothed || 0) + (desiredYaw - (e.lookYawSmoothed || 0)) * lookAlpha;
    e.lookPitchSmoothed = (e.lookPitchSmoothed || 0) + (desiredPitch - (e.lookPitchSmoothed || 0)) * lookAlpha;

    if (b.spine) applyEnemyBoneEulerDelta(b.spine, e.lookPitchSmoothed * 0.15, e.lookYawSmoothed * 0.15, 0);
    if (b.chest && b.chest !== b.spine) applyEnemyBoneEulerDelta(b.chest, e.lookPitchSmoothed * 0.25, e.lookYawSmoothed * 0.25, 0);
    if (b.neck) applyEnemyBoneEulerDelta(b.neck, e.lookPitchSmoothed * 0.25, e.lookYawSmoothed * 0.25, 0);
    if (b.head) applyEnemyBoneEulerDelta(b.head, e.lookPitchSmoothed * 0.35, e.lookYawSmoothed * 0.35, -e.lookYawSmoothed * 0.08);

    if (e.hitFlashTimer > 0) {
      const uHit = e.hitFlashTimer / 0.16;
      const imp = Math.sin(uHit * Math.PI) * Math.exp(-3.5 * (1.0 - uHit));
      if (b.spine) applyEnemyBoneEulerDelta(b.spine, -0.34 * imp, 0, 0.16 * imp);
      if (b.head) applyEnemyBoneEulerDelta(b.head, -0.38 * imp, 0, 0.20 * imp);
      if (b.leftArm) applyEnemyBoneEulerDelta(b.leftArm, 0, 0, 0.28 * imp);
      if (b.rightArm) applyEnemyBoneEulerDelta(b.rightArm, 0, 0, -0.28 * imp);
    }

    if (e.stunTimer > 0) {
      const wobX = 0.18 + Math.sin(elapsed * 11.5) * 0.13;
      const wobZ = Math.cos(elapsed * 11.5) * 0.16;
      if (b.chest) applyEnemyBoneEulerDelta(b.chest, wobX * 0.45, 0, wobZ * 0.45);
      if (b.head) applyEnemyBoneEulerDelta(b.head, wobX, Math.sin(elapsed * 7.0) * 0.22, wobZ);
    }

    if (e.isBoss) {
      if (e.phase2Triggered && b.chest) {
        const pulse = 1.0 + 0.09 * Math.sin(elapsed * 7.5);
        b.chest.scale.set(b.chest.scale.x * pulse, b.chest.scale.y * (1.0 + 0.045 * Math.sin(elapsed * 7.5)), b.chest.scale.z * pulse);
      }
      if (e.enrageRoarTimer > 0) {
        e.enrageRoarTimer = Math.max(0, e.enrageRoarTimer - dt);
        const rEnv = Math.sin((e.enrageRoarTimer / 1.1) * Math.PI);
        if (b.chest) applyEnemyBoneEulerDelta(b.chest, -0.32 * rEnv, 0, 0);
        if (b.head) applyEnemyBoneEulerDelta(b.head, -0.44 * rEnv, Math.sin(elapsed * 18.0) * 0.12 * rEnv, 0);
      }
      if (e.telegraphCastTimer > 0) {
        e.telegraphCastTimer = Math.max(0, e.telegraphCastTimer - dt);
        const cEnv = Math.sin(Math.min(1.0, e.telegraphCastTimer / 1.4) * Math.PI);
        if (b.leftArm) applyEnemyBoneEulerDelta(b.leftArm, -1.25 * cEnv, 0, 0.30 * cEnv);
        if (b.rightArm) applyEnemyBoneEulerDelta(b.rightArm, -1.25 * cEnv, 0, -0.30 * cEnv);
      }
    }

    syncEnemyAttachedProps(e, elapsed);
  }

  function mountGlbRigIntoEnemy(e, tpl, profile, spec, roleKey, isBoss) {
    if (!e || e.disposed || !tpl || !tpl.scene) return;
    if (e.portalPlaceholder) {
      e.actionWrap.remove(e.portalPlaceholder);
      if (e.portalPlaceholder.material) e.portalPlaceholder.material.dispose();
      e.portalPlaceholder = null;
    }

    const clonedRoot = SkeletonUtils && typeof SkeletonUtils.clone === 'function'
      ? SkeletonUtils.clone(tpl.scene)
      : tpl.scene.clone(true);

    const targetH = isBoss ? Math.max(2.35, profile.targetHeight || 2.55) : (profile.targetHeight || 1.50);
    const { normWrap, actualHeight } = normalizeClonedGlbScene(clonedRoot, targetH, profile.facingYawOffset || 0);
    e.bodyMats = upgradeGlbMaterialsForDefense(clonedRoot, spec, roleKey, isBoss);
    const { rigBones, allBones } = discoverEnemySkeletonBones(clonedRoot);

    e.clonedRoot = clonedRoot;
    e.normWrap = normWrap;
    e.rigBones = rigBones;
    e.allBones = allBones;
    e.height = actualHeight;
    e.actionWrap.add(normWrap);

    if (e.hpBarMesh) {
      e.hpBarMesh.position.y = Math.max(1.85, actualHeight + 0.36);
    }

    bindEnemyAnimationFSM(e, clonedRoot, tpl.animations || [], profile, roleKey, isBoss);
    attachRoleGearPropsToEnemy(e, profile, spec, roleKey, isBoss);
    const isActiveMove = (typeof e.dyingTimer !== 'number' || e.dyingTimer < 0) && (!e.stunTimer || e.stunTimer <= 0);
    updateEnemyAnimationSystem(e, 0.016, 0, isActiveMove, 1.0, 0, 0, 1.0);
  }

  let monsterSpawnCounter = 0;

  function createEnemyGlbHolder(spec, isBoss = false, forcedRoleKey = null, forcedOfficeId = null) {
    const seq = monsterSpawnCounter++;
    const officeSpec = pickSecretOfficeEnemySpec(
      isBoss ? 'boss' : (forcedRoleKey || pickEnemyTacticalRole(combatState.wave || 1, seq)),
      isBoss,
      seq,
      forcedOfficeId
    );
    const roleKey = isBoss ? 'boss' : (officeSpec.roleKey || forcedRoleKey || 'vanguard');
    const roleSpec = TACTICAL_ROLE_SPECS[roleKey] || TACTICAL_ROLE_SPECS.vanguard;

    const modelHolder = new THREE.Group();
    const actionWrap = new THREE.Group();
    modelHolder.add(actionWrap);

    const matHelpers = { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat };
    const built = buildSecretOfficeEnemy3D(THREE, matHelpers, officeSpec, isBoss);
    actionWrap.add(built.root);

    const enemyObj = {
      isOfficeEnemy: true,
      officeSpec,
      officeRig: built.officeRig,
      modelHolder,
      actionWrap,
      portalPlaceholder: null,
      profile: { targetHeight: built.actualHeight, hitFrameRatio: 0.42 },
      roleKey,
      roleSpec,
      clonedRoot: built.root,
      normWrap: built.root,
      rigBones: {},
      allBones: [],
      animFsm: null,
      propsWrap: null,
      propBindings: [],
      shieldMesh: built.shieldMesh || null,
      floatingOrb: null,
      shamanTotem: null,
      bodyMats: built.bodyMats || [],
      ownedPropMats: built.ownedPropMats || [],
      hitFrameRatio: 0.42,
      pendingAttackHit: false,
      attackFallbackTimer: 0,
      onAttackHitCallback: null,
      stridePhase: Math.random() * Math.PI * 2,
      lookYawSmoothed: 0,
      lookPitchSmoothed: 0,
      enrageRoarTimer: 0,
      telegraphCastTimer: 0,
      disposed: false,
      height: built.actualHeight || 1.58,
    };

    updateSecretOfficeEnemyAnimation(enemyObj, 0.016, 0, true, 1.0, 0, 0, 1.0);
    return enemyObj;
  }

  // ===========================================================================
  // 5. Sculpted 3D Hero Weapons ('fist', 'sword', 'bow', 'gun')
  // ===========================================================================
  const heroRightHandGroup = new THREE.Group();
  heroRightHandGroup.name = 'HeroRightHandWeapon';
  heroRightHandGroup.visible = false;
  worldRoot.add(heroRightHandGroup);

  const heroLeftHandGroup = new THREE.Group();
  heroLeftHandGroup.name = 'HeroLeftHandWeapon';
  heroLeftHandGroup.visible = false;
  worldRoot.add(heroLeftHandGroup);

  const heroBackQuiverGroup = new THREE.Group();
  heroBackQuiverGroup.name = 'HeroBackQuiver';
  heroBackQuiverGroup.visible = false;
  worldRoot.add(heroBackQuiverGroup);

  // Kingshot Hero King Crown + Royal Blue Cape attached during defense
  const heroCrownGroup = new THREE.Group();
  heroCrownGroup.name = 'HeroKingshotCrown';
  heroCrownGroup.visible = false;
  {
    const crownGoldMat = makeDefenseSatinMetalMat({ color: 0xfacc15, roughness: 0.22, metalness: 0.82 });
    const crownRim = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.20, 0.14, 12), crownGoldMat);
    heroCrownGroup.add(crownRim);
    for (let k = 0; k < 5; k++) {
      const a = (k * Math.PI * 2) / 5;
      const tip = new THREE.Mesh(new THREE.ConeGeometry(0.065, 0.14, 6), crownGoldMat);
      tip.position.set(Math.cos(a) * 0.21, 0.12, Math.sin(a) * 0.21);
      heroCrownGroup.add(tip);
    }
  }
  worldRoot.add(heroCrownGroup);

  const heroCapeGroup = new THREE.Group();
  heroCapeGroup.name = 'HeroKingshotCape';
  heroCapeGroup.visible = false;
  {
    const capeMat = new THREE.MeshLambertMaterial({ color: 0x1d4ed8, side: THREE.DoubleSide });
    const capeMesh = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.72, 0.06), capeMat);
    capeMesh.position.set(0, -0.30, -0.18);
    capeMesh.rotation.x = 0.22;
    heroCapeGroup.add(capeMesh);
  }
  worldRoot.add(heroCapeGroup);

  function ensureHeroRoyalGearVisible(vis) {
    heroCrownGroup.visible = Boolean(vis);
    heroCapeGroup.visible = Boolean(vis);
  }

  let gunMuzzleFlashMesh = null;

  const slashArcMat = new THREE.ShaderMaterial({
    uniforms: {
      uColor: { value: new THREE.Color(0x38bdf8) },
      uOpacity: { value: 0.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      void main() {
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        float ang = atan(p.y, p.x);
        float angMask = smoothstep(-1.45, -0.15, ang) * (1.0 - smoothstep(0.15, 1.45, ang));
        float thick = mix(0.05, 0.24, pow(max(0.0, cos(ang * 0.9)), 1.3));
        float rMid = 0.64;
        float d = abs(r - rMid) / max(0.02, thick);
        float body = exp(-d * d * 2.4) * smoothstep(1.0, 0.72, d);
        float core = exp(-d * d * 9.0) * 0.75;
        float alpha = (body + core) * angMask * uOpacity;
        if (alpha < 0.01) discard;
        vec3 col = mix(uColor, vec3(1.0), core * 0.72);
        gl_FragColor = vec4(col, alpha);
      }
    `,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    toneMapped: false,
    side: THREE.DoubleSide,
  });
  slashArcMat.customProgramCacheKey = () => 'def_sdf_slash_v1';
  const slashArcMesh = new THREE.Mesh(SHARED_GEO.shockwaveQuad, slashArcMat);
  slashArcMesh.visible = false;
  slashArcMesh.userData.sharedGeo = true;
  worldRoot.add(slashArcMesh);

  const whirlwindMat = new THREE.ShaderMaterial({
    uniforms: {
      uColor: { value: new THREE.Color(0xfacc15) },
      uOpacity: { value: 0.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      void main() {
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0 || r < 0.26) discard;
        float ang = atan(p.y, p.x);
        float vane = pow(0.5 + 0.5 * cos(ang * 3.0 + r * 5.0), 1.4);
        float radial = smoothstep(0.28, 0.48, r) * (1.0 - smoothstep(0.76, 0.98, r));
        float rim = exp(-pow((r - 0.76) * 9.5, 2.0)) * 0.85;
        float alpha = (radial * (0.40 + 0.60 * vane) + rim * vane) * uOpacity;
        vec3 col = mix(uColor, vec3(1.0, 0.98, 0.85), rim * 0.65);
        gl_FragColor = vec4(col, alpha);
      }
    `,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    toneMapped: false,
    side: THREE.DoubleSide,
  });
  whirlwindMat.customProgramCacheKey = () => 'def_sdf_whirlwind_v1';
  const whirlwindMesh = new THREE.Mesh(SHARED_GEO.shockwaveQuad, whirlwindMat);
  whirlwindMesh.visible = false;
  whirlwindMesh.userData.sharedGeo = true;
  worldRoot.add(whirlwindMesh);

  function clearGroupChildren(grp) {
    while (grp.children.length > 0) {
      const ch = grp.children[0];
      grp.remove(ch);
      ch.traverse((node) => {
        if (node.geometry && !node.userData?.sharedGeo && typeof node.geometry.dispose === 'function') {
          node.geometry.dispose();
        }
        if (!node.material) return;
        const mats = Array.isArray(node.material) ? node.material : [node.material];
        for (let i = 0; i < mats.length; i++) {
          if (mats[i] && !node.userData?.sharedMat && typeof mats[i].dispose === 'function') mats[i].dispose();
        }
      });
    }
  }

  let heroWeaponBuildSeq = 0;
  let lastBuiltWeaponSig = '';

  function normalizeHeroWeaponGlb(templateScene, targetSize, opts = {}) {
    const clone = templateScene.clone(true);
    clone.traverse((n) => {
      if (n.isMesh) n.userData.sharedGeo = true;
    });
    clone.position.set(0, 0, 0);
    clone.rotation.set(0, 0, 0);
    clone.scale.setScalar(1.0);
    clone.updateMatrixWorld(true);

    const box = new THREE.Box3().setFromObject(clone);
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);

    const maxDim = Math.max(0.001, size.x, size.y, size.z);
    const s = targetSize / maxDim;
    clone.scale.setScalar(s);

    const anchorMode = opts.anchorMode || 'grip_y';
    if (anchorMode === 'grip_y') {
      // Sword: grip near bottom (+16% from pommel), blade extends along +Y
      clone.position.set(-center.x * s, -box.min.y * s - size.y * s * 0.16, -center.z * s);
    } else if (anchorMode === 'gun_x_to_z') {
      // Sci-Fi Gun: raw barrel points +X; anchor near grip & rotate -90 deg Y so barrel points +Z
      clone.position.set(-center.x * s + size.x * s * 0.16, -center.y * s + size.y * s * 0.12, -center.z * s);
    } else {
      clone.position.set(-center.x * s, -center.y * s, -center.z * s);
    }

    // Upgrade PBR sheen & emissive highlights on collected weapon meshes
    clone.traverse((child) => {
      if (child.isMesh && child.material) {
        const mats = Array.isArray(child.material) ? child.material : [child.material];
        const nextMats = mats.map((m) => {
          const clonedMat = m.clone();
          if (clonedMat.isMeshStandardMaterial) {
            clonedMat.roughness = Math.min(clonedMat.roughness ?? 0.45, 0.32);
            clonedMat.metalness = Math.max(clonedMat.metalness ?? 0.35, opts.metalness ?? 0.62);
            if (opts.emissiveHex && opts.emissiveIntensity) {
              clonedMat.emissive = new THREE.Color(opts.emissiveHex);
              clonedMat.emissiveIntensity = opts.emissiveIntensity;
            }
          }
          return clonedMat;
        });
        child.material = Array.isArray(child.material) ? nextMats : nextMats[0];
      }
    });

    const wrap = new THREE.Group();
    const rot = opts.rot || [0, 0, 0];
    wrap.rotation.set(rot[0], rot[1], rot[2]);
    wrap.add(clone);
    return wrap;
  }

  function rebuildHeroWeapon(forceRebuild = false) {
    const wepType = rpgState.equippedWeapon || 'fist';
    const tier = Math.max(1, Math.min(4, rpgState.weaponTier || 1));
    const sig = `${wepType}|${tier}|${rpgState.worldview}`;
    if (!forceRebuild && sig === lastBuiltWeaponSig && (heroRightHandGroup.children.length > 0 || heroLeftHandGroup.children.length > 0)) {
      return;
    }
    lastBuiltWeaponSig = sig;
    heroWeaponBuildSeq += 1;
    const seq = heroWeaponBuildSeq;
    clearGroupChildren(heroRightHandGroup);
    clearGroupChildren(heroLeftHandGroup);
    clearGroupChildren(heroBackQuiverGroup);
    gunMuzzleFlashMesh = null;

    const theme = WORLDVIEW_THEMES[rpgState.worldview] || WORLDVIEW_THEMES.fantasy;
    const colHex = theme.weaponColor[tier - 1] || 0x38bdf8;
    if (slashArcMat.uniforms?.uColor) slashArcMat.uniforms.uColor.value.setHex(colHex);

    if (wepType === 'fist') {
      const auraMat = new THREE.MeshBasicMaterial({ color: 0xfacc15, transparent: true, opacity: 0.85, toneMapped: false });
      const knuckleMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, metalness: 0.85, roughness: 0.22, emissive: 0xd97706, emissiveIntensity: 0.3 });
      const rGlove = new THREE.Group();
      rGlove.add(new THREE.Mesh(new THREE.TorusGeometry(0.11, 0.018, 10, 22), auraMat));
      rGlove.add(new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 12), knuckleMat));
      const lGlove = new THREE.Group();
      lGlove.add(new THREE.Mesh(new THREE.TorusGeometry(0.11, 0.018, 10, 22), auraMat.clone()));
      lGlove.add(new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 12), knuckleMat.clone()));
      heroRightHandGroup.add(rGlove);
      heroLeftHandGroup.add(lGlove);
      return;
    }

    if (wepType === 'sword') {
      const swordUrl = rpgState.worldview === 'cyberpunk'
        ? HERO_WEAPON_GLB_URLS.sword_katana
        : (tier >= 3 ? HERO_WEAPON_GLB_URLS.sword_t3 : (tier === 2 ? HERO_WEAPON_GLB_URLS.sword_t2 : HERO_WEAPON_GLB_URLS.sword_t1));
      const targetLen = 1.05 + tier * 0.12;

      const mountSwordGlb = (tpl) => {
        if (seq !== heroWeaponBuildSeq || !tpl || !tpl.scene) return;
        clearGroupChildren(heroRightHandGroup);
        const swordObj = normalizeHeroWeaponGlb(tpl.scene, targetLen, {
          anchorMode: 'grip_y',
          rot: [0.06, 0, 0],
          metalness: 0.72,
          emissiveHex: colHex,
          emissiveIntensity: tier >= 2 ? 0.24 : 0.10,
        });
        // Add subtle radiant rune collar aura at the hilt
        const hiltGlow = new THREE.Mesh(
          new THREE.TorusGeometry(0.075, 0.012, 8, 20),
          new THREE.MeshBasicMaterial({ color: colHex, transparent: true, opacity: 0.75, toneMapped: false })
        );
        hiltGlow.rotation.x = Math.PI / 2;
        hiltGlow.position.y = 0.08;
        swordObj.add(hiltGlow);
        heroRightHandGroup.add(swordObj);
      };

      const cached = GLB_RESOLVED_CACHE.get(swordUrl);
      if (cached) {
        mountSwordGlb(cached);
      } else {
        // Brief procedural placeholder until CC0 .glb finishes loading (<5ms locally)
        const metalMat = new THREE.MeshStandardMaterial({ color: colHex, metalness: 0.82, roughness: 0.20, emissive: colHex, emissiveIntensity: 0.28 });
        const goldMat = new THREE.MeshStandardMaterial({ color: 0xfacc15, metalness: 0.88, roughness: 0.22 });
        const ph = new THREE.Group();
        ph.add(new THREE.Mesh(new THREE.BoxGeometry(0.075, targetLen * 0.78, 0.024), metalMat));
        ph.children[0].position.y = targetLen * 0.42;
        const guard = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.042, 0.058), goldMat);
        guard.position.y = 0.08;
        ph.add(guard);
        heroRightHandGroup.add(ph);
        loadGlbTemplateCached(swordUrl).then(mountSwordGlb);
      }
      return;
    }

    if (wepType === 'bow') {
      const bowUrl = HERO_WEAPON_GLB_URLS.bow_golden;
      const mountBowGlb = (tpl) => {
        if (seq !== heroWeaponBuildSeq || !tpl || !tpl.scene) return;
        clearGroupChildren(heroLeftHandGroup);
        const bowObj = normalizeHeroWeaponGlb(tpl.scene, 1.05, {
          anchorMode: 'center',
          rot: [0, -Math.PI * 0.5, 0],
          metalness: 0.65,
          emissiveHex: 0x4ade80,
          emissiveIntensity: 0.16,
        });
        heroLeftHandGroup.add(bowObj);
      };
      const cachedBow = GLB_RESOLVED_CACHE.get(bowUrl);
      if (cachedBow) {
        mountBowGlb(cachedBow);
      } else {
        const bowWoodMat = new THREE.MeshStandardMaterial({ color: 0xca8a04, roughness: 0.35, metalness: 0.65 });
        const bowCurve = new THREE.CatmullRomCurve3([
          new THREE.Vector3(0, -0.42, -0.08),
          new THREE.Vector3(0, -0.24, 0.10),
          new THREE.Vector3(0, 0.0, 0.16),
          new THREE.Vector3(0, 0.24, 0.10),
          new THREE.Vector3(0, 0.42, -0.08),
        ]);
        heroLeftHandGroup.add(new THREE.Mesh(new THREE.TubeGeometry(bowCurve, 24, 0.024, 8, false), bowWoodMat));
        loadGlbTemplateCached(bowUrl).then(mountBowGlb);
      }
      // Preload golden arrow GLB for projectiles
      loadGlbTemplateCached(HERO_WEAPON_GLB_URLS.arrow_golden);
      const quiverMat = new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.55, metalness: 0.25 });
      const quiver = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.048, 0.40, 12), quiverMat);
      quiver.rotation.z = -0.35;
      heroBackQuiverGroup.add(quiver);
      return;
    }

    if (wepType === 'gun') {
      const gunUrl = tier >= 3
        ? HERO_WEAPON_GLB_URLS.gun_t3
        : (tier === 2 ? HERO_WEAPON_GLB_URLS.gun_t2 : HERO_WEAPON_GLB_URLS.gun_t1);
      const targetLen = tier >= 3 ? 0.96 : (tier === 2 ? 0.84 : 0.72);
      const muzzleZ = targetLen * 0.64;

      const buildMuzzleFlash = () => {
        const flashGrp = new THREE.Group();
        const coreMat = new THREE.MeshBasicMaterial({ color: 0xfef08a, transparent: true, opacity: 0.0, toneMapped: false });
        const ringMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.0, toneMapped: false });
        const star = new THREE.Mesh(new THREE.OctahedronGeometry(0.11, 0), coreMat);
        star.scale.set(0.8, 0.8, 1.8);
        const shock = new THREE.Mesh(new THREE.TorusGeometry(0.10, 0.02, 8, 16), ringMat);
        flashGrp.add(star, shock);
        flashGrp.position.set(0, 0.06, muzzleZ);
        flashGrp.userData.mats = [coreMat, ringMat];
        return flashGrp;
      };

      const mountGunGlb = (tpl) => {
        if (seq !== heroWeaponBuildSeq || !tpl || !tpl.scene) return;
        clearGroupChildren(heroRightHandGroup);
        const gunHolder = new THREE.Group();
        const gunObj = normalizeHeroWeaponGlb(tpl.scene, targetLen, {
          anchorMode: 'gun_x_to_z',
          rot: [0, -Math.PI * 0.5, 0],
          metalness: 0.78,
          emissiveHex: colHex,
          emissiveIntensity: 0.20,
        });
        gunHolder.add(gunObj);

        // Glowing plasma barrel energy ring
        const plasmaCoil = new THREE.Mesh(
          new THREE.TorusGeometry(0.048, 0.012, 8, 18),
          new THREE.MeshBasicMaterial({ color: colHex, transparent: true, opacity: 0.85, toneMapped: false })
        );
        plasmaCoil.position.set(0, 0.06, muzzleZ * 0.72);
        gunHolder.add(plasmaCoil);

        gunMuzzleFlashMesh = buildMuzzleFlash();
        gunHolder.add(gunMuzzleFlashMesh);
        heroRightHandGroup.add(gunHolder);
      };

      const cachedGun = GLB_RESOLVED_CACHE.get(gunUrl);
      if (cachedGun) {
        mountGunGlb(cachedGun);
      } else {
        const chassisMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.82, roughness: 0.25 });
        const barrelMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.9, roughness: 0.2 });
        const gunHolder = new THREE.Group();
        const receiver = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.11, targetLen * 0.55), chassisMat);
        receiver.position.set(0, 0.04, targetLen * 0.16);
        const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.030, targetLen * 0.45, 10), barrelMat);
        barrel.rotation.x = Math.PI / 2;
        barrel.position.set(0, 0.06, targetLen * 0.45);
        gunHolder.add(receiver, barrel);
        gunMuzzleFlashMesh = buildMuzzleFlash();
        gunHolder.add(gunMuzzleFlashMesh);
        heroRightHandGroup.add(gunHolder);
        loadGlbTemplateCached(gunUrl).then(mountGunGlb);
      }
    }
  }

  // ===========================================================================
  // 6. Combat State, Desktop World Bounds & VFX Containers
  // ===========================================================================
  const activeEnemies = [];
  const activeProjectiles = [];
  const activeEnemyProjectiles = [];
  const activeBossTelegraphs = [];
  const activeMeteors = [];
  const activeParticles = [];
  const activeFloatTexts = [];
  const activeGoldCoins = [];

  const combatState = {
    mode: 'PEACE',
    opaqueTerrain: true,
    manualMoveTarget: null,
    manualPointerDown: false,
    manualMoveClearCd: 0,
    wave: 1,
    bossSpawnedThisWave: false,
    enemiesToSpawn: 0,
    spawnTimer: 0,
    heroHp: 280,
    heroMaxHp: 280,
    heroReviveTimer: 0,
    partnerHp: 240,
    partnerMaxHp: 240,
    partnerAtk: 18,
    partnerReviveTimer: 0,
    partnerCooldown: 0,
    partnerNovaCd: 3.5,
    baseHp: 750,
    baseMaxHp: 750,
    heroAtk: 22,
    heroAps: 1.0,
    attackCooldown: 0,
    comboStep: 0,
    slashAnimTimer: 0,
    slashAnimDur: 0.80,
    pendingAttack: null,
    aimPitch: 0,
    whirlwindTimer: 0,
    muzzleFlashTimer: 0,
    heroLeapTimer: 0,
    bentoBuffTimer: 0,
    bentoAtkMult: 1.0,
    bentoSpdMult: 1.0,
    hasteBuffTimer: 0,
    rageBuffTimer: 0,
    luckBuffTimer: 0,
    shieldBuffTimer: 0,
    overdriveTimer: 0,
    skillCdQ: 0,
    skillCdW: 0,
    skillCdE: 0,
    lockedTarget: null,
    turretCooldowns: { ballista: 0, cannon: 0, frost: 0, arc: 0, sniper: 0 },
    selectedPadId: null,
    hudThrottleTimer: 0,
    smiteCooldown: 0,
    smiteComboCount: 0,
    smiteComboTimer: 0,
    waveTotalCount: 24,
    telegraphClickCd: 0,
    bentoCooldown: 0,
    heroInvulnTimer: 0,
    partnerInvulnTimer: 0,
    retargetTimer: 0,
    camShake: 0,
    spawnQueue: [],
    telemetry: {
      waveStartMs: 0,
      totalDamageDealt: 0,
      dmgBySource: { hero: 0, partner: 0, ballista: 0, cannon: 0, frost: 0, arc: 0, sniper: 0, skill: 0 },
      killsBySource: { hero: 0, partner: 0, ballista: 0, cannon: 0, frost: 0, arc: 0, sniper: 0, skill: 0 },
      damageTakenBySource: { vanguard: 0, shield_tank: 0, arcane_ranger: 0, support_shaman: 0, boss: 0 },
      baseDmgTaken: 0,
      baseBreaches: [],
      skillsUsed: { Q: 0, W: 0, E: 0 },
      tipsShown: {},
    },
  };

  function triggerCameraShake(intensity = 0.14) {
    combatState.camShake = Math.min(0.32, Math.max(combatState.camShake || 0, Number(intensity) || 0));
  }

  function applyDefenseCameraMode(enableDefense) {
    if (!camera) return;
    combatState.camShake = 0;
    const pos = enableDefense ? DEFENSE_CAMERA_POS : NORMAL_CAMERA_POS;
    camera.position.set(pos.x, pos.y, pos.z);
    camera.lookAt(0, pos.lookY, 0);
    camera.updateProjectionMatrix();
  }

  function getDesktopWorldBounds() {
    const aspect = Math.max(0.55, (window.innerWidth || 1920) / Math.max(1, window.innerHeight || 1080));
    const camZ = DEFENSE_CAMERA_POS.z;
    const fovRad = THREE.MathUtils.degToRad(camera?.fov || 27);
    const halfH = camZ * Math.tan(fovRad * 0.5);
    const halfW = halfH * aspect;

    const xMin = -halfW;
    const xMax = halfW;
    const yMin = DEFENSE_CAMERA_POS.lookY - halfH;
    const yMax = DEFENSE_CAMERA_POS.lookY + halfH;
    const width = xMax - xMin;
    const height = yMax - yMin;

    const baseX = xMin + width * 0.78;
    const baseY = yMin + height * 0.25;

    return { xMin, xMax, yMin, yMax, width, height, baseX, baseY };
  }

  function getDesktopDirectionalSpawnPoint(zoneIdx = null) {
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const zone = zoneIdx !== null ? ((zoneIdx % 4 + 4) % 4) : 0;
    const wp0 = (dynamicCorridorWaypoints && dynamicCorridorWaypoints[0]) || MAZE_CORRIDOR_WAYPOINTS[0] || { nx: 0.14, ny: 0.94 };
    const laneJitter = (((monsterSpawnCounter % 5) - 2) * 0.24);
    const depthJitter = ((((monsterSpawnCounter >> 2) % 3) - 1) * 0.18);
    return {
      x: xMin + width * wp0.nx + laneJitter,
      y: yMin + height * wp0.ny + depthJitter,
      zone,
    };
  }

  function getStageBracketInfo(stageNum = 1) {
    const s = Math.max(1, parseInt(stageNum, 10) || 1);
    const bracketIdx = Math.min(STAGE_BRACKET_SPECS.length - 1, Math.floor((s - 1) / 10));
    const inBracketIdx = bracketIdx === STAGE_BRACKET_SPECS.length - 1
      ? (s - 1 - bracketIdx * 10)
      : ((s - 1) % 10);
    return { stage: s, bracketIdx, inBracketIdx, spec: STAGE_BRACKET_SPECS[bracketIdx] };
  }

  let floatTextSeq = 0;
  const floatTextTexCache = new Map();
  const FLOAT_TEXT_CACHE_MAX = 48;

  function getCachedFloatTextTexture(text, colorStr) {
    const cacheKey = `${text}|${colorStr}`;
    if (floatTextTexCache.has(cacheKey)) {
      const hit = floatTextTexCache.get(cacheKey);
      floatTextTexCache.delete(cacheKey);
      floatTextTexCache.set(cacheKey, hit);
      return hit;
    }
    const canvas = document.createElement('canvas');
    const c2d = canvas.getContext('2d');
    const font = '700 32px "Pretendard", -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Malgun Gothic", "Segoe UI Emoji", sans-serif';
    c2d.font = font;
    const measuredW = Math.ceil(c2d.measureText(text).width);
    const isCompactHit = text.includes('CRIT') || (text.length <= 10 && (text.startsWith('-') || text.startsWith('+')));
    const leftPad = isCompactHit ? 24 : 34;
    const rightPad = 24;
    canvas.width = Math.max(96, measuredW + leftPad + rightPad);
    canvas.height = 64;

    const bx = 4;
    const by = 6;
    const bw = canvas.width - 8;
    const bh = canvas.height - 12;
    const r = bh * 0.5; // Full Cupertino / Material minimal capsule pill

    const tracePill = (x, y, w, h, rad) => {
      c2d.beginPath();
      if (typeof c2d.roundRect === 'function') {
        c2d.roundRect(x, y, w, h, rad);
      } else {
        c2d.rect(x, y, w, h);
      }
    };

    // 1. Flat / Minimal ambient elevation + Dark-Mode Glassmorphic capsule fill
    c2d.save();
    c2d.shadowColor = 'rgba(2, 6, 23, 0.36)';
    c2d.shadowBlur = 7;
    c2d.shadowOffsetY = 2;
    const bgGrad = c2d.createLinearGradient(0, by, 0, by + bh);
    bgGrad.addColorStop(0, 'rgba(17, 24, 39, 0.84)');
    bgGrad.addColorStop(1, 'rgba(10, 15, 28, 0.91)');
    tracePill(bx, by, bw, bh, r);
    c2d.fillStyle = bgGrad;
    c2d.fill();
    c2d.restore();

    // 2. Neumorphic dual-tone inner highlight (top specular + bottom recess)
    const rimGrad = c2d.createLinearGradient(0, by, 0, by + bh);
    rimGrad.addColorStop(0, 'rgba(255, 255, 255, 0.24)');
    rimGrad.addColorStop(0.5, 'rgba(255, 255, 255, 0.08)');
    rimGrad.addColorStop(1, 'rgba(2, 6, 23, 0.52)');
    tracePill(bx + 0.75, by + 0.75, bw - 1.5, bh - 1.5, r - 0.75);
    c2d.lineWidth = 1.25;
    c2d.strokeStyle = rimGrad;
    c2d.stroke();

    // 3. Cupertino / Material left semantic accent indicator pill (for status/skill/loot boxes)
    if (!isCompactHit) {
      const ax = bx + 13;
      const ay = by + (bh - 20) * 0.5;
      tracePill(ax - 1, ay - 1, 6, 22, 3);
      c2d.fillStyle = 'rgba(2, 6, 23, 0.65)';
      c2d.fill();
      tracePill(ax, ay, 4, 20, 2);
      c2d.fillStyle = colorStr;
      c2d.fill();
    }

    // 4. High-contrast crisp Dark-Mode typography (zero heavy cartoon outline)
    c2d.save();
    c2d.font = font;
    c2d.textAlign = 'center';
    c2d.textBaseline = 'middle';
    c2d.shadowColor = 'rgba(2, 6, 23, 0.62)';
    c2d.shadowBlur = 3;
    c2d.shadowOffsetY = 1;
    const textCenterX = bx + leftPad + (bw - leftPad - rightPad) * 0.5;
    c2d.fillStyle = isCompactHit ? colorStr : '#F8FAFC';
    c2d.fillText(text, textCenterX, canvas.height * 0.5 + 0.5);
    c2d.restore();

    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    const entry = { tex, width: canvas.width, height: canvas.height };
    floatTextTexCache.set(cacheKey, entry);

    while (floatTextTexCache.size > FLOAT_TEXT_CACHE_MAX) {
      const oldestKey = floatTextTexCache.keys().next().value;
      const oldestEntry = floatTextTexCache.get(oldestKey);
      floatTextTexCache.delete(oldestKey);
      if (oldestEntry && oldestEntry.tex) {
        const stillActive = activeFloatTexts.some((ft) => ft.sprite && ft.sprite.material && ft.sprite.material.map === oldestEntry.tex);
        if (!stillActive) oldestEntry.tex.dispose();
      }
    }
    return entry;
  }

  function spawnFloatText(text, worldPos, colorStr = '#fde047', scale = 1.0) {
    if (activeFloatTexts.length >= 16) {
      const oldest = activeFloatTexts.shift();
      projectilesGroup.remove(oldest.sprite);
      oldest.sprite.material.dispose();
    }
    const { tex, width: texW, height: texH } = getCachedFloatTextTexture(text, colorStr);
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false });
    const sprite = new THREE.Sprite(mat);
    sprite.renderOrder = 30;

    const worldH = 0.46 * scale;
    const worldW = worldH * (texW / texH);

    // Smart anti-overlap stacking: resolve vertical lane & slight alternating horizontal stagger
    floatTextSeq = (floatTextSeq + 1) % 6;
    const baseStaggerX = ((floatTextSeq % 3) - 1) * 0.42;
    let spawnX = worldPos.x + baseStaggerX;
    let spawnY = worldPos.y + 0.88;
    const minSepY = Math.max(0.50, worldH * 1.12);
    for (let attempt = 0; attempt < 6; attempt++) {
      let collided = false;
      for (let i = 0; i < activeFloatTexts.length; i++) {
        const ft = activeFloatTexts[i];
        if (ft.life > 0.78) continue;
        const otherHalfW = (ft.worldW || 1.2) * 0.5;
        const dx = Math.abs(ft.sprite.position.x - spawnX);
        const dy = Math.abs(ft.sprite.position.y - spawnY);
        if (dx < (worldW * 0.48 + otherHalfW) && dy < minSepY) {
          collided = true;
          break;
        }
      }
      if (!collided) break;
      spawnY += minSepY;
      if (attempt % 2 === 1) {
        spawnX += (attempt % 4 === 1 ? 0.55 : -0.55);
      }
    }
    const { xMin, xMax, yMin, yMax } = getDesktopWorldBounds();
    const halfW = worldW * 0.54;
    spawnX = THREE.MathUtils.clamp(spawnX, xMin + halfW + 0.15, xMax - halfW - 0.15);
    spawnY = THREE.MathUtils.clamp(spawnY, yMin + 0.5, yMax - 0.45);

    sprite.position.set(spawnX, spawnY, 0.25 + floatTextSeq * 0.01);
    sprite.scale.set(worldW, worldH, 1);
    projectilesGroup.add(sprite);

    activeFloatTexts.push({ sprite, worldW, vy: 0.64, life: 0, maxLife: 1.0 });
  }

  const freeParticlePool = [];
  const freeShockwavePool = [];
  const freeRibbonPool = [];
  let vfxPoolsPrimed = false;

  function ensureVfxPoolsPrimed() {
    if (vfxPoolsPrimed) return;
    vfxPoolsPrimed = true;
    for (let i = 0; i < 48; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 1.0,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        toneMapped: false,
      });
      const m = new THREE.Mesh(SHARED_GEO.particleSphere, mat);
      m.visible = false;
      m.userData.sharedGeo = true;
      m.userData.pooledKind = 'particle';
      freeParticlePool.push(m);
    }
    for (let i = 0; i < 16; i++) {
      const mat = new THREE.ShaderMaterial({
        uniforms: {
          uColor: { value: new THREE.Color(0x38bdf8) },
          uProgress: { value: 0.0 },
        },
        vertexShader: `
          varying vec2 vUv;
          void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: `
          uniform vec3 uColor;
          uniform float uProgress;
          varying vec2 vUv;
          void main() {
            vec2 p = vUv * 2.0 - 1.0;
            float r = length(p);
            if (r > 1.0) discard;
            float frontR = 0.25 + uProgress * 0.65;
            float ring1 = exp(-pow((r - frontR) * 11.0, 2.0));
            float ring2 = exp(-pow((r - frontR * 0.72) * 14.0, 2.0)) * 0.52;
            float fade = (1.0 - uProgress) * (1.0 - uProgress * 0.35);
            float alpha = (ring1 + ring2) * smoothstep(1.0, 0.80, r) * fade;
            vec3 col = mix(uColor, vec3(1.0), ring1 * 0.48);
            gl_FragColor = vec4(col, alpha);
          }
        `,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        toneMapped: false,
        side: THREE.DoubleSide,
      });
      mat.customProgramCacheKey = () => 'def_sdf_shockwave_v1';
      const ring = new THREE.Mesh(SHARED_GEO.shockwaveQuad, mat);
      ring.visible = false;
      ring.userData.sharedGeo = true;
      ring.userData.pooledKind = 'shockwave';
      freeShockwavePool.push(ring);
    }
    for (let i = 0; i < 24; i++) {
      const mat = new THREE.ShaderMaterial({
        uniforms: {
          uColor: { value: new THREE.Color(0x38bdf8) },
          uProgress: { value: 0.0 },
          uIsLaser: { value: 0.0 },
        },
        vertexShader: `
          varying vec2 vUv;
          void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: `
          uniform vec3 uColor;
          uniform float uProgress;
          uniform float uIsLaser;
          varying vec2 vUv;
          void main() {
            float d = (vUv.y - 0.5) * 2.0;
            float core = exp(-d * d * (uIsLaser > 0.5 ? 24.0 : 18.0));
            float corona = exp(-d * d * 4.5) * 0.72;
            float ends = smoothstep(0.0, 0.08, vUv.x) * (1.0 - smoothstep(0.92, 1.0, vUv.x));
            float fade = 1.0 - uProgress * uProgress;
            float alpha = (core + corona) * ends * fade;
            vec3 col = mix(uColor, vec3(1.0), core * 0.85);
            gl_FragColor = vec4(col, alpha);
          }
        `,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        toneMapped: false,
        side: THREE.DoubleSide,
      });
      mat.customProgramCacheKey = () => 'def_gauss_ribbon_v1';
      const quad = new THREE.Mesh(SHARED_GEO.ribbonQuad, mat);
      quad.visible = false;
      quad.userData.sharedGeo = true;
      quad.userData.pooledKind = 'ribbon';
      freeRibbonPool.push(quad);
    }
  }

  function releasePooledVfxEntry(p) {
    const m = p.mesh;
    if (!m) return;
    projectilesGroup.remove(m);
    const kind = m.userData?.pooledKind;
    if (kind === 'particle') {
      m.visible = false;
      freeParticlePool.push(m);
    } else if (kind === 'shockwave') {
      m.visible = false;
      freeShockwavePool.push(m);
    } else if (kind === 'ribbon') {
      m.visible = false;
      freeRibbonPool.push(m);
    } else {
      if (m.geometry && p.isLine) m.geometry.dispose();
      m.material?.dispose?.();
    }
  }

  function spawnParticleBurst(origin, colorHex = 0x38bdf8, count = 7, speed = 1.1) {
    ensureVfxPoolsPrimed();
    const capCount = Math.min(count, freeParticlePool.length, Math.max(0, 48 - activeParticles.length));
    for (let i = 0; i < capCount; i++) {
      const m = freeParticlePool.pop();
      const useStar = (i % 2 === 0);
      m.geometry = useStar ? SHARED_GEO.particleStar : SHARED_GEO.particleSphere;
      m.material.color.setHex(colorHex);
      m.material.opacity = 1.0;
      m.scale.setScalar(useStar ? (0.85 + Math.random() * 0.55) : (0.80 + Math.random() * 0.50));
      m.rotation.set(0, 0, Math.random() * Math.PI);
      m.position.set(origin.x, origin.y + 0.62, 0.14);
      m.visible = true;
      const a = Math.random() * Math.PI * 2;
      const spd = (0.55 + Math.random() * 1.1) * speed;
      projectilesGroup.add(m);
      activeParticles.push({
        mesh: m,
        isStar: useStar,
        spin: (Math.random() - 0.5) * 14.0,
        vx: Math.cos(a) * spd,
        vy: Math.sin(a) * spd + 0.4,
        life: 0,
        maxLife: 0.42 + Math.random() * 0.24,
      });
    }
  }

  function spawnShockwaveRing(origin, colorHex = 0x38bdf8, maxScale = 1.6) {
    ensureVfxPoolsPrimed();
    if (freeShockwavePool.length === 0) return;
    const ring = freeShockwavePool.pop();
    ring.material.uniforms.uColor.value.setHex(colorHex);
    ring.material.uniforms.uProgress.value = 0.0;
    ring.position.set(origin.x, origin.y + 0.22, 0.10);
    ring.scale.setScalar(0.35);
    ring.visible = true;
    projectilesGroup.add(ring);
    activeParticles.push({ mesh: ring, isRing: true, maxScale, vx: 0, vy: 0, life: 0, maxLife: 0.44 });
  }

  function spawnRibbonSegment(p1, p2, colorHex, width = 0.24, maxLife = 0.24, isLaser = false) {
    ensureVfxPoolsPrimed();
    if (freeRibbonPool.length === 0) return;
    const quad = freeRibbonPool.pop();
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    const len = Math.max(0.08, Math.hypot(dx, dy));
    quad.material.uniforms.uColor.value.setHex(colorHex);
    quad.material.uniforms.uProgress.value = 0.0;
    quad.material.uniforms.uIsLaser.value = isLaser ? 1.0 : 0.0;
    quad.position.set((p1.x + p2.x) * 0.5, (p1.y + p2.y) * 0.5, 0.20);
    quad.rotation.set(0, 0, Math.atan2(dy, dx));
    quad.scale.set(len, width, 1.0);
    quad.visible = true;
    projectilesGroup.add(quad);
    activeParticles.push({ mesh: quad, isRibbon: true, vx: 0, vy: 0, life: 0, maxLife });
  }

  function spawnChainLightningVFX(pointsArray, colorHex = 0x38bdf8) {
    for (let i = 0; i < pointsArray.length - 1; i++) {
      const p1 = pointsArray[i];
      const p2 = pointsArray[i + 1];
      let prev = p1;
      for (let s = 1; s <= 3; s++) {
        const f = s / 4;
        const jPt = new THREE.Vector3(
          THREE.MathUtils.lerp(p1.x, p2.x, f) + (Math.random() - 0.5) * 0.30,
          THREE.MathUtils.lerp(p1.y, p2.y, f) + (Math.random() - 0.5) * 0.30,
          0.20
        );
        spawnRibbonSegment(prev, jPt, colorHex, 0.22, 0.24, false);
        prev = jPt;
      }
      spawnRibbonSegment(prev, p2, colorHex, 0.22, 0.24, false);
    }
  }

  function spawnBossTelegraph(targetPos, casterEnemy) {
    const zStagger = Math.min(4, activeBossTelegraphs.length) * 0.004;
    const telMat = new THREE.ShaderMaterial({
      uniforms: {
        uProgress: { value: 0.0 },
        uTime: { value: 0.0 },
        uSmiteRatio: { value: 0.0 },
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uProgress;
        uniform float uTime;
        uniform float uSmiteRatio;
        varying vec2 vUv;
        void main() {
          vec2 p = vUv * 2.0 - 1.0;
          float r = length(p);
          if (r > 1.0) discard;
          float ang = atan(p.y, p.x);
          float dash = step(0.18, fract(ang * 2.866 + uTime * 0.85));
          float outerRim = smoothstep(0.84, 0.90, r) * (1.0 - smoothstep(0.95, 0.99, r));
          float warnWave = smoothstep(max(0.0, uProgress - 0.06), uProgress, r) * step(r, uProgress + 0.02);
          float innerFill = smoothstep(r - 0.03, r + 0.02, uProgress) * (1.0 - smoothstep(0.88, 0.94, r));
          vec3 baseRed = mix(vec3(0.96, 0.24, 0.36), vec3(0.22, 0.74, 0.98), uSmiteRatio * 0.55);
          vec3 col = mix(baseRed, vec3(1.0, 0.72, 0.35), outerRim * 0.65);
          float alpha = outerRim * (0.55 + 0.40 * dash) + innerFill * 0.28 + warnWave * 0.42;
          gl_FragColor = vec4(col, clamp(alpha, 0.0, 0.92));
        }
      `,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    telMat.customProgramCacheKey = () => 'def_boss_telegraph_v1';
    const mesh = new THREE.Mesh(SHARED_GEO.telegraphQuad, telMat);
    mesh.position.set(targetPos.x, targetPos.y + 0.15, 0.025 + zStagger);
    mesh.userData.sharedGeo = true;
    projectilesGroup.add(mesh);
    spawnFloatText('⚠️ 회피 / 클릭 차단!', targetPos, '#f43f5e', 1.0);
    spawnShockwaveRing(targetPos, 0xf43f5e, 1.1);
    activeBossTelegraphs.push({
      mesh,
      mat: telMat,
      caster: casterEnemy,
      elapsed: 0,
      duration: 1.65,
      radius: 1.85,
      smiteHits: 0,
    });
  }

  const roleBadgeTexCache = new Map();
  function getRoleBadgeTexture(iconStr) {
    if (roleBadgeTexCache.has(iconStr)) return roleBadgeTexCache.get(iconStr);
    const c = document.createElement('canvas');
    c.width = 48;
    c.height = 48;
    const ctx2 = c.getContext('2d');
    ctx2.fillStyle = 'rgba(15, 23, 42, 0.85)';
    ctx2.beginPath();
    ctx2.arc(24, 24, 20, 0, Math.PI * 2);
    ctx2.fill();
    ctx2.lineWidth = 2;
    ctx2.strokeStyle = 'rgba(255, 255, 255, 0.30)';
    ctx2.stroke();
    ctx2.font = '24px "Segoe UI Emoji", "Apple Color Emoji", sans-serif';
    ctx2.textAlign = 'center';
    ctx2.textBaseline = 'middle';
    ctx2.fillText(iconStr || '⚔️', 24, 25);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    roleBadgeTexCache.set(iconStr, tex);
    return tex;
  }

  function spawnDesktopStageEnemy(stageNum = 1, zoneIdx = null, forceBoss = false, forcedRoleKey = null, forcedOfficeId = null, isMiniBoss = false) {
    const { stage, inBracketIdx, spec } = getStageBracketInfo(stageNum);
    const isBoss = Boolean(forceBoss);
    if (isBoss && !isMiniBoss) combatState.bossSpawnedThisWave = true;
    const spawnPt = getDesktopDirectionalSpawnPoint(zoneIdx);

    const instanceData = createEnemyGlbHolder(spec, isBoss, isBoss ? 'boss' : forcedRoleKey, forcedOfficeId);
    const roleSpec = instanceData.roleSpec;
    const officeSpec = instanceData.officeSpec || SECRET_OFFICE_ENEMY_ROSTER[0];

    const intraStageMult = Math.pow(1.14, inBracketIdx);
    const hpBase = spec.baseHp * intraStageMult;
    const maxHp = Math.round(
      isBoss
        ? hpBase * (isMiniBoss ? 2.65 : Math.max(4.6, officeSpec.hpMult * 3.8))
        : Math.max(68, hpBase * 0.66 * (officeSpec.hpMult || roleSpec.hpMult))
    );
    const maxShieldHp = isBoss
      ? Math.round(hpBase * (isMiniBoss ? 0.55 : 1.35))
      : Math.round(maxHp * (roleSpec.shieldMult || 0) * 0.45);
    const armor = Math.round((spec.baseArmor * 0.6) + (isBoss ? (isMiniBoss ? 5 : 9) : Math.floor((officeSpec.armorBonus ?? roleSpec.armorBonus ?? 0) * 0.35)));
    const atk = Math.round((spec.baseAtk + inBracketIdx * 1.8) * (isBoss ? (isMiniBoss ? 1.45 : 1.85) : (officeSpec.atkMult || roleSpec.atkMult) * 0.72));
    const spd = (spec.baseSpeed + Math.min(18, inBracketIdx) * 0.015) * (isBoss ? (isMiniBoss ? 0.90 : 0.82) : (officeSpec.spdMult || roleSpec.spdMult) * 1.15);

    const root = new THREE.Group();
    root.position.set(spawnPt.x, spawnPt.y, 0.0);
    const roleSc = isBoss ? 1.0 : (roleSpec.scaleMult || 1.0);
    root.scale.setScalar(isBoss ? (isMiniBoss ? 0.66 : 0.78) : 0.48 * roleSc);
    root.add(instanceData.modelHolder);

    const shadow = new THREE.Mesh(SHARED_GEO.shadowDisc, SHARED_MAT.softContactShadow);
    shadow.rotation.x = -Math.PI * 0.34;
    shadow.position.y = 0.004;
    shadow.scale.setScalar(isBoss ? 1.95 : 1.05);
    shadow.renderOrder = 3;
    shadow.userData.sharedGeo = true;
    shadow.userData.sharedMat = true;
    root.add(shadow);

    let telegraphRing = null;
    if (isBoss) {
      const ringCol = new THREE.Color(0xfacc15);
      const ringMat = new THREE.ShaderMaterial({
        uniforms: {
          uColor: { value: ringCol },
          uOpacity: { value: 0.64 },
        },
        vertexShader: `
          varying vec2 vUv;
          void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: `
          uniform vec3 uColor;
          uniform float uOpacity;
          varying vec2 vUv;
          void main() {
            vec2 p = vUv * 2.0 - 1.0;
            float r = length(p);
            if (r > 1.0) discard;
            float outer = smoothstep(0.68, 0.78, r) * (1.0 - smoothstep(0.84, 0.94, r));
            gl_FragColor = vec4(uColor, outer * uOpacity);
          }
        `,
        transparent: true,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      ringMat.customProgramCacheKey = () => 'def_enemy_role_ring_v1';
      telegraphRing = new THREE.Mesh(SHARED_GEO.shadowDisc, ringMat);
      telegraphRing.rotation.x = -Math.PI * 0.34;
      telegraphRing.position.y = 0.008;
      telegraphRing.scale.setScalar(2.10);
      telegraphRing.renderOrder = 4;
      telegraphRing.userData.sharedGeo = true;
      root.add(telegraphRing);
    }

    let bossAuraMesh = null;
    if (isBoss) {
      bossAuraMesh = new THREE.Mesh(new THREE.RingGeometry(1.08, 1.32, 24), SHARED_MAT.bossAuraRing);
      bossAuraMesh.position.y = 0.014;
      bossAuraMesh.renderOrder = 4;
      bossAuraMesh.userData.sharedMat = true;
      root.add(bossAuraMesh);
    }

    const hpHeight = Math.max(1.45, instanceData.height + 0.34);
    const barW = isBoss ? 1.80 : 1.02;
    const barH = isBoss ? 0.22 : 0.16;
    const hpBarMesh = createRoundedPillBarMesh(
      barW,
      barH,
      isBoss ? 0xf43f5e : 0xef4444,
      maxShieldHp > 0
    );
    hpBarMesh.position.set(0, hpHeight, 0.05);
    hpBarMesh.visible = isBoss; // Hide undamaged horde minion HP bars for crisp Kingshot readability!
    root.add(hpBarMesh);

    let roleIconSprite = null;
    if (isBoss) {
      roleIconSprite = new THREE.Sprite(
        new THREE.SpriteMaterial({ map: getRoleBadgeTexture(roleSpec.icon || '⚔️'), transparent: true, depthTest: false, depthWrite: false })
      );
      roleIconSprite.scale.set(0.32, 0.32, 1);
      roleIconSprite.position.set(-barW * 0.5 - 0.20, hpHeight, 0.06);
      roleIconSprite.renderOrder = 25;
      root.add(roleIconSprite);
    }

    if (isBoss && !isMiniBoss) {
      const nameTex = getOfficeEnemyNameplateTexture(THREE, officeSpec, true);
      if (nameTex) {
        const nameSprite = new THREE.Sprite(
          new THREE.SpriteMaterial({ map: nameTex, transparent: true, depthTest: false, depthWrite: false })
        );
        nameSprite.scale.set(1.80, 0.42, 1);
        nameSprite.position.set(0, hpHeight + 0.36, 0.07);
        nameSprite.renderOrder = 26;
        root.add(nameSprite);
      }
    }

    instanceData.modelHolder.rotation.y = 0.78;
    enemiesGroup.add(root);
    if (isBoss && !isMiniBoss) {
      spawnShockwaveRing(root.position, 0xfacc15, 2.0);
      triggerChronicleStoryBanner('boss_intro', stage, { name: `👑 거대 대검 군주 등장!`, officeSpec });
    }

    const laneOffset = (((activeEnemies.length + monsterSpawnCounter) % 5) - 2) * 0.26;

    Object.assign(instanceData, {
      archetype: officeSpec.id,
      officeId: officeSpec.id,
      officeNum: officeSpec.num,
      callout: isBoss ? officeSpec.callout : (officeSpec.minionCallout || officeSpec.callout),
      bracketIdx: spec.bracket,
      inBracketIdx,
      lootSpec: officeSpec.loot || spec.loot,
      isMinion: !isBoss,
      bossAuraMesh,
      name: isBoss
        ? `👑 [BOSS ${officeSpec.num}] ${officeSpec.nameKr} (${officeSpec.nameEn})`
        : `${officeSpec.minionIcon || '👾'} ${officeSpec.minionNameKr || officeSpec.nameKr} (${officeSpec.nameKr} 졸개)`,
      isBoss,
      mesh: root,
      hpBarMesh,
      roleIconSprite,
      telegraphRing,
      zoneIdx: spawnPt.zone ?? 0,
      waypointIdx: 0,
      laneOffset,
      shoutCooldown: 4.5 + Math.random() * 3.0,
      pendingIncomingDmg: 0,
      markedTimer: 0,
      hp: maxHp,
      maxHp,
      shieldHp: maxShieldHp,
      maxShieldHp,
      armor,
      speed: spd,
      atk,
      attackRange: isBoss ? 1.35 : roleSpec.attackRange,
      atkCooldown: 1.25,
      healTimer: roleSpec.healInterval || 0,
      bossAoETimer: isBoss ? 2.4 : 0,
      phase2Triggered: false,
      slowTimer: 0,
      stunTimer: 0,
      hitFlashTimer: 0,
      hitSquash: 0,
      stridePhase: Math.random() * Math.PI * 2,
      attackWindup: 0,
      dyingTimer: -1,
      knockVx: 0,
      knockVy: 0,
    });
    activeEnemies.push(instanceData);
  }

  function disposeEnemy(e) {
    if (!e) return;
    e.disposed = true;
    if (e.animFsm && e.animFsm.mixer) {
      e.animFsm.mixer.stopAllAction();
      if (e.clonedRoot) e.animFsm.mixer.uncacheRoot(e.clonedRoot);
    }
    if (e.mesh) {
      enemiesGroup.remove(e.mesh);
      e.mesh.traverse((node) => {
        if (node.geometry && !node.userData?.sharedGeo && typeof node.geometry.dispose === 'function') {
          node.geometry.dispose();
        }
        if (node.isSprite && node.material && typeof node.material.dispose === 'function') {
          node.material.dispose();
        }
      });
    }
    if (e.hpBarMesh && e.hpBarMesh.material) e.hpBarMesh.material.dispose();
    if (e.telegraphRing && e.telegraphRing.material) e.telegraphRing.material.dispose();
    if (e.bodyMats) {
      for (let i = 0; i < e.bodyMats.length; i++) {
        if (e.bodyMats[i] && typeof e.bodyMats[i].dispose === 'function') e.bodyMats[i].dispose();
      }
    }
    if (e.ownedPropMats) {
      for (let i = 0; i < e.ownedPropMats.length; i++) {
        if (e.ownedPropMats[i] && typeof e.ownedPropMats[i].dispose === 'function') e.ownedPropMats[i].dispose();
      }
    }
  }

  function disposeProjectileMesh(mesh) {
    if (!mesh) return;
    projectilesGroup.remove(mesh);
    mesh.traverse((node) => {
      if (node.geometry && !node.userData?.sharedGeo && typeof node.geometry.dispose === 'function') {
        node.geometry.dispose();
      }
      if (node.material && !node.userData?.sharedMat && typeof node.material.dispose === 'function') {
        node.material.dispose();
      }
    });
  }

  function clearAllEnemies() {
    while (activeEnemies.length > 0) disposeEnemy(activeEnemies.pop());
    while (activeProjectiles.length > 0) {
      const p = activeProjectiles.pop();
      disposeProjectileMesh(p.mesh);
    }
    while (activeEnemyProjectiles.length > 0) {
      const ep = activeEnemyProjectiles.pop();
      disposeProjectileMesh(ep.mesh);
    }
    while (activeBossTelegraphs.length > 0) {
      const bt = activeBossTelegraphs.pop();
      projectilesGroup.remove(bt.mesh);
      bt.mat?.dispose?.();
    }
    while (activeMeteors.length > 0) {
      const m = activeMeteors.pop();
      projectilesGroup.remove(m.mesh);
      if (m.coreMat) m.coreMat.dispose();
      if (m.rockMat) m.rockMat.dispose();
      if (m.haloMat) m.haloMat.dispose();
    }
    while (activeParticles.length > 0) {
      releasePooledVfxEntry(activeParticles.pop());
    }
    while (activeFloatTexts.length > 0) {
      const ft = activeFloatTexts.pop();
      if (ft && ft.sprite) {
        projectilesGroup.remove(ft.sprite);
        ft.sprite.material?.dispose?.();
      }
    }
    while (activeGoldCoins.length > 0) {
      const c = activeGoldCoins.pop();
      if (c && c.mesh) projectilesGroup.remove(c.mesh);
    }
    combatState.lockedTarget = null;
    combatState.manualMoveTarget = null;
  }

  let sharedCoinGeo = null;
  let sharedCoinMat = null;
  let sharedCoinRimGeo = null;
  let sharedCoinRimMat = null;
  function spawnDroppingGoldCoins(worldPos, count = 2, goldEach = 3) {
    if (!sharedCoinGeo) {
      sharedCoinGeo = new THREE.CylinderGeometry(0.21, 0.21, 0.065, 12);
      sharedCoinGeo.rotateX(Math.PI * 0.5);
      sharedCoinMat = new THREE.MeshLambertMaterial({ color: 0xfacc15, emissive: 0xca8a04, emissiveIntensity: 0.42 });
      sharedCoinRimGeo = new THREE.CylinderGeometry(0.13, 0.13, 0.075, 10);
      sharedCoinRimGeo.rotateX(Math.PI * 0.5);
      sharedCoinRimMat = new THREE.MeshBasicMaterial({ color: 0xfef08a, toneMapped: false });
    }
    const maxCap = Math.min(count, Math.max(0, 90 - activeGoldCoins.length));
    for (let i = 0; i < maxCap; i++) {
      const cg = new THREE.Group();
      const body = new THREE.Mesh(sharedCoinGeo, sharedCoinMat);
      body.userData.sharedGeo = true;
      body.userData.sharedMat = true;
      const rim = new THREE.Mesh(sharedCoinRimGeo, sharedCoinRimMat);
      rim.userData.sharedGeo = true;
      rim.userData.sharedMat = true;
      cg.add(body, rim);
      const scatterAng = Math.random() * Math.PI * 2;
      const scatterR = 0.28 + Math.random() * 0.72;
      cg.position.set(
        worldPos.x + Math.cos(scatterAng) * scatterR * 0.4,
        worldPos.y + Math.sin(scatterAng) * scatterR * 0.4,
        0.18
      );
      projectilesGroup.add(cg);
      activeGoldCoins.push({
        mesh: cg,
        targetX: worldPos.x + Math.cos(scatterAng) * scatterR,
        targetY: worldPos.y + Math.sin(scatterAng) * scatterR * 0.7,
        hopTimer: 0,
        hopDur: 0.36 + Math.random() * 0.16,
        restTimer: 1.8 + Math.random() * 1.4,
        magnetized: false,
        goldVal: goldEach,
      });
    }
  }

  // ===========================================================================
  // 7. TTK Combat Damage (Armor, Front Shield Break, Boss Cap & Phase 2 Enrage)
  // ===========================================================================
  function damageEnemy(idx, rawDmg, isCrit = false, slowSec = 0, stunSec = 0, knockbackForce = 0.55, armorPen = 0.0, sourceKey = 'hero', extraFlags = null) {
    const e = activeEnemies[idx];
    if (!e || e.dyingTimer >= 0) return;

    // Frost Lv.3+ Brittle (+20%), Ballista Lv.5 Mark (+15%), Arc vs Ranger/Shaman (+35%) & Frozen Shatter (+25%)
    const brittleMult = (e.brittleTimer || 0) > 0 ? 1.20 : 1.0;
    const markMult = (e.markedTimer || 0) > 0 ? 1.15 : 1.0;
    let roleCounterMult = 1.0;
    if (sourceKey === 'arc') {
      if (e.roleKey === 'arcane_ranger' || e.roleKey === 'support_shaman') roleCounterMult *= 1.35;
      if (extraFlags?.arcShatter && (e.slowTimer || 0) > 0) roleCounterMult *= 1.25;
    }

    // 1. Armor Mitigation Formula
    const effectiveArmor = Math.max(0, (e.armor || 0) * (1.0 - Math.min(1.0, armorPen)));
    const armorMitigation = 100 / (100 + effectiveArmor * 6.5);
    let finalDmg = Math.max(2, Math.round(rawDmg * brittleMult * markMult * roleCounterMult * armorMitigation));

    // 2. Boss Single-Hit Damage Cap (guarantees 25~45 hits multi-phase boss battle)
    if (e.isBoss) {
      finalDmg = Math.min(finalDmg, Math.max(8, Math.round(e.maxHp * 0.042)));
    }

    // 3. Front Shield Absorption & Guard Break (Cannon deals 1.65x bonus shield-breaker damage!)
    let shieldAbsorbed = false;
    if (e.shieldHp > 0) {
      shieldAbsorbed = true;
      const shieldMult = sourceKey === 'cannon' ? 1.65 : 0.85;
      const shDmg = Math.max(1, Math.round(finalDmg * shieldMult));
      if (e.shieldHp >= shDmg) {
        e.shieldHp -= shDmg;
        finalDmg = 0;
      } else {
        const overflow = shDmg - e.shieldHp;
        e.shieldHp = 0;
        finalDmg = overflow;
        triggerCameraShake(0.14);
        spawnFloatText('🛡️ 방패 파괴!! (BREAK!)', e.mesh.position, '#38bdf8', 1.15);
        spawnShockwaveRing(e.mesh.position, 0x38bdf8, 1.55);
        if (e.shieldMesh) e.shieldMesh.visible = false;
        e.stunTimer = Math.max(e.stunTimer, 0.85);
        setEnemyAnimState(e, 'HIT', 0.06);
      }
      if (e.hpBarMesh) {
        setPillBarValues(
          e.hpBarMesh,
          e.hp / Math.max(1, e.maxHp),
          e.maxShieldHp > 0 ? e.shieldHp / e.maxShieldHp : 0,
          e.shieldHp > 0
        );
      }
    }

    e.hp = Math.max(0, e.hp - finalDmg);
    if (combatState.telemetry && finalDmg > 0) {
      combatState.telemetry.totalDamageDealt = (combatState.telemetry.totalDamageDealt || 0) + finalDmg;
      const bucket = combatState.telemetry.dmgBySource;
      if (bucket) bucket[sourceKey] = (bucket[sourceKey] || 0) + finalDmg;
    }
    e.hitFlashTimer = 0.16;
    e.hitSquash = e.roleKey === 'shield_tank' && e.shieldHp > 0 ? -0.10 : -0.26;
    if (slowSec > 0) e.slowTimer = Math.max(e.slowTimer, slowSec);
    if (extraFlags && extraFlags.brittleSec > 0) e.brittleTimer = Math.max(e.brittleTimer || 0, extraFlags.brittleSec);
    if (extraFlags && extraFlags.antiHealSec > 0) e.antiHealTimer = Math.max(e.antiHealTimer || 0, extraFlags.antiHealSec);
    if (extraFlags && extraFlags.markSec > 0) e.markedTimer = Math.max(e.markedTimer || 0, extraFlags.markSec);
    if (stunSec > 0 && !(e.roleKey === 'shield_tank' && e.shieldHp > 0)) {
      const effStun = e.isBoss ? stunSec * 0.5 : stunSec;
      e.stunTimer = Math.max(e.stunTimer, effStun);
    }

    const dxOut = e.mesh.position.x - stageGroup.position.x;
    const dyOut = e.mesh.position.y - stageGroup.position.y;
    const distOut = Math.hypot(dxOut, dyOut) || 1.0;
    const kbResist = (e.roleKey === 'shield_tank' && e.shieldHp > 0) ? 0.25 : 1.0;
    const kb = (e.isBoss ? knockbackForce * 0.28 : knockbackForce) * kbResist * (isCrit ? 1.25 : 1.0);
    e.knockVx = (dxOut / distOut) * kb;
    e.knockVy = (dyOut / distOut) * kb;

    if (e.hpBarMesh) {
      e.hpBarMesh.visible = true;
      setPillBarValues(
        e.hpBarMesh,
        e.hp / Math.max(1, e.maxHp),
        e.maxShieldHp > 0 ? e.shieldHp / e.maxShieldHp : 0,
        e.shieldHp > 0
      );
    }

    if (shieldAbsorbed && finalDmg === 0) {
      if (e.isBoss) spawnFloatText(`🛡️ 막음`, e.mesh.position, '#38bdf8', 0.82);
    } else if (e.isBoss && isCrit) {
      spawnFloatText(`💥 -${finalDmg}!`, e.mesh.position, '#facc15', 0.98);
      spawnShockwaveRing(e.mesh.position, 0xbae6fd, 0.72);
    } else if (isCrit && finalDmg > 0) {
      spawnShockwaveRing(e.mesh.position, 0xe0f2fe, 0.65);
    }
    spawnParticleBurst(e.mesh.position, shieldAbsorbed ? 0x38bdf8 : (isCrit ? 0xe0f2fe : 0xfca5a5), isCrit ? 4 : 2, 0.85);

    // 4. Boss Phase 2 Enrage at <=50% HP
    if (e.isBoss && !e.phase2Triggered && e.hp <= e.maxHp * 0.50 && e.hp > 0) {
      e.phase2Triggered = true;
      e.enrageRoarTimer = 1.10;
      e.speed *= 1.22;
      e.atk = Math.round(e.atk * 1.26);
      e.shieldHp = Math.round(e.maxHp * 0.22);
      e.maxShieldHp = e.shieldHp;
      if (e.hpBarMesh) {
        setPillBarValues(e.hpBarMesh, e.hp / Math.max(1, e.maxHp), 1.0, true);
      }
      if (e.shieldMesh) e.shieldMesh.visible = true;
      triggerCameraShake(0.26);
      spawnShockwaveRing(e.mesh.position, 0xf43f5e, 2.8);
      spawnParticleBurst(e.mesh.position, 0xf97316, 14, 1.5);
      spawnFloatText('🔥 Phase 2 광폭화!', e.mesh.position, '#f43f5e', 1.25);
      triggerChronicleStoryBanner('boss_phase2', combatState.wave, e);
    }

    if (e.hp <= 0) {
      const luckMult = combatState.luckBuffTimer > 0 ? 2 : 1;
      const synInfo = computeActiveOfficeSynergy();
      let trashBonusMult = 1.0;
      for (let bi = 0; bi < desktopIconBarricades.length; bi++) {
        const b = desktopIconBarricades[bi];
        if (!b.destroyed && b.kind === 'trash' && Math.hypot(e.mesh.position.x - b.wx, e.mesh.position.y - b.wy) <= 2.35) {
          trashBonusMult = 1.15;
          break;
        }
      }
      const smiteBonus = extraFlags && extraFlags.fromSmite ? 2 : 0;
      const baseGold = e.isBoss ? 48 : (4 + Math.min(6, combatState.wave));
      const goldReward = Math.round(baseGold * luckMult * trashBonusMult) + (synInfo.goldBonus || 0) + smiteBonus;
      const xpReward = e.isBoss ? 80 : 12;
      const coreDrop = (e.isBoss ? 3 : 1) * luckMult;
      const lootSpec = e.lootSpec || { name: '침입자 마력 핵', icon: '💎', tier: 'Common' };

      const coinDrops = e.isBoss ? 8 : 2;
      spawnDroppingGoldCoins(e.mesh.position, coinDrops, Math.max(1, Math.round(goldReward / coinDrops)));
      rpgState.gold = (rpgState.gold || 0) + goldReward;
      e.pendingIncomingDmg = 0;
      if (e.isBoss) {
        spawnFloatText(`+${goldReward} 🪙`, e.mesh.position, '#fde047', 1.12);
      }
      spawnShockwaveRing(e.mesh.position, e.isBoss ? 0xfacc15 : 0xbae6fd, e.isBoss ? 1.9 : 0.95);
      addInCombatPetXp(xpReward);

      if (typeof window.emitPpongSync === 'function') {
        window.emitPpongSync({
          type: 'enemy_defeated',
          archetype: e.archetype,
          isBoss: e.isBoss,
          goldReward,
          xpReward,
          coreDrop,
          lootName: lootSpec.name,
          lootIcon: lootSpec.icon,
          lootTier: lootSpec.tier,
        });
      }

      if (combatState.telemetry && combatState.telemetry.killsBySource) {
        combatState.telemetry.killsBySource[sourceKey] = (combatState.telemetry.killsBySource[sourceKey] || 0) + 1;
      }
      if (combatState.lockedTarget === e) combatState.lockedTarget = null;
      e.dyingTimer = 0.78;
      e.pendingAttackHit = false;
      setEnemyAnimState(e, 'DEATH', 0.08);
    }
  }

  function checkWaveOrSkirmishVictory() {
    const aliveCount = activeEnemies.filter((en) => en.dyingTimer < 0).length;
    if (combatState.enemiesToSpawn <= 0 && aliveCount === 0) {
      if (combatState.mode === 'SKIRMISH') finishSkirmishVictory();
      else if (combatState.mode === 'WAVE_DEFENSE') finishWaveDefense(true);
    }
  }

  // ===========================================================================
  // 8. Weapon, Turret & Enemy Projectiles (Cached Shared Materials)
  // ===========================================================================
  let projMatPool = null;

  function getProjMatPool() {
    if (projMatPool) return projMatPool;
    projMatPool = {
      arrowShaft: makeDefenseSatinMetalMat({ color: 0xfde047, emissive: 0xca8a04, emissiveIntensity: 0.45 }),
      arrowHead: makeDefenseCrystalMat({ color: 0x4ade80, emissive: 0x22c55e, emissiveIntensity: 0.85, opacity: 0.96 }),
      arrowFeather: makeSoftVinylMat({ color: 0xffffff, sssColor: 0xe0f2fe, rimColor: 0xbae6fd }),
      frostCore: makeDefenseCrystalMat({ color: 0x7dd3fc, emissive: 0x0ea5e9, emissiveIntensity: 0.72, opacity: 0.92 }),
      frostHalo: makeAdditiveHaloMat(0x38bdf8, 0.56, 1.9),
      plasmaCore: makeDefenseCrystalMat({ color: 0xfb923c, emissive: 0xea580c, emissiveIntensity: 0.85, opacity: 0.95 }),
      plasmaHalo: makeAdditiveHaloMat(0xf97316, 0.62, 1.8),
      cannonCore: makeDefenseSatinMetalMat({ color: 0x334155, roughness: 0.34, metalness: 0.68, emissive: 0xf97316, emissiveIntensity: 0.45 }),
      cannonHalo: makeAdditiveHaloMat(0xf97316, 0.58, 2.0),
      bulletCore: new THREE.MeshStandardMaterial({ color: 0xfda4af, emissive: 0xf43f5e, emissiveIntensity: 1.15, roughness: 0.22, metalness: 0.3 }),
      starComet: makeDefenseCrystalMat({ color: 0xfde047, emissive: 0xf59e0b, emissiveIntensity: 0.85, opacity: 0.96 }),
      starCometHalo: makeAdditiveHaloMat(0xfef08a, 0.64, 1.7),
      enemyBoltCore: makeDefenseCrystalMat({ color: 0xd8b4fe, emissive: 0x9333ea, emissiveIntensity: 0.88, opacity: 0.95 }),
      enemyBoltHalo: makeAdditiveHaloMat(0xc084fc, 0.62, 1.8),
    };
    return projMatPool;
  }

  function makeSharedProjMesh(geo, mat, scale = 1.0) {
    const m = new THREE.Mesh(geo, mat);
    if (scale !== 1.0) m.scale.setScalar(scale);
    m.userData.sharedGeo = true;
    m.userData.sharedMat = true;
    return m;
  }

  function spawnOfficeTowerProjectile(startPos, targetEnemy, typeKey, level, dmg, isCrit, opts = {}) {
    const normType = normalizeTowerTypeKey(typeKey) || 'ballista';
    const matHelpers = { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat };
    const projObj = buildOfficeTowerProjectile3D(THREE, matHelpers, normType, level);
    projObj.position.copy(startPos);
    projObj.lookAt(targetEnemy.mesh.position.x, targetEnemy.mesh.position.y + 0.65, 0.14);
    projectilesGroup.add(projObj);

    targetEnemy.pendingIncomingDmg = Math.max(0, (targetEnemy.pendingIncomingDmg || 0)) + dmg * 0.75;
    activeProjectiles.push({
      isParabolicArrow: false,
      isExplosive: Boolean(opts.isExplosive),
      isFrostSplash: Boolean(opts.isFrostSplash),
      isCannon: normType === 'cannon',
      isShuttle: normType === 'arc',
      splashRadius: opts.splashRadius || 2.1,
      mesh: projObj,
      target: targetEnemy,
      lastX: targetEnemy.mesh.position.x,
      lastY: targetEnemy.mesh.position.y,
      speed: opts.speed || (normType === 'arc' ? 23.0 : (normType === 'ballista' ? 20.0 : (normType === 'frost' ? 13.5 : 15.0))),
      dmg,
      pendingContrib: dmg * 0.75,
      isCrit,
      slowSec: opts.slowSec || 0,
      stunSec: opts.stunSec || 0,
      knockback: opts.knockback || 0.45,
      armorPen: opts.armorPen || 0.25,
      sourceKey: normType,
      extraFlags: opts.extraFlags || null,
    });
  }

  function spawnBowArrowProjectile(startPos, targetEnemy, dmg, isCrit, armorPen = 0.20, sourceKey = 'hero') {
    const pm = getProjMatPool();
    const arrowGroup = new THREE.Group();
    arrowGroup.add(
      makeSharedProjMesh(SHARED_GEO.arrowShaft, pm.arrowShaft),
      makeSharedProjMesh(SHARED_GEO.arrowHead, pm.arrowHead),
      makeSharedProjMesh(SHARED_GEO.arrowFeather, pm.arrowFeather)
    );
    arrowGroup.position.copy(startPos);
    projectilesGroup.add(arrowGroup);

    const dist = Math.hypot(targetEnemy.mesh.position.x - startPos.x, targetEnemy.mesh.position.y - startPos.y);
    targetEnemy.pendingIncomingDmg = Math.max(0, (targetEnemy.pendingIncomingDmg || 0)) + dmg * 0.75;
    activeProjectiles.push({
      isParabolicArrow: true,
      mesh: arrowGroup,
      startPos: startPos.clone(),
      target: targetEnemy,
      lastX: targetEnemy.mesh.position.x,
      lastY: targetEnemy.mesh.position.y,
      elapsed: 0,
      duration: Math.max(0.20, Math.min(0.55, dist / 14.0)),
      arcHeight: Math.min(1.1, dist * 0.14),
      dmg,
      pendingContrib: dmg * 0.75,
      isCrit,
      slowSec: 0,
      knockback: WEAPON_SPECS.bow.knockback,
      armorPen,
      sourceKey,
    });
  }

  function spawnGunBulletProjectile(startPos, targetEnemy, dmg, isCrit, isExplosiveThirdShot = false, slowSec = 0, armorPen = 0.35, sourceKey = 'hero', splashRadius = 1.65, stunOverride = 0, extraFlags = null) {
    const pm = getProjMatPool();
    let projObj;
    if (sourceKey === 'cannon') {
      projObj = new THREE.Group();
      projObj.add(
        makeSharedProjMesh(SHARED_GEO.cannonShell, pm.cannonCore),
        makeSharedProjMesh(SHARED_GEO.cannonHalo, pm.cannonHalo)
      );
    } else if (slowSec > 0) {
      projObj = new THREE.Group();
      projObj.add(
        makeSharedProjMesh(SHARED_GEO.frostOrb, pm.frostCore),
        makeSharedProjMesh(SHARED_GEO.cannonHalo, pm.frostHalo, 0.85)
      );
    } else if (isExplosiveThirdShot) {
      projObj = new THREE.Group();
      projObj.add(
        makeSharedProjMesh(SHARED_GEO.plasmaOrb, pm.plasmaCore),
        makeSharedProjMesh(SHARED_GEO.cannonHalo, pm.plasmaHalo, 0.78)
      );
    } else {
      projObj = makeSharedProjMesh(SHARED_GEO.bulletTracer, pm.bulletCore);
    }
    projObj.position.copy(startPos);
    projObj.lookAt(targetEnemy.mesh.position.x, targetEnemy.mesh.position.y + 0.65, 0.12);
    projectilesGroup.add(projObj);

    targetEnemy.pendingIncomingDmg = Math.max(0, (targetEnemy.pendingIncomingDmg || 0)) + dmg * 0.75;
    activeProjectiles.push({
      isParabolicArrow: false,
      isExplosive: isExplosiveThirdShot,
      isFrostSplash: slowSec > 0,
      isCannon: sourceKey === 'cannon',
      splashRadius,
      mesh: projObj,
      target: targetEnemy,
      lastX: targetEnemy.mesh.position.x,
      lastY: targetEnemy.mesh.position.y,
      speed: slowSec > 0 ? 12.5 : (isExplosiveThirdShot ? 14.5 : 21.0),
      dmg,
      pendingContrib: dmg * 0.75,
      isCrit,
      slowSec,
      stunSec: stunOverride > 0 ? stunOverride : (isExplosiveThirdShot ? 0.45 : 0),
      knockback: WEAPON_SPECS.gun.knockback,
      armorPen,
      sourceKey,
      extraFlags,
    });
  }

  function spawnPartnerStarProjectile(startPos, targetEnemy, dmg) {
    const pm = getProjMatPool();
    const g = new THREE.Group();
    g.add(
      makeSharedProjMesh(SHARED_GEO.starComet, pm.starComet, 1.15),
      makeSharedProjMesh(SHARED_GEO.cannonHalo, pm.starCometHalo, 1.05)
    );
    g.position.copy(startPos);
    projectilesGroup.add(g);
    targetEnemy.pendingIncomingDmg = Math.max(0, (targetEnemy.pendingIncomingDmg || 0)) + dmg * 0.70;
    activeProjectiles.push({
      isParabolicArrow: false,
      isExplosive: false,
      isFrostSplash: false,
      isStar: true,
      mesh: g,
      target: targetEnemy,
      lastX: targetEnemy.mesh.position.x,
      lastY: targetEnemy.mesh.position.y,
      speed: 14.5,
      dmg,
      pendingContrib: dmg * 0.70,
      isCrit: Math.random() < (getTypingLevelInfo().critChance || 0.22),
      slowSec: 0.6,
      stunSec: 0,
      knockback: 0.42,
      armorPen: 0.25,
      sourceKey: 'partner',
    });
  }

  function spawnSniperBeamVFX(startPos, endPos) {
    const p1 = new THREE.Vector3(startPos.x, startPos.y + 0.55, 0.22);
    const p2 = new THREE.Vector3(endPos.x, endPos.y + 0.65, 0.22);
    spawnRibbonSegment(p1, p2, 0xe879f9, 0.42, 0.30, true);
    spawnParticleBurst(endPos, 0xf0abfc, 4, 1.0);
  }

  function spawnEnemyMagicProjectile(startPos, targetPos, targetType, dmg) {
    const pm = getProjMatPool();
    const g = new THREE.Group();
    g.add(
      makeSharedProjMesh(SHARED_GEO.enemyBolt, pm.enemyBoltCore),
      makeSharedProjMesh(SHARED_GEO.cannonHalo, pm.enemyBoltHalo, 0.85)
    );
    g.position.set(startPos.x, startPos.y + 0.85, 0.16);
    projectilesGroup.add(g);
    activeEnemyProjectiles.push({
      mesh: g,
      targetType,
      targetX: targetPos.x,
      targetY: targetPos.y + 0.5,
      speed: 7.5,
      dmg,
    });
  }

  // ===========================================================================
  // 9. Public Actions, Tactical Skills [Q/W/E] & Mode Transitions
  // ===========================================================================
  let sharedMeteorMats = null;
  function getSharedMeteorMats() {
    if (sharedMeteorMats) return sharedMeteorMats;
    const rockMat = new THREE.MeshStandardMaterial({
      color: 0x3b180e,
      emissive: 0xea580c,
      emissiveIntensity: 0.65,
      roughness: 0.58,
      metalness: 0.12,
    });
    rockMat.customProgramCacheKey = () => 'def_meteor_rock_v1';
    rockMat.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader.replace(
        '#include <common>',
        `#include <common>\nvarying vec3 vLocalPos;`
      ).replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>\nvLocalPos = position;`
      );
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <common>',
        `#include <common>\nvarying vec3 vLocalPos;`
      ).replace(
        '#include <tonemapping_fragment>',
        `float crack = smoothstep(0.55, 0.92, abs(sin(vLocalPos.x * 16.0 + vLocalPos.y * 13.0) * cos(vLocalPos.z * 15.0 - vLocalPos.y * 11.0)));
         gl_FragColor.rgb += vec3(1.15, 0.42, 0.08) * crack;
         #include <tonemapping_fragment>`
      );
    };
    const coreMat = new THREE.MeshBasicMaterial({ color: 0xfef08a, toneMapped: false });
    const haloMat = makeAdditiveHaloMat(0xf97316, 0.72, 1.85);
    sharedMeteorMats = { rockMat, coreMat, haloMat };
    return sharedMeteorMats;
  }

  function spawnMeteorBarrage(count = 4) {
    const { xMin, xMax, yMin, yMax, baseX, baseY } = getDesktopWorldBounds();
    const alive = activeEnemies.filter((en) => en.dyingTimer < 0);
    const mats = getSharedMeteorMats();
    for (let i = 0; i < count; i++) {
      const te = alive.length > 0 ? alive[i % alive.length] : null;
      let tx, ty;
      if (te) {
        const dxB = baseX - te.mesh.position.x;
        const dyB = baseY - te.mesh.position.y;
        const dB = Math.max(0.1, Math.hypot(dxB, dyB));
        const leadDist = (te.stunTimer > 0 ? 0 : (te.speed || 1.3)) * 0.55;
        const scatterA = i * 2.1;
        const scatterR = i >= alive.length ? 0.55 : 0.15;
        tx = THREE.MathUtils.clamp(te.mesh.position.x + (dxB / dB) * leadDist + Math.cos(scatterA) * scatterR, xMin + 0.8, xMax - 0.8);
        ty = THREE.MathUtils.clamp(te.mesh.position.y + (dyB / dB) * leadDist + Math.sin(scatterA) * scatterR, yMin + 0.6, yMax - 0.8);
      } else {
        tx = THREE.MathUtils.lerp(xMin * 0.3, xMax * 0.8, Math.random());
        ty = THREE.MathUtils.lerp(yMin * 0.4, yMax * 0.6, Math.random());
      }
      const mGroup = new THREE.Group();
      const rockMesh = makeSharedProjMesh(SHARED_GEO.meteorRock, mats.rockMat);
      const coreMesh = makeSharedProjMesh(SHARED_GEO.meteorCore, mats.coreMat);
      const haloMesh = makeSharedProjMesh(SHARED_GEO.meteorHalo, mats.haloMat);
      mGroup.add(rockMesh, coreMesh, haloMesh);
      mGroup.position.set(tx - 1.5, yMax + 1.2 + i * 0.72, 0.1);
      projectilesGroup.add(mGroup);
      activeMeteors.push({ mesh: mGroup, sharedMats: true, targetX: tx, targetY: ty, speed: 10.4, trailCd: 0.02 });
    }
  }

  function syncStatsFromRpgState() {
    const tInfo = getTypingLevelInfo();
    const lv = Math.max(1, tInfo.level || rpgState.petLevel || 1);
    rpgState.petLevel = lv;
    const enh = Math.max(0, rpgState.weaponEnhance || 0);
    const tier = enh >= 10 ? 4 : enh >= 7 ? 3 : enh >= 3 ? 2 : 1;
    rpgState.weaponTier = tier;

    const wepSpec = WEAPON_SPECS[rpgState.equippedWeapon] || WEAPON_SPECS.fist;
    const baseWep = 6 + tier * 4;
    const feverMult = tInfo.feverActive ? 1.12 : 1.0;
    combatState.heroAtk = Math.round((10 + 4 * lv + baseWep * (1 + 0.13 * enh)) * wepSpec.atkMult * tInfo.atkMult * feverMult);
    combatState.heroMaxHp = Math.round(240 + 55 * lv + enh * 25 + (rpgState.turrets.barricade || 0) * 140);
    combatState.partnerAtk = Math.round(combatState.heroAtk * 0.78);
    combatState.partnerMaxHp = Math.round(combatState.heroMaxHp * 0.85 + Math.max(0, lv - 1) * 35);
    combatState.baseMaxHp = Math.round(750 + 85 * lv + (rpgState.turrets.barricade || 0) * 260);

    const levelApsBonus = (lv - 1) * 0.025 + enh * 0.015;
    combatState.heroAps = (0.95 + Math.min(0.65, levelApsBonus)) * wepSpec.apsMult * (tInfo.cpmHasteMult || 1.0);

    if (combatState.mode !== 'PEACE') {
      rebuildHeroWeapon();
      refreshTurretMeshesVisibility();
    }
    if (combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE') {
      const wepType = rpgState.equippedWeapon || 'fist';
      if (heroRightHandGroup) heroRightHandGroup.visible = true;
      if (heroLeftHandGroup) heroLeftHandGroup.visible = (wepType === 'fist' || wepType === 'bow');
      if (heroBackQuiverGroup) heroBackQuiverGroup.visible = (wepType === 'bow');
    }
  }

  function setWeaponType(wepKey) {
    if (!WEAPON_SPECS[wepKey]) return false;
    const unlocked = Array.isArray(rpgState.unlockedWeapons) && rpgState.unlockedWeapons.length > 0
      ? rpgState.unlockedWeapons
      : ['fist'];
    if (!unlocked.includes(wepKey)) {
      showLiveCoachingToast(`🔒 [${WEAPON_SPECS[wepKey].name}] 미해금! 적 처치 또는 사령부에서 해금하세요.`);
      return false;
    }
    rpgState.equippedWeapon = wepKey;
    syncStatsFromRpgState();
    spawnFloatText(`⚔️ 무장: ${WEAPON_SPECS[wepKey].name}`, stageGroup.position, '#fde047', 1.1);
    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({ type: 'weapon_equipped', weapon: wepKey });
    }
    updateTacticalHudVisibility(combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE');
    return true;
  }

  function tryUseBattleQuickItem(itemKey) {
    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return false;
    const cnt = parseInt((rpgState.consumables && rpgState.consumables[itemKey]) || 0, 10);
    if (cnt <= 0) {
      showLiveCoachingToast('⚠️ 보유한 비약/포션이 없습니다! 사령부 가방에서 연성하세요.');
      return false;
    }
    rpgState.consumables[itemKey] = Math.max(0, cnt - 1);
    useConsumableItem(itemKey);
    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({ type: 'consumable_used_in_js', itemKey });
    }
    updateTacticalHudVisibility(true);
    return true;
  }

  function retreatFromDefense() {
    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return false;
    stopCombatAndDefense();
    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({ type: 'defeat_action', action: 'close', wave: combatState.wave || 1 });
    }
    return true;
  }

  function triggerTacticalSkill(skillKey) {
    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return false;
    const key = String(skillKey || '').toUpperCase();
    const heroPos = stageGroup.position.clone();
    const tInfo = getTypingLevelInfo();
    const cdMult = tInfo.skillCdMult || 1.0;

    if (key === 'Q') {
      if (combatState.skillCdQ > 0) return false;
      combatState.skillCdQ = Number((18.0 * cdMult).toFixed(1));
      if (combatState.telemetry?.skillsUsed) combatState.telemetry.skillsUsed.Q += 1;
      const count = combatState.overdriveTimer > 0 ? 5 : 4;
      spawnFloatText(`☄️ 합동 유성우 폭격 (${count}발)!!`, heroPos, '#f97316', 1.25);
      spawnMeteorBarrage(count);
      // Dual-Hero Synergy [Q]: Partner launches 3 Star-Comets!
      if (partnerStageGroup?.visible && combatState.partnerHp > 0 && activeEnemies.length > 0) {
        const alive = activeEnemies.filter((en) => en.dyingTimer < 0);
        for (let k = 0; k < Math.min(3, alive.length); k++) {
          spawnPartnerStarProjectile(partnerStageGroup.position.clone(), alive[k % alive.length], combatState.partnerAtk * 1.45);
        }
        spawnShockwaveRing(partnerStageGroup.position, 0xfde047, 1.5);
      }
      updateTacticalHudVisibility(true);
      return true;
    }

    if (key === 'W') {
      if (combatState.skillCdW > 0) return false;
      combatState.skillCdW = Number((15.0 * cdMult).toFixed(1));
      if (combatState.telemetry?.skillsUsed) combatState.telemetry.skillsUsed.W += 1;
      combatState.shieldBuffTimer = Math.max(combatState.shieldBuffTimer, 5.5);
      const healBase = Math.round(combatState.baseMaxHp * 0.15);
      combatState.baseHp = Math.min(combatState.baseMaxHp, combatState.baseHp + healBase);
      combatState.heroHp = Math.min(combatState.heroMaxHp, combatState.heroHp + 90);
      if (partnerStageGroup?.visible && combatState.partnerHp > 0) {
        combatState.partnerHp = Math.min(combatState.partnerMaxHp, combatState.partnerHp + 120);
        spawnShockwaveRing(partnerStageGroup.position, 0x4ade80, 2.2);
        spawnFloatText(`🌟 ${PARTNER_NAME_KR} 별빛 개화 +120HP!`, partnerStageGroup.position, '#4ade80', 1.05);
      }
      if (towerHpBar) setPillBarValues(towerHpBar, combatState.baseHp / Math.max(1, combatState.baseMaxHp));
      spawnShockwaveRing(defenseTowerGroup.position, 0x38bdf8, 2.5);
      spawnFloatText(`🛡️ 성소 절대방어막 + 수리 +${healBase}!`, defenseTowerGroup.position, '#38bdf8', 1.15);
      updateTacticalHudVisibility(true);
      return true;
    }

    if (key === 'E') {
      if (combatState.skillCdE > 0) return false;
      combatState.skillCdE = Number((22.0 * cdMult).toFixed(1));
      if (combatState.telemetry?.skillsUsed) combatState.telemetry.skillsUsed.E += 1;
      combatState.overdriveTimer = 10.0;
      spawnShockwaveRing(heroPos, 0xfacc15, 2.4);
      spawnFloatText('🔥 합동 거대화 싱크로 오버드라이브!!', heroPos, '#facc15', 1.3);
      if (typeof playAnimation === 'function') playAnimation('HappySpin', { emotion: 'proud' });
      if (partnerStageGroup?.visible && typeof playPartnerAnimation === 'function') playPartnerAnimation('HappySpin');
      updateTacticalHudVisibility(true);
      return true;
    }
    return false;
  }

  function enterDefenseArenaSetup(stageNum) {
    ensureDefenseDomOverlays();
    ensureDefenseTowerBuilt();
    ensureBuildPadsInitialized();
    hideBuildPadPopover();
    hideDefenseDefeatReport();
    rebuildHeroWeapon();
    const { spec: _enterSpec } = getStageBracketInfo(stageNum);
    preloadBracketEnemyAssets(_enterSpec.bracket);
    combatState.wave = stageNum;
    applyDefenseCameraMode(true);
    if (typeof setHeroAnimTimeScale === 'function') setHeroAnimTimeScale(0.88);

    const { baseX, baseY } = getDesktopWorldBounds();
    if (hemiLight) hemiLight.intensity = 1.18;
    if (keyLight) keyLight.intensity = 1.62;
    if (backRimLight) backRimLight.intensity = 0.46;
    if (fillLight) fillLight.intensity = 0.84;
    defenseTowerGroup.position.set(baseX, baseY, -0.10);
    defenseTowerGroup.scale.setScalar(0.86);
    defenseTowerGroup.visible = true;
    padTowersGroup.visible = true;
    towerShowcaseGroup.visible = false;
    stageGroup.visible = true;
    desktopIconMazeGroup.visible = true;
    ensureDesktopIconMazeBuilt();
    restoreAllDesktopIconBarricades();
    refreshTurretMeshesVisibility();
    heroCombatShadow.visible = true;
    heroCombatShadow.scale.setScalar(0.42);
    ensureHeroRoyalGearVisible(true);

    combatState.heroHp = combatState.heroMaxHp;
    combatState.heroReviveTimer = 0;
    combatState.partnerHp = combatState.partnerMaxHp;
    combatState.partnerReviveTimer = 0;
    combatState.partnerCooldown = 0.4;
    combatState.partnerNovaCd = 3.5;
    combatState.baseHp = combatState.baseMaxHp;
    combatState.overdriveTimer = 0;
    combatState.pendingAttack = null;
    combatState.slashAnimTimer = 0;
    combatState.skillCdQ = 0;
    combatState.skillCdW = 0;
    combatState.skillCdE = 0;
    combatState.telemetry = {
      waveStartMs: Date.now(),
      totalDamageDealt: 0,
      dmgBySource: { hero: 0, partner: 0, ballista: 0, cannon: 0, frost: 0, arc: 0, sniper: 0, skill: 0 },
      killsBySource: { hero: 0, partner: 0, ballista: 0, cannon: 0, frost: 0, arc: 0, sniper: 0, skill: 0 },
      damageTakenBySource: { vanguard: 0, shield_tank: 0, arcane_ranger: 0, support_shaman: 0, boss: 0 },
      baseDmgTaken: 0,
      baseBreaches: [],
      skillsUsed: { Q: 0, W: 0, E: 0 },
      tipsShown: {},
    };
    if (towerHpBar) setPillBarValues(towerHpBar, 1.0);

    characterPivot.position.set(0, 0, 0);
    stageGroup.position.set(baseX - 1.55, baseY + 1.05, 0.0);
    stageGroup.scale.setScalar(0.52);
    combatState.manualMoveTarget = null;
    if (typeof setStageYawOverride === 'function') setStageYawOverride(-0.85);

    if (typeof ensurePartnerRigReady === 'function') ensurePartnerRigReady();
    if (partnerStageGroup && rpgState.dualHeroEnabled !== false) {
      if (partnerPivot) partnerPivot.position.set(0, 0, 0);
      partnerStageGroup.position.set(baseX - 0.85, baseY + 1.85, 0.0);
      partnerStageGroup.rotation.set(0, -0.72, 0);
      partnerStageGroup.scale.setScalar(0.42);
      partnerStageGroup.visible = true;
      partnerCombatShadow.visible = true;
      partnerCombatShadow.position.set(baseX - 0.85, baseY + 1.85, 0.0);
      partnerCombatShadow.scale.setScalar(0.40);
      if (partnerStaffOrb) partnerStaffOrb.visible = true;
      if (partnerAuraRing) partnerAuraRing.visible = true;
    }

    const wepType = rpgState.equippedWeapon || 'fist';
    heroRightHandGroup.visible = true;
    heroLeftHandGroup.visible = (wepType === 'fist' || wepType === 'bow');
    heroBackQuiverGroup.visible = (wepType === 'bow');
    heroRightHandGroup.scale.setScalar(0.46);
    heroLeftHandGroup.scale.setScalar(0.46);
    heroBackQuiverGroup.scale.setScalar(0.46);
    updateTacticalHudVisibility(true);
  }

  function restorePeaceModeSetup() {
    combatState.mode = 'PEACE';
    combatState.overdriveTimer = 0;
    applyDefenseCameraMode(false);
    if (hemiLight) hemiLight.intensity = 1.35;
    if (keyLight) keyLight.intensity = 1.45;
    if (backRimLight) backRimLight.intensity = 0.52;
    if (fillLight) fillLight.intensity = 0.68;
    if (typeof setHeroAnimTimeScale === 'function') setHeroAnimTimeScale(1.0);
    if (typeof setStageYawOverride === 'function') setStageYawOverride(null);

    defenseTowerGroup.visible = false;
    padTowersGroup.visible = false;
    towerShowcaseGroup.visible = false;
    stageGroup.visible = true;
    desktopIconMazeGroup.visible = false;
    hideBuildPadPopover();
    if (towerShieldDomeMesh) towerShieldDomeMesh.visible = false;
    heroCombatShadow.visible = false;
    partnerCombatShadow.visible = false;
    if (synchroBeamMesh) synchroBeamMesh.visible = false;
    if (partnerStaffOrb) partnerStaffOrb.visible = false;
    if (partnerAuraRing) partnerAuraRing.visible = false;
    if (partnerStageGroup) {
      partnerStageGroup.visible = false;
      partnerStageGroup.position.set(0, 0, 0);
      partnerStageGroup.rotation.set(0, 0, 0);
      partnerStageGroup.scale.setScalar(1.0);
    }
    heroRightHandGroup.visible = false;
    heroLeftHandGroup.visible = false;
    heroBackQuiverGroup.visible = false;
    ensureHeroRoyalGearVisible(false);
    combatState.manualMoveTarget = null;
    combatState.manualPointerDown = false;
    slashArcMesh.visible = false;
    whirlwindMesh.visible = false;
    excavationGroup.visible = false;

    characterPivot.position.set(0, 0, 0);
    stageGroup.position.set(0, 0, 0);
    stageGroup.rotation.set(0, 0, 0);
    stageGroup.scale.setScalar(1.0);
    hideDefenseStoryBanner();
    updateTacticalHudVisibility(false);
  }

  let combatSessionSeq = 0;

  function hideDefenseStoryBanner() {
    if (storyBannerTimer) {
      clearTimeout(storyBannerTimer);
      storyBannerTimer = null;
    }
    if (typeof document !== 'undefined') {
      const banner = document.getElementById('defense-story-banner');
      if (banner) {
        banner.classList.remove('visible');
        banner.style.opacity = '0';
      }
    }
  }

  function prepareDefenseArena() {
    combatSessionSeq += 1;
    clearAllEnemies();
    combatState.mode = 'PREPARING';
    combatState.enemiesToSpawn = 0;
    combatState.lockedTarget = null;
    combatState.hudThrottleTimer = 0;
    hideDefenseStoryBanner();
    if (typeof document !== 'undefined') {
      const badge = document.getElementById('status-badge');
      if (badge) {
        badge.className = '';
        badge.style.opacity = '0';
      }
    }
    const w = Math.max(1, rpgState.highestWave || 1);
    const { spec } = getStageBracketInfo(w);
    preloadBracketEnemyAssets(spec.bracket);
    return true;
  }

  function startSkirmish() {
    combatSessionSeq += 1;
    hideDefenseDefeatReport();
    hideBuildPadPopover();
    clearAllEnemies();
    combatState.bossSpawnedThisWave = false;
    syncStatsFromRpgState();
    const stageNum = Math.max(1, rpgState.highestWave || 1);
    combatState.mode = 'SKIRMISH';
    enterDefenseArenaSetup(stageNum);

    combatState.spawnQueue = buildTacticalSpawnQueue(stageNum, 10);
    combatState.enemiesToSpawn = combatState.spawnQueue.length;
    combatState.spawnTimer = 0.65;
    triggerChronicleStoryBanner('intro', stageNum);

    if (combatState.spawnQueue.length > 0) {
      const first = combatState.spawnQueue.shift();
      combatState.enemiesToSpawn = combatState.spawnQueue.length;
      spawnDesktopStageEnemy(stageNum, first.zoneIdx, first.isBoss, first.roleKey, first.officeId);
    }

    if (typeof triggerEmotionEmote === 'function') triggerEmotionEmote('excited');
    updateMiniHudBadge(true);
    return true;
  }

  function buildTacticalSpawnQueue(waveNum, totalCount) {
    const q = [];
    const waveBossSpec = pickWaveBossOfficeSpec(waveNum);
    const bossIndex = Math.max(4, totalCount - 2);
    const miniBoss1 = Math.floor(totalCount * 0.35);
    const miniBoss2 = Math.floor(totalCount * 0.70);
    const minionRosterPool = SECRET_OFFICE_ENEMY_ROSTER.map((x) => x.id);
    for (let i = 0; i < totalCount; i++) {
      const squadIdx = Math.floor(i / 6);
      const zone = (waveNum + squadIdx) % 4;
      const isFinalBoss = (i === bossIndex);
      const isMiniBoss = !isFinalBoss && (i === miniBoss1 || i === miniBoss2);
      const isBoss = isFinalBoss || isMiniBoss;
      const officeId = isBoss
        ? waveBossSpec.id
        : (i % 2 === 0 ? waveBossSpec.id : minionRosterPool[(waveNum + i) % minionRosterPool.length]);
      const officeEntry = SECRET_OFFICE_ENEMY_ROSTER.find((x) => x.id === officeId) || waveBossSpec;
      const role = isBoss ? 'boss' : officeEntry.roleKey;
      // Rapid continuous crimson river of Kingshot soldiers
      const gap = isFinalBoss ? 0.65 : (0.075 + (i % 3) * 0.015);
      q.push({
        zone,
        zoneIdx: zone,
        isBoss,
        isMiniBoss,
        role,
        roleKey: role,
        officeId,
        delay: gap,
        delayAfter: gap,
      });
    }
    return q;
  }

  function startWaveDefense(waveNumber = 1) {
    combatSessionSeq += 1;
    hideDefenseDefeatReport();
    hideBuildPadPopover();
    clearAllEnemies();
    combatState.bossSpawnedThisWave = false;
    combatState.smiteComboCount = 0;
    combatState.smiteComboTimer = 0;
    syncStatsFromRpgState();
    const w = Math.max(1, parseInt(waveNumber, 10) || 1);
    const tInfo = getTypingLevelInfo();
    if (tInfo.waveStartGoldBonus > 0) {
      rpgState.gold = (rpgState.gold || 0) + tInfo.waveStartGoldBonus;
    }
    // Guarantee minimum starter coins so player can always build 1~2 Crossbow towers immediately
    if ((rpgState.gold || 0) < 45) rpgState.gold = 45;
    combatState.mode = 'WAVE_DEFENSE';
    combatState.isShowcaseMode = false;
    enterDefenseArenaSetup(w);

    const totalCount = 56 + (w - 1) * 12;
    combatState.waveTotalCount = totalCount;
    combatState.spawnQueue = buildTacticalSpawnQueue(w, totalCount);
    combatState.enemiesToSpawn = combatState.spawnQueue.length;
    combatState.spawnTimer = 0.25;
    combatState.bentoCooldown = 0;
    combatState.heroInvulnTimer = 0;
    combatState.partnerInvulnTimer = 0;

    triggerChronicleStoryBanner('intro', w);

    // Pre-spawn initial 20 crimson front-runners in a 3-abreast marching column down upper-to-mid road!
    const preSpawn = Math.min(20, combatState.spawnQueue.length);
    for (let k = 0; k < preSpawn; k++) {
      const first = combatState.spawnQueue.shift();
      combatState.enemiesToSpawn = combatState.spawnQueue.length;
      spawnDesktopStageEnemy(w, first.zoneIdx, first.isBoss, first.roleKey, first.officeId, first.isMiniBoss);
      const spawned = activeEnemies[activeEnemies.length - 1];
      if (spawned && spawned.mesh) {
        const { xMin, yMin, width, height } = getDesktopWorldBounds();
        const wps = dynamicCorridorWaypoints || MAZE_CORRIDOR_WAYPOINTS;
        const progressIdx = Math.min(wps.length - 2, Math.floor(k / 5));
        const subT = ((k % 5) / 5) * 0.85;
        const pA = wps[progressIdx] || wps[0];
        const pB = wps[Math.min(wps.length - 1, progressIdx + 1)] || pA;
        const nx = pA.nx + (pB.nx - pA.nx) * subT;
        const ny = pA.ny + (pB.ny - pA.ny) * subT;
        const rowLane = ((k % 3) - 1) * 0.36;
        spawned.waypointIdx = Math.min(wps.length - 1, progressIdx + 1);
        spawned.mesh.position.x = xMin + width * nx + rowLane;
        spawned.mesh.position.y = yMin + height * ny + (((k % 2) - 0.5) * 0.22);
      }
    }

    if (typeof triggerEmotionEmote === 'function') triggerEmotionEmote('proud');
    updateMiniHudBadge(true);
    return true;
  }

  function finishSkirmishVictory() {
    combatSessionSeq += 1;
    clearAllEnemies();
    restorePeaceModeSetup();
    triggerChronicleStoryBanner('victory', combatState.wave);
    if (typeof playAnimation === 'function') playAnimation('HappySpin', { durationMs: 2600, emotion: 'proud' });
    updateMiniHudBadge(true);

    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({ type: 'skirmish_victory', bonusGold: 45, bonusXp: 35 });
    }
  }

  function finishWaveDefense(victory) {
    combatSessionSeq += 1;
    const w = combatState.wave;
    const diag = !victory ? buildDefeatDiagnosis() : null;
    clearAllEnemies();
    restorePeaceModeSetup();

    if (victory) {
      if (w >= rpgState.highestWave) rpgState.highestWave = w + 1;
      addInCombatPetXp(55 + w * 18);
      triggerChronicleStoryBanner('victory', w);
      if (typeof playAnimation === 'function') playAnimation('HappySpin', { durationMs: 3200, emotion: 'proud' });
      const { spec: nextSpec } = getStageBracketInfo(w + 1);
      preloadBracketEnemyAssets(nextSpec.bracket);
    } else {
      showDefenseStoryBanner('💥 성소 방어선 돌파', `STAGE ${w} 방어 실패`, '대장간 무기 강화·포탑 건설·전술 스킬로 다시 도전하세요!', '#ef4444', 4500);
      if (typeof playAnimation === 'function') playAnimation('Sad', { durationMs: 3000, emotion: 'sad' });
      if (diag) openDefenseDefeatReport(diag);
    }
    updateMiniHudBadge(true);

    if (typeof window.emitPpongSync === 'function') {
      const kills = Object.values(combatState.telemetry?.killsBySource || {}).reduce((a, b) => a + (b || 0), 0);
      const consolationGold = Math.min(35, kills * 2);
      const consolationXp = Math.min(20, kills);
      window.emitPpongSync({
        type: 'wave_defense_result',
        victory,
        wave: w,
        goldReward: victory ? 95 + w * 40 : consolationGold,
        xpReward: victory ? 55 + w * 18 : consolationXp,
        coreReward: victory ? (w % 5 === 0 ? 3 : 1) : 0,
        defeatReport: diag,
      });
    }
  }

  function stopCombatAndDefense() {
    combatSessionSeq += 1;
    clearAllEnemies();
    hideDefenseStoryBanner();
    hideDefenseDefeatReport();
    hideBuildPadPopover();
    restorePeaceModeSetup();
    updateMiniHudBadge(true);
  }

  const raycaster = new THREE.Raycaster();
  const screenPlaneMath = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
  const rayHitPoint = new THREE.Vector3();
  const ndcVec = new THREE.Vector2();
  let draggingDesktopBarricade = null;

  if (typeof window !== 'undefined' && !window.__ppongBarricadeDragBound) {
    window.__ppongBarricadeDragBound = true;
    window.addEventListener('pointerup', () => {
      if (draggingDesktopBarricade) {
        if (draggingDesktopBarricade.mesh && !draggingDesktopBarricade.destroyed) {
          draggingDesktopBarricade.mesh.position.z = -0.02;
        }
        spawnFloatText(`📁 ${draggingDesktopBarricade.label} 방어선 배치!`, { x: draggingDesktopBarricade.wx, y: draggingDesktopBarricade.wy }, '#38bdf8', 0.95);
        draggingDesktopBarricade = null;
        rebuildDynamicDesktopPath();
      }
    });
  }

  function quickBuildKingshotTowerAtPad(pad, towerType = 'ballista') {
    if (!pad || pad.type || pad.isLocked) return false;
    const normType = normalizeTowerTypeKey(towerType) || 'ballista';
    const spec = getTowerDef(normType);
    const cost = Math.max(1, Number(pad.plotCost || (spec ? spec.costs[0] : 20)));
    if ((rpgState.gold || 0) < cost) {
      showLiveCoachingToast(`🪙 코인 부족! ${cost} 🪙 가 필요합니다.`);
      return false;
    }
    rpgState.gold -= cost;
    if (!rpgState.towerPads) rpgState.towerPads = {};
    rpgState.towerPads[pad.id] = { type: normType, level: 1 };
    pad.evolvePity = 0;
    pad.investedGold = cost;
    pad.walkBuildProgress = 0;
    buildTowerMeshForPad(pad, normType, 1);
    spawnShockwaveRing(pad.group.position, spec ? spec.accentHex : 0x38bdf8, 1.45);
    spawnParticleBurst(pad.group.position, 0xfde047, 7, 1.0);
    spawnFloatText(`🏹 석궁 발리스타 건설 (-${cost}🪙)`, pad.group.position, '#38bdf8', 1.02);
    if (typeof window.emitPpongSync === 'function') {
      window.emitPpongSync({
        type: 'tower_pad_action',
        action: 'build',
        padId: pad.id,
        towerType: normType,
        level: 1,
        cost,
        goldDelta: -cost,
      });
    }
    hideBuildPadPopover();
    updateTacticalHudVisibility(true);
    return true;
  }

  function tryHandleBuildPadClick(nx, ny) {
    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return false;
    syncBuildPadsToRpgState();
    ndcVec.set(nx, ny);
    raycaster.setFromCamera(ndcVec, camera);
    const hasHit = raycaster.ray.intersectPlane(screenPlaneMath, rayHitPoint);
    if (!hasHit) return false;

    let bestPad = null;
    let bestDist = 1.25;
    for (let i = 0; i < buildPads.length; i++) {
      const p = buildPads[i];
      if (p.isFreePad && !p.type) continue;
      const d = Math.hypot(p.group.position.x - rayHitPoint.x, p.group.position.y - rayHitPoint.y);
      if (d <= bestDist) {
        bestDist = d;
        bestPad = p;
      }
    }
    if (bestPad) {
      if (!bestPad.type) {
        // Kingshot 1-Click Instant Build on dashed plot!
        quickBuildKingshotTowerAtPad(bestPad, 'ballista');
        return true;
      }
      openBuildPadPopover(bestPad.id);
      return true;
    }
    if (combatState.selectedPadId) {
      hideBuildPadPopover();
      return true;
    }
    // Check Boss Red Telegraph click interrupt
    for (let i = 0; i < activeBossTelegraphs.length; i++) {
      const bt = activeBossTelegraphs[i];
      if (Math.hypot(bt.mesh.position.x - rayHitPoint.x, bt.mesh.position.y - rayHitPoint.y) <= bt.radius * 1.25) {
        return false;
      }
    }
    // Kingshot Hero Movement: Clicking/dragging anywhere on turf/road steers the King hero there!
    const { xMin, xMax, yMin, yMax } = getDesktopWorldBounds();
    combatState.manualMoveTarget = {
      x: THREE.MathUtils.clamp(rayHitPoint.x, xMin + 0.8, xMax - 0.8),
      y: THREE.MathUtils.clamp(rayHitPoint.y, yMin + 0.6, yMax - 0.9),
    };
    combatState.manualPointerDown = true;
    combatState.manualMoveClearCd = 4.5;
    spawnShockwaveRing(combatState.manualMoveTarget, 0x4ade80, 0.72);
    return true;
  }

  function triggerCursorSmite(nx, ny) {
    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return false;

    ndcVec.set(nx, ny);
    raycaster.setFromCamera(ndcVec, camera);
    const hasHit = raycaster.ray.intersectPlane(screenPlaneMath, rayHitPoint);

    // 1. Check if clicking inside a Boss Red Telegraph AoE circle to interrupt it (fast 0.10s debounce so rapid 2-click works!)
    if (hasHit && activeBossTelegraphs.length > 0 && (combatState.telegraphClickCd || 0) <= 0) {
      for (let t = activeBossTelegraphs.length - 1; t >= 0; t--) {
        const bt = activeBossTelegraphs[t];
        const dTel = Math.hypot(bt.mesh.position.x - rayHitPoint.x, bt.mesh.position.y - rayHitPoint.y);
        if (dTel <= bt.radius * 1.25) {
          combatState.telegraphClickCd = 0.10;
          bt.smiteHits += 1;
          if (bt.mat?.uniforms?.uSmiteRatio) {
            bt.mat.uniforms.uSmiteRatio.value = Math.min(1.0, bt.smiteHits / 2);
          }
          spawnShockwaveRing(bt.mesh.position, 0x38bdf8, 1.5);
          if (bt.smiteHits >= 2) {
            triggerCameraShake(0.16);
            spawnFloatText('💥 보스 패턴 차단!! (STUN)', bt.mesh.position, '#38bdf8', 1.25);
            if (bt.caster) bt.caster.stunTimer = Math.max(bt.caster.stunTimer, 1.4);
            projectilesGroup.remove(bt.mesh);
            bt.mat?.dispose?.();
            activeBossTelegraphs.splice(t, 1);
            return true;
          }
          spawnFloatText('⚡ 패턴 저지 (1/2)! 한 번 더 클릭!', bt.mesh.position, '#facc15', 1.0);
          return true;
        }
      }
    }

    if (combatState.smiteCooldown > 0) return false;
    if (activeEnemies.length === 0) return false;
    let bestIdx = -1;
    let bestDist = 2.65;
    for (let i = 0; i < activeEnemies.length; i++) {
      const e = activeEnemies[i];
      if (e.dyingTimer >= 0) continue;
      const d = hasHit ? Math.hypot(e.mesh.position.x - rayHitPoint.x, e.mesh.position.y - rayHitPoint.y) : 0;
      if (d <= bestDist) {
        bestDist = d;
        bestIdx = i;
      }
    }

    if (bestIdx === -1) {
      if (hasHit) spawnShockwaveRing(rayHitPoint, 0x94a3b8, 0.55);
      return false;
    }
    combatState.smiteComboCount = Math.min(20, (combatState.smiteComboCount || 0) + 1);
    combatState.smiteComboTimer = 2.8;
    const combo = combatState.smiteComboCount;
    combatState.smiteCooldown = Math.max(0.28, 0.55 - Math.min(10, combo) * 0.025);
    const target = activeEnemies[bestIdx];
    combatState.lockedTarget = target;
    combatState.retargetTimer = 1.6;
    const smiteOrigin = target.mesh.position;
    const skyOrigin = { x: smiteOrigin.x, y: smiteOrigin.y + 3.2 };
    const hitCenter = { x: smiteOrigin.x, y: smiteOrigin.y + 0.55 };
    const tInfo = getTypingLevelInfo();
    const isCrit = Math.random() < (tInfo.critChance || 0.20) + Math.min(0.25, combo * 0.02);
    const comboDmgMult = 1.0 + Math.min(0.45, (combo - 1) * 0.05);
    const smiteDmg = Math.max(8, Math.round(combatState.heroAtk * 0.56 * comboDmgMult * (isCrit ? (tInfo.critMult || 1.35) : 1.0)));
    spawnRibbonSegment(skyOrigin, hitCenter, combo >= 5 ? 0x38bdf8 : 0xfde047, 0.34, 0.22, true);
    spawnShockwaveRing(smiteOrigin, combo >= 5 ? 0x38bdf8 : 0xfacc15, 1.35);
    spawnParticleBurst(smiteOrigin, 0xfef08a, 8, 1.2);
    damageEnemy(bestIdx, smiteDmg, isCrit, 0, 0.25, 0.45, 0.25, 'hero', { fromSmite: true });
    if (combo >= 3 && combo % 3 === 0) {
      rpgState.gold = (rpgState.gold || 0) + 2;
      spawnFloatText(`⚡ 칼퇴 콤보 x${combo}! +2G`, smiteOrigin, '#fde047', 1.05);
    }
    if (combo % 5 === 0) {
      combatState.skillCdQ = Math.max(0, (combatState.skillCdQ || 0) - 1.0);
      combatState.skillCdW = Math.max(0, (combatState.skillCdW || 0) - 1.0);
      combatState.skillCdE = Math.max(0, (combatState.skillCdE || 0) - 1.0);
      for (let j = activeEnemies.length - 1; j >= 0; j--) {
        if (j === bestIdx || activeEnemies[j].dyingTimer >= 0) continue;
        if (Math.hypot(activeEnemies[j].mesh.position.x - smiteOrigin.x, activeEnemies[j].mesh.position.y - smiteOrigin.y) <= 2.15) {
          damageEnemy(j, Math.round(smiteDmg * 0.72), true, 0, 0.65, 0.40, 0.25, 'skill', { fromSmite: true });
        }
      }
      spawnFloatText(`💼 칼퇴 과부하 x${combo}! 쿨타임-1s`, smiteOrigin, '#38bdf8', 1.18);
    }
    return true;
  }

  function useConsumableItem(itemKey) {
    const heroPos = stageGroup.position.clone();
    if (itemKey === 'hp_potion') {
      combatState.heroHp = Math.min(combatState.heroMaxHp, combatState.heroHp + 220);
      combatState.partnerHp = Math.min(combatState.partnerMaxHp, combatState.partnerHp + 180);
      combatState.baseHp = Math.min(combatState.baseMaxHp, combatState.baseHp + 150);
      if (towerHpBar) setPillBarValues(towerHpBar, combatState.baseHp / Math.max(1, combatState.baseMaxHp));
      spawnShockwaveRing(heroPos, 0x4ade80, 1.6);
      spawnFloatText('🧪 생명 포션! 영웅·동료·성소 회복', heroPos, '#4ade80', 1.1);
      return true;
    }
    if (itemKey === 'haste_elixir') {
      combatState.hasteBuffTimer = 25.0;
      spawnShockwaveRing(heroPos, 0x38bdf8, 1.7);
      spawnFloatText('⚡ 질풍 비약! 공속·이속 +50%', heroPos, '#38bdf8', 1.1);
      return true;
    }
    if (itemKey === 'rage_elixir') {
      combatState.rageBuffTimer = 25.0;
      spawnShockwaveRing(heroPos, 0xf43f5e, 1.7);
      spawnFloatText('🔥 광전사 비약! 영웅·포탑 공격력 +65%', heroPos, '#f43f5e', 1.1);
      return true;
    }
    if (itemKey === 'shield_scroll') {
      combatState.heroHp = combatState.heroMaxHp;
      combatState.partnerHp = combatState.partnerMaxHp;
      combatState.baseHp = Math.min(combatState.baseMaxHp, combatState.baseHp + 350);
      if (towerHpBar) setPillBarValues(towerHpBar, combatState.baseHp / Math.max(1, combatState.baseMaxHp));
      combatState.shieldBuffTimer = 12.0;
      spawnShockwaveRing(heroPos, 0x38bdf8, 2.0);
      spawnFloatText('🛡️ 절대방어! 12초 무적 & 성소+350!', heroPos, '#38bdf8', 1.15);
      return true;
    }
    if (itemKey === 'luck_potion') {
      combatState.luckBuffTimer = 45.0;
      spawnShockwaveRing(heroPos, 0xfacc15, 1.7);
      spawnFloatText('🍀 황금 행운! 45초간 보상 2배!', heroPos, '#facc15', 1.1);
      return true;
    }
    if (itemKey === 'meteor_scroll') {
      spawnFloatText('☄️ 메테오 주문서 6연속 폭격!!', heroPos, '#f97316', 1.25);
      spawnMeteorBarrage(6);
      return true;
    }
    return false;
  }

  function tryConsumeBattleBento() {
    if ((combatState.bentoCooldown || 0) > 0) return false;
    const order = [
      { key: 'star_emperor', name: '🍱 별빛 황제 도시락', heal: 500, atk: 1.45, spd: 1.25 },
      { key: 'carp_stew', name: '🍲 황금 잉어 매운탕', heal: 280, atk: 1.35, spd: 1.18 },
      { key: 'trout_steak', name: '🍣 무지개 송어 스테이크', heal: 180, atk: 1.20, spd: 1.20 },
      { key: 'potato_fish', name: '🥔 감자 생선구이', heal: 120, atk: 1.12, spd: 1.10 },
    ];
    for (const item of order) {
      if ((rpgState.bentos[item.key] || 0) > 0) {
        rpgState.bentos[item.key] -= 1;
        combatState.bentoCooldown = 8.0;
        combatState.heroHp = Math.min(combatState.heroMaxHp, combatState.heroHp + item.heal);
        combatState.partnerHp = Math.min(combatState.partnerMaxHp, combatState.partnerHp + Math.round(item.heal * 0.8));
        combatState.bentoBuffTimer = 18.0;
        combatState.bentoAtkMult = item.atk;
        combatState.bentoSpdMult = item.spd;
        spawnFloatText(`${item.name} 섭취! (HP+${item.heal})`, stageGroup.position, '#facc15', 1.1);
        spawnShockwaveRing(stageGroup.position, 0xfacc15, 1.6);
        if (typeof window.emitPpongSync === 'function') window.emitPpongSync({ type: 'bento_consumed', bentoKey: item.key });
        return true;
      }
    }
    return false;
  }

  function applyWorldviewTheme(themeKey, silent = false) {
    const t = WORLDVIEW_THEMES[themeKey] || WORLDVIEW_THEMES.fantasy;
    rpgState.worldview = t.key;
    if (hemiLight) {
      hemiLight.color.setHex(t.hemiSky);
      hemiLight.groundColor.setHex(t.hemiGround);
    }
    if (keyLight) keyLight.color.setHex(t.keyColor);
    if (backRimLight) backRimLight.color.setHex(t.rimColor);
    if (fillLight && t.fillColor) fillLight.color.setHex(t.fillColor);
    if (combatState.mode !== 'PEACE') {
      rebuildHeroWeapon();
    }
    if (!silent) {
      spawnFloatText(`🌌 세계관: ${t.name}`, stageGroup.position, '#38bdf8', 1.1);
    }
    return t.key;
  }

  function updateMiniHudBadge(force = false) {
    if (!force && combatState.hudThrottleTimer > 0) return;
    combatState.hudThrottleTimer = 0.25;
    const badge = document.getElementById('status-badge');
    if (badge) {
      badge.className = '';
      badge.style.opacity = '0';
    }
    const inCombat = combatState.mode === 'WAVE_DEFENSE' || combatState.mode === 'SKIRMISH';
    updateTacticalHudVisibility(inCombat);
  }

  function syncTypingHudPulse(typingStats) {
    if (!typingStats || typeof typingStats !== 'object') return false;
    rpgState.typingStats = Object.assign({}, rpgState.typingStats || {}, typingStats);
    syncStatsFromRpgState();
    prevHudSnap = null;
    updateTacticalHudVisibility(combatState.mode === 'WAVE_DEFENSE' || combatState.mode === 'SKIRMISH');
    return true;
  }

  function syncRPGStateFromPython(newState) {
    if (!newState || typeof newState !== 'object') return;
    const prevWv = rpgState.worldview;
    const prevEnh = rpgState.weaponEnhance;
    const prevWep = rpgState.equippedWeapon;
    Object.assign(rpgState, newState);
    if (newState.turrets) Object.assign(rpgState.turrets, newState.turrets);
    if (newState.bentos) Object.assign(rpgState.bentos, newState.bentos);
    if (newState.consumables) Object.assign(rpgState.consumables, newState.consumables);
    if (newState.farm) Object.assign(rpgState.farm, newState.farm);
    if (newState.typingStats) rpgState.typingStats = Object.assign({}, rpgState.typingStats || {}, newState.typingStats);
    if (Number.isFinite(Number(newState.petLevel))) {
      const incomingLv = Math.max(1, parseInt(newState.petLevel, 10) || 1);
      rpgState.petLevel = incomingLv;
      if (rpgState.typingStats) rpgState.typingStats.level = incomingLv;
    }
    if (Number.isFinite(Number(newState.maxTowerSlots))) {
      rpgState.maxTowerSlots = Math.max(1, parseInt(newState.maxTowerSlots, 10) || 1);
    }
    if (newState.towerPads && typeof newState.towerPads === 'object') {
      const nextPads = Object.assign({}, rpgState.towerPads || {});
      Object.entries(newState.towerPads).forEach(([pid, v]) => {
        const normT = v && typeof v === 'object' ? normalizeTowerTypeKey(v.type) : null;
        nextPads[pid] = normT
          ? { type: normT, level: Math.max(1, Math.min(5, parseInt(v.level || 1, 10) || 1)) }
          : { type: null, level: 0 };
      });
      PAD_SLOT_SPECS.forEach((slot) => {
        if (!nextPads[slot.id]) nextPads[slot.id] = { type: null, level: 0 };
      });
      rpgState.towerPads = nextPads;
    }
    if (Array.isArray(newState.desktopIcons) && newState.desktopIcons.length > 0) {
      rpgState.desktopIcons = newState.desktopIcons;
      if (desktopIconMazeGroup.visible) {
        ensureDesktopIconMazeBuilt();
      } else {
        desktopIconMazeBuilt = false;
      }
    }

    syncStatsFromRpgState();
    syncBuildPadsToRpgState();

    if (newState.worldview && newState.worldview !== prevWv) {
      applyWorldviewTheme(newState.worldview, true);
    } else if (combatState.mode !== 'PEACE' && (newState.weaponEnhance !== prevEnh || newState.equippedWeapon !== prevWep)) {
      rebuildHeroWeapon();
    }
  }

  const heldArrowKeys = new Set();
  if (typeof window !== 'undefined' && !window.__ppongDefenseKeysBound) {
    window.__ppongDefenseKeysBound = true;
    window.addEventListener('pointerup', () => {
      combatState.manualPointerDown = false;
    });
    window.addEventListener('keyup', (e) => {
      heldArrowKeys.delete(e.key);
    });
    window.addEventListener('keydown', (e) => {
      if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return;
      if (e.key === 'ArrowUp' || e.key === 'ArrowDown' || e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        heldArrowKeys.add(e.key);
        combatState.manualMoveTarget = null;
        return;
      }
      if (e.repeat) return;
      const tag = e.target && e.target.tagName ? e.target.tagName : '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || (e.target && e.target.isContentEditable)) return;
      if (e.key === 'Escape') {
        if (combatState.selectedPadId) hideBuildPadPopover();
        else retreatFromDefense();
        return;
      }
      const k = e.key.toUpperCase();
      if (k === 'Q' || k === 'W' || k === 'E') triggerTacticalSkill(k);
      else if (k === 'R') summonRandomTowerAuto();
      else if (k === 'M') autoMergeBestMatchingTowers();
      else if (k === 'F') deployExtraFolderBarricade();
      else if (e.key === '1') setWeaponType('fist');
      else if (e.key === '2') setWeaponType('sword');
      else if (e.key === '3') setWeaponType('bow');
      else if (e.key === '4') setWeaponType('gun');
      else if (e.key === '5') tryUseBattleQuickItem('hp_potion');
      else if (e.key === '6') tryUseBattleQuickItem('haste_elixir');
    });
  }

  // ===========================================================================
  // 10. Main 60 FPS Combat, Turrets, Enemy Projectiles & Boss Telegraph Loop
  // ===========================================================================
  const tmpHandR = new THREE.Vector3();
  const tmpHandL = new THREE.Vector3();
  const tmpChest = new THREE.Vector3();

  function updateWorldRPGDefense(dt, elapsed) {
    if (combatState.hudThrottleTimer > 0) combatState.hudThrottleTimer -= dt;
    if (combatState.smiteCooldown > 0) combatState.smiteCooldown -= dt;
    if (combatState.smiteComboTimer > 0) {
      combatState.smiteComboTimer = Math.max(0, combatState.smiteComboTimer - dt);
      if (combatState.smiteComboTimer <= 0) combatState.smiteComboCount = 0;
    }
    if (combatState.telegraphClickCd > 0) combatState.telegraphClickCd = Math.max(0, combatState.telegraphClickCd - dt);
    if (combatState.bentoCooldown > 0) combatState.bentoCooldown = Math.max(0, combatState.bentoCooldown - dt);
    if (combatState.heroInvulnTimer > 0) combatState.heroInvulnTimer = Math.max(0, combatState.heroInvulnTimer - dt);
    if (combatState.partnerInvulnTimer > 0) combatState.partnerInvulnTimer = Math.max(0, combatState.partnerInvulnTimer - dt);
    if (combatState.retargetTimer > 0) combatState.retargetTimer = Math.max(0, combatState.retargetTimer - dt);
    if (combatState.skillCdQ > 0) combatState.skillCdQ = Math.max(0, combatState.skillCdQ - dt);
    if (combatState.skillCdW > 0) combatState.skillCdW = Math.max(0, combatState.skillCdW - dt);
    if (combatState.skillCdE > 0) combatState.skillCdE = Math.max(0, combatState.skillCdE - dt);
    if (combatState.overdriveTimer > 0) combatState.overdriveTimer = Math.max(0, combatState.overdriveTimer - dt);
    if (combatState.bentoBuffTimer > 0) {
      combatState.bentoBuffTimer -= dt;
      if (combatState.bentoBuffTimer <= 0) {
        combatState.bentoAtkMult = 1.0;
        combatState.bentoSpdMult = 1.0;
      }
    }
    if (combatState.hasteBuffTimer > 0) combatState.hasteBuffTimer -= dt;
    if (combatState.rageBuffTimer > 0) combatState.rageBuffTimer -= dt;
    if (combatState.luckBuffTimer > 0) combatState.luckBuffTimer -= dt;
    if (combatState.shieldBuffTimer > 0) combatState.shieldBuffTimer -= dt;
    if (combatState.camShake > 0) {
      combatState.camShake = Math.max(0, combatState.camShake - dt * 1.45);
      if (camera && (combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE')) {
        const s = combatState.camShake;
        camera.position.set(
          DEFENSE_CAMERA_POS.x + (Math.random() - 0.5) * s * 0.45,
          DEFENSE_CAMERA_POS.y + (Math.random() - 0.5) * s * 0.45,
          DEFENSE_CAMERA_POS.z
        );
      }
    } else if (camera && (combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE')) {
      camera.position.copy(DEFENSE_CAMERA_POS);
    }
    if (!combatState.isShowcaseMode && (combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE')) {
      const nowHud = (typeof performance !== 'undefined') ? performance.now() : Date.now();
      if (nowHud - lastHudSyncAt >= 150) {
        updateTacticalHudVisibility(true);
      }
    }

    // 1. Floating Texts (maps cached in floatTextTexCache LRU)
    for (let i = activeFloatTexts.length - 1; i >= 0; i--) {
      const ft = activeFloatTexts[i];
      ft.life += dt;
      const u = ft.life / ft.maxLife;
      if (u >= 1.0) {
        projectilesGroup.remove(ft.sprite);
        ft.sprite.material.dispose();
        activeFloatTexts.splice(i, 1);
        continue;
      }
      ft.sprite.position.y += ft.vy * dt;
      ft.sprite.material.opacity = 1.0 - u * u;
    }

    // 2. Pooled Starburst Particles, SDF Shockwaves & Volumetric Ribbons
    for (let i = activeParticles.length - 1; i >= 0; i--) {
      const p = activeParticles[i];
      p.life += dt;
      const u = p.life / p.maxLife;
      if (u >= 1.0) {
        releasePooledVfxEntry(p);
        activeParticles.splice(i, 1);
        continue;
      }
      if (p.isRibbon) {
        if (p.mesh.material?.uniforms?.uProgress) p.mesh.material.uniforms.uProgress.value = u;
      } else if (p.isLine) {
        p.mesh.material.opacity = 1.0 - u;
      } else if (p.isRing) {
        p.mesh.scale.setScalar(0.35 + u * p.maxScale * 1.15);
        if (p.mesh.material?.uniforms?.uProgress) p.mesh.material.uniforms.uProgress.value = u;
      } else {
        p.mesh.position.x += p.vx * dt;
        p.mesh.position.y += p.vy * dt;
        p.vy -= 2.2 * dt;
        if (p.spin) p.mesh.rotation.z += p.spin * dt;
        p.mesh.material.opacity = 1.0 - u;
      }
    }

    // 3. Volcanic Cracked Meteors (Pooled materials)
    for (let i = activeMeteors.length - 1; i >= 0; i--) {
      const m = activeMeteors[i];
      const dx = m.targetX - m.mesh.position.x;
      const dy = m.targetY - m.mesh.position.y;
      const dist = Math.hypot(dx, dy);
      m.mesh.rotation.x += dt * 7.0;
      m.mesh.rotation.y += dt * 5.0;
      m.trailCd = (m.trailCd || 0) - dt;
      if (m.trailCd <= 0) {
        m.trailCd = 0.055;
        spawnParticleBurst(m.mesh.position, 0xf97316, 1, 0.45);
      }
      if (dist <= m.speed * dt + 0.25) {
        const impactPos = new THREE.Vector3(m.targetX, m.targetY, 0.08);
        spawnShockwaveRing(impactPos, 0xf97316, 2.3);
        spawnParticleBurst(impactPos, 0xfde047, 10, 1.5);
        triggerCameraShake(0.16);
        for (let j = activeEnemies.length - 1; j >= 0; j--) {
          const e = activeEnemies[j];
          if (e.dyingTimer >= 0) continue;
          if (Math.hypot(e.mesh.position.x - m.targetX, e.mesh.position.y - m.targetY) <= 2.35) {
            damageEnemy(j, combatState.heroAtk * 2.4, true, 0, 0.5, 0.85, 0.4, 'skill');
          }
        }
        projectilesGroup.remove(m.mesh);
        if (!m.sharedMats) {
          m.rockMat?.dispose?.();
          m.coreMat?.dispose?.();
          m.haloMat?.dispose?.();
        }
        activeMeteors.splice(i, 1);
      } else {
        m.mesh.position.x += (dx / dist) * m.speed * dt;
        m.mesh.position.y += (dy / dist) * m.speed * dt;
      }
    }

    if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return;

    if (combatState.isShowcaseMode) {
      updateTacticalHudVisibility(false);
      if (Array.isArray(combatState.showcaseTowers)) {
        for (let si = 0; si < combatState.showcaseTowers.length; si++) {
          updateOfficeTowerAnimation(combatState.showcaseTowers[si], dt, elapsed);
        }
      }
      for (let i = 0; i < activeEnemies.length; i++) {
        const e = activeEnemies[i];
        updateEnemyAnimationSystem(e, dt, elapsed, true, 0.75, 0, 0, 1.0);
      }
      return;
    }

    updateMiniHudBadge(false);
    const { xMin, xMax, yMin, yMax, baseX, baseY } = getDesktopWorldBounds();

    // Anchor Defense Tower & Animate Shield Dome / Crystal
    defenseTowerGroup.position.set(baseX, baseY, -0.15);
    towerSquash += (0 - towerSquash) * Math.min(1, dt * 12.0);
    const tSy = Math.max(0.72, 1.0 + towerSquash);
    const tSxz = 1.0 / Math.sqrt(tSy);
    towerVisualWrap.scale.set(tSxz, tSy, tSxz);

    if (towerCrystalMesh) {
      towerCrystalMesh.position.y = 2.66 + Math.sin(elapsed * 2.6) * 0.08;
      towerCrystalMesh.rotation.y += dt * 1.4;
    }
    if (towerHaloRing) {
      towerHaloRing.position.y = towerCrystalMesh ? towerCrystalMesh.position.y : 2.66;
      towerHaloRing.rotation.x = Math.sin(elapsed * 1.8) * 0.45;
      towerHaloRing.rotation.y += dt * 2.0;
    }
    if (towerOuterRing) {
      towerOuterRing.position.y = towerCrystalMesh ? towerCrystalMesh.position.y : 2.66;
      towerOuterRing.rotation.z = Math.cos(elapsed * 1.4) * 0.35;
      towerOuterRing.rotation.y -= dt * 1.4;
    }
    if (towerLanternHalo) {
      const lp = 0.90 + 0.14 * Math.sin(elapsed * 5.2);
      towerLanternHalo.scale.setScalar(lp);
    }
    if (towerRangeRingMesh && towerRangeRingMesh.material?.uniforms?.uTime) {
      towerRangeRingMesh.material.uniforms.uTime.value = elapsed;
    }
    if (towerShieldDomeMesh) {
      towerShieldDomeMesh.visible = combatState.shieldBuffTimer > 0;
      if (towerShieldDomeMesh.visible) {
        towerShieldDomeMesh.rotation.y += dt * 0.7;
        if (towerShieldDomeMesh.material?.uniforms?.uTime) {
          towerShieldDomeMesh.material.uniforms.uTime.value = elapsed;
        }
      }
    }

    // 4. Desktop Build Grid Turrets Combat AI (☕ 에스프레소, ⏰ 칼퇴 알람, 📩 사직서 박격포, 🚌 칼퇴 셔틀 LV.1~5)
    updateTacticalPathAndWallVisuals(desktopIconMazeGroup, elapsed);
    for (let pi = 0; pi < buildPads.length; pi++) {
      const pad = buildPads[pi];
      updateOfficeTowerAnimation(pad, dt, elapsed);
    }
    const aliveEnemies = activeEnemies.filter((en) => en.dyingTimer < 0);
    const tInfoLoop = getTypingLevelInfo();
    const synLoop = computeActiveOfficeSynergy();
    const turretSpdBuff = (combatState.hasteBuffTimer > 0 ? 1.5 : 1.0) * (tInfoLoop.towerSpdMult || 1.0) * (tInfoLoop.cpmHasteMult || 1.0) * (synLoop.spdMult || 1.0);
    const turretAtkBuff = (combatState.rageBuffTimer > 0 ? 1.5 : 1.0) * (tInfoLoop.towerDmgMult || 1.0) * (synLoop.dmgMult || 1.0);
    if (!buildPadsInitialized || combatState._lastBoundsW !== (window.innerWidth || 1920) || combatState._lastBoundsH !== (window.innerHeight || 1080)) {
      combatState._lastBoundsW = window.innerWidth || 1920;
      combatState._lastBoundsH = window.innerHeight || 1080;
      syncBuildPadsToRpgState();
    }

    for (let pi = 0; pi < buildPads.length; pi++) {
      const pad = buildPads[pi];
      if (pad.runeMat?.uniforms?.uTime) pad.runeMat.uniforms.uTime.value = elapsed + pi * 0.7;
      if (pad.beaconGroup && pad.beaconGroup.visible) {
        pad.beaconGroup.rotation.y = elapsed * 1.8 + pi;
        pad.beaconGroup.position.y = 0.24 + Math.sin(elapsed * 3.0 + pi) * 0.05;
      }
      const wantRange = (pad.id === hoveredPadId && !!pad.type) || (pad.id === combatState.selectedPadId && (!!pad.type || (pad.previewRange || 0) > 0));
      pad.rangeAlpha = THREE.MathUtils.lerp(pad.rangeAlpha || 0, wantRange ? 1.0 : 0.0, Math.min(1, dt * 10.0));
      if (pad.rangeField) {
        pad.rangeField.visible = pad.rangeAlpha > 0.02;
        if (pad.rangeField.visible && pad.rangeFieldMat?.uniforms) {
          pad.rangeFieldMat.uniforms.uAlpha.value = pad.rangeAlpha;
          pad.rangeFieldMat.uniforms.uTime.value = elapsed;
        }
      }
      if (pad.orbMesh) {
        pad.orbMesh.rotation.y = elapsed * 2.2 + pi;
        pad.orbMesh.position.y = (pad.type === 'arc' ? 0.92 : 0.74) + Math.sin(elapsed * 3.4 + pi) * 0.04;
      }
      if (pad.orbitGroup) pad.orbitGroup.rotation.y -= dt * 2.1;
      if (pad.crownGroup) {
        pad.crownGroup.rotation.y += dt * 1.5;
        pad.crownGroup.position.y = 1.02 + Math.sin(elapsed * 2.6 + pi) * 0.035;
      }
      if (pad.recoil > 0) {
        pad.recoil *= Math.exp(-14.0 * dt);
        if (pad.recoil < 0.01) pad.recoil = 0;
      }
      const bScale = pad.baseScale || 0.90;
      const rSq = pad.recoil || 0;
      pad.turretRoot.scale.set(bScale * (1.0 - 0.05 * rSq), bScale * (1.0 + 0.09 * rSq), bScale * (1.0 - 0.05 * rSq));
      if (pad.pitchGroup) pad.pitchGroup.position.x = -0.07 * rSq;

      const normType = normalizeTowerTypeKey(pad.type);
      const spec = normType ? getTowerDef(normType) : null;
      if (!spec || pad.level <= 0) continue;
      const lv = Math.max(1, Math.min(5, pad.level));
      const effRange = getEffectiveTowerRange(normType, lv, pad);

      pad.cooldown = Math.max(0, (pad.cooldown || 0) - dt * turretSpdBuff);
      if (aliveEnemies.length === 0) continue;

      const px = pad.group.position.x;
      const py = pad.group.position.y;
      const tMode = pad.targetMode || (normType === 'arc' ? 'strong' : 'first');
      const inRange = [];
      for (let ei = 0; ei < aliveEnemies.length; ei++) {
        const en = aliveEnemies[ei];
        const dPad = Math.hypot(en.mesh.position.x - px, en.mesh.position.y - py);
        if (dPad <= effRange) {
          const dBase = Math.hypot(en.mesh.position.x - baseX, en.mesh.position.y - baseY);
          const pendingKillBias = ((en.pendingIncomingDmg || 0) >= (en.hp + (en.shieldHp || 0))) ? 25.0 : 0.0;
          let modeScore = dBase;
          if (tMode === 'strong') {
            modeScore = -en.maxHp * 0.01 + (en.isBoss ? -50 : 0) + dBase * 0.25;
          } else if (tMode === 'support') {
            const supBias = (en.roleKey === 'support_shaman' || en.roleKey === 'arcane_ranger') ? -30.0 : 0.0;
            modeScore = dBase + supBias;
          } else if (tMode === 'shield') {
            const shBias = (en.shieldHp > 0 || en.roleKey === 'shield_tank') ? -30.0 : 0.0;
            modeScore = dBase + shBias;
          }
          inRange.push({ en, score: modeScore + pendingKillBias });
        }
      }
      if (inRange.length === 0) continue;
      inRange.sort((a, b) => a.score - b.score);
      const target = inRange[0].en;
      if (pad.turretHead && pad.pitchGroup) {
        const tdx = target.mesh.position.x - px;
        const tdy = target.mesh.position.y - py;
        const faceRight = tdx >= 0;
        const wantY = faceRight ? 0.28 : (Math.PI - 0.28);
        pad.turretHead.rotation.y = THREE.MathUtils.lerp(pad.turretHead.rotation.y, wantY, Math.min(1, dt * 12.0));
        const pitchA = THREE.MathUtils.clamp(Math.atan2(tdy, Math.max(0.30, Math.abs(tdx))), -0.45, 0.55);
        const signedPitch = faceRight ? pitchA : -pitchA;
        pad.pitchGroup.rotation.z = THREE.MathUtils.lerp(pad.pitchGroup.rotation.z, signedPitch, Math.min(1, dt * 12.0));
      }

      if (pad.cooldown <= 0) {
        pad.cooldown = 1.0 / Math.max(0.2, spec.rate[lv - 1]);
        pad.recoil = 1.0;
        const baseDmg = combatState.heroAtk * spec.dmgMult[lv - 1] * turretAtkBuff;
        const pen = spec.armorPen + (tInfoLoop.armorPenBonus || 0);
        const fireOrigin = new THREE.Vector3(px, py + 0.52, 0.28);

        if (normType === 'ballista') {
          const isCrit = Math.random() < (0.24 + (tInfoLoop.critChance || 0) * 0.5);
          const extraFlags = lv >= 5 ? { markSec: 4.0 } : null;
          const targetCenter = { x: target.mesh.position.x, y: target.mesh.position.y + 0.52, z: 0.16 };
          spawnRibbonSegment(fireOrigin, targetCenter, 0xffffff, 0.085, 0.16, true);
          spawnOfficeTowerProjectile(fireOrigin, target, 'ballista', lv, Math.round(baseDmg), isCrit, {
            armorPen: pen,
            knockback: 0.35,
            speed: 25.0,
            extraFlags,
          });
          if (lv >= 2) {
            const secondTarget = (inRange.length > 1 ? inRange[1].en : target);
            const twinOrigin = new THREE.Vector3(px + 0.12, py + 0.56, 0.28);
            const secondCenter = { x: secondTarget.mesh.position.x, y: secondTarget.mesh.position.y + 0.52, z: 0.16 };
            spawnRibbonSegment(twinOrigin, secondCenter, 0xe0f2fe, 0.075, 0.16, true);
            spawnOfficeTowerProjectile(twinOrigin, secondTarget, 'ballista', lv, Math.round(baseDmg * 0.78), isCrit, {
              armorPen: pen,
              knockback: 0.32,
              speed: 25.0,
              extraFlags,
            });
          }
        } else if (normType === 'cannon') {
          const splashRad = (spec.splashRadius || 2.35) + (lv >= 5 ? 0.55 : 0.0);
          const clusterDmg = Math.round(baseDmg * (lv >= 5 ? 1.25 : 1.0));
          spawnOfficeTowerProjectile(fireOrigin, target, 'cannon', lv, clusterDmg, true, {
            isExplosive: true,
            splashRadius: splashRad,
            stunSec: lv >= 3 ? 0.38 : 0,
            armorPen: pen,
            knockback: 0.85,
          });
        } else if (normType === 'frost') {
          spawnShockwaveRing({ x: px, y: py + 0.35 }, 0x38bdf8, 1.35 + lv * 0.18);
          spawnOfficeTowerProjectile(fireOrigin, target, 'frost', lv, Math.round(baseDmg), false, {
            isFrostSplash: true,
            slowSec: (spec.slowSec || 3.4) + lv * 0.25,
            splashRadius: 2.1 + lv * 0.18,
            stunSec: lv >= 4 ? 0.45 : 0,
            armorPen: pen,
            extraFlags: {
              brittleSec: lv >= 3 ? 3.5 : 0,
              antiHealSec: lv >= 2 ? 4.0 : 0,
            },
          });
        } else if (normType === 'arc') {
          const maxChains = (spec.chains && spec.chains[lv - 1]) || 3;
          const chainHopRange = 4.2;
          const visited = new Set([target]);
          const targets = [target];
          let currentNode = target;
          while (targets.length < maxChains) {
            let nextBest = null;
            let nextBestDist = chainHopRange;
            for (let ci = 0; ci < aliveEnemies.length; ci++) {
              const cand = aliveEnemies[ci];
              if (visited.has(cand)) continue;
              const dHop = Math.hypot(cand.mesh.position.x - currentNode.mesh.position.x, cand.mesh.position.y - currentNode.mesh.position.y);
              if (dHop <= nextBestDist) {
                nextBestDist = dHop;
                nextBest = cand;
              }
            }
            if (!nextBest) break;
            visited.add(nextBest);
            targets.push(nextBest);
            currentNode = nextBest;
          }
          // Launch 3D Express Shuttle Bus at lead target + chain ram all linked enemies!
          spawnOfficeTowerProjectile(fireOrigin, target, 'arc', lv, Math.round(baseDmg), true, {
            armorPen: Math.min(1.0, pen + lv * 0.06),
            stunSec: lv >= 5 ? 0.35 : 0.18,
            knockback: 0.72,
            extraFlags: { arcShatter: lv >= 4 },
          });
          const linePts = [fireOrigin];
          targets.forEach((tg, tidx) => {
            linePts.push(new THREE.Vector3(tg.mesh.position.x, tg.mesh.position.y + 0.55, 0.18));
            if (tidx > 0) {
              const idx = activeEnemies.indexOf(tg);
              if (idx !== -1) {
                damageEnemy(idx, Math.round(baseDmg * 0.82), true, 0, 0.25, 0.35, Math.min(1.0, pen + lv * 0.06), 'arc', {
                  arcShatter: lv >= 4,
                });
              }
            }
          });
          if (linePts.length > 1) spawnChainLightningVFX(linePts, lv >= 5 ? 0xfde047 : 0x38bdf8);
        }
      }
    }

    // Live 1-line Contextual Coaching Toast Check
    combatState.coachEvalTimer = (combatState.coachEvalTimer || 0) + dt;
    if (combatState.coachEvalTimer >= 2.8) {
      combatState.coachEvalTimer = 0;
      const tips = combatState.telemetry?.tipsShown || {};
      const maxSlotsNow = getMaxTowerSlots();
      const activeCntNow = getActiveTowerCount();
      const hasFrost = buildPads.some((p) => p.type === 'frost');
      const hasPierce = buildPads.some((p) => p.type === 'arc' || p.type === 'cannon');
      if (!tips.emptyPad && activeCntNow < maxSlotsNow && (rpgState.gold || 0) >= getRandomSummonCost()) {
        tips.emptyPad = true;
        showLiveCoachingToast(`💡 타워 슬롯 확장 가능 (${activeCntNow}/${maxSlotsNow}기)! 빈 패드를 클릭해 배치하세요!`);
      } else if (!tips.shieldTip && !hasPierce && aliveEnemies.some((e) => e.roleKey === 'shield_tank' && e.shieldHp > 0)) {
        tips.shieldTip = true;
        showLiveCoachingToast('🛡️ 방패병 돌진! 📩 사직서 박격포 또는 🚌 칼퇴 셔틀버스가 유리합니다.');
      } else if (!tips.shamanTip && !hasFrost && aliveEnemies.some((e) => e.roleKey === 'support_shaman')) {
        tips.shamanTip = true;
        showLiveCoachingToast('🚩 주술사 회복 중! ⏰ 칼퇴 알람탑이나 [Q] 유성우로 끊으세요.');
      }
    }

    // 4A. Spawn Remaining Wave Enemies from Sub-Wave Tactical Squad Queue
    if (combatState.enemiesToSpawn > 0) {
      combatState.spawnTimer -= dt;
      if (combatState.spawnTimer <= 0) {
        combatState.enemiesToSpawn -= 1;
        const nextSpec = (combatState.spawnQueue && combatState.spawnQueue.length > 0)
          ? combatState.spawnQueue.shift()
          : { zoneIdx: Math.floor(Math.random() * 4), isBoss: false, roleKey: null, officeId: null, delay: 1.05 };
        combatState.spawnTimer = nextSpec.delay || (0.65 + Math.random() * 1.15);
        spawnDesktopStageEnemy(combatState.wave, nextSpec.zoneIdx, !!nextSpec.isBoss, nextSpec.roleKey, nextSpec.officeId || null);
      }
    }

    const recordTaken = (roleKey, dmg, toBase = false) => {
      if (!combatState.telemetry) return;
      const rk = roleKey || 'vanguard';
      const tbl = combatState.telemetry.damageTakenBySource;
      if (tbl) tbl[rk] = (tbl[rk] || 0) + dmg;
      if (toBase) {
        combatState.telemetry.baseDmgTaken = (combatState.telemetry.baseDmgTaken || 0) + dmg;
        combatState.telemetry.baseBreaches.push({ role: rk, wave: combatState.wave, dmg });
      }
    };

    const triggerCheckDualDefeat = () => {
      const partnerAlive = !!(partnerStageGroup && partnerStageGroup.visible && combatState.partnerHp > 0);
      if (combatState.baseHp <= 0) {
        finishWaveDefense(false);
        return true;
      }
      if (combatState.heroHp <= 0 && !partnerAlive) {
        finishWaveDefense(false);
        return true;
      }
      return false;
    };

    const applyHeroHit = (rawDmg, roleKey, col = '#f87171') => {
      if (combatState.heroHp <= 0) return false;
      if (combatState.heroInvulnTimer > 0) {
        spawnFloatText('✨ 부활 무적!', stageGroup.position, '#38bdf8', 0.85);
        return false;
      }
      combatState.heroHp = Math.max(0, combatState.heroHp - rawDmg);
      recordTaken(roleKey, rawDmg, false);
      spawnFloatText(`-${rawDmg}`, stageGroup.position, col, 0.90);
      if (combatState.heroHp > 0 && combatState.heroHp <= combatState.heroMaxHp * 0.45) tryConsumeBattleBento();
      if (combatState.heroHp <= 0) {
        if (partnerStageGroup && partnerStageGroup.visible && combatState.partnerHp > 0 && combatState.baseHp > 0) {
          combatState.heroReviveTimer = 8.0;
          spawnFloatText('💫 영웅 부활 대기 (8s)', stageGroup.position, '#fbbf24', 1.05);
          return false;
        }
        return triggerCheckDualDefeat();
      }
      return false;
    };

    const applyPartnerHit = (rawDmg, roleKey, col = '#fb923c') => {
      if (!partnerStageGroup || !partnerStageGroup.visible || combatState.partnerHp <= 0) return false;
      if (combatState.partnerInvulnTimer > 0) {
        spawnFloatText('✨ 부활 무적!', partnerStageGroup.position, '#38bdf8', 0.85);
        return false;
      }
      combatState.partnerHp = Math.max(0, combatState.partnerHp - rawDmg);
      recordTaken(roleKey, rawDmg, false);
      spawnFloatText(`-${rawDmg}`, partnerStageGroup.position, col, 0.90);
      if (combatState.partnerHp > 0 && combatState.partnerHp <= combatState.partnerMaxHp * 0.40) tryConsumeBattleBento();
      if (combatState.partnerHp <= 0) {
        if (combatState.heroHp > 0 && combatState.baseHp > 0) {
          combatState.partnerReviveTimer = 8.0;
          spawnFloatText(`💫 ${PARTNER_NAME_KR} 부활 대기 (8s)`, partnerStageGroup.position, '#fde047', 1.05);
          return false;
        }
        return triggerCheckDualDefeat();
      }
      return false;
    };

    const applyBaseHit = (rawDmg, roleKey, col = '#f87171', label = '🏰 기지') => {
      combatState.baseHp = Math.max(0, combatState.baseHp - rawDmg);
      recordTaken(roleKey, rawDmg, true);
      towerSquash = -0.18;
      triggerCameraShake(0.18);
      if (towerHpBar) setPillBarValues(towerHpBar, combatState.baseHp / Math.max(1, combatState.baseMaxHp));
      spawnFloatText(`${label} -${rawDmg}`, defenseTowerGroup.position, col, 0.95);
      spawnShockwaveRing(defenseTowerGroup.position, 0xf43f5e, 1.2);
      return triggerCheckDualDefeat();
    };

    // 4A-2. Boss Red Telegraph AoE Countdown & Explosion
    for (let t = activeBossTelegraphs.length - 1; t >= 0; t--) {
      const bt = activeBossTelegraphs[t];
      bt.elapsed += dt;
      const p = Math.min(1.0, bt.elapsed / bt.duration);
      if (bt.mat?.uniforms) {
        bt.mat.uniforms.uProgress.value = p;
        bt.mat.uniforms.uTime.value = elapsed;
      }
      if (p >= 1.0) {
        const tx = bt.mesh.position.x;
        const ty = bt.mesh.position.y;
        spawnShockwaveRing(bt.mesh.position, 0xef4444, 2.5);
        spawnParticleBurst(bt.mesh.position, 0xf97316, 12, 1.5);
        triggerCameraShake(0.24);
        const blastDmg = bt.caster ? Math.round(bt.caster.atk * 2.1) : 28;

        if (combatState.shieldBuffTimer <= 0) {
          if (Math.hypot(stageGroup.position.x - tx, stageGroup.position.y - ty) <= bt.radius) {
            if (applyHeroHit(blastDmg, 'boss', '#ef4444')) return;
          }
          if (partnerStageGroup && partnerStageGroup.visible && Math.hypot(partnerStageGroup.position.x - tx, partnerStageGroup.position.y - ty) <= bt.radius) {
            if (applyPartnerHit(blastDmg, 'boss', '#ef4444')) return;
          }
          if (Math.hypot(baseX - tx, baseY - ty) <= bt.radius + 0.5) {
            if (applyBaseHit(blastDmg, 'boss', '#ef4444', '🔥 성소 피격')) return;
          }
        }
        projectilesGroup.remove(bt.mesh);
        bt.mat?.dispose?.();
        activeBossTelegraphs.splice(t, 1);
      }
    }

    // 4A-3. Enemy Ranged Projectiles
    for (let i = activeEnemyProjectiles.length - 1; i >= 0; i--) {
      const ep = activeEnemyProjectiles[i];
      if (ep.targetType === 'hero' && (combatState.heroHp <= 0 || combatState.heroReviveTimer > 0)) {
        if (partnerStageGroup && partnerStageGroup.visible && combatState.partnerHp > 0) {
          ep.targetType = 'partner';
        } else {
          disposeProjectileMesh(ep.mesh);
          activeEnemyProjectiles.splice(i, 1);
          continue;
        }
      } else if (ep.targetType === 'partner' && (!partnerStageGroup || !partnerStageGroup.visible || combatState.partnerHp <= 0 || combatState.partnerReviveTimer > 0)) {
        if (combatState.heroHp > 0) {
          ep.targetType = 'hero';
        } else {
          disposeProjectileMesh(ep.mesh);
          activeEnemyProjectiles.splice(i, 1);
          continue;
        }
      }
      const tx = ep.targetType === 'hero' ? stageGroup.position.x : (ep.targetType === 'partner' && partnerStageGroup ? partnerStageGroup.position.x : baseX);
      const ty = ep.targetType === 'hero' ? stageGroup.position.y + 0.65 : (ep.targetType === 'partner' && partnerStageGroup ? partnerStageGroup.position.y + 0.65 : baseY + 0.65);
      const dx = tx - ep.mesh.position.x;
      const dy = ty - ep.mesh.position.y;
      const dist = Math.hypot(dx, dy);
      if (dist <= ep.speed * dt + 0.25) {
        if (combatState.shieldBuffTimer > 0) {
          const sPos = ep.targetType === 'hero' ? stageGroup.position : (ep.targetType === 'partner' && partnerStageGroup ? partnerStageGroup.position : defenseTowerGroup.position);
          spawnFloatText('🛡️ 절대방어!', sPos, '#38bdf8', 0.85);
        } else {
          const armorMult = Math.max(0.45, 1.0 - (rpgState.turrets.barricade || 0) * 0.08);
          const taken = Math.max(1, Math.round(ep.dmg * armorMult));
          if (ep.targetType === 'hero') {
            if (applyHeroHit(taken, 'arcane_ranger', '#c084fc')) return;
          } else if (ep.targetType === 'partner') {
            if (applyPartnerHit(taken, 'arcane_ranger', '#c084fc')) return;
          } else {
            if (applyBaseHit(taken, 'arcane_ranger', '#c084fc', '🏰')) return;
          }
        }
        disposeProjectileMesh(ep.mesh);
        activeEnemyProjectiles.splice(i, 1);
      } else {
        ep.mesh.position.x += (dx / dist) * ep.speed * dt;
        ep.mesh.position.y += (dy / dist) * ep.speed * dt;
        ep.mesh.rotation.z += dt * 8;
        ep.mesh.rotation.y += dt * 5;
      }
    }

    // 4B-0. Animate Desktop Icon / Folder / File Barricade Hit-Shake
    for (let bi = 0; bi < desktopIconBarricades.length; bi++) {
      const bar = desktopIconBarricades[bi];
      if (bar.hitFlashTimer > 0) {
        bar.hitFlashTimer = Math.max(0, bar.hitFlashTimer - dt);
        if (bar.mesh && !bar.destroyed) {
          const env = bar.hitFlashTimer / 0.26;
          bar.mesh.rotation.z = Math.sin(elapsed * 46.0) * env * 0.16;
          bar.mesh.scale.setScalar(0.50 + env * 0.08);
        }
      } else if (bar.mesh && !bar.destroyed) {
        bar.mesh.rotation.z = 0;
        bar.mesh.scale.setScalar(0.54);
      }
    }

    // 4B. Update 22-Joint Articulated Monsters
    for (let i = activeEnemies.length - 1; i >= 0; i--) {
      const e = activeEnemies[i];

      if (e.dyingTimer >= 0) {
        e.dyingTimer -= dt;
        e.mesh.position.x += e.knockVx * dt * 1.4;
        e.mesh.position.y += e.knockVy * dt * 1.4;
        e.knockVx *= Math.pow(0.08, dt);
        e.knockVy *= Math.pow(0.08, dt);
        updateEnemyAnimationSystem(e, dt, elapsed, false, 0, 0, 0, 1.0);
        if (e.dyingTimer < 0.22) {
          e.mesh.scale.setScalar(Math.max(0.01, e.dyingTimer / 0.22));
        }
        if (e.dyingTimer <= 0) {
          disposeEnemy(e);
          activeEnemies.splice(i, 1);
          checkWaveOrSkirmishVictory();
        }
        continue;
      }

      if (e.slowTimer > 0) e.slowTimer -= dt;
      if (e.stunTimer > 0) e.stunTimer -= dt;
      if ((e.brittleTimer || 0) > 0) e.brittleTimer -= dt;
      if ((e.antiHealTimer || 0) > 0) e.antiHealTimer -= dt;
      if ((e.markedTimer || 0) > 0) e.markedTimer -= dt;

      if (e.hitFlashTimer > 0) {
        e.hitFlashTimer = Math.max(0, e.hitFlashTimer - dt);
        const flashIntensity = e.hitFlashTimer > 0
          ? Math.min(0.55, (e.hitFlashTimer / 0.14) * 0.55)
          : (e.isBoss ? (e.phase2Triggered ? 0.34 : 0.16) : 0.0);
        for (let m = 0; m < e.bodyMats.length; m++) {
          if (e.bodyMats[m] && e.bodyMats[m].emissive) e.bodyMats[m].emissiveIntensity = flashIntensity;
        }
      }
      if (e.bossAuraMesh) {
        e.bossAuraMesh.rotation.z = elapsed * (e.phase2Triggered ? 2.4 : 1.1);
      }

      e.hitSquash += (0 - e.hitSquash) * Math.min(1, dt * 12.0);
      if (e.attackWindup > 0) e.attackWindup = Math.max(0, e.attackWindup - dt * 2.8);

      if (Math.abs(e.knockVx) > 0.01 || Math.abs(e.knockVy) > 0.01) {
        e.mesh.position.x = Math.max(xMin + 0.5, Math.min(xMax - 0.5, e.mesh.position.x + e.knockVx * dt * 3.5));
        e.mesh.position.y = Math.max(yMin + 0.4, Math.min(yMax - 0.9, e.mesh.position.y + e.knockVy * dt * 3.5));
        e.knockVx *= Math.pow(0.05, dt);
        e.knockVy *= Math.pow(0.05, dt);
      }

      // Shaman Support AoE Heal Wave (only triggers when at least 1 injured ally is in range!)
      if (e.roleKey === 'support_shaman' && e.stunTimer <= 0) {
        e.healTimer -= dt;
        if (e.healTimer <= 0) {
          const injuredAllies = [];
          for (let j = 0; j < activeEnemies.length; j++) {
            const ally = activeEnemies[j];
            if (ally.dyingTimer >= 0 || ally.hp >= ally.maxHp) continue;
            if (Math.hypot(ally.mesh.position.x - e.mesh.position.x, ally.mesh.position.y - e.mesh.position.y) <= 2.9) {
              injuredAllies.push(ally);
            }
          }
          if (injuredAllies.length === 0) {
            e.healTimer = 0.35; // Hold heal wave ready until an ally is hurt
          } else {
            e.healTimer = 3.5;
            spawnShockwaveRing(e.mesh.position, 0x4ade80, 2.3);
            let healedCount = 0;
            for (let k = 0; k < injuredAllies.length; k++) {
              const ally = injuredAllies[k];
              const antiMult = ((ally.antiHealTimer || 0) > 0 || (e.antiHealTimer || 0) > 0) ? 0.5 : 1.0;
              const healAmt = Math.max(1, Math.round(ally.maxHp * 0.12 * antiMult));
              ally.hp = Math.min(ally.maxHp, ally.hp + healAmt);
              if (ally.hpBarMesh) {
                setPillBarValues(
                  ally.hpBarMesh,
                  ally.hp / Math.max(1, ally.maxHp),
                  ally.maxShieldHp > 0 ? ally.shieldHp / ally.maxShieldHp : 0,
                  ally.shieldHp > 0
                );
              }
              healedCount++;
            }
            if (healedCount > 0) spawnFloatText(`💚 군단 치유 x${healedCount}`, e.mesh.position, '#4ade80', 0.95);
          }
        }
      }

      // Boss Red Telegraph Cast Timer (targets Partner or chokepoint if Hero is reviving)
      if (e.isBoss && e.stunTimer <= 0) {
        e.bossAoETimer -= dt;
        if (e.bossAoETimer <= 0) {
          e.bossAoETimer = e.phase2Triggered ? 3.8 : 5.2;
          e.telegraphCastTimer = 1.40;
          const teleTarget = (combatState.heroHp > 0 && combatState.heroReviveTimer <= 0)
            ? stageGroup.position
            : ((partnerStageGroup && partnerStageGroup.visible && combatState.partnerHp > 0)
              ? partnerStageGroup.position
              : { x: baseX + 2.5, y: baseY + 1.5 });
          spawnBossTelegraph(teleTarget, e);
        }
      }

      const heroAlive = combatState.heroHp > 0 && combatState.heroReviveTimer <= 0;
      const partnerAlive = !!(partnerStageGroup && partnerStageGroup.visible && combatState.partnerHp > 0 && combatState.partnerReviveTimer <= 0);
      const dxHero = stageGroup.position.x - e.mesh.position.x;
      const dyHero = stageGroup.position.y - e.mesh.position.y;
      const distToHero = heroAlive ? Math.hypot(dxHero, dyHero) : 999;

      const dxPartner = partnerStageGroup ? (partnerStageGroup.position.x - e.mesh.position.x) : 999;
      const dyPartner = partnerStageGroup ? (partnerStageGroup.position.y - e.mesh.position.y) : 999;
      const distToPartner = partnerAlive ? Math.hypot(dxPartner, dyPartner) : 999;

      const dxBase = baseX - e.mesh.position.x;
      const dyBase = baseY - e.mesh.position.y;
      const distToBase = Math.hypot(dxBase, dyBase);

      const engageRange = e.attackRange || 0.95;
      const attackingHero = heroAlive && distToHero <= engageRange && distToHero <= distToPartner;
      const attackingPartner = !attackingHero && partnerAlive && distToPartner <= engageRange;
      const attackingBase = !attackingHero && !attackingPartner && distToBase <= (e.roleKey === 'arcane_ranger' ? engageRange : (e.isBoss ? 1.35 : 1.05));

      // Detect if an intact Desktop Folder / File Barricade is blocking this enemy's path
      let blockingBarricade = null;
      if (!attackingHero && !attackingPartner && !attackingBase) {
        if (e.collidedBarricade && !e.collidedBarricade.destroyed && e.collidedBarricade.hp > 0) {
          const cd = Math.hypot(e.collidedBarricade.wx - e.mesh.position.x, e.collidedBarricade.wy - e.mesh.position.y);
          if (cd <= (e.collidedBarricade.radius || 0.40) + (e.isBoss ? 0.34 : 0.22)) {
            blockingBarricade = e.collidedBarricade;
          } else {
            e.collidedBarricade = null;
          }
        }
        if (!blockingBarricade) {
          let bestBarD = 999;
          for (let bIdx = 0; bIdx < desktopIconBarricades.length; bIdx++) {
            const bar = desktopIconBarricades[bIdx];
            if (bar.destroyed || (bar.hp !== undefined && bar.hp <= 0)) continue;
            const bx = bar.wx - e.mesh.position.x;
            const by = bar.wy - e.mesh.position.y;
            const bDist = Math.hypot(bx, by);
            const bashReach = (bar.radius || 0.40) + (e.isBoss ? 0.28 : 0.18);
            if (bDist <= bashReach && bDist < bestBarD) {
              const dotToBase = (bx * dxBase + by * dyBase) / (Math.max(0.01, bDist) * Math.max(0.01, distToBase));
              if (dotToBase > 0.25 || bDist <= (bar.radius || 0.40) + 0.08) {
                bestBarD = bDist;
                blockingBarricade = bar;
              }
            }
          }
        }
      }
      const attackingBarricade = !attackingHero && !attackingPartner && !attackingBase && blockingBarricade !== null;
      const isMoving = !attackingHero && !attackingPartner && !attackingBase && !attackingBarricade && e.stunTimer <= 0;
      const spdMult = e.stunTimer > 0 ? 0.0 : (e.slowTimer > 0 ? 0.52 : 1.0);

      let facingSign = 1;
      let moveDirX = attackingHero ? dxHero : (attackingPartner ? dxPartner : (attackingBarricade ? (blockingBarricade.wx - e.mesh.position.x) : dxBase));
      let moveDirY = attackingHero ? dyHero : (attackingPartner ? dyPartner : (attackingBarricade ? (blockingBarricade.wy - e.mesh.position.y) : dyBase));
      if (isMoving) {
        const steerToPartner = partnerAlive && distToPartner < 2.2 && distToPartner <= distToHero;
        const steerToHero = heroAlive && !steerToPartner && distToHero < 2.1;

        let navGoalX = baseX;
        let navGoalY = baseY;
        const lanePts = LANE_WAYPOINTS[e.zoneIdx || 0] || LANE_WAYPOINTS[0];
        if (!e.waypointReached && lanePts && lanePts.length > 0) {
          const wpIdx = Math.max(0, Math.min(lanePts.length - 1, e.waypointIdx || 0));
          const wp = lanePts[wpIdx] || lanePts[0];
          const wpU = Number.isFinite(wp.nx) ? wp.nx : (Number.isFinite(wp.u) ? wp.u : 0.35);
          const wpV = Number.isFinite(wp.ny) ? wp.ny : (Number.isFinite(wp.v) ? wp.v : 0.35);
          const nextWpRef = lanePts[Math.min(lanePts.length - 1, wpIdx + 1)] || wp;
          const prevWpRef = lanePts[Math.max(0, wpIdx - 1)] || wp;
          const segDx = ((nextWpRef.nx ?? 0.5) - (prevWpRef.nx ?? 0.5)) * (xMax - xMin);
          const segDy = ((nextWpRef.ny ?? 0.5) - (prevWpRef.ny ?? 0.5)) * (yMax - yMin);
          const segLen = Math.max(0.01, Math.hypot(segDx, segDy));
          const latOff = e.isBoss ? 0 : (e.laneOffset || 0);
          const wpX = THREE.MathUtils.lerp(xMin, xMax, wpU) + (-segDy / segLen) * latOff;
          const wpY = THREE.MathUtils.lerp(yMin, yMax, wpV) + (segDx / segLen) * latOff;
          if (Math.hypot(wpX - e.mesh.position.x, wpY - e.mesh.position.y) <= 0.78) {
            if (wpIdx + 1 < lanePts.length) {
              e.waypointIdx = wpIdx + 1;
              const nextWp = lanePts[e.waypointIdx];
              const nU = Number.isFinite(nextWp.nx) ? nextWp.nx : (Number.isFinite(nextWp.u) ? nextWp.u : 0.25);
              const nV = Number.isFinite(nextWp.ny) ? nextWp.ny : (Number.isFinite(nextWp.v) ? nextWp.v : 0.25);
              navGoalX = THREE.MathUtils.lerp(xMin, xMax, nU) + (-segDy / segLen) * latOff;
              navGoalY = THREE.MathUtils.lerp(yMin, yMax, nV) + (segDx / segLen) * latOff;
            } else {
              e.waypointReached = true;
            }
          } else {
            navGoalX = wpX;
            navGoalY = wpY;
          }
        }

        const dxGoal = navGoalX - e.mesh.position.x;
        const dyGoal = navGoalY - e.mesh.position.y;
        const targetDx = steerToPartner ? dxPartner : (steerToHero ? dxHero : dxGoal);
        const targetDy = steerToPartner ? dyPartner : (steerToHero ? dyHero : dyGoal);
        const targetDist = Math.max(0.001, Math.hypot(targetDx, targetDy));

        let sepX = 0, sepY = 0;
        const jStart = Math.max(0, i - 10);
        const jEnd = Math.min(activeEnemies.length, i + 10);
        for (let j = jStart; j < jEnd; j++) {
          if (i === j) continue;
          const other = activeEnemies[j];
          if (other.dyingTimer >= 0) continue;
          const sx = e.mesh.position.x - other.mesh.position.x;
          const sy = e.mesh.position.y - other.mesh.position.y;
          const sd = Math.hypot(sx, sy);
          if (sd > 0.001 && sd < 0.52) {
            sepX += (sx / sd) * 0.42;
            sepY += (sy / sd) * 0.42;
          }
        }
        const sepMag = Math.hypot(sepX, sepY);
        if (sepMag > 0.58) {
          sepX = (sepX / sepMag) * 0.58;
          sepY = (sepY / sepMag) * 0.58;
        }

        const dirX = targetDx / targetDist + sepX;
        const dirY = targetDy / targetDist + sepY;
        moveDirX = dirX;
        moveDirY = dirY;
        const dirLen = Math.hypot(dirX, dirY) || 1.0;

        // Check Desktop Icon / Excel (.xlsx) Barricade Slow Aura & Office Enemy Speed Gimmicks
        let iconAuraMult = 1.0;
        for (let bIdx = 0; bIdx < desktopIconBarricades.length; bIdx++) {
          const bar = desktopIconBarricades[bIdx];
          if (bar.destroyed) continue;
          const dBar = Math.hypot(e.mesh.position.x - bar.wx, e.mesh.position.y - bar.wy);
          if (bar.kind === 'xlsx' && dBar <= 1.75) {
            iconAuraMult = 0.82; // 📊 Excel Data Slow Barricade (-18% move speed)
            break;
          }
        }
        if (e.officeId === 'overtime_clock' && e.slowTimer <= 0) {
          iconAuraMult *= 1.18; // ⏰ 야근 시계 직선 가속
        }

        const moveStep = e.speed * spdMult * iconAuraMult * dt;
        let nextX = e.mesh.position.x + (dirX / dirLen) * moveStep;
        let nextY = e.mesh.position.y + (dirY / dirLen) * moveStep;

        // Desktop Icon / Folder / Document 3D Barricade Hard Push-Out & Energy Wall Segment Blocking
        for (let bIdx = 0; bIdx < desktopIconBarricades.length; bIdx++) {
          const bar = desktopIconBarricades[bIdx];
          if (bar.destroyed || (bar.hp !== undefined && bar.hp <= 0)) continue;
          const bx = nextX - bar.wx;
          const by = nextY - bar.wy;
          const bDist = Math.hypot(bx, by);
          const minClear = (bar.radius || 0.40) + (e.isBoss ? 0.24 : 0.14);
          if (bDist > 0.001 && bDist < minClear) {
            const overlap = minClear - bDist;
            const nx = bx / bDist;
            const ny = by / bDist;
            nextX += nx * overlap;
            nextY += ny * overlap;
            e.collidedBarricade = bar;
          }
        }
        // Prevent enemies from walking through connected laser barrier walls between nearby intact icons
        for (let wi = 0; wi < desktopWallLinks.length; wi++) {
          const lnk = desktopWallLinks[wi];
          const a = lnk.a;
          const b = lnk.b;
          if (!a || !b || a.destroyed || b.destroyed || a.hp <= 0 || b.hp <= 0) continue;
          const abx = b.wx - a.wx;
          const aby = b.wy - a.wy;
          const abLen2 = abx * abx + aby * aby;
          if (abLen2 <= 0.01) continue;
          const tSeg = Math.max(0, Math.min(1, ((nextX - a.wx) * abx + (nextY - a.wy) * aby) / abLen2));
          const cx = a.wx + tSeg * abx;
          const cy = a.wy + tSeg * aby;
          const wxOff = nextX - cx;
          const wyOff = nextY - cy;
          const dWall = Math.hypot(wxOff, wyOff);
          const minWallClear = 0.32;
          if (dWall < minWallClear) {
            const abLen = Math.sqrt(abLen2);
            const pushX = dWall > 0.001 ? (wxOff / dWall) : (-aby / abLen);
            const pushY = dWall > 0.001 ? (wyOff / dWall) : (abx / abLen);
            nextX = cx + pushX * minWallClear;
            nextY = cy + pushY * minWallClear;
            // Assign closer endpoint icon as bash target if blocked
            const dA = Math.hypot(nextX - a.wx, nextY - a.wy);
            const dB = Math.hypot(nextX - b.wx, nextY - b.wy);
            e.collidedBarricade = dA <= dB ? a : b;
          }
        }

        if (Number.isFinite(nextX) && Number.isFinite(nextY)) {
          e.mesh.position.x = Math.max(xMin + 0.5, Math.min(xMax - 0.5, nextX));
          e.mesh.position.y = Math.max(yMin + 0.4, Math.min(yMax - 0.9, nextY));
          e.mesh.position.z = 0.0;
        }

        // Office Enemy Periodic Signature Callout Speech / Gimmick
        if (e.callout && typeof e.shoutCooldown === 'number') {
          e.shoutCooldown -= dt;
          if (e.shoutCooldown <= 0) {
            e.shoutCooldown = 7.5 + Math.random() * 5.0;
            if (e.officeId === 'dept_manager') {
              // 04 부장님: Cleanse slow on nearby allies
              for (let k = 0; k < activeEnemies.length; k++) {
                const ally = activeEnemies[k];
                if (ally.dyingTimer < 0 && Math.hypot(ally.mesh.position.x - e.mesh.position.x, ally.mesh.position.y - e.mesh.position.y) <= 2.6) {
                  ally.slowTimer = 0;
                }
              }
            }
            if (Math.random() < 0.42) {
              spawnFloatText(e.callout, e.mesh.position, e.officeSpec?.accentCss || '#fde047', 0.88);
            }
          }
        }

        facingSign = dirX >= 0 ? 1 : -1;
        const desiredYaw = facingSign * (0.85 - THREE.MathUtils.clamp(dirY / dirLen, -0.35, 0.35) * 0.22);
        e.modelHolder.rotation.y = THREE.MathUtils.lerp(e.modelHolder.rotation.y, desiredYaw, Math.min(1, dt * 8.0));
      } else {
        const lookDx = attackingHero
          ? dxHero
          : (attackingPartner
            ? dxPartner
            : (attackingBarricade && blockingBarricade ? (blockingBarricade.wx - e.mesh.position.x) : dxBase));
        facingSign = lookDx >= 0 ? 1 : -1;
        e.modelHolder.rotation.y = THREE.MathUtils.lerp(e.modelHolder.rotation.y, facingSign * 0.85, Math.min(1, dt * 10));

        e.atkCooldown -= dt;
        if (e.atkCooldown <= 0 && e.stunTimer <= 0) {
          e.atkCooldown = attackingBarricade
            ? (e.isBoss ? 0.62 : 0.78)
            : (e.roleKey === 'arcane_ranger' ? 2.2 : (e.isBoss ? 1.45 : 1.65));
          e.attackWindup = 1.0;
          setEnemyAnimState(e, 'ATTACK', 0.10);
          if (e.animFsm && e.animFsm.currentAction) {
            e.animFsm.currentAction.setEffectiveTimeScale(1.18);
          }

          const impactAttackingHero = attackingHero;
          const impactAttackingPartner = attackingPartner;
          const impactAttackingBase = attackingBase;
          const impactAttackingBarricade = attackingBarricade;
          const targetBarObj = blockingBarricade;
          const atkRole = e.isBoss ? 'boss' : (e.roleKey || 'vanguard');
          const runImpact = () => {
            if (e.disposed || e.dyingTimer >= 0 || (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE')) return;
            if (impactAttackingBarricade && targetBarObj) {
              const broken = damageDesktopIconBarricade(targetBarObj, e.isBoss ? 2 : 1, e);
              if (broken && e.collidedBarricade === targetBarObj) {
                e.collidedBarricade = null;
              }
              return;
            }
            if (e.roleKey === 'arcane_ranger') {
              const tType = impactAttackingHero ? 'hero' : (impactAttackingPartner ? 'partner' : 'base');
              const tPos = impactAttackingHero ? stageGroup.position : (impactAttackingPartner && partnerStageGroup ? partnerStageGroup.position : { x: baseX, y: baseY });
              spawnEnemyMagicProjectile(e.mesh.position, tPos, tType, e.atk);
            } else if (combatState.shieldBuffTimer > 0) {
              const sPos = impactAttackingHero ? stageGroup.position : (impactAttackingPartner && partnerStageGroup ? partnerStageGroup.position : defenseTowerGroup.position);
              spawnFloatText('🛡️ 절대방어!', sPos, '#38bdf8', 0.85);
            } else {
              const armorMult = Math.max(0.45, 1.0 - (rpgState.turrets.barricade || 0) * 0.08);
              const taken = Math.max(1, Math.round(e.atk * armorMult));

              if (impactAttackingBase) {
                applyBaseHit(taken, atkRole, '#f87171', '🏰 기지');
              } else if (impactAttackingPartner) {
                applyPartnerHit(taken, atkRole, '#fb923c');
              } else {
                applyHeroHit(taken, atkRole, '#f87171');
              }
            }
          };

          e.pendingAttackHit = true;
          e.attackFallbackTimer = 0.34;
          e.onAttackHitCallback = runImpact;
        }
      }

      // Drive Skeletal AnimationMixer FSM + Post-Mixer Additive Bone Layering + Weapon Sockets
      updateEnemyAnimationSystem(e, dt, elapsed, isMoving, spdMult, moveDirX, moveDirY, Math.hypot(moveDirX, moveDirY) || 1.0);
      if (combatState.mode !== 'SKIRMISH' && combatState.mode !== 'WAVE_DEFENSE') return;
    }

    // 4C. Ppong-ppong-i Hunter-Seeker Combat AI + Overdrive [E] Scaling
    const bones = typeof getRigBones === 'function' ? getRigBones() : null;
    const wepSpec = WEAPON_SPECS[rpgState.equippedWeapon] || WEAPON_SPECS.fist;
    const isOverdrive = combatState.overdriveTimer > 0;
    const hasteMult = (combatState.hasteBuffTimer > 0 ? 1.4 : 1.0) * (isOverdrive ? 1.55 : 1.0) * (tInfoLoop.cpmHasteMult || 1.0);
    const rageMult = (combatState.rageBuffTimer > 0 ? 1.65 : 1.0) * (isOverdrive ? 1.45 : 1.0);

    const desiredHeroScale = combatState.heroReviveTimer > 0 ? 0.24 : (isOverdrive ? 0.58 : 0.42);
    stageGroup.scale.setScalar(THREE.MathUtils.lerp(stageGroup.scale.x, desiredHeroScale, Math.min(1, dt * 8.0)));
    heroRightHandGroup.scale.setScalar(stageGroup.scale.x * 1.05);
    heroLeftHandGroup.scale.setScalar(stageGroup.scale.x * 1.05);
    heroBackQuiverGroup.scale.setScalar(stageGroup.scale.x * 1.05);

    if (combatState.heroReviveTimer > 0) {
      combatState.heroReviveTimer = Math.max(0, combatState.heroReviveTimer - dt);
      if (typeof playAnimation === 'function') playAnimation('Idle');
      stageGroup.position.set(baseX - 1.55, baseY + 1.05, 0.0);
      if (combatState.heroReviveTimer <= 0) {
        combatState.heroHp = Math.round(combatState.heroMaxHp * 0.60);
        combatState.heroInvulnTimer = 2.2;
        spawnShockwaveRing(stageGroup.position, 0x4ade80, 1.6);
        spawnFloatText('💚 영웅 부활!! (2.2s 무적)', stageGroup.position, '#4ade80', 1.15);
      }
    }

    // Kingshot Coin Collection Physics & Hero Walk-On Auto-Build Plots
    for (let ci = activeGoldCoins.length - 1; ci >= 0; ci--) {
      const c = activeGoldCoins[ci];
      c.mesh.rotation.y += dt * 7.5;
      if (c.hopTimer < c.hopDur) {
        c.hopTimer += dt;
        const u = Math.min(1.0, c.hopTimer / c.hopDur);
        c.mesh.position.x = THREE.MathUtils.lerp(c.mesh.position.x, c.targetX, dt * 8.0);
        c.mesh.position.y = THREE.MathUtils.lerp(c.mesh.position.y, c.targetY, dt * 8.0);
        c.mesh.position.z = 0.16 + Math.sin(u * Math.PI) * 0.65;
      } else {
        c.restTimer -= dt;
        const dHeroCoin = Math.hypot(stageGroup.position.x - c.mesh.position.x, stageGroup.position.y - c.mesh.position.y);
        if (dHeroCoin <= 2.4 || c.restTimer <= 0) {
          c.magnetized = true;
        }
        if (c.magnetized) {
          const hx = stageGroup.position.x - c.mesh.position.x;
          const hy = stageGroup.position.y + 0.55 - c.mesh.position.y;
          const hd = Math.hypot(hx, hy);
          if (hd <= 0.45) {
            projectilesGroup.remove(c.mesh);
            activeGoldCoins.splice(ci, 1);
            continue;
          }
          const cStep = Math.min(hd, 16.5 * dt);
          c.mesh.position.x += (hx / Math.max(0.01, hd)) * cStep;
          c.mesh.position.y += (hy / Math.max(0.01, hd)) * cStep;
          c.mesh.position.z = 0.25;
        } else {
          c.mesh.position.z = 0.14;
        }
      }
    }

    if (combatState.heroReviveTimer <= 0) {
      for (let pi = 0; pi < buildPads.length; pi++) {
        const pad = buildPads[pi];
        if (!pad || pad.type || pad.isLocked) continue;
        const dPad = Math.hypot(stageGroup.position.x - pad.group.position.x, stageGroup.position.y - pad.group.position.y);
        const needCost = pad.plotCost || 20;
        if (dPad <= 1.25 && (rpgState.gold || 0) >= needCost) {
          pad.walkBuildProgress = Math.min(1.0, (pad.walkBuildProgress || 0) + dt * 2.4);
          if (pad.walkRingMesh) {
            pad.walkRingMesh.visible = true;
            pad.walkRingMesh.scale.setScalar(0.6 + pad.walkBuildProgress * 0.55);
          }
          if (pad.walkBuildProgress >= 1.0) {
            quickBuildKingshotTowerAtPad(pad, 'ballista');
          }
        } else {
          pad.walkBuildProgress = Math.max(0, (pad.walkBuildProgress || 0) - dt * 3.0);
          if (pad.walkRingMesh) pad.walkRingMesh.visible = pad.walkBuildProgress > 0.05;
        }
      }
    }

    let targetEnemy = combatState.heroReviveTimer > 0 ? null : combatState.lockedTarget;
    if (combatState.heroReviveTimer <= 0 && (combatState.retargetTimer <= 0 || !targetEnemy || targetEnemy.hp <= 0 || targetEnemy.dyingTimer >= 0 || !activeEnemies.includes(targetEnemy))) {
      combatState.retargetTimer = 0.55;
      targetEnemy = null;
      let bestScore = 9999;
      for (let i = 0; i < activeEnemies.length; i++) {
        const cand = activeEnemies[i];
        if (cand.dyingTimer >= 0) continue;
        const dHero = Math.hypot(cand.mesh.position.x - stageGroup.position.x, cand.mesh.position.y - stageGroup.position.y);
        const dBase = Math.hypot(cand.mesh.position.x - baseX, cand.mesh.position.y - baseY);
        const rolePriority = (cand.roleKey === 'support_shaman' || cand.roleKey === 'arcane_ranger') ? -1.4 : 0.0;
        const breachEmergency = dBase < 3.6 ? -3.2 : 0.0;
        const score = dHero * 0.55 + dBase * 0.45 + rolePriority + breachEmergency;
        if (score < bestScore) {
          bestScore = score;
          targetEnemy = cand;
        }
      }
      combatState.lockedTarget = targetEnemy;
    }

    // Helper: fire actual weapon impact / projectile right at the animation Hit-Frame!
    const executeHeroAttackImpact = (pa) => {
      if (!pa) return;
      const tEnemy = (pa.target && pa.target.hp > 0 && pa.target.dyingTimer < 0 && activeEnemies.includes(pa.target))
        ? pa.target
        : targetEnemy;
      if (!tEnemy) return;
      const targetIdx = activeEnemies.indexOf(tEnemy);
      const dirS = (tEnemy.mesh.position.x - stageGroup.position.x) >= 0 ? 1 : -1;
      const wSpec = WEAPON_SPECS[pa.wepKey] || wepSpec;

      if (pa.wepKey === 'fist') {
        if (pa.isThirdCombo || pa.isOverdrive) {
          combatState.heroLeapTimer = 0.42;
          spawnShockwaveRing(tEnemy.mesh.position, 0xfacc15, pa.isOverdrive ? 1.85 : 1.35);
          if (pa.isThirdCombo) spawnFloatText('👊 승룡권 어퍼컷!!', stageGroup.position, '#facc15', 1.05);
          for (let j = activeEnemies.length - 1; j >= 0; j--) {
            if (activeEnemies[j].dyingTimer >= 0) continue;
            const dAoE = Math.hypot(activeEnemies[j].mesh.position.x - tEnemy.mesh.position.x, activeEnemies[j].mesh.position.y - tEnemy.mesh.position.y);
            if (dAoE <= (pa.isOverdrive ? 2.0 : 1.6)) damageEnemy(j, pa.dmg, true, 0, 0.25, wSpec.knockback * 1.2, wSpec.armorPen);
          }
        } else if (targetIdx !== -1) {
          spawnShockwaveRing(tEnemy.mesh.position, 0xfde047, 0.95);
          damageEnemy(targetIdx, pa.dmg, pa.isCrit, 0, 0, wSpec.knockback, wSpec.armorPen);
        }
      } else if (pa.wepKey === 'sword') {
        slashArcMesh.visible = true;
        if (slashArcMat.uniforms?.uOpacity) slashArcMat.uniforms.uOpacity.value = 0.94;
        slashArcMesh.position.set(stageGroup.position.x + dirS * 0.65, stageGroup.position.y + 0.62, 0.16);
        slashArcMesh.rotation.set(0, 0, pa.comboStep === 1 ? -0.85 : (pa.comboStep === 2 ? 0.15 : 0.72));
        slashArcMesh.scale.setScalar(pa.isThirdCombo ? 1.25 : 0.95);

        if (pa.isThirdCombo || pa.isOverdrive) {
          combatState.whirlwindTimer = 0.48;
          combatState.heroLeapTimer = 0.44;
          whirlwindMesh.visible = true;
          if (whirlwindMat.uniforms?.uOpacity) whirlwindMat.uniforms.uOpacity.value = 0.95;
          whirlwindMesh.position.set(stageGroup.position.x, stageGroup.position.y + 0.58, 0.16);
          if (pa.isThirdCombo) spawnFloatText('⚔️ 초승달 회전 참격!!', stageGroup.position, '#38bdf8', 1.08);
          for (let j = activeEnemies.length - 1; j >= 0; j--) {
            if (activeEnemies[j].dyingTimer >= 0) continue;
            const dAoE = Math.hypot(activeEnemies[j].mesh.position.x - stageGroup.position.x, activeEnemies[j].mesh.position.y - stageGroup.position.y);
            if (dAoE <= (pa.isOverdrive ? 2.4 : 2.0)) damageEnemy(j, pa.dmg, true, 0, 0.22, wSpec.knockback * 1.25, wSpec.armorPen);
          }
        } else if (targetIdx !== -1) {
          damageEnemy(targetIdx, pa.dmg, pa.isCrit, 0, 0, wSpec.knockback, wSpec.armorPen);
        }
      } else if (pa.wepKey === 'bow') {
        const launchOrigin = new THREE.Vector3();
        if (heroLeftHandGroup) heroLeftHandGroup.getWorldPosition(launchOrigin);
        else launchOrigin.set(stageGroup.position.x + dirS * 0.35, stageGroup.position.y + 0.68, 0.12);
        if (pa.isThirdCombo || pa.isOverdrive) {
          if (pa.isThirdCombo) spawnFloatText('🏹 멀티샷 3연발!!', stageGroup.position, '#4ade80', 1.05);
          let shots = 0;
          for (let j = 0; j < activeEnemies.length && shots < 3; j++) {
            if (activeEnemies[j].dyingTimer < 0) {
              spawnBowArrowProjectile(launchOrigin, activeEnemies[j], pa.dmg * 0.85, true, wSpec.armorPen);
              shots++;
            }
          }
          while (shots < 3) {
            spawnBowArrowProjectile(launchOrigin, tEnemy, pa.dmg * 0.65, true, wSpec.armorPen);
            shots++;
          }
        } else {
          spawnBowArrowProjectile(launchOrigin, tEnemy, pa.dmg, pa.isCrit, wSpec.armorPen);
        }
      } else if (pa.wepKey === 'gun') {
        combatState.muzzleFlashTimer = 0.16;
        const muzzleOrigin = new THREE.Vector3();
        if (gunMuzzleFlashMesh) {
          gunMuzzleFlashMesh.getWorldPosition(muzzleOrigin);
        } else {
          muzzleOrigin.set(stageGroup.position.x + dirS * 0.50, stageGroup.position.y + 0.66, 0.14);
        }
        spawnParticleBurst(muzzleOrigin, 0xfde047, 7, 1.1);
        if (pa.isThirdCombo) spawnFloatText('🔫 플라즈마 폭발탄!!', stageGroup.position, '#f43f5e', 1.08);
        spawnGunBulletProjectile(muzzleOrigin, tEnemy, pa.dmg, pa.isCrit, pa.isThirdCombo || pa.isOverdrive, 0, wSpec.armorPen);
      }
    };

    // Manual Movement (Arrow keys or Click/Drag on battlefield) + Simultaneous Rapid Arrow Fire!
    let manualMoving = false;
    if (combatState.heroReviveTimer <= 0) {
      let ax = 0;
      let ay = 0;
      if (heldArrowKeys.has('ArrowLeft')) ax -= 1;
      if (heldArrowKeys.has('ArrowRight')) ax += 1;
      if (heldArrowKeys.has('ArrowUp')) ay += 1;
      if (heldArrowKeys.has('ArrowDown')) ay -= 1;
      const moveSpeedHero = 5.4 * Math.min(1.55, hasteMult) * combatState.bentoSpdMult;
      if (ax !== 0 || ay !== 0) {
        manualMoving = true;
        const aLen = Math.hypot(ax, ay);
        stageGroup.position.x = THREE.MathUtils.clamp(stageGroup.position.x + (ax / aLen) * moveSpeedHero * dt, xMin + 0.7, xMax - 0.7);
        stageGroup.position.y = THREE.MathUtils.clamp(stageGroup.position.y + (ay / aLen) * moveSpeedHero * dt, yMin + 0.5, yMax - 0.85);
        stageGroup.position.z = 0.0;
        if (!targetEnemy && typeof setStageYawOverride === 'function') setStageYawOverride(ax >= 0 ? 1.05 : -1.05);
      } else if (combatState.manualMoveTarget) {
        const mdx = combatState.manualMoveTarget.x - stageGroup.position.x;
        const mdy = combatState.manualMoveTarget.y - stageGroup.position.y;
        const md = Math.hypot(mdx, mdy);
        if (md > 0.16) {
          manualMoving = true;
          const step = Math.min(md, moveSpeedHero * dt);
          stageGroup.position.x += (mdx / md) * step;
          stageGroup.position.y += (mdy / md) * step;
          stageGroup.position.z = 0.0;
          if (!targetEnemy && typeof setStageYawOverride === 'function') setStageYawOverride(mdx >= 0 ? 1.05 : -1.05);
        } else {
          combatState.manualMoveTarget = null;
        }
      }
      if (combatState.manualMoveClearCd > 0) {
        combatState.manualMoveClearCd -= dt;
        if (combatState.manualMoveClearCd <= 0 && !combatState.manualPointerDown) combatState.manualMoveTarget = null;
      }
    }

    if (targetEnemy) {
      const dx = targetEnemy.mesh.position.x - stageGroup.position.x;
      const dy = targetEnemy.mesh.position.y - stageGroup.position.y;
      const dist = Math.hypot(dx, dy);
      const dirSign = dx >= 0 ? 1 : -1;
      const desiredYaw = dirSign * (1.08 - THREE.MathUtils.clamp(dy / Math.max(0.5, dist), -0.35, 0.35) * 0.18);
      if (typeof setStageYawOverride === 'function') setStageYawOverride(desiredYaw);

      const targetAimPitch = THREE.MathUtils.clamp(Math.atan2(dy, Math.max(0.6, Math.abs(dx))), -0.68, 0.68);
      combatState.aimPitch = THREE.MathUtils.lerp(combatState.aimPitch || 0, targetAimPitch, Math.min(1, dt * 10.0));

      const kingshotFireRange = Math.max(8.2, wepSpec.engageRange || 7.4);
      if (!manualMoving) {
        const shouldKiteBack = dist < 2.35 && combatState.slashAnimTimer <= 0 && (stageGroup.position.x < xMax - 1.2);
        if (dist > kingshotFireRange && combatState.slashAnimTimer <= 0) {
          if (typeof playAnimation === 'function') playAnimation('Run');
          if (typeof setHeroAnimTimeScale === 'function') setHeroAnimTimeScale(0.96);
          const heroMoveSpeed = 4.9 * Math.min(1.55, hasteMult) * combatState.bentoSpdMult;
          const step = Math.min(dist - kingshotFireRange * 0.85, heroMoveSpeed * dt);
          stageGroup.position.x = Math.max(xMin + 0.6, Math.min(xMax - 0.6, stageGroup.position.x + (dx / dist) * step));
          stageGroup.position.y = Math.max(yMin + 0.4, Math.min(yMax - 0.9, stageGroup.position.y + (dy / dist) * step));
          stageGroup.position.z = 0.0;
        } else if (shouldKiteBack && dist > 0.05) {
          if (typeof playAnimation === 'function') playAnimation('Walk');
          const kiteStep = 2.35 * dt;
          stageGroup.position.x = Math.max(xMin + 0.6, Math.min(xMax - 0.6, stageGroup.position.x - (dx / dist) * kiteStep));
          stageGroup.position.y = Math.max(yMin + 0.4, Math.min(yMax - 0.9, stageGroup.position.y - (dy / dist) * kiteStep * 0.5));
        } else if (typeof playAnimation === 'function' && combatState.slashAnimTimer <= 0) {
          playAnimation('Idle');
        }
      } else if (typeof playAnimation === 'function') {
        playAnimation('Run');
      }

      // Kingshot Hero shoots rapid multi-arrows while running OR standing, plus equips selected weapon special!
      if (dist <= kingshotFireRange) {
        const effectiveRate = Math.min(2.80, combatState.bentoSpdMult * hasteMult * 1.45);
        combatState.attackCooldown -= dt * effectiveRate;
        if (combatState.attackCooldown <= 0) {
          combatState.attackCooldown = 1.0 / Math.max(0.55, combatState.heroAps * 1.65);
          combatState.comboStep = (combatState.comboStep + 1) % 3;
          const isThirdCombo = combatState.comboStep === 2;
          const critChance = 0.22 + (tInfoLoop.critChance || 0);
          const critMult = Math.max(1.25, tInfoLoop.critMult || 1.50);
          const isCrit = isThirdCombo || Math.random() < critChance;
          const dmg = Math.max(10, Math.round(combatState.heroAtk * 0.72 * combatState.bentoAtkMult * rageMult * (isThirdCombo ? 1.35 : (isCrit ? critMult : 1.0))));

          if (wepSpec.key === 'sword' && dist <= 2.35) {
            const animDur = 0.48;
            combatState.slashAnimDur = animDur;
            combatState.slashAnimTimer = animDur;
            combatState.pendingAttack = {
              fired: false,
              hitRatio: 0.35,
              wepKey: 'sword',
              comboStep: combatState.comboStep,
              isThirdCombo,
              isCrit,
              isOverdrive,
              dmg: dmg * 1.45,
              target: targetEnemy,
            };
          } else {
            // Instant Kingshot rapid white-gold arrow volley (2~3 fast arrows into the horde front!)
            const launchOrigin = new THREE.Vector3(stageGroup.position.x + dirSign * 0.38, stageGroup.position.y + 0.65, 0.18);
            const arrowCount = (isThirdCombo || isOverdrive) ? 3 : 2;
            const shotIndices = [];
            for (let j = 0; j < activeEnemies.length && shotIndices.length < arrowCount; j++) {
              if (activeEnemies[j].dyingTimer < 0 && Math.hypot(activeEnemies[j].mesh.position.x - stageGroup.position.x, activeEnemies[j].mesh.position.y - stageGroup.position.y) <= kingshotFireRange + 1.2) {
                shotIndices.push(activeEnemies[j]);
              }
            }
            if (shotIndices.length === 0) shotIndices.push(targetEnemy);
            for (let s = 0; s < arrowCount; s++) {
              const tPick = shotIndices[s % shotIndices.length];
              spawnRibbonSegment(launchOrigin, { x: tPick.mesh.position.x, y: tPick.mesh.position.y + 0.48, z: 0.16 }, 0xffffff, 0.08, 0.13, true);
              spawnBowArrowProjectile(launchOrigin, tPick, dmg, isCrit && s === 0, 0.25, 'hero');
            }
            if (isCrit) {
              spawnParticleBurst({ x: targetEnemy.mesh.position.x, y: targetEnemy.mesh.position.y + 0.45, z: 0.2 }, 0xbae6fd, 4, 0.85);
            }
          }
        }
      }
    } else {
      const homeX = baseX - 1.55;
      const homeY = baseY + 1.05;
      if (combatState.heroReviveTimer <= 0 && !manualMoving) {
        const dxHome = homeX - stageGroup.position.x;
        const dyHome = homeY - stageGroup.position.y;
        const dHome = Math.hypot(dxHome, dyHome);
        if (dHome > 0.28) {
          if (typeof setHeroAnimTimeScale === 'function') setHeroAnimTimeScale(1.0);
          if (typeof playAnimation === 'function') playAnimation('Walk');
          const step = Math.min(dHome, 2.8 * dt);
          stageGroup.position.x += (dxHome / dHome) * step;
          stageGroup.position.y += (dyHome / dHome) * step;
          stageGroup.position.z = 0.0;
          if (typeof setStageYawOverride === 'function') setStageYawOverride(dxHome >= 0 ? 0.95 : -0.95);
        } else {
          if (typeof setHeroAnimTimeScale === 'function') setHeroAnimTimeScale(1.0);
          if (typeof playAnimation === 'function') playAnimation('Idle');
          if (typeof setStageYawOverride === 'function') setStageYawOverride(-0.85);
        }
      } else if (manualMoving && typeof playAnimation === 'function') {
        playAnimation('Run');
      }
    }

    heroCombatShadow.position.set(stageGroup.position.x, stageGroup.position.y + 0.004, 0.0);
    if (heroCrownGroup.visible) {
      heroCrownGroup.position.set(stageGroup.position.x, stageGroup.position.y + 1.12 * (stageGroup.scale.y / 0.44), 0.16);
      heroCrownGroup.scale.setScalar(stageGroup.scale.x * 1.15);
    }
    if (heroCapeGroup.visible) {
      heroCapeGroup.position.set(stageGroup.position.x, stageGroup.position.y + 0.56 * (stageGroup.scale.y / 0.44), 0.04);
      heroCapeGroup.rotation.y = stageGroup.rotation.y;
      heroCapeGroup.scale.setScalar(stageGroup.scale.x * 1.05);
    }

    // 4D-2. Dual-Hero Partner Sanctuary Star-Orb Guardian AI & [E] Synchro Tether
    if (partnerStageGroup && partnerStageGroup.visible) {
      const guardX = baseX + 2.35;
      const guardY = baseY + 1.45;
      if (partnerStaffOrb) {
        partnerStaffOrb.rotation.y += dt * 2.4;
        partnerStaffOrb.position.y = 1.48 + Math.sin(elapsed * 3.1) * 0.10;
      }
      if (partnerAuraRing) {
        partnerAuraRing.rotation.z -= dt * 1.1;
      }

      if (combatState.partnerReviveTimer > 0) {
        combatState.partnerReviveTimer = Math.max(0, combatState.partnerReviveTimer - dt);
        partnerStageGroup.scale.setScalar(THREE.MathUtils.lerp(partnerStageGroup.scale.x, 0.24, Math.min(1, dt * 8.0)));
        partnerStageGroup.position.set(guardX, guardY, 0.0);
        if (typeof playPartnerAnimation === 'function') playPartnerAnimation('Idle');
        if (combatState.partnerReviveTimer <= 0) {
          combatState.partnerHp = Math.round(combatState.partnerMaxHp * 0.60);
          combatState.partnerInvulnTimer = 2.2;
          spawnShockwaveRing(partnerStageGroup.position, 0x4ade80, 1.6);
          spawnFloatText(`💚 ${PARTNER_NAME_KR} 부활!! (2.2s 무적)`, partnerStageGroup.position, '#fde047', 1.15);
        }
      } else {
        const wantPScale = isOverdrive ? 0.56 : 0.42;
        partnerStageGroup.scale.setScalar(THREE.MathUtils.lerp(partnerStageGroup.scale.x, wantPScale, Math.min(1, dt * 8.0)));

        // Pick closest enemy threatening sanctuary within 12.5u leash, or assist Hero's lockedTarget!
        let pTarget = null;
        let pBest = 9999;
        for (let ei = 0; ei < aliveEnemies.length; ei++) {
          const en = aliveEnemies[ei];
          const dBaseEn = Math.hypot(en.mesh.position.x - baseX, en.mesh.position.y - baseY);
          if (dBaseEn <= 12.5 && dBaseEn < pBest) {
            pBest = dBaseEn;
            pTarget = en;
          }
        }
        if (!pTarget && targetEnemy && targetEnemy.dyingTimer < 0) {
          pTarget = targetEnemy;
          pBest = Math.hypot(pTarget.mesh.position.x - baseX, pTarget.mesh.position.y - baseY);
        }

        if (pTarget) {
          const isThreatCloseToBase = pBest < 4.5;
          const desiredX = isThreatCloseToBase
            ? THREE.MathUtils.lerp(baseX, pTarget.mesh.position.x, 0.45)
            : THREE.MathUtils.clamp(pTarget.mesh.position.x - 2.1, baseX + 0.5, baseX + 10.5);
          const desiredY = isThreatCloseToBase
            ? THREE.MathUtils.lerp(baseY, pTarget.mesh.position.y, 0.45)
            : THREE.MathUtils.clamp(pTarget.mesh.position.y, yMin + 0.6, baseY + 8.0);
          const pdx = desiredX - partnerStageGroup.position.x;
          const pdy = desiredY - partnerStageGroup.position.y;
          const pDist = Math.hypot(pdx, pdy);
          if (pDist > 0.35) {
            const pStep = Math.min(pDist, (isThreatCloseToBase ? 4.4 : 3.6) * dt);
            partnerStageGroup.position.x += (pdx / pDist) * pStep;
            partnerStageGroup.position.y += (pdy / pDist) * pStep;
            if (typeof playPartnerAnimation === 'function') playPartnerAnimation('Run');
          } else if (typeof playPartnerAnimation === 'function') {
            playPartnerAnimation('Idle');
          }
          const faceDx = pTarget.mesh.position.x - partnerStageGroup.position.x;
          partnerStageGroup.rotation.y = THREE.MathUtils.lerp(partnerStageGroup.rotation.y, faceDx >= 0 ? 0.85 : -0.85, Math.min(1, dt * 8.0));

          combatState.partnerCooldown = Math.max(0, (combatState.partnerCooldown || 0) - dt * hasteMult);
          if (combatState.partnerCooldown <= 0) {
            combatState.partnerCooldown = 0.80;
            const orbOrigin = partnerStageGroup.position.clone().add(new THREE.Vector3(0, 0.65, 0.15));
            spawnPartnerStarProjectile(orbOrigin, pTarget, combatState.partnerAtk * rageMult);
          }
        } else {
          const escortX = combatState.heroHp > 0 ? THREE.MathUtils.clamp(stageGroup.position.x - 1.6, baseX + 1.2, baseX + 7.5) : guardX;
          const escortY = combatState.heroHp > 0 ? THREE.MathUtils.clamp(stageGroup.position.y + 0.55, yMin + 0.6, yMax - 1.2) : guardY;
          const pdx = escortX - partnerStageGroup.position.x;
          const pdy = escortY - partnerStageGroup.position.y;
          const pDist = Math.hypot(pdx, pdy);
          if (pDist > 0.25) {
            const pStep = Math.min(pDist, 2.8 * dt);
            partnerStageGroup.position.x += (pdx / pDist) * pStep;
            partnerStageGroup.position.y += (pdy / pDist) * pStep;
            if (typeof playPartnerAnimation === 'function') playPartnerAnimation('Walk');
          } else if (typeof playPartnerAnimation === 'function') {
            playPartnerAnimation('Idle');
          }
          partnerStageGroup.rotation.y = THREE.MathUtils.lerp(partnerStageGroup.rotation.y, 0.72, Math.min(1, dt * 8.0));
        }

        // Starfall Nova AoE Slow + Team/Nexus 3.5% Heal every 6.5s
        combatState.partnerNovaCd = Math.max(0, (combatState.partnerNovaCd || 0) - dt);
        if (combatState.partnerNovaCd <= 0) {
          let nearCount = 0;
          for (let ei = 0; ei < aliveEnemies.length; ei++) {
            const en = aliveEnemies[ei];
            if (Math.hypot(en.mesh.position.x - partnerStageGroup.position.x, en.mesh.position.y - partnerStageGroup.position.y) <= 3.8) {
              nearCount++;
            }
          }
          if (nearCount >= 2) {
            combatState.partnerNovaCd = 6.5;
            const novaDmg = combatState.partnerAtk * (getTypingLevelInfo().level >= 5 ? 1.85 : 1.25);
            spawnShockwaveRing(partnerStageGroup.position, 0x4ade80, 2.6);
            spawnFloatText(`🌟 ${PARTNER_NAME_KR} 별빛 파동!`, partnerStageGroup.position, '#fde047', 1.08);
            combatState.heroHp = Math.min(combatState.heroMaxHp, combatState.heroHp + Math.round(combatState.heroMaxHp * 0.035));
            combatState.partnerHp = Math.min(combatState.partnerMaxHp, combatState.partnerHp + Math.round(combatState.partnerMaxHp * 0.035));
            combatState.baseHp = Math.min(combatState.baseMaxHp, combatState.baseHp + Math.round(combatState.baseMaxHp * 0.035));
            if (towerHpBar) setPillBarValues(towerHpBar, combatState.baseHp / Math.max(1, combatState.baseMaxHp));
            for (let j = activeEnemies.length - 1; j >= 0; j--) {
              if (activeEnemies[j].dyingTimer >= 0) continue;
              if (Math.hypot(activeEnemies[j].mesh.position.x - partnerStageGroup.position.x, activeEnemies[j].mesh.position.y - partnerStageGroup.position.y) <= 3.8) {
                damageEnemy(j, Math.round(novaDmg), true, 2.2, 0, 0.6, 0.3, 'partner');
              }
            }
          }
        }
      }
      partnerCombatShadow.position.set(partnerStageGroup.position.x, partnerStageGroup.position.y + 0.004, 0.0);

      // Synchro Rainbow-Gold Tether Beam between Hero and Partner during [E] Overdrive!
      if (synchroBeamMesh) {
        const showSync = isOverdrive && combatState.heroHp > 0 && combatState.partnerHp > 0;
        synchroBeamMesh.visible = showSync;
        if (showSync) {
          const hx = stageGroup.position.x;
          const hy = stageGroup.position.y + 0.55;
          const ppx = partnerStageGroup.position.x;
          const ppy = partnerStageGroup.position.y + 0.55;
          const bDist = Math.hypot(ppx - hx, ppy - hy);
          synchroBeamMesh.position.set((hx + ppx) * 0.5, (hy + ppy) * 0.5, 0.16);
          synchroBeamMesh.scale.set(1.0, Math.max(0.1, bDist), 1.0);
          synchroBeamMesh.rotation.z = Math.atan2(ppy - hy, ppx - hx) - Math.PI / 2;
        }
      }
    }

    // 4D. Hero Leap Arc + Full-Body Multi-Phase Combat Choreography & Dynamic Weapon Rotation
    if (combatState.heroLeapTimer > 0) {
      combatState.heroLeapTimer -= dt;
      const u = 1.0 - Math.max(0, combatState.heroLeapTimer) / 0.44;
      characterPivot.position.y = Math.sin(u * Math.PI) * 0.46;
    } else {
      characterPivot.position.y = THREE.MathUtils.lerp(characterPivot.position.y, 0, 1.0 - Math.exp(-14 * dt));
    }

    const smoothStep = (e0, e1, x) => {
      const t = Math.max(0, Math.min(1, (x - e0) / Math.max(0.0001, e1 - e0)));
      return t * t * (3 - 2 * t);
    };

    // Per-frame weapon dynamic orientation offsets (applied to heroRightHandGroup / heroLeftHandGroup)
    let wepPitchOffset = 0.18;
    let wepYawOffset = 0.0;
    let wepRollOffset = 0.0;
    let bowPitchOffset = 0.0;

    if (bones && addBoneEulerOffset) {
      if (combatState.slashAnimTimer > 0) {
        combatState.slashAnimTimer = Math.max(0, combatState.slashAnimTimer - dt);
        const dur = Math.max(0.25, combatState.slashAnimDur || 0.80);
        const p = Math.max(0, Math.min(1, 1.0 - combatState.slashAnimTimer / dur));

        // Trigger weapon damage / slash / gunshot / arrow release at exact Hit-Frame!
        if (combatState.pendingAttack && !combatState.pendingAttack.fired && p >= combatState.pendingAttack.hitRatio) {
          combatState.pendingAttack.fired = true;
          executeHeroAttackImpact(combatState.pendingAttack);
        }
        if (combatState.slashAnimTimer <= 0) {
          combatState.pendingAttack = null;
        }

        if (wepSpec.key === 'sword') {
          // 3-Phase Natural Sword Cleave: Wind-Up (0..0.32) -> Explosive Slash (0.32..0.58) -> Follow-Through & Recover (0.58..1.0)
          const wind = smoothStep(0.0, 0.30, p) * (1.0 - smoothStep(0.30, 0.42, p));
          const cleave = smoothStep(0.30, 0.56, p) * (1.0 - smoothStep(0.68, 1.0, p));
          const combo = combatState.comboStep;
          if (combo === 0) {
            // Overhead Right-to-Left Diagonal Cleave
            if (bones.spine) addBoneEulerOffset(bones.spine, -0.18 * wind + 0.24 * cleave, -0.42 * wind + 0.46 * cleave, 0);
            if (bones.chest) addBoneEulerOffset(bones.chest, -0.12 * wind + 0.18 * cleave, -0.32 * wind + 0.40 * cleave, 0);
            if (bones.head) addBoneEulerOffset(bones.head, 0.08 * wind - 0.10 * cleave, 0.32 * wind - 0.32 * cleave, 0);
            if (bones.rightArm) addBoneEulerOffset(bones.rightArm, -0.18 * wind + 0.10 * cleave, 0.52 * wind - 1.32 * cleave, 1.35 * wind - 0.55 * cleave);
            if (bones.rightForeArm) addBoneEulerOffset(bones.rightForeArm, 0, -0.95 * wind - 0.35 * cleave, 0);
            if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, -0.35 * wind + 0.45 * cleave, 0.42 * cleave);
            wepPitchOffset = -0.78 * wind + 1.55 * cleave;
            wepYawOffset = -0.35 * wind + 0.72 * cleave;
            wepRollOffset = -0.45 * wind + 0.55 * cleave;
          } else if (combo === 1) {
            // Reverse Sweeping Horizontal Backhand Slash
            if (bones.spine) addBoneEulerOffset(bones.spine, 0.10 * wind + 0.16 * cleave, 0.48 * wind - 0.52 * cleave, 0);
            if (bones.chest) addBoneEulerOffset(bones.chest, 0.08 * cleave, 0.36 * wind - 0.44 * cleave, 0);
            if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -1.25 * wind + 0.65 * cleave, 0.15 * wind + 0.42 * cleave);
            if (bones.rightForeArm) addBoneEulerOffset(bones.rightForeArm, 0, -0.75 * wind - 0.25 * cleave, 0);
            wepPitchOffset = 1.15 * (wind + cleave * 0.9);
            wepYawOffset = 0.95 * wind - 1.15 * cleave;
            wepRollOffset = 1.25 * (wind * 0.5 + cleave);
          } else {
            // Finisher: 360° Leaping Whirlwind Overhead Slam
            const spinA = smoothStep(0.18, 0.78, p) * Math.PI * 2.0;
            if (bones.hips) addBoneEulerOffset(bones.hips, 0, spinA, 0);
            if (bones.spine) addBoneEulerOffset(bones.spine, -0.25 * wind + 0.34 * cleave, 0, 0);
            if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -0.95 * cleave, 1.55 * wind - 0.42 * cleave);
            if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, 0.85 * cleave, -0.85 * wind);
            wepPitchOffset = -0.55 * wind + 1.85 * cleave;
            wepYawOffset = spinA * 0.35;
            wepRollOffset = 0.65 * cleave;
          }
        } else if (wepSpec.key === 'gun') {
          // 3-Phase Natural Gun Aim -> Fire & Recoil Kick -> Smooth Sight Settle
          const aim = smoothStep(0.0, 0.24, p) * (1.0 - smoothStep(0.76, 1.0, p));
          const recoil = smoothStep(0.32, 0.42, p) * (1.0 - smoothStep(0.42, 0.72, p));
          const aimP = combatState.aimPitch || 0;
          if (bones.spine) addBoneEulerOffset(bones.spine, -0.14 * recoil, -0.26 * aim, 0);
          if (bones.chest) addBoneEulerOffset(bones.chest, -0.12 * recoil, -0.22 * aim, 0);
          if (bones.head) addBoneEulerOffset(bones.head, -0.06 * recoil - aimP * 0.35 * aim, 0.36 * aim, 0);
          // Raise right arm straight ahead on target, kick upward on recoil
          if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -1.18 * aim + 0.16 * recoil, (0.18 + aimP * 0.65) * aim + 0.46 * recoil);
          if (bones.rightForeArm) addBoneEulerOffset(bones.rightForeArm, 0, -0.22 * aim - 0.35 * recoil, 0);
          // Left arm braces steadily across chest
          if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, 0.92 * aim, -0.12 * aim + 0.15 * recoil);
          if (bones.leftForeArm) addBoneEulerOffset(bones.leftForeArm, 0, 0.58 * aim, 0);
          wepPitchOffset = -aimP * aim - 0.42 * recoil;
          wepYawOffset = 0.06 * aim;
          wepRollOffset = 0.0;
        } else if (wepSpec.key === 'bow') {
          // 3-Phase Bow Draw -> Hold -> Crisp Release Snap
          const draw = smoothStep(0.0, 0.44, p) * (1.0 - smoothStep(0.46, 0.60, p));
          const holdPose = smoothStep(0.0, 0.22, p) * (1.0 - smoothStep(0.78, 1.0, p));
          const releaseSnap = smoothStep(0.46, 0.56, p) * (1.0 - smoothStep(0.62, 0.95, p));
          const aimP = combatState.aimPitch || 0;
          if (bones.spine) addBoneEulerOffset(bones.spine, 0, 0.38 * holdPose, 0);
          if (bones.chest) addBoneEulerOffset(bones.chest, 0, 0.30 * holdPose, 0);
          if (bones.head) addBoneEulerOffset(bones.head, -aimP * 0.3 * holdPose, -0.52 * holdPose, 0);
          // Left arm extends Bow_Golden straight toward target
          if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, 1.18 * holdPose, (-0.15 - aimP * 0.5) * holdPose);
          // Right arm draws bowstring back to cheek, then snaps open
          if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -0.45 * holdPose + 0.72 * draw + 0.45 * releaseSnap, 0.38 * draw);
          if (bones.rightForeArm) addBoneEulerOffset(bones.rightForeArm, 0, -1.25 * draw - 0.35 * releaseSnap, 0);
          bowPitchOffset = -aimP * holdPose;
        } else {
          // Fist: Crisp 1-2-Uppercut Boxing Combo with torso snap
          const wind = smoothStep(0.0, 0.28, p) * (1.0 - smoothStep(0.28, 0.40, p));
          const punch = smoothStep(0.28, 0.50, p) * (1.0 - smoothStep(0.62, 1.0, p));
          if (combatState.comboStep === 0) {
            if (bones.chest) addBoneEulerOffset(bones.chest, 0.14 * punch, -0.32 * wind + 0.44 * punch, 0);
            if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, -0.35 * wind + 1.38 * punch, -0.25 * punch);
            if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -0.55 * punch, 0.22);
          } else if (combatState.comboStep === 1) {
            if (bones.chest) addBoneEulerOffset(bones.chest, 0.16 * punch, 0.35 * wind - 0.48 * punch, 0);
            if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, 0.35 * wind - 1.42 * punch, 0.28 * punch);
            if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, 0.55 * punch, -0.22);
          } else {
            // Dragon Uppercut
            if (bones.spine) addBoneEulerOffset(bones.spine, 0.24 * wind - 0.28 * punch, -0.36 * punch, 0);
            if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -1.15 * punch, -0.35 * wind + 1.55 * punch);
            if (bones.leftArm) addBoneEulerOffset(bones.leftArm, 0, 0.65 * punch, -0.65 * punch);
          }
        }
      } else if (wepSpec.key === 'gun' && targetEnemy) {
        // Ready-aim tactical gun stance between shots
        if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -0.82, 0.10 + (combatState.aimPitch || 0) * 0.4);
        wepPitchOffset = -(combatState.aimPitch || 0) * 0.65;
      } else if (wepSpec.key === 'sword' && targetEnemy) {
        // Ready knight combat guard stance
        if (bones.rightArm) addBoneEulerOffset(bones.rightArm, 0, -0.38, 0.22);
        wepPitchOffset = 0.28;
      }

      if (bones.rightHand) {
        bones.rightHand.getWorldPosition(tmpHandR);
        heroRightHandGroup.position.copy(tmpHandR);
        heroRightHandGroup.rotation.order = 'YXZ';
        heroRightHandGroup.rotation.set(wepPitchOffset, stageGroup.rotation.y + wepYawOffset, wepRollOffset);
      }
      if (bones.leftHand) {
        bones.leftHand.getWorldPosition(tmpHandL);
        heroLeftHandGroup.position.copy(tmpHandL);
        heroLeftHandGroup.rotation.order = 'YXZ';
        heroLeftHandGroup.rotation.set(bowPitchOffset, stageGroup.rotation.y, 0);
      }
      if (bones.chest && heroBackQuiverGroup.visible) {
        bones.chest.getWorldPosition(tmpChest);
        heroBackQuiverGroup.position.set(tmpChest.x - Math.sin(stageGroup.rotation.y) * 0.20, tmpChest.y + 0.04, tmpChest.z - Math.cos(stageGroup.rotation.y) * 0.20);
        heroBackQuiverGroup.rotation.y = stageGroup.rotation.y;
      }
    }

    if (gunMuzzleFlashMesh) {
      const fMats = gunMuzzleFlashMesh.userData.mats || (gunMuzzleFlashMesh.material ? [gunMuzzleFlashMesh.material] : []);
      if (combatState.muzzleFlashTimer > 0) {
        combatState.muzzleFlashTimer -= dt;
        const fOp = Math.min(1.0, combatState.muzzleFlashTimer / 0.14);
        fMats.forEach((m) => { if (m) m.opacity = 0.95 * fOp; });
        gunMuzzleFlashMesh.scale.setScalar(0.85 + Math.random() * 0.65);
        gunMuzzleFlashMesh.rotation.z += dt * 24.0;
      } else {
        fMats.forEach((m) => { if (m) m.opacity = 0.0; });
      }
    }

    if (slashArcMesh.visible) {
      const nextOp = (slashArcMat.uniforms?.uOpacity?.value || 0) - dt * 3.2;
      if (slashArcMat.uniforms?.uOpacity) slashArcMat.uniforms.uOpacity.value = Math.max(0, nextOp);
      if (nextOp <= 0) slashArcMesh.visible = false;
    }
    if (whirlwindMesh.visible) {
      whirlwindMesh.rotation.z += dt * 16.0;
      const nextWh = (whirlwindMat.uniforms?.uOpacity?.value || 0) - dt * 2.5;
      if (whirlwindMat.uniforms?.uOpacity) whirlwindMat.uniforms.uOpacity.value = Math.max(0, nextWh);
      if (nextWh <= 0) whirlwindMesh.visible = false;
    }

    // 4E. Update Projectiles (Hero & Turrets) — AoE shells detonate at last coordinates even if target dies mid-flight!
    const releaseProjectileReservation = (proj) => {
      if (proj && proj.reservedDmg && proj.target) {
        proj.target.pendingIncomingDmg = Math.max(0, (proj.target.pendingIncomingDmg || 0) - proj.reservedDmg);
        proj.reservedDmg = 0;
      }
    };

    for (let i = activeProjectiles.length - 1; i >= 0; i--) {
      const p = activeProjectiles[i];
      const targetAlive = !!(p.target && p.target.hp > 0 && p.target.dyingTimer < 0 && activeEnemies.includes(p.target));
      if (targetAlive) {
        p.lastX = p.target.mesh.position.x;
        p.lastY = p.target.mesh.position.y;
      } else if (!p.isFrostSplash && !p.isExplosive) {
        releaseProjectileReservation(p);
        disposeProjectileMesh(p.mesh);
        activeProjectiles.splice(i, 1);
        continue;
      }

      if (p.isParabolicArrow) {
        p.elapsed += dt;
        const u = Math.min(1.0, p.elapsed / p.duration);
        const endX = targetAlive ? p.target.mesh.position.x : (p.lastX ?? p.startPos.x);
        const endY = targetAlive ? p.target.mesh.position.y : (p.lastY ?? p.startPos.y);
        const curX = THREE.MathUtils.lerp(p.startPos.x, endX, u);
        const curY = THREE.MathUtils.lerp(p.startPos.y, endY + 0.65, u) + 4.0 * p.arcHeight * u * (1.0 - u);

        const nextU = Math.min(1.0, u + 0.05);
        const nextX = THREE.MathUtils.lerp(p.startPos.x, endX, nextU);
        const nextY = THREE.MathUtils.lerp(p.startPos.y, endY + 0.65, nextU) + 4.0 * p.arcHeight * nextU * (1.0 - nextU);

        p.mesh.position.set(curX, curY, 0.14);
        p.mesh.lookAt(nextX, nextY, 0.14);

        if (u >= 1.0) {
          releaseProjectileReservation(p);
          const idx = targetAlive ? activeEnemies.indexOf(p.target) : -1;
          if (idx !== -1) damageEnemy(idx, p.dmg, p.isCrit, p.slowSec, 0, p.knockback, p.armorPen || 0.20, p.sourceKey || 'hero', p.extraFlags || null);
          disposeProjectileMesh(p.mesh);
          activeProjectiles.splice(i, 1);
        }
      } else {
        const tx = targetAlive ? p.target.mesh.position.x : (p.lastX ?? p.mesh.position.x);
        const tyGround = targetAlive ? p.target.mesh.position.y : (p.lastY ?? p.mesh.position.y);
        const ty = tyGround + 0.65;
        const dx = tx - p.mesh.position.x;
        const dy = ty - p.mesh.position.y;
        const dist = Math.hypot(dx, dy);

        if (dist <= p.speed * dt + 0.22) {
          releaseProjectileReservation(p);
          const idx = targetAlive ? activeEnemies.indexOf(p.target) : -1;
          const sKey = p.sourceKey || 'hero';
          const impactVec = new THREE.Vector3(tx, tyGround, 0.08);
          if (p.isFrostSplash) {
            spawnShockwaveRing(impactVec, 0x38bdf8, p.splashRadius || 1.85);
            for (let j = activeEnemies.length - 1; j >= 0; j--) {
              if (activeEnemies[j].dyingTimer >= 0) continue;
              if (Math.hypot(activeEnemies[j].mesh.position.x - tx, activeEnemies[j].mesh.position.y - tyGround) <= (p.splashRadius || 1.75)) {
                damageEnemy(j, p.dmg, false, p.slowSec || 3.2, p.stunSec || 0, 0.25, p.armorPen || 0.25, sKey, p.extraFlags || null);
              }
            }
          } else if (p.isExplosive) {
            spawnShockwaveRing(impactVec, 0xfacc15, p.splashRadius || 1.65);
            for (let j = activeEnemies.length - 1; j >= 0; j--) {
              if (activeEnemies[j].dyingTimer >= 0) continue;
              if (Math.hypot(activeEnemies[j].mesh.position.x - tx, activeEnemies[j].mesh.position.y - tyGround) <= (p.splashRadius || 1.65)) {
                damageEnemy(j, p.dmg, true, 0, p.stunSec, p.knockback * 1.2, p.armorPen || 0.35, sKey, p.extraFlags || null);
              }
            }
          } else if (idx !== -1) {
            damageEnemy(idx, p.dmg, p.isCrit, p.slowSec, p.stunSec, p.knockback, p.armorPen || 0.35, sKey, p.extraFlags || null);
          }
          disposeProjectileMesh(p.mesh);
          activeProjectiles.splice(i, 1);
        } else {
          p.mesh.position.x += (dx / dist) * p.speed * dt;
          p.mesh.position.y += (dy / dist) * p.speed * dt;
          p.mesh.position.z = 0.14;
          if (p.isShuttle) {
            p.mesh.lookAt(tx, ty, 0.14);
          } else if (p.isFrostSplash || p.isCannon || p.isStar) {
            p.mesh.rotation.z += dt * 9.0;
            p.mesh.rotation.y += dt * 6.0;
          }
        }
      }
    }
  }

  function spawnSecretOfficeRosterShowcase() {
    combatSessionSeq += 1;
    combatState.mode = 'WAVE_DEFENSE';
    combatState.isShowcaseMode = true;
    enterDefenseArenaSetup(1);
    clearAllEnemies();
    combatState.spawnQueue = [];
    combatState.enemiesToSpawn = 0;
    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    // Spawn all 10 Secret Office Enemies in a clear 2x5 showcase formation across the desktop
    SECRET_OFFICE_ENEMY_ROSTER.forEach((officeSpec, idx) => {
      const row = Math.floor(idx / 5);
      const col = idx % 5;
      const nx = 0.21 + col * 0.148;
      const ny = row === 0 ? 0.64 : 0.31;
      spawnDesktopStageEnemy(1, 0, true, officeSpec.roleKey, officeSpec.id);
      const spawned = activeEnemies[activeEnemies.length - 1];
      if (spawned && spawned.mesh) {
        spawned.mesh.position.set(xMin + width * nx, yMin + height * ny, 0.05);
        spawned.mesh.rotation.y = 0;
        if (spawned.modelHolder) {
          spawned.modelHolder.rotation.y = 0.16;
        }
        spawned.mesh.scale.setScalar(isBoss ? 0.74 : 0.62);
        spawned.speed = 0.0;
        spawned.hp = 999999;
        spawned.maxHp = 999999;
        spawned.waypointIdx = Math.min(MAZE_CORRIDOR_WAYPOINTS.length - 1, Math.floor(idx / 2));
      }
    });
    showDefenseStoryBanner(
      '🏢 사무실 몰래 디펜스 - ENEMY ROSTER',
      '퇴근을 방해하는 10인의 적들 (01 산더미 서류 ~ 10 월요병 슬라임)',
      '3D Soft-Vinyl SSS + Satin Metal + Crystal 관절 모델 & 바탕화면 아이콘·폴더·문서 방어막 미로',
      '#38bdf8',
      6500
    );
    updateTacticalHudVisibility(true);
    return activeEnemies.length;
  }

  const towerShowcaseGroup = new THREE.Group();
  towerShowcaseGroup.name = 'OfficeTowerEvolutionShowcase4x5';
  towerShowcaseGroup.visible = false;
  worldRoot.add(towerShowcaseGroup);

  function spawnOfficeTowerEvolutionShowcase() {
    combatSessionSeq += 1;
    ensureDefenseDomOverlays();
    hideBuildPadPopover();
    hideDefenseDefeatReport();
    combatState.mode = 'WAVE_DEFENSE';
    combatState.isShowcaseMode = true;
    applyDefenseCameraMode(true);
    clearAllEnemies();
    combatState.spawnQueue = [];
    combatState.enemiesToSpawn = 0;
    combatState.showcaseTowers = [];
    desktopIconMazeGroup.visible = false;
    padTowersGroup.visible = false;
    defenseTowerGroup.visible = false;
    stageGroup.visible = false;
    heroCombatShadow.visible = false;
    if (partnerStageGroup) partnerStageGroup.visible = false;
    partnerCombatShadow.visible = false;
    if (synchroBeamMesh) synchroBeamMesh.visible = false;
    if (hemiLight) hemiLight.intensity = 1.28;
    if (keyLight) keyLight.intensity = 1.65;
    if (fillLight) fillLight.intensity = 0.88;

    if (typeof document !== 'undefined') {
      const coachEl = document.getElementById('def-live-coach-toast');
      if (coachEl) coachEl.classList.remove('visible');
    }
    updateTacticalHudVisibility(false);

    disposeObjectTreeChildren(towerShowcaseGroup);
    towerShowcaseGroup.visible = true;

    const { xMin, yMin, width, height } = getDesktopWorldBounds();
    const matHelpers = { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat };
    let builtCount = 0;

    // Column Header Badges (LV.1 ~ LV.5)
    const colTitles = ['LV.1 기초형', 'LV.2 강화형', 'LV.3 숙련형', 'LV.4 정예형', 'LV.5 최종형 MAX'];
    colTitles.forEach((cTitle, ci) => {
      const cx = xMin + width * (0.24 + ci * 0.16);
      const cy = yMin + height * 0.87;
      const { tex, width: tw, height: th } = getCachedFloatTextTexture(cTitle, ci >= 4 ? '#facc15' : '#38bdf8');
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false }));
      const wh = 0.42;
      sp.scale.set(wh * (tw / th), wh, 1);
      sp.position.set(cx, cy, 0.35);
      sp.renderOrder = 30;
      towerShowcaseGroup.add(sp);
    });

    OFFICE_TOWER_KEYS.forEach((tk, rowIdx) => {
      const spec = TOWER_DEFS[tk];
      const wy = yMin + height * (0.74 - rowIdx * 0.205);

      // Left Row Title Plaque
      const rowLabel = `${spec.icon} ${spec.name}`;
      const rTex = getCachedFloatTextTexture(rowLabel, spec.accentCss || '#f8fafc');
      const rSp = new THREE.Sprite(new THREE.SpriteMaterial({ map: rTex.tex, transparent: true, depthTest: false, depthWrite: false }));
      const rH = 0.44;
      rSp.scale.set(rH * (rTex.width / rTex.height), rH, 1);
      rSp.position.set(xMin + width * 0.10, wy + 0.18, 0.35);
      rSp.renderOrder = 30;
      towerShowcaseGroup.add(rSp);

      for (let lv = 1; lv <= 5; lv++) {
        const nx = 0.24 + (lv - 1) * 0.16;
        const wx = xMin + width * nx;
        const built = buildOfficeTower3D(THREE, matHelpers, tk, lv);
        built.root.position.set(wx, wy, 0.12);
        built.root.rotation.x = 0.22;
        built.root.scale.setScalar(1.38);
        towerShowcaseGroup.add(built.root);
        combatState.showcaseTowers.push({ animParts: built.animParts, recoil: lv === 5 ? 0.2 : 0 });
        builtCount += 1;

        const stSpec = getTowerStageSpec(tk, lv);
        const lblText = `${stSpec.name}`;
        const { tex, width: tw, height: th } = getCachedFloatTextTexture(lblText, lv >= 5 ? '#facc15' : '#e2e8f0');
        const spMat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false });
        const sp = new THREE.Sprite(spMat);
        const worldH = 0.32;
        sp.scale.set(worldH * (tw / th), worldH, 1);
        sp.position.set(wx, wy - 0.50, 0.35);
        sp.renderOrder = 30;
        towerShowcaseGroup.add(sp);
      }
    });

    showDefenseStoryBanner(
      '🏢 사무실 몰래 디펜스 · 타워 5단계 진화 3D 도감',
      '4종 오피스 타워 × LV.1 기초형 ~ LV.5 최종형 (20종 3D 모델)',
      '에스프레소 타워 · 칼퇴 알람탑 · 사직서 박격포 · 칼퇴 셔틀버스 발사대',
      '#fde047',
      7500
    );
    return builtCount;
  }

  function setDefensePetLevel(newLevel) {
    const lv = Math.max(1, parseInt(newLevel, 10) || 1);
    rpgState.petLevel = lv;
    if (rpgState.typingStats) rpgState.typingStats.level = lv;
    getMaxTowerSlots();
    syncStatsFromRpgState();
    syncBuildPadsToRpgState();
    prevHudSnap = null;
    updateTacticalHudVisibility(combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE');
    return { petLevel: rpgState.petLevel, maxTowerSlots: getMaxTowerSlots(), activeTowerCount: getActiveTowerCount() };
  }

  function getDefenseVerificationState() {
    const enemiesInfo = activeEnemies.map((e) => ({
      officeId: e.officeSpec ? e.officeSpec.id : null,
      name: e.name || e.typeName,
      isBoss: Boolean(e.isBoss),
      isMinion: Boolean(!e.isBoss),
      x: e.mesh ? Number(e.mesh.position.x.toFixed(3)) : null,
      y: e.mesh ? Number(e.mesh.position.y.toFixed(3)) : null,
      waypointIdx: e.waypointIdx,
      finite: Boolean(e.mesh && Number.isFinite(e.mesh.position.x) && Number.isFinite(e.mesh.position.y)),
    }));
    const iconsInfo = desktopIconBarricades.map((b) => ({
      id: b.id,
      label: b.label,
      kind: b.kind,
      nx: b.nx,
      ny: b.ny,
      radius: b.radius || 0.40,
      hp: b.hp,
      maxHp: b.maxHp,
      destroyed: Boolean(b.destroyed),
    }));
    const padsInfo = buildPads.map((p) => ({
      id: p.id,
      type: p.type,
      level: p.level,
      isLocked: Boolean(p.isLocked),
      towerScale: p.turretRoot ? Number(p.turretRoot.scale.x.toFixed(2)) : 0,
      evolvePity: Number((p.evolvePity || 0).toFixed(2)),
      stageName: p.type ? getTowerStageSpec(p.type, p.level).name : null,
    }));
    const nanCount = enemiesInfo.filter((info) => !info.finite).length;
    const synState = computeActiveOfficeSynergy();
    const waveBossSpec = pickWaveBossOfficeSpec(combatState.wave || 1);
    return {
      mode: combatState.mode,
      isShowcaseMode: Boolean(combatState.isShowcaseMode),
      wave: combatState.wave,
      waveBossId: waveBossSpec ? waveBossSpec.id : null,
      waveBossNameKr: waveBossSpec ? waveBossSpec.nameKr : null,
      synergyCount: synState.count,
      synergyLabel: synState.label,
      smiteComboCount: combatState.smiteComboCount || 0,
      petLevel: Math.max(1, Number(rpgState.petLevel || 1)),
      maxTowerSlots: getMaxTowerSlots(),
      activeTowerCount: getActiveTowerCount(),
      gold: rpgState.gold || 0,
      activeEnemyCount: activeEnemies.length,
      nanEnemyCount: nanCount,
      spawnQueueRemaining: (combatState.spawnQueue || []).length,
      spawnQueueBossIndex: (combatState.spawnQueue || []).findIndex((q) => Boolean(q.isBoss)),
      desktopIconBarricadesCount: desktopIconBarricades.length,
      iconRadius: desktopIconBarricades[0]?.radius || 0,
      wallLinksCount: desktopWallLinks.length,
      desktopIcons: iconsInfo,
      dynamicWaypointsCount: dynamicCorridorWaypoints.length,
      dynamicWaypoints: dynamicCorridorWaypoints,
      towerPads: rpgState.towerPads || {},
      padsDetail: padsInfo,
      showcaseModelsCount: towerShowcaseGroup.visible ? towerShowcaseGroup.children.length : 0,
      enemies: enemiesInfo,
    };
  }

  if (typeof window !== 'undefined') {
    window.summonRandomTowerAtPad = summonRandomTowerAtPad;
    window.summonRandomTowerAtWorld = summonRandomTowerAtWorld;
    window.summonRandomTowerAuto = summonRandomTowerAuto;
    window.autoMergeBestMatchingTowers = autoMergeBestMatchingTowers;
    window.applyPadTowerAction = applyPadTowerAction;
    window.setDefensePetLevel = setDefensePetLevel;
    window.deployExtraFolderBarricade = deployExtraFolderBarricade;
    window.randomizeRealDesktopIconsLayout = randomizeRealDesktopIconsLayout;
    window.damageDesktopIconBarricade = damageDesktopIconBarricade;
    window.openBuildPadPopover = openBuildPadPopover;
    window.spawnSecretOfficeRosterShowcase = spawnSecretOfficeRosterShowcase;
    window.spawnOfficeTowerEvolutionShowcase = spawnOfficeTowerEvolutionShowcase;
    window.spawnDesktopStageEnemy = spawnDesktopStageEnemy;
    window.getDefenseVerificationState = getDefenseVerificationState;
  }

  return {
    prepareDefenseArena,
    startSkirmish,
    startWaveDefense,
    stopCombatAndDefense,
    showDefenseNotice,
    preloadDefenseEnemyAssets: preloadAllEnemyGlbAssets,
    triggerCursorSmite,
    tryHandleBuildPadClick,
    updateBuildPadHover,
    triggerTacticalSkill,
    useConsumableItem,
    setWeaponType,
    applyWorldviewTheme,
    syncRPGStateFromPython,
    syncTypingHudPulse,
    getDesktopBuildPads,
    openBuildPadPopover,
    applyPadTowerAction,
    summonRandomTowerAuto,
    autoMergeBestMatchingTowers,
    deployExtraFolderBarricade,
    spawnSecretOfficeRosterShowcase,
    spawnOfficeTowerEvolutionShowcase,
    setDefensePetLevel,
    buildDefeatDiagnosis,
    openDefenseDefeatReport,
    hideDefenseDefeatReport,
    getDefenseTelemetry: () => combatState.telemetry,
    getRPGState: () => rpgState,
    isCombatActive: () => combatState.mode === 'SKIRMISH' || combatState.mode === 'WAVE_DEFENSE',
    updateWorldRPGDefense,
  };
}
