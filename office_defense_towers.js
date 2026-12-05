/**
 * office_defense_towers.js — "사무실 몰래 디펜스 - 타워 5단계 업그레이드 진화 도감 (4종 × LV.1~5)"
 * ======================================================================================================
 * Implements:
 *   1. Extensible Registry of 4 Office Defense Towers (`registerOfficeTowerSpec` for future additions):
 *      - `ballista` (`espresso`): ☕ 에스프레소 타워 (종이컵 -> 핸드드립 -> 에스프레소 머신 -> 듀얼 캐논 -> 황금 개틀링)
 *      - `frost`    (`alarm`):    ⏰ 칼퇴 카운트다운 알람탑 (태엽시계 -> 17:00 메가폰 -> 17:30 트윈벨 -> 17:55 경광등 -> 18:00 칼퇴 방송탑)
 *      - `cannon`   (`mortar`):   📩 사직서 투하 박격포 (목제 투석기 -> 서류함 박격포 -> 크랭크 중포 -> 황금날개 3연장 -> 발키리 사직서 포)
 *      - `arc`      (`shuttle`):  🚌 칼퇴 셔틀버스 발사대 (버스정류장 -> 개찰구 -> 캐노피 승강장 -> 퇴근행 터미널 -> 칼퇴셔틀 황금리무진)
 *   2. High-Difficulty 5-Stage Evolution Rules (`TOWER_EVOLUTION_DIFFICULTY`):
 *      - Merging 2 matching towers or performing high-stakes breakthrough evolution with escalating difficulty & failure pity.
 *   3. Character-Level Deployment Scaling (`getMaxTowerSlotsForLevel`):
 *      - Starts with 1 tower slot at Hero Lv.1 and unlocks additional deployment capacity per character level.
 *   4. Clear 3D Wall-Blocking Barriers & Animated Directional Path Visualization:
 *      - Continuous energy fence links between desktop folder/file walls, animated flowing `>>>` lane chevrons,
 *        Spawn Gate, Sanctuary Goal Gate, and Breach Warning beacons.
 */

export const OFFICE_TOWER_SPECS = {
  ballista: {
    key: 'ballista',
    alias: 'espresso',
    name: '왕국 석궁 발리스타',
    shortName: '석궁 발리스타',
    icon: '🏹',
    role: '고속 볼트 연사',
    accentHex: 0x38bdf8,
    accentCss: '#38bdf8',
    costs: [20, 45, 90, 160, 280],
    dmgMult: [1.15, 1.55, 2.15, 3.00, 4.25],
    rate: [1.55, 1.85, 2.25, 2.70, 3.30],
    range: 8.6,
    armorPen: 0.24,
    stages: [
      { lv: 1, tierTitle: '기초형', name: '초소형 목재 석궁탑', desc: '석조 초소 위의 회전 발리스타가 하얀 볼트를 빠르게 연사합니다' },
      { lv: 2, tierTitle: '강화형', name: '수비대 2연장 석궁탑', desc: '강화된 참나무 활대로 적군 선두를 2연사 요격합니다' },
      { lv: 3, tierTitle: '숙련형', name: '성채 쌍발 아발레스트', desc: '강철 도르래 석궁으로 다중 표적을 동시 저격합니다' },
      { lv: 4, tierTitle: '정예형', name: '왕실 근위 중형 발리스타', desc: '금장 석조 탑에서 장갑 관통 대형 화살을 쏟아냅니다' },
      { lv: 5, tierTitle: '최종형 (MAX)', name: '국왕의 황금 폭풍 발리스타', desc: '초고속 연사 + 치명 표식으로 붉은 적군을 휩씁니다!' },
    ],
  },
  frost: {
    key: 'frost',
    alias: 'alarm',
    name: '빙결 룬 감시탑',
    shortName: '빙결 탑',
    icon: '❄️',
    role: '광역 냉기 감속',
    accentHex: 0x38bdf8,
    accentCss: '#7dd3fc',
    costs: [25, 55, 110, 190, 320],
    dmgMult: [0.68, 0.96, 1.38, 1.95, 2.75],
    rate: [1.02, 1.15, 1.32, 1.50, 1.72],
    range: 7.2,
    slowSec: 3.6,
    armorPen: 0.28,
    stages: [
      { lv: 1, tierTitle: '기초형', name: '서리 수정 석탑', desc: '푸른 냉기 수정이 주변 적의 진군 속도를 크게 늦춥니다' },
      { lv: 2, tierTitle: '강화형', name: '혹한 룬 감시탑', desc: '광역 서리 폭발로 적군의 치유와 돌격을 억제합니다' },
      { lv: 3, tierTitle: '숙련형', name: '북방 빙하 요새탑', desc: '빙결 취약(+20% 피해) 효과를 부여해 화력을 배가합니다' },
      { lv: 4, tierTitle: '정예형', name: '만년설 대수정탑', desc: '냉기 폭풍으로 0.45초 빙결 기절 + 강감속을 겁니다' },
      { lv: 5, tierTitle: '최종형 (MAX)', name: '절대영도 왕실 비전탑', desc: '지면을 얼려 적군 무리를 제자리에 묶어버립니다!' },
    ],
  },
  cannon: {
    key: 'cannon',
    alias: 'mortar',
    name: '왕실 화염 포격탑',
    shortName: '화염 포격탑',
    icon: '💣',
    role: '광역 폭발·방패파쇄',
    accentHex: 0xf97316,
    accentCss: '#fb923c',
    costs: [30, 65, 125, 220, 360],
    dmgMult: [1.80, 2.55, 3.55, 4.85, 6.60],
    rate: [0.62, 0.70, 0.78, 0.88, 1.02],
    range: 7.6,
    splashRadius: 2.55,
    armorPen: 0.45,
    stages: [
      { lv: 1, tierTitle: '기초형', name: '성벽 수성 화포', desc: '뭉쳐 오는 붉은 보병 무리를 광역 포탄으로 날립니다' },
      { lv: 2, tierTitle: '강화형', name: '철제 공성 박격포', desc: '무거운 포탄이 착탄 지점 적군에게 범위 폭발 피해를 줍니다' },
      { lv: 3, tierTitle: '숙련형', name: '중장갑 파쇄 포대', desc: '0.35초 충격 기절과 거대 보스 방패 1.65배 파쇄!' },
      { lv: 4, tierTitle: '정예형', name: '왕국 쌍열 공성포', desc: '황동 쌍열 포신으로 화염 파편 클러스터를 퍼붓습니다' },
      { lv: 5, tierTitle: '최종형 (MAX)', name: '국왕 근위 황금 공성포', desc: '거대한 황금 유성 포탄으로 군단을 초토화합니다!' },
    ],
  },
  arc: {
    key: 'arc',
    alias: 'shuttle',
    name: '천둥 마도 아크탑',
    shortName: '천둥 아크탑',
    icon: '⚡',
    role: '연쇄 번개 관통',
    accentHex: 0xfacc15,
    accentCss: '#fde047',
    costs: [35, 75, 140, 240, 400],
    dmgMult: [1.30, 1.88, 2.65, 3.70, 5.10],
    rate: [0.92, 1.04, 1.18, 1.34, 1.52],
    range: 8.8,
    chains: [3, 4, 5, 6, 8],
    armorPen: 0.64,
    stages: [
      { lv: 1, tierTitle: '기초형', name: '번개 마도 첨탑', desc: '적을 3명까지 꿰뚫는 전격 창을 발사합니다' },
      { lv: 2, tierTitle: '강화형', name: '뇌전 마법 초소', desc: '연쇄 번개가 4명의 붉은 적을 연속 감전시킵니다' },
      { lv: 3, tierTitle: '숙련형', name: '왕립 뇌전 공명탑', desc: '방어 64% 관통 전격으로 5연쇄 관통 타격을 가합니다' },
      { lv: 4, tierTitle: '정예형', name: '폭풍우 마도 성탑', desc: '감속된 적에게 +35% 추가 전격 파열을 일으킵니다!' },
      { lv: 5, tierTitle: '최종형 (MAX)', name: '천공의 황금 심판탑', desc: '최대 8연쇄 황금 번개로 도로 위의 적을 섬멸합니다!' },
    ],
  },
};

export const OFFICE_TOWER_KEYS = ['ballista', 'frost', 'cannon', 'arc'];

export const TOWER_KEY_ALIASES = {
  espresso: 'ballista',
  alarm: 'frost',
  mortar: 'cannon',
  shuttle: 'arc',
  sniper: 'arc',
};

export function normalizeTowerTypeKey(rawKey) {
  if (!rawKey) return null;
  const k = String(rawKey).trim();
  if (OFFICE_TOWER_SPECS[k]) return k;
  if (TOWER_KEY_ALIASES[k]) return TOWER_KEY_ALIASES[k];
  return null;
}

/** Extensible registration API for adding future tower designs later */
export function registerOfficeTowerSpec(key, specObj) {
  if (!key || !specObj || typeof specObj !== 'object') return false;
  OFFICE_TOWER_SPECS[key] = Object.assign({ key }, specObj);
  if (!OFFICE_TOWER_KEYS.includes(key)) {
    OFFICE_TOWER_KEYS.push(key);
  }
  return true;
}

/**
 * Character level determines desktop tower deployment limit:
 * Lv.1 starts at 1 tower, and every character level-up grants +1 deployment slot.
 */
export function getMaxTowerSlotsForLevel(petLevel = 1) {
  const lv = Math.max(1, parseInt(petLevel, 10) || 1);
  return Math.max(8, Math.min(18, 7 + lv));
}

export const TOWER_EVOLUTION_DIFFICULTY = {
  2: {
    targetLv: 2,
    tierTitle: 'LV.2 강화형',
    mergeCost: 25,
    mergeChance: 1.0,
    mergePityGain: 0.25,
    soloCost: 35,
    soloChance: 1.0,
    soloPityGain: 0.25,
  },
  3: {
    targetLv: 3,
    tierTitle: 'LV.3 숙련형',
    mergeCost: 45,
    mergeChance: 0.85,
    mergePityGain: 0.22,
    soloCost: 70,
    soloChance: 1.0,
    soloPityGain: 0.20,
  },
  4: {
    targetLv: 4,
    tierTitle: 'LV.4 정예형',
    mergeCost: 90,
    mergeChance: 0.58,
    mergePityGain: 0.22,
    soloCost: 140,
    soloChance: 0.52,
    soloPityGain: 0.24,
  },
  5: {
    targetLv: 5,
    tierTitle: 'LV.5 최종형(MAX)',
    mergeCost: 180,
    mergeChance: 0.32,
    mergePityGain: 0.22,
    soloCost: 260,
    soloChance: 0.28,
    soloPityGain: 0.22,
  },
};

export function getTowerStageSpec(typeKey, level = 1) {
  const norm = normalizeTowerTypeKey(typeKey) || 'ballista';
  const def = OFFICE_TOWER_SPECS[norm] || OFFICE_TOWER_SPECS.ballista;
  const lv = Math.max(1, Math.min(5, parseInt(level, 10) || 1));
  return (def.stages && def.stages[lv - 1]) || {
    lv,
    tierTitle: `LV.${lv}`,
    name: `${def.name} Lv.${lv}`,
    desc: def.role || '',
  };
}

export function getTowerEvolutionChanceInfo(currentLevel, mode = 'merge', pityBonus = 0) {
  const nextLv = Math.min(5, Math.max(2, (parseInt(currentLevel, 10) || 1) + 1));
  const row = TOWER_EVOLUTION_DIFFICULTY[nextLv] || TOWER_EVOLUTION_DIFFICULTY[5];
  const isMerge = mode === 'merge';
  const baseChance = isMerge ? row.mergeChance : row.soloChance;
  const pity = Math.max(0, Math.min(0.95, Number(pityBonus) || 0));
  const finalChance = Math.min(1.0, baseChance + pity);
  return {
    nextLv,
    tierTitle: row.tierTitle,
    cost: isMerge ? row.mergeCost : row.soloCost,
    baseChance,
    pityBonus: pity,
    finalChance,
    pityGain: isMerge ? row.mergePityGain : row.soloPityGain,
  };
}

// ============================================================================
// High-DPI Cached Canvas Textures for Crisp 3D Clock Displays, Signs & Badges
// ============================================================================
const towerTexCache = new Map();

function getTowerCanvasTexture(THREE, key, w, h, drawFn) {
  if (towerTexCache.has(key)) return towerTexCache.get(key);
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  drawFn(ctx, w, h);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  towerTexCache.set(key, tex);
  return tex;
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

function getLevelPlaqueTexture(THREE, lv) {
  return getTowerCanvasTexture(THREE, `lv_plaque_${lv}`, 192, 68, (ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    drawRoundedRect(ctx, 6, 6, w - 12, h - 12, 16);
    const g = ctx.createLinearGradient(0, 6, 0, h - 6);
    if (lv >= 5) {
      g.addColorStop(0, '#facc15');
      g.addColorStop(1, '#b45309');
    } else if (lv === 4) {
      g.addColorStop(0, '#fb923c');
      g.addColorStop(1, '#9a3412');
    } else if (lv === 3) {
      g.addColorStop(0, '#38bdf8');
      g.addColorStop(1, '#1e3a8a');
    } else if (lv === 2) {
      g.addColorStop(0, '#cbd5e1');
      g.addColorStop(1, '#475569');
    } else {
      g.addColorStop(0, '#d6b48c');
      g.addColorStop(1, '#7c5836');
    }
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.strokeStyle = lv >= 4 ? '#fef08a' : '#f8fafc';
    ctx.stroke();

    ctx.font = '900 32px "Pretendard", "Segoe UI", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = lv >= 5 || lv === 2 || lv === 1 ? '#0f172a' : '#ffffff';
    ctx.fillText(`LV.${lv}`, w * 0.5, h * 0.52);
  });
}

function getSignTexture(THREE, cacheKey, w, h, drawFn) {
  return getTowerCanvasTexture(THREE, cacheKey, w, h, drawFn);
}

// Shared Materials Pool helper (safe against disposal leaks via userData.sharedMat)
let sharedTowerMats = null;
function getTowerMaterials(THREE, matHelpers) {
  if (sharedTowerMats) return sharedTowerMats;
  const { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat } = matHelpers;
  sharedTowerMats = {
    woodBase: makeSoftVinylMat({ color: 0xb67b45, sssColor: 0x7c4a26, rimColor: 0xfef3c7, roughness: 0.54 }),
    woodDark: makeSoftVinylMat({ color: 0x6b3e22, sssColor: 0x451a03, rimColor: 0xd97706, roughness: 0.58 }),
    stoneWall: makeSoftVinylMat({ color: 0xcbd5e1, sssColor: 0x94a3b8, rimColor: 0xf8fafc, roughness: 0.66 }),
    stoneDark: makeSoftVinylMat({ color: 0x7b8698, sssColor: 0x475569, rimColor: 0xe2e8f0, roughness: 0.70 }),
    steelPlinth: makeDefenseSatinMetalMat({ color: 0xcbd5e1, roughness: 0.30, metalness: 0.65, clearcoat: 0.4 }),
    gunmetal: makeDefenseSatinMetalMat({ color: 0x334155, roughness: 0.32, metalness: 0.76, clearcoat: 0.45 }),
    darkSlate: makeSoftVinylMat({ color: 0x1e293b, sssColor: 0x0f172a, rimColor: 0x64748b, roughness: 0.44 }),
    brass: makeDefenseSatinMetalMat({ color: 0xd97706, roughness: 0.24, metalness: 0.80, clearcoat: 0.55 }),
    copper: makeDefenseSatinMetalMat({ color: 0xc2410c, roughness: 0.26, metalness: 0.78, clearcoat: 0.5 }),
    gold: makeDefenseSatinMetalMat({ color: 0xfacc15, roughness: 0.20, metalness: 0.85, clearcoat: 0.7 }),
    paperWhite: makeSoftVinylMat({ color: 0xf8fafc, sssColor: 0xe2e8f0, rimColor: 0xffffff, roughness: 0.42 }),
    creamCardboard: makeSoftVinylMat({ color: 0xe2c7a3, sssColor: 0xb48a5a, rimColor: 0xfef3c7, roughness: 0.58 }),
    coffeeLiquid: makeSoftVinylMat({ color: 0x2c1409, sssColor: 0x78350f, rimColor: 0xd97706, roughness: 0.18 }),
    coffeeBean: makeSoftVinylMat({ color: 0x451a03, sssColor: 0x92400e, rimColor: 0xf59e0b, roughness: 0.34 }),
    glassClear: makeDefenseCrystalMat({ color: 0xe0f2fe, emissive: 0x38bdf8, emissiveIntensity: 0.14, opacity: 0.48 }),
    glassTeal: makeDefenseCrystalMat({ color: 0x7dd3fc, emissive: 0x0284c7, emissiveIntensity: 0.42, opacity: 0.76 }),
    redAccent: makeSoftVinylMat({ color: 0xef4444, sssColor: 0xb91c1c, rimColor: 0xfca5a5, roughness: 0.38 }),
    blueAccent: makeSoftVinylMat({ color: 0x2563eb, sssColor: 0x1d4ed8, rimColor: 0x93c5fd, roughness: 0.38 }),
    skyBusBlue: makeSoftVinylMat({ color: 0x38bdf8, sssColor: 0x0284c7, rimColor: 0xe0f2fe, roughness: 0.36 }),
    yellowBus: makeSoftVinylMat({ color: 0xfbbf24, sssColor: 0xd97706, rimColor: 0xfef08a, roughness: 0.36 }),
    tireBlack: makeSoftVinylMat({ color: 0x111827, sssColor: 0x030712, rimColor: 0x475569, roughness: 0.72 }),
    crimsonTower: makeSoftVinylMat({ color: 0xdc2626, sssColor: 0x991b1b, rimColor: 0xfca5a5, roughness: 0.36 }),
    asphaltGray: makeSoftVinylMat({ color: 0x475569, sssColor: 0x1e293b, rimColor: 0x94a3b8, roughness: 0.70 }),
    whiteBolt: new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }),
    iceBolt: new THREE.MeshBasicMaterial({ color: 0xbae6fd, toneMapped: false }),
    cyanGlow: new THREE.MeshBasicMaterial({ color: 0x38bdf8, toneMapped: false }),
    amberGlow: new THREE.MeshBasicMaterial({ color: 0xf97316, toneMapped: false }),
    goldGlow: new THREE.MeshBasicMaterial({ color: 0xfde047, toneMapped: false }),
    redGlow: new THREE.MeshBasicMaterial({ color: 0xf43f5e, toneMapped: false }),
    steamWhite: new THREE.MeshBasicMaterial({ color: 0xf8fafc, transparent: true, opacity: 0.72, toneMapped: false }),
    cyanHalo: makeAdditiveHaloMat(0x38bdf8, 0.56, 2.1),
    amberHalo: makeAdditiveHaloMat(0xf97316, 0.60, 2.0),
    goldHalo: makeAdditiveHaloMat(0xfde047, 0.62, 1.9),
    redHalo: makeAdditiveHaloMat(0xf43f5e, 0.66, 1.8),
  };
  return sharedTowerMats;
}

function makeMatMesh(THREE, geo, mat, sharedMat = true) {
  const m = new THREE.Mesh(geo, mat);
  m.userData.sharedMat = Boolean(sharedMat);
  return m;
}

// ============================================================================
// Kingshot Medieval Stone Tower Pedestal (Lv.1 ~ Lv.5)
// ============================================================================
export function buildEvolutionPedestal3D(THREE, matHelpers, level = 1, typeKey = 'ballista') {
  const M = getTowerMaterials(THREE, matHelpers);
  const lv = Math.max(1, Math.min(5, level));
  const grp = new THREE.Group();

  // Tapered light-gray medieval masonry stone tower body
  const baseFooting = makeMatMesh(THREE, new THREE.BoxGeometry(0.68, 0.14, 0.68), M.stoneDark);
  baseFooting.position.y = 0.07;
  const bodyColumn = makeMatMesh(THREE, new THREE.CylinderGeometry(0.28, 0.36, 0.42, 4), M.stoneWall);
  bodyColumn.rotation.y = Math.PI * 0.25;
  bodyColumn.position.y = 0.34;
  const collarDeck = makeMatMesh(THREE, new THREE.BoxGeometry(0.56 + lv * 0.02, 0.10, 0.56 + lv * 0.02), M.stoneWall);
  collarDeck.position.y = 0.58;
  grp.add(baseFooting, bodyColumn, collarDeck);

  // Corner battlements on top deck
  const merlonMat = lv >= 4 ? M.gold : M.stoneWall;
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const m = makeMatMesh(THREE, new THREE.BoxGeometry(0.12, 0.09, 0.12), merlonMat);
      m.position.set(sx * 0.23, 0.66, sz * 0.23);
      grp.add(m);
    }
  }

  // Royal Blue Shield / Banner on tower facade (matches Kingshot stone tower screenshot!)
  const bannerMat = typeKey === 'cannon' ? M.crimsonTower : (typeKey === 'arc' ? M.gold : M.blueAccent);
  const banner = makeMatMesh(THREE, new THREE.BoxGeometry(0.22, 0.34, 0.05), bannerMat);
  banner.position.set(0, 0.33, 0.26);
  const crest = makeMatMesh(THREE, new THREE.BoxGeometry(0.11, 0.10, 0.065), lv >= 3 ? M.gold : M.stoneDark);
  crest.position.set(0, 0.36, 0.27);
  grp.add(banner, crest);

  // Level-tier trim rings & plaques
  if (lv >= 3) {
    const trim = makeMatMesh(THREE, new THREE.BoxGeometry(0.58, 0.045, 0.58), lv >= 4 ? M.gold : M.steelPlinth);
    trim.position.y = 0.53;
    grp.add(trim);
  }
  if (lv >= 5) {
    const outerGold = makeMatMesh(THREE, new THREE.TorusGeometry(0.46, 0.024, 8, 24), M.goldGlow);
    outerGold.rotation.x = Math.PI * 0.5;
    outerGold.position.y = 0.05;
    grp.add(outerGold);
  }

  if (lv >= 2) {
    const lvTex = getLevelPlaqueTexture(THREE, lv);
    if (lvTex) {
      const plaqueMat = new THREE.MeshBasicMaterial({ map: lvTex, transparent: true, toneMapped: false });
      const plaque = new THREE.Mesh(new THREE.PlaneGeometry(0.40, 0.14), plaqueMat);
      plaque.position.set(0, 0.11, 0.38);
      plaque.rotation.x = -0.22;
      grp.add(plaque);
    }
  }
  return grp;
}

// ============================================================================
// Build Complete Kingshot 3D Medieval Tower Mesh (LV.1 ~ LV.5)
// ============================================================================
export function buildOfficeTower3D(THREE, matHelpers, rawTypeKey, level = 1) {
  const typeKey = normalizeTowerTypeKey(rawTypeKey) || 'ballista';
  const lv = Math.max(1, Math.min(5, parseInt(level, 10) || 1));
  const M = getTowerMaterials(THREE, matHelpers);

  const root = new THREE.Group();
  root.name = `OfficeTower_${typeKey}_Lv${lv}`;
  root.add(buildEvolutionPedestal3D(THREE, matHelpers, lv, typeKey));

  const yawWrap = new THREE.Group();
  yawWrap.position.y = 0.64;
  yawWrap.rotation.y = 0.28;
  const pitchWrap = new THREE.Group();
  yawWrap.add(pitchWrap);
  root.add(yawWrap);

  const animParts = {};

  // --------------------------------------------------------------------------
  // 1. 🏹 왕국 석궁 발리스타 (ballista) — Kingshot Crossbow Watchtower
  // --------------------------------------------------------------------------
  if (typeKey === 'ballista') {
    const baseMount = makeMatMesh(THREE, new THREE.CylinderGeometry(0.11, 0.14, 0.12, 12), M.woodDark);
    baseMount.position.y = 0.06;
    yawWrap.add(baseMount);

    const turretSc = 0.92 + lv * 0.08;
    const xbowGrp = new THREE.Group();
    xbowGrp.position.y = 0.14;
    xbowGrp.scale.setScalar(turretSc);

    const limbMat = lv >= 5 ? M.gold : (lv >= 3 ? M.steelPlinth : M.woodBase);
    const frameMat = lv >= 4 ? M.brass : M.woodDark;

    // Central stock pointing along +X (matching tower yaw target alignment)
    const stock = makeMatMesh(THREE, new THREE.BoxGeometry(0.56, 0.08, 0.12), M.woodBase);
    stock.position.set(0.08, 0, 0);
    const guideRail = makeMatMesh(THREE, new THREE.BoxGeometry(0.48, 0.035, 0.06), frameMat);
    guideRail.position.set(0.12, 0.05, 0);
    xbowGrp.add(stock, guideRail);

    // Swept bow arms on left/right (along +-Z)
    for (const side of [-1, 1]) {
      const arm = makeMatMesh(THREE, new THREE.BoxGeometry(0.08, 0.065, 0.34), limbMat);
      arm.position.set(0.24, 0.01, side * 0.19);
      arm.rotation.y = -side * 0.32;
      const tip = makeMatMesh(THREE, new THREE.SphereGeometry(0.042, 8, 8), M.gold);
      tip.position.set(0.19, 0.01, side * 0.34);
      // White bowstring back to latch
      const str = makeMatMesh(THREE, new THREE.BoxGeometry(0.018, 0.018, 0.35), M.paperWhite);
      str.position.set(0.03, 0.035, side * 0.17);
      str.rotation.y = side * 0.42;
      xbowGrp.add(arm, tip, str);
    }

    // Twin side bolts on Lv.3+, loaded glowing white/ice bolt on center rail
    const boltShaft = makeMatMesh(THREE, new THREE.CylinderGeometry(0.022, 0.022, 0.46, 8), M.paperWhite);
    boltShaft.rotation.z = -Math.PI * 0.5;
    boltShaft.position.set(0.20, 0.075, 0);
    const boltHead = makeMatMesh(THREE, new THREE.ConeGeometry(0.055, 0.14, 8), lv >= 4 ? M.goldGlow : M.cyanGlow);
    boltHead.rotation.z = -Math.PI * 0.5;
    boltHead.position.set(0.45, 0.075, 0);
    xbowGrp.add(boltShaft, boltHead);

    if (lv >= 3) {
      for (const sz of [-0.07, 0.07]) {
        const sideBolt = makeMatMesh(THREE, new THREE.CylinderGeometry(0.016, 0.016, 0.36, 8), M.iceBolt);
        sideBolt.rotation.z = -Math.PI * 0.5;
        sideBolt.position.set(0.22, 0.07, sz);
        xbowGrp.add(sideBolt);
      }
    }
    if (lv >= 5) {
      const crestOrb = makeMatMesh(THREE, new THREE.SphereGeometry(0.075, 10, 8), M.goldHalo);
      crestOrb.position.set(0.46, 0.075, 0);
      xbowGrp.add(crestOrb);
      animParts.gatlingRotor = crestOrb;
    }

    pitchWrap.add(xbowGrp);
    animParts.catapultArm = xbowGrp;
  }

  // --------------------------------------------------------------------------
  // 2. ❄️ 빙결 룬 감시탑 (frost) — Ice Crystal Watchtower
  // --------------------------------------------------------------------------
  else if (typeKey === 'frost') {
    const cradle = makeMatMesh(THREE, new THREE.CylinderGeometry(0.18, 0.22, 0.12, 8), M.stoneDark);
    cradle.position.y = 0.06;
    const cryMat = lv >= 4 ? M.cyanGlow : M.glassTeal;
    const crystal = makeMatMesh(THREE, new THREE.OctahedronGeometry(0.22 + lv * 0.02, 0), cryMat);
    crystal.scale.set(0.85, 1.45, 0.85);
    crystal.position.y = 0.36;
    const frostHalo = makeMatMesh(THREE, new THREE.SphereGeometry(0.32, 12, 10), M.cyanHalo);
    frostHalo.position.y = 0.36;
    const ring = makeMatMesh(THREE, new THREE.TorusGeometry(0.28 + lv * 0.02, 0.022, 8, 22), M.cyanGlow);
    ring.rotation.x = Math.PI * 0.5;
    ring.position.y = 0.24;
    yawWrap.add(cradle, crystal, frostHalo, ring);
    animParts.orbit = crystal;
    animParts.sonicRing = ring;
  }

  // --------------------------------------------------------------------------
  // 3. 💣 왕실 화염 포격탑 (cannon) — Cast-Iron Royal Siege Cannon
  // --------------------------------------------------------------------------
  else if (typeKey === 'cannon') {
    const carriage = makeMatMesh(THREE, new THREE.BoxGeometry(0.36, 0.14, 0.30), M.woodDark);
    carriage.position.y = 0.07;
    yawWrap.add(carriage);

    const barrelMat = lv >= 5 ? M.gold : (lv >= 4 ? M.brass : M.gunmetal);
    const barrelCount = lv >= 4 ? 2 : 1;
    for (let bi = 0; bi < barrelCount; bi++) {
      const oz = barrelCount === 2 ? (bi === 0 ? -0.09 : 0.09) : 0;
      const tube = makeMatMesh(THREE, new THREE.CylinderGeometry(0.11, 0.145, 0.48 + lv * 0.03, 18), barrelMat);
      tube.rotation.z = -1.02;
      tube.position.set(0.10, 0.22, oz);
      const lip = makeMatMesh(THREE, new THREE.TorusGeometry(0.115, 0.022, 8, 18), lv >= 3 ? M.gold : M.steelPlinth);
      lip.rotation.y = Math.PI * 0.5;
      lip.rotation.z = -1.02;
      lip.position.set(0.30, 0.34, oz);
      const ember = makeMatMesh(THREE, new THREE.SphereGeometry(0.08, 10, 8), M.amberGlow);
      ember.position.set(0.32, 0.35, oz);
      pitchWrap.add(tube, lip, ember);
    }
    const bomb = makeMatMesh(THREE, new THREE.SphereGeometry(0.11, 12, 10), M.darkSlate);
    bomb.position.set(-0.18, 0.18, 0);
    yawWrap.add(bomb);
  }

  // --------------------------------------------------------------------------
  // 4. ⚡ 천둥 마도 아크탑 (arc) — Arcane Storm Spire
  // --------------------------------------------------------------------------
  else if (typeKey === 'arc') {
    const spireMat = lv >= 4 ? M.gold : M.brass;
    const spire = makeMatMesh(THREE, new THREE.ConeGeometry(0.18, 0.54, 12), spireMat);
    spire.position.y = 0.27;
    const coreOrb = makeMatMesh(THREE, new THREE.SphereGeometry(0.13 + lv * 0.015, 12, 10), M.goldGlow);
    coreOrb.position.y = 0.58;
    const halo = makeMatMesh(THREE, new THREE.SphereGeometry(0.28, 12, 10), M.goldHalo);
    halo.position.y = 0.58;
    yawWrap.add(spire, coreOrb, halo);

    const orbitGrp = new THREE.Group();
    orbitGrp.position.y = 0.58;
    const orbCount = Math.min(4, 1 + lv);
    for (let k = 0; k < orbCount; k++) {
      const a = (k * Math.PI * 2) / orbCount;
      const sat = makeMatMesh(THREE, new THREE.SphereGeometry(0.048, 8, 8), M.cyanGlow);
      sat.position.set(Math.cos(a) * 0.24, 0, Math.sin(a) * 0.24);
      orbitGrp.add(sat);
    }
    yawWrap.add(orbitGrp);
    animParts.orbit = orbitGrp;
  }

  const allowAimTurretHead = (typeKey === 'ballista' || typeKey === 'cannon');
  return {
    root,
    turretHead: allowAimTurretHead ? yawWrap : null,
    pitchGroup: allowAimTurretHead ? pitchWrap : null,
    animParts,
  };
}

export function updateOfficeTowerAnimation(padObj, dt, elapsed) {
  if (!padObj || !padObj.animParts) return;
  const ap = padObj.animParts;
  const recoil = padObj.recoil || 0;

  if (ap.gatlingRotor) {
    const spinSpd = recoil > 0.05 ? 24.0 : 3.2;
    ap.gatlingRotor.rotation.x += dt * spinSpd;
  }
  if (ap.steam) {
    ap.steam.position.y = Math.sin(elapsed * 3.8) * 0.03;
  }
  if (ap.orbit) {
    ap.orbit.rotation.y += dt * 2.2;
  }
  if (ap.bellHammer) {
    ap.bellHammer.position.x = Math.sin(elapsed * 28.0) * 0.035;
  }
  if (ap.sirenBeacon) {
    const pulse = 0.85 + Math.sin(elapsed * 11.0) * 0.25;
    ap.sirenBeacon.scale.setScalar(pulse);
  }
  if (ap.sonicRing) {
    const w = (elapsed * 1.4) % 1.0;
    ap.sonicRing.scale.setScalar(0.65 + w * 0.55);
  }
  if (ap.catapultArm) {
    ap.catapultArm.rotation.z = recoil > 0.05 ? -recoil * 0.65 : 0;
  }
  if (ap.resignEnvelope) {
    ap.resignEnvelope.position.y = 0.96 + Math.sin(elapsed * 3.2) * 0.05;
    ap.resignEnvelope.rotation.y = Math.sin(elapsed * 1.8) * 0.25;
  }
  if (ap.shuttleBus) {
    ap.shuttleBus.position.x = 0.08 + recoil * 0.16;
    ap.shuttleBus.position.y = 0.14 + Math.abs(Math.sin(elapsed * 6.0)) * 0.012;
  }
}

export function buildOfficeTowerProjectile3D(THREE, matHelpers, rawTypeKey, level = 1) {
  const typeKey = normalizeTowerTypeKey(rawTypeKey) || 'ballista';
  const lv = Math.max(1, Math.min(5, parseInt(level, 10) || 1));
  const M = getTowerMaterials(THREE, matHelpers);
  const g = new THREE.Group();

  if (typeKey === 'ballista') {
    // Crisp high-visibility white Kingshot Crossbow Bolt
    const core = makeMatMesh(THREE, new THREE.CylinderGeometry(0.036, 0.036, 0.44, 6), M.whiteBolt);
    core.rotation.z = Math.PI * 0.5;
    const tip = makeMatMesh(THREE, new THREE.ConeGeometry(0.075, 0.18, 6), lv >= 4 ? M.goldGlow : M.iceBolt);
    tip.rotation.z = -Math.PI * 0.5;
    tip.position.x = 0.24;
    const halo = makeMatMesh(THREE, new THREE.SphereGeometry(0.18, 8, 6), M.cyanHalo);
    g.add(core, tip, halo);
  } else if (typeKey === 'frost') {
    const cry = makeMatMesh(THREE, new THREE.OctahedronGeometry(0.16, 0), M.cyanGlow);
    const halo = makeMatMesh(THREE, new THREE.SphereGeometry(0.24, 10, 8), M.cyanHalo);
    g.add(cry, halo);
  } else if (typeKey === 'cannon') {
    const bomb = makeMatMesh(THREE, new THREE.SphereGeometry(0.16, 10, 8), lv >= 4 ? M.gold : M.gunmetal);
    const ember = makeMatMesh(THREE, new THREE.SphereGeometry(0.09, 8, 6), M.amberGlow);
    ember.position.y = 0.10;
    const halo = makeMatMesh(THREE, new THREE.SphereGeometry(0.26, 10, 8), M.amberHalo);
    g.add(bomb, ember, halo);
  } else {
    const lance = makeMatMesh(THREE, new THREE.CylinderGeometry(0.04, 0.04, 0.48, 6), M.goldGlow);
    lance.rotation.z = Math.PI * 0.5;
    const halo = makeMatMesh(THREE, new THREE.SphereGeometry(0.24, 10, 8), M.cyanHalo);
    g.add(lance, halo);
  }
  return g;
}

// ============================================================================
// Clear 3D Wall-Blocking Barriers & Continuous Spline Enemy Path Track
// ============================================================================
function pointToSegmentDist2D(px, py, ax, ay, bx, by) {
  const dx = bx - ax;
  const dy = by - ay;
  const len2 = dx * dx + dy * dy;
  if (len2 <= 1e-6) return Math.hypot(px - ax, py - ay);
  const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

function segmentsIntersect2D(a, b, c, d) {
  const ccw = (p1, p2, p3) => (p3.wy - p1.wy) * (p2.wx - p1.wx) > (p2.wy - p1.wy) * (p3.wx - p1.wx);
  return (ccw(a, c, d) !== ccw(b, c, d)) && (ccw(a, b, c) !== ccw(a, b, d));
}

export function computeTacticalWallLinks(intactBars = [], startPt = null) {
  const links = [];
  if (!Array.isArray(intactBars) || intactBars.length < 2) return links;

  const candPairs = [];
  for (let i = 0; i < intactBars.length; i++) {
    for (let j = i + 1; j < intactBars.length; j++) {
      const a = intactBars[i];
      const b = intactBars[j];
      const d = Math.hypot(b.wx - a.wx, b.wy - a.wy);
      // Connect icons sitting in neighboring desktop grid slots (<= 2.75 world units) for fine maze walls
      if (d <= 2.75 && d >= 0.35) {
        candPairs.push({ i, j, a, b, d });
      }
    }
  }
  candPairs.sort((p, q) => p.d - q.d);
  const degree = new Int32Array(intactBars.length);

  for (let ci = 0; ci < candPairs.length; ci++) {
    const { i, j, a, b, d } = candPairs[ci];
    if (degree[i] >= 2 || degree[j] >= 2) continue;

    let blockedOrCrossed = false;
    for (let k = 0; k < intactBars.length; k++) {
      if (k === i || k === j) continue;
      const c = intactBars[k];
      if (pointToSegmentDist2D(c.wx, c.wy, a.wx, a.wy, b.wx, b.wy) < 0.42) {
        blockedOrCrossed = true;
        break;
      }
    }
    if (!blockedOrCrossed) {
      for (let wi = 0; wi < links.length; wi++) {
        const wL = links[wi];
        if (wL.a === a || wL.a === b || wL.b === a || wL.b === b) continue;
        if (segmentsIntersect2D(a, b, wL.a, wL.b)) {
          blockedOrCrossed = true;
          break;
        }
      }
    }
    if (!blockedOrCrossed && startPt) {
      if (pointToSegmentDist2D(startPt.x, startPt.y, a.wx, a.wy, b.wx, b.wy) < 0.65) {
        blockedOrCrossed = true;
      }
    }
    if (blockedOrCrossed) continue;

    degree[i] += 1;
    degree[j] += 1;
    links.push({ a, b, d });
  }
  return links;
}

function buildContinuousRibbonGeometry(THREE, samplePts, centerOffset, halfWidth, zPos) {
  const count = samplePts.length;
  const positions = new Float32Array(count * 2 * 3);
  const uvs = new Float32Array(count * 2 * 2);
  const indices = [];

  for (let i = 0; i < count; i++) {
    const p = samplePts[i];
    const pPrev = samplePts[Math.max(0, i - 1)];
    const pNext = samplePts[Math.min(count - 1, i + 1)];
    const tx = pNext.x - pPrev.x;
    const ty = pNext.y - pPrev.y;
    const tLen = Math.hypot(tx, ty) || 1.0;
    const nx = -ty / tLen;
    const ny = tx / tLen;

    const cx = p.x + nx * centerOffset;
    const cy = p.y + ny * centerOffset;
    const lx = cx + nx * halfWidth;
    const ly = cy + ny * halfWidth;
    const rx = cx - nx * halfWidth;
    const ry = cy - ny * halfWidth;

    const vIdx = i * 2;
    positions[vIdx * 3] = lx;
    positions[vIdx * 3 + 1] = ly;
    positions[vIdx * 3 + 2] = zPos;
    positions[(vIdx + 1) * 3] = rx;
    positions[(vIdx + 1) * 3 + 1] = ry;
    positions[(vIdx + 1) * 3 + 2] = zPos;

    const u = i / Math.max(1, count - 1);
    uvs[vIdx * 2] = u;
    uvs[vIdx * 2 + 1] = 0;
    uvs[(vIdx + 1) * 2] = u;
    uvs[(vIdx + 1) * 2 + 1] = 1;

    if (i < count - 1) {
      const a = vIdx;
      const b = vIdx + 1;
      const c = vIdx + 2;
      const d = vIdx + 3;
      indices.push(a, b, c, b, d, c);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

export function rebuildTacticalPathAndWallVisuals(THREE, mazeGroup, options) {
  const {
    pts,
    intactBars = [],
    breachBarIds = new Set(),
    wallLinksOut = [],
    bounds = null,
    opaqueTerrain = true,
    kingshotMode = true,
  } = options;

  for (let i = mazeGroup.children.length - 1; i >= 0; i--) {
    const ch = mazeGroup.children[i];
    if (ch.userData && ch.userData.isTacticalPathVisual) {
      mazeGroup.remove(ch);
      ch.traverse((node) => {
        if (node.geometry && !node.userData?.sharedGeo && typeof node.geometry.dispose === 'function') {
          node.geometry.dispose();
        }
        if (node.material && !node.userData?.sharedMat && typeof node.material.dispose === 'function') {
          node.material.dispose();
        }
      });
    }
  }
  wallLinksOut.length = 0;

  const visualRoot = new THREE.Group();
  visualRoot.name = 'TacticalPathAndWallRoot';
  visualRoot.userData.isTacticalPathVisual = true;
  visualRoot.userData.chevrons = [];
  visualRoot.userData.breachRings = [];
  visualRoot.userData.curve = null;

  const dedupPts = [];
  for (let i = 0; i < (pts ? pts.length : 0); i++) {
    const p = pts[i];
    if (dedupPts.length === 0 || Math.hypot(p.x - dedupPts[dedupPts.length - 1].x, p.y - dedupPts[dedupPts.length - 1].y) > 0.06) {
      dedupPts.push(p);
    }
  }

  // 1. Kingshot Vibrant Sunlit Emerald Meadow Terrain + Scenic Cliffs, Castle Walls & Pines
  if (kingshotMode && opaqueTerrain && bounds) {
    const tw = (bounds.width || 34) + 12;
    const th = (bounds.height || 19) + 12;
    const cx = ((bounds.xMin || -17) + (bounds.xMax || 17)) * 0.5;
    const cy = ((bounds.yMin || -8.5) + (bounds.yMax || 10.5)) * 0.5;

    const grassTex = getTowerCanvasTexture(THREE, 'kingshot_meadow_tex_v2', 512, 512, (ctx, w, h) => {
      ctx.fillStyle = '#3cb45b';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 42; i++) {
        const px = ((i * 197 + 43) % 512);
        const py = ((i * 313 + 71) % 512);
        const r = 24 + (i % 4) * 16;
        ctx.fillStyle = i % 2 === 0 ? 'rgba(92, 218, 114, 0.14)' : 'rgba(28, 128, 56, 0.12)';
        ctx.beginPath();
        ctx.ellipse(px, py, r, r * 0.72, (i * 0.4) % Math.PI, 0, Math.PI * 2);
        ctx.fill();
      }
    });
    if (grassTex) {
      grassTex.wrapS = THREE.RepeatWrapping;
      grassTex.wrapT = THREE.RepeatWrapping;
      grassTex.repeat.set(4, 3);
    }
    const terrainMat = new THREE.MeshLambertMaterial({
      map: grassTex || null,
      color: grassTex ? 0xffffff : 0x3cb45b,
      depthWrite: true,
    });
    const terrainPlane = new THREE.Mesh(new THREE.PlaneGeometry(tw, th), terrainMat);
    terrainPlane.position.set(cx, cy, -0.24);
    terrainPlane.renderOrder = 0;
    visualRoot.add(terrainPlane);

    const wallBrickMat = new THREE.MeshLambertMaterial({ color: 0xd1d5db });
    const wallCapMat = new THREE.MeshLambertMaterial({ color: 0xe2e8f0 });
    const wallShadowMat = new THREE.MeshLambertMaterial({ color: 0x94a3b8 });
    const woodPostMat = new THREE.MeshLambertMaterial({ color: 0x854d27 });
    const redCourtyardMat = new THREE.MeshLambertMaterial({ color: 0xd99b8c });

    const { xMin, yMin, width, height } = bounds;
    // Wall-aligned Enemy Bastion Courtyard polygon inside upper-right castle wall
    const wallNodes = [
      { nx: 0.36, ny: 0.98 },
      { nx: 0.48, ny: 0.78 },
      { nx: 0.62, ny: 0.62 },
      { nx: 0.78, ny: 0.54 },
      { nx: 1.04, ny: 0.54 },
    ];
    const courtShape = new THREE.Shape();
    wallNodes.forEach((n, idx) => {
      const px = xMin + width * n.nx;
      const py = yMin + height * n.ny;
      if (idx === 0) courtShape.moveTo(px, py);
      else courtShape.lineTo(px, py);
    });
    courtShape.lineTo(xMin + width * 1.06, yMin + height * 1.08);
    courtShape.lineTo(xMin + width * 0.34, yMin + height * 1.08);
    courtShape.closePath();
    const enemyCourt = new THREE.Mesh(new THREE.ShapeGeometry(courtShape), redCourtyardMat);
    enemyCourt.position.z = -0.22;
    visualRoot.add(enemyCourt);

    // Compact Red War-Camp Barracks Keep inside enemy bastion courtyard (matches Image 2!)
    const campGrp = new THREE.Group();
    campGrp.position.set(xMin + width * 0.80, yMin + height * 0.78, -0.02);
    campGrp.rotation.x = 0.28;
    const campBase = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.9, 1.4), wallBrickMat);
    campBase.position.y = 0.45;
    const campRoof = new THREE.Mesh(new THREE.ConeGeometry(1.65, 1.05, 4), new THREE.MeshLambertMaterial({ color: 0xb91c1c }));
    campRoof.rotation.y = Math.PI * 0.25;
    campRoof.position.y = 1.42;
    const campBanner = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.78, 0.08), new THREE.MeshLambertMaterial({ color: 0xdc2626 }));
    campBanner.position.set(-0.6, 0.55, 0.78);
    campGrp.add(campBase, campRoof, campBanner);
    visualRoot.add(campGrp);

    // Medieval Castle Wall segments bordering upper-right flank (clear of all build plots!)
    for (let wi = 0; wi < wallNodes.length - 1; wi++) {
      const a = wallNodes[wi];
      const b = wallNodes[wi + 1];
      const ax = xMin + width * a.nx;
      const ay = yMin + height * a.ny;
      const bx = xMin + width * b.nx;
      const by = yMin + height * b.ny;
      const segLen = Math.hypot(bx - ax, by - ay);
      const ang = Math.atan2(by - ay, bx - ax);

      const wallGrp = new THREE.Group();
      wallGrp.position.set((ax + bx) * 0.5, (ay + by) * 0.5, -0.02);
      wallGrp.rotation.z = ang;

      // Stepped front wall bevel + bright top walk + merlon battlements readable in 3D relief
      const plinth = new THREE.Mesh(new THREE.BoxGeometry(segLen + 0.08, 0.78, 0.24), wallShadowMat);
      plinth.position.set(0, -0.10, 0.12);
      const body = new THREE.Mesh(new THREE.BoxGeometry(segLen, 0.58, 0.92), wallBrickMat);
      body.position.z = 0.46;
      const topWalk = new THREE.Mesh(new THREE.BoxGeometry(segLen + 0.04, 0.66, 0.14), wallCapMat);
      topWalk.position.z = 0.94;
      wallGrp.add(plinth, body, topWalk);

      const mCnt = Math.max(3, Math.floor(segLen / 0.85));
      for (let mi = 0; mi < mCnt; mi++) {
        const mx = -segLen * 0.42 + (mi / Math.max(1, mCnt - 1)) * segLen * 0.84;
        const merlon = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.68, 0.30), wallCapMat);
        merlon.position.set(mx, 0, 1.12);
        wallGrp.add(merlon);
      }
      visualRoot.add(wallGrp);
    }
    for (let wi = 0; wi < wallNodes.length; wi++) {
      const n = wallNodes[wi];
      const px = xMin + width * n.nx;
      const py = yMin + height * n.ny;
      const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.96, 1.32), wallBrickMat);
      pillar.position.set(px, py, 0.64);
      const cap = new THREE.Mesh(new THREE.BoxGeometry(1.08, 1.10, 0.24), wallCapMat);
      cap.position.set(px, py, 1.38);
      visualRoot.add(pillar, cap);
    }

    // Left / Bottom-Left Low-Poly Warm Beige Cliffs (vertical bluff on -Y + bright top plateau)
    const cliffTopMat = new THREE.MeshLambertMaterial({ color: 0xe8d5b9 });
    const cliffSideMat = new THREE.MeshLambertMaterial({ color: 0xbfa07a });
    const cliffBlocks = [
      { nx: 0.05, ny: 0.22, w: 3.4, h: 4.8, d: 1.55, rz: 0.12 },
      { nx: 0.09, ny: 0.09, w: 4.4, h: 3.0, d: 1.35, rz: -0.06 },
      { nx: 0.20, ny: 0.06, w: 3.0, h: 2.2, d: 0.85, rz: 0.18 },
      { nx: 0.03, ny: 0.48, w: 2.2, h: 3.4, d: 1.15, rz: -0.10 },
      { nx: 0.96, ny: 0.12, w: 2.8, h: 3.4, d: 1.05, rz: 0.08 },
    ];
    for (let ci = 0; ci < cliffBlocks.length; ci++) {
      const c = cliffBlocks[ci];
      const cg = new THREE.Group();
      cg.position.set(xMin + width * c.nx, yMin + height * c.ny, -0.04);
      cg.rotation.z = c.rz;
      const base = new THREE.Mesh(new THREE.CylinderGeometry(c.w * 0.48, c.w * 0.56, c.d, 6), cliffSideMat);
      base.rotation.x = Math.PI * 0.5;
      base.scale.set(1.0, 1.0, c.h / Math.max(1, c.w));
      base.position.set(0, -0.16, c.d * 0.48);
      const top = new THREE.Mesh(new THREE.CylinderGeometry(c.w * 0.43, c.w * 0.48, 0.20, 6), cliffTopMat);
      top.rotation.x = Math.PI * 0.5;
      top.scale.set(1.0, 1.0, c.h / Math.max(1, c.w));
      top.position.set(0, 0.08, c.d + 0.06);
      cg.add(base, top);
      visualRoot.add(cg);
    }

    // Stylized Layered Pine Trees standing upright along +Y with 3D diorama tilt
    const pineDarkMat = new THREE.MeshLambertMaterial({ color: 0x22683b });
    const pineBrightMat = new THREE.MeshLambertMaterial({ color: 0x2e8b4e });
    const shadowTreeMat = new THREE.MeshBasicMaterial({ color: 0x103820, transparent: true, opacity: 0.28, depthWrite: false });
    const treeCoords = [
      { nx: 0.06, ny: 0.82, sc: 1.1 }, { nx: 0.09, ny: 0.62, sc: 0.95 },
      { nx: 0.15, ny: 0.34, sc: 1.05 }, { nx: 0.25, ny: 0.17, sc: 0.9 },
      { nx: 0.48, ny: 0.11, sc: 1.0 }, { nx: 0.93, ny: 0.78, sc: 1.05 },
      { nx: 0.91, ny: 0.24, sc: 0.92 }, { nx: 0.62, ny: 0.88, sc: 1.0 },
    ];
    for (let ti = 0; ti < treeCoords.length; ti++) {
      const tr = treeCoords[ti];
      const tg = new THREE.Group();
      tg.position.set(xMin + width * tr.nx, yMin + height * tr.ny, -0.02);
      tg.rotation.x = 0.26;
      tg.scale.setScalar(tr.sc);
      const tShad = new THREE.Mesh(new THREE.CircleGeometry(0.46, 12), shadowTreeMat);
      tShad.rotation.x = -Math.PI * 0.42;
      tShad.position.set(0.12, 0.02, -0.04);
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 0.38, 7), woodPostMat);
      trunk.position.y = 0.20;
      const c1 = new THREE.Mesh(new THREE.ConeGeometry(0.48, 0.68, 7), pineDarkMat);
      c1.position.y = 0.56;
      const c2 = new THREE.Mesh(new THREE.ConeGeometry(0.36, 0.58, 7), pineBrightMat);
      c2.position.y = 0.92;
      tg.add(tShad, trunk, c1, c2);
      visualRoot.add(tg);
    }
  }

  // 2. Smooth Continuous Winding Cream-Sand Road + Subtle Direction Chevrons
  if (dedupPts.length >= 2) {
    const vecPts = dedupPts.map((p) => new THREE.Vector3(p.x, p.y, 0));
    const curve = new THREE.CatmullRomCurve3(vecPts, false, 'centripetal', 0.28);
    visualRoot.userData.curve = curve;

    const sampleN = Math.max(64, dedupPts.length * 12);
    const samplePts = curve.getPoints(sampleN);

    // Outer warm tan dirt shoulder border
    const borderGeo = buildContinuousRibbonGeometry(THREE, samplePts, 0.0, 1.06, -0.18);
    const borderMat = new THREE.MeshBasicMaterial({
      color: 0xcab08a,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    visualRoot.add(new THREE.Mesh(borderGeo, borderMat));

    // Inner bright cream-sand road surface (matches Kingshot path)
    const roadGeo = buildContinuousRibbonGeometry(THREE, samplePts, 0.0, 0.90, -0.16);
    const roadMat = new THREE.MeshBasicMaterial({
      color: 0xead6b5,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    visualRoot.add(new THREE.Mesh(roadGeo, roadMat));

    // Soft cream highlight center track
    const centerStripeGeo = buildContinuousRibbonGeometry(THREE, samplePts, 0.0, 0.34, -0.145);
    const centerStripeMat = new THREE.MeshBasicMaterial({
      color: 0xf4e5cb,
      transparent: true,
      opacity: 0.65,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    visualRoot.add(new THREE.Mesh(centerStripeGeo, centerStripeMat));

    // Subtle marching direction arrows along the sand road
    const chevShape = new THREE.Shape();
    chevShape.moveTo(-0.16, 0.20);
    chevShape.lineTo(0.18, 0.0);
    chevShape.lineTo(-0.16, -0.20);
    chevShape.lineTo(-0.04, 0.0);
    chevShape.closePath();
    const chevGeo = new THREE.ShapeGeometry(chevShape);

    const totalLen = Math.max(1.0, curve.getLength());
    const chevCount = Math.max(8, Math.min(18, Math.floor(totalLen / 1.45)));
    for (let c = 0; c < chevCount; c++) {
      const baseU = c / chevCount;
      const cMat = new THREE.MeshBasicMaterial({
        color: 0xd97706,
        transparent: true,
        opacity: 0.28,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const cMesh = new THREE.Mesh(chevGeo, cMat);
      const pt = curve.getPointAt(baseU);
      const tan = curve.getTangentAt(baseU);
      cMesh.position.set(pt.x, pt.y, -0.12);
      cMesh.rotation.z = Math.atan2(tan.y, tan.x);
      visualRoot.add(cMesh);
      visualRoot.userData.chevrons.push({ mesh: cMesh, baseU });
    }
  }

  mazeGroup.add(visualRoot);
  return visualRoot;
}

export function updateTacticalPathAndWallVisuals(mazeGroup, elapsed) {
  if (!mazeGroup || !mazeGroup.visible) return;
  for (let i = 0; i < mazeGroup.children.length; i++) {
    const ch = mazeGroup.children[i];
    if (!ch.userData || !ch.userData.isTacticalPathVisual) continue;
    const chevs = ch.userData.chevrons || [];
    const curve = ch.userData.curve || null;
    for (let c = 0; c < chevs.length; c++) {
      const it = chevs[c];
      const u = (it.baseU + elapsed * 0.085) % 1.0;
      if (curve) {
        const pt = curve.getPointAt(u);
        const tan = curve.getTangentAt(u);
        it.mesh.position.x = pt.x;
        it.mesh.position.y = pt.y;
        it.mesh.rotation.z = Math.atan2(tan.y, tan.x);
      } else if (it.pA && it.pB) {
        it.mesh.position.x = it.pA.x + (it.pB.x - it.pA.x) * u;
        it.mesh.position.y = it.pA.y + (it.pB.y - it.pA.y) * u;
      }
      it.mesh.material.opacity = 0.35 + Math.sin(u * Math.PI) * 0.60;
    }
    const brs = ch.userData.breachRings || [];
    const pulse = 0.96 + Math.sin(elapsed * 7.0) * 0.12;
    for (let b = 0; b < brs.length; b++) {
      brs[b].scale.setScalar(pulse);
    }
  }
}
