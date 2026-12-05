/**
 * office_defense_enemies.js — "사무실 몰래 디펜스 - ENEMY ROSTER: 퇴근을 방해하는 10인의 적들"
 * ==============================================================================================
 * Implements high-detail 3D collectible Soft-Vinyl SSS + Satin Metal + Crystal procedural rigs
 * and 60fps procedural skeletal animations for all 10 Secret Office Defense enemies:
 *   01 산더미 서류 (Paperwork Heap)
 *   02 야근 시계 (Overtime Clock)
 *   03 팀장님 (Team Leader)
 *   04 부장님 (Department Manager)
 *   05 상무님 (Executive Director)
 *   06 대표님 (The CEO - FINAL BOSS)
 *   07 메신저 폭탄 (Messenger Bomb)
 *   08 무한 수정 (Endless Revision)
 *   09 화상 회의 드론 (Video Call Drone)
 *   10 월요병 슬라임 (Monday Blues Slime)
 *
 * Also implements 3D Desktop Icon / Folder / Document Barricade Walls for the Random Maze Defense!
 */

export const SECRET_OFFICE_ENEMY_ROSTER = [
  {
    id: 'paperwork_heap',
    num: '01',
    index: 0,
    nameKr: '산더미 서류',
    nameEn: 'Paperwork Heap',
    minionNameKr: '결재서류 낱장 졸개',
    minionNameEn: 'Paper Sheet Minion',
    minionIcon: '📄',
    minionShape: 'sheet',
    roleKey: 'vanguard',
    callout: '📑 결재 서류 산더미!',
    minionCallout: '📄 이면지도 결재!',
    waveTitleKr: '결재 서류 쓰나미 주의보',
    waveBriefKr: '결재판과 낱장 서류 졸개들이 몰려옵니다! 빈 땅 클릭으로 랜덤 타워를 배치하세요!',
    bossIntroLine: '“서류 한 장이라 얕보았느냐? 이면지까지 전부 결재받아라!”',
    bossPhase2Line: '“긴급 추가 첨부파일 300장 투하! 정시 퇴근 서명 취소!!”',
    victoryLine: '결재 서류 전량 파쇄 완료! 책상이 깨끗해졌습니다!',
    targetHeight: 1.56,
    hpMult: 1.05,
    spdMult: 1.04,
    atkMult: 1.00,
    armorBonus: 2,
    rimHex: 0x38bdf8,
    accentCss: '#38bdf8',
    loot: { name: '미결재 서류 뭉치', icon: '📑', tier: 'Common' },
  },
  {
    id: 'overtime_clock',
    num: '02',
    index: 1,
    nameKr: '야근 시계',
    nameEn: 'Overtime Clock',
    minionNameKr: '째깍 초침 졸개',
    minionNameEn: 'Tick-Tock Minion',
    minionIcon: '⏱️',
    minionShape: 'clock',
    roleKey: 'arcane_ranger',
    callout: '⏰ 야근 확정 11:55!',
    minionCallout: '⏱️ 째깍째깍 야근각!',
    waveTitleKr: '야근 시계 11:55 봉쇄작전',
    waveBriefKr: '원거리 야근 포격을 퍼붓는 야근 시계와 초침 졸개들을 셔틀/에스프레소로 요격하세요!',
    bossIntroLine: '“째깍… 6시 땡은 환상일 뿐! 오늘 밤 야근 시계는 멈추지 않는다!”',
    bossPhase2Line: '“자정 연장 근무 모드 돌입! 시침 가속 + 야근 장판 전개!!”',
    victoryLine: '야근 시계 알람 해제! 18:00 칼퇴 시계가 다시 움직입니다!',
    targetHeight: 1.58,
    hpMult: 0.95,
    spdMult: 1.00,
    atkMult: 1.18,
    armorBonus: 1,
    rimHex: 0x22d3ee,
    accentCss: '#22d3ee',
    loot: { name: '야근 에너지 드링크', icon: '🥫', tier: 'Common' },
  },
  {
    id: 'team_leader',
    num: '03',
    index: 2,
    nameKr: '팀장님',
    nameEn: 'Team Leader',
    minionNameKr: '반려 포스트잇 졸개',
    minionNameEn: 'Rejected Memo Minion',
    minionIcon: '📌',
    minionShape: 'sticky',
    roleKey: 'vanguard',
    callout: '📋 반려! 다시 해와!',
    minionCallout: '📌 수정 요청 메모!',
    waveTitleKr: '팀장님의 무한 반려 폭풍',
    waveBriefKr: '반려 포스트잇 졸개들이 길을 메웁니다! [M] 타워 합성으로 상위 화력을 확보하세요!',
    bossIntroLine: '“잠깐, 이 방향이 아닌데? 방향성부터 처음부터 다시 잡아와!”',
    bossPhase2Line: '“전부 반려! 초안부터 백지 재작업 지시 발동!!”',
    victoryLine: '팀장님 결재 통과! 반려 도장을 봉인했습니다!',
    targetHeight: 1.62,
    hpMult: 1.28,
    spdMult: 1.06,
    atkMult: 1.15,
    armorBonus: 3,
    rimHex: 0xfbbf24,
    accentCss: '#fbbf24',
    loot: { name: '반려 도장 클립보드', icon: '📋', tier: 'Rare' },
  },
  {
    id: 'dept_manager',
    num: '04',
    index: 3,
    nameKr: '부장님',
    nameEn: 'Department Manager',
    minionNameKr: '결재도장 졸개',
    minionNameEn: 'Stamp Minion',
    minionIcon: '🛑',
    minionShape: 'stamp',
    roleKey: 'shield_tank',
    callout: '📢 잠깐! HOLD ON!',
    minionCallout: '🛑 보류! 보류!',
    waveTitleKr: '부장님 HOLD ON 철벽 결재선',
    waveBriefKr: '중갑 방패를 두른 결재도장 부대! 📩 사직서 박격포 & 🚌 칼퇴 셔틀로 방패를 깨세요!',
    bossIntroLine: '“다들 어딜 가나? 아직 내 결재 도장 안 찍었어! HOLD ON!!”',
    bossPhase2Line: '“전 부서 외출 금지령! 부장님 특제 결재 방패 전개!!”',
    victoryLine: '부장님 방패 격파! 최종 퇴근 허가를 받아냈습니다!',
    targetHeight: 1.68,
    hpMult: 1.65,
    spdMult: 0.84,
    atkMult: 1.22,
    armorBonus: 7,
    rimHex: 0xf59e0b,
    accentCss: '#f59e0b',
    loot: { name: '부장님의 HOLD ON 도장', icon: '🧱', tier: 'Rare' },
  },
  {
    id: 'exec_director',
    num: '05',
    index: 4,
    nameKr: '상무님',
    nameEn: 'Executive Director',
    minionNameKr: '실적 그래프 졸개',
    minionNameEn: 'KPI Chart Minion',
    minionIcon: '📉',
    minionShape: 'chart',
    roleKey: 'support_shaman',
    callout: '📈 KPI 실적 점검!',
    minionCallout: '📉 목표 미달 경보!',
    waveTitleKr: '상무님 긴급 KPI 감사단',
    waveBriefKr: '아군을 치유하는 상무님과 실적 그래프 졸개! ⏰ 알람탑 치유 저지와 [Q] 유성우로 끊으세요!',
    bossIntroLine: '“실적 그래프가 이게 뭐야? 전년 대비 200% 채우기 전엔 못 가!”',
    bossPhase2Line: '“임원 긴급 감사 돌입! KPI 미달 구역 즉시 징계 장판!!”',
    victoryLine: 'KPI 200% 달성 판정! 상무님 감사단을 돌파했습니다!',
    targetHeight: 1.66,
    hpMult: 1.35,
    spdMult: 0.92,
    atkMult: 1.05,
    armorBonus: 4,
    rimHex: 0x38bdf8,
    accentCss: '#38bdf8',
    loot: { name: '임원용 KPI 태블릿', icon: '📈', tier: 'Epic' },
  },
  {
    id: 'ceo_final_boss',
    num: '06',
    index: 5,
    nameKr: '대표님',
    nameEn: 'The CEO - FINAL BOSS',
    minionNameKr: '긴급 지시서 졸개',
    minionNameEn: 'ASAP Directive Minion',
    minionIcon: '✉️',
    minionShape: 'envelope',
    roleKey: 'boss',
    isFinalBoss: true,
    callout: '👑 오늘까지 ASAP!!',
    minionCallout: '✉️ 대표님 급한 건!',
    waveTitleKr: '대표님 주말 출근 ASAP 총공세',
    waveBriefKr: '최종 결전! 대표님의 붉은 ASAP 회의 장판이 뜨면 마우스로 빠르게 2회 클릭해 차단하세요!',
    bossIntroLine: '“퇴근이라고? 주말에 잠깐 볼까? 이 기획안 오늘까지 ASAP으로 다시 가져와!!”',
    bossPhase2Line: '“감히 내 ASAP 결재를 미뤄?! 전사 비상 소집 장판 강제 개방!!”',
    victoryLine: '황금 ASAP 의사봉 격파! 완벽한 칼퇴근 대승리!!',
    targetHeight: 2.35,
    hpMult: 6.20,
    spdMult: 0.78,
    atkMult: 1.85,
    armorBonus: 12,
    rimHex: 0xfacc15,
    accentCss: '#facc15',
    loot: { name: '대표님의 황금 ASAP 의사봉', icon: '🔨', tier: 'Legendary' },
  },
  {
    id: 'messenger_bomb',
    num: '07',
    index: 6,
    nameKr: '메신저 폭탄',
    nameEn: 'Messenger Bomb',
    minionNameKr: '단톡 알림방울 졸개',
    minionNameEn: 'Ping Bubble Minion',
    minionIcon: '💬',
    minionShape: 'bubble',
    roleKey: 'vanguard',
    callout: '🚨 확인 바람! 99+',
    minionCallout: '💬 1+ 읽으세요!',
    waveTitleKr: '단톡방 99+ 야간 호출령',
    waveBriefKr: '빠르게 쇄도하는 알림방울 졸개들! [F] 폴더 방어막과 ⏰ 알람탑 감속으로 속도를 꺾으세요!',
    bossIntroLine: '“단톡방 @all 멘션 떴습니다! 지금 당장 확인 바람!!”',
    bossPhase2Line: '“읽씹 감지! 전 사원 전체 호출(@all) 연쇄 폭격 개시!!”',
    victoryLine: '단톡방 방해금지 모드 전환 완료! 알림 폭탄을 잠재웠습니다!',
    targetHeight: 1.48,
    hpMult: 0.92,
    spdMult: 1.28,
    atkMult: 1.08,
    armorBonus: 0,
    rimHex: 0xf97316,
    accentCss: '#fb923c',
    loot: { name: '99+ 단톡방 알림 배지', icon: '🚨', tier: 'Common' },
  },
  {
    id: 'endless_revision',
    num: '08',
    index: 7,
    nameKr: '무한 수정',
    nameEn: 'Endless Revision',
    minionNameKr: '구겨진 교정지 졸개',
    minionNameEn: 'Crumpled Draft Minion',
    minionIcon: '🖍️',
    minionShape: 'crumpled',
    roleKey: 'shield_tank',
    callout: '✏️ 최종_진짜최종_v2!',
    minionCallout: '🖍️ 빨간펜 수정!',
    waveTitleKr: '최종_진짜최종_v99 수정 지옥',
    waveBriefKr: '파일명이 길어질수록 단단해지는 수정 군단! 4종 타워 세트 시너지로 장갑을 뚫으세요!',
    bossIntroLine: '“수고했어, 이제 ‘최종_진짜최종_v2’로만 딱 한 번 더 고치자!”',
    bossPhase2Line: '“클라이언트 변심 발동! ‘최종_v99_최최종’ 방어막 재구축!!”',
    victoryLine: '진짜 최종 확정본 서명 완료! 더 이상의 수정은 없습니다!',
    targetHeight: 1.64,
    hpMult: 1.52,
    spdMult: 0.88,
    atkMult: 1.24,
    armorBonus: 6,
    rimHex: 0xef4444,
    accentCss: '#f87171',
    loot: { name: '진짜최종_최종v2 수정펜', icon: '✏️', tier: 'Epic' },
  },
  {
    id: 'video_call_drone',
    num: '09',
    index: 8,
    nameKr: '화상 회의 드론',
    nameEn: 'Video Call Drone',
    minionNameKr: '웹캠 렌즈 졸개',
    minionNameEn: 'Cam Eye Minion',
    minionIcon: '📹',
    minionShape: 'drone_bit',
    roleKey: 'arcane_ranger',
    callout: '📹 음소거 해제!',
    minionCallout: '📹 카메라 켜세요!',
    waveTitleKr: '음소거 해제 화상회의 공습',
    waveBriefKr: '공중 원거리 사격을 가하는 웹캠 드론 편대! 클릭 콤보와 🚌 셔틀 연쇄로 격추하세요!',
    bossIntroLine: '“화면 공유 켜보세요~ 목소리가 안 들리는데 마이크 켜시죠?”',
    bossPhase2Line: '“강제 스포트라이트 줌인! 전체 회의 녹화 폭격!!”',
    victoryLine: '화상 회의 종료 버튼 클릭 완료! 전원 음소거 상태입니다!',
    targetHeight: 1.56,
    hpMult: 0.90,
    spdMult: 1.06,
    atkMult: 1.18,
    armorBonus: 1,
    rimHex: 0x38bdf8,
    accentCss: '#38bdf8',
    loot: { name: '화상회의 웹캠 렌즈 코어', icon: '📹', tier: 'Rare' },
  },
  {
    id: 'monday_slime',
    num: '10',
    index: 9,
    nameKr: '월요병 슬라임',
    nameEn: 'Monday Blues Slime',
    minionNameKr: '월요병 물방울 졸개',
    minionNameEn: 'Blue Droplet Minion',
    minionIcon: '💧',
    minionShape: 'droplet',
    roleKey: 'support_shaman',
    callout: '🧊 아아... 월요일...',
    minionCallout: '💧 출근하기 싫어...',
    waveTitleKr: '월요병 아이스 아메리카노 늪',
    waveBriefKr: '아아로도 안 풀리는 끈적한 회복 슬라임 웨이브! ☕ 에스프레소 + ⏰ 알람탑 조합이 핵심입니다!',
    bossIntroLine: '“아이스 아메리카노 한 잔 마셔도… 월요일은 끝나지 않아… 흐물…”',
    bossPhase2Line: '“월요병 수분 폭주! 전 라인 피로감 치유 장판 확산!!”',
    victoryLine: '월요병 완전 극복! 금요일 저녁 감성으로 부활했습니다!',
    targetHeight: 1.54,
    hpMult: 1.25,
    spdMult: 0.85,
    atkMult: 0.92,
    armorBonus: 3,
    rimHex: 0x06b6d4,
    accentCss: '#22d3ee',
    loot: { name: '월요병 아이스 아메리카노', icon: '🧊', tier: 'Rare' },
  },
];

const OFFICE_ENEMY_BY_ID = new Map(SECRET_OFFICE_ENEMY_ROSTER.map((item) => [item.id, item]));

const WAVE_BOSS_CYCLE = [
  'paperwork_heap',     // Wave 1 Boss: 01 산더미 서류
  'messenger_bomb',     // Wave 2 Boss: 07 메신저 폭탄
  'overtime_clock',     // Wave 3 Boss: 02 야근 시계
  'team_leader',        // Wave 4 Boss: 03 팀장님
  'dept_manager',       // Wave 5 Boss: 04 부장님
  'video_call_drone',   // Wave 6 Boss: 09 화상 회의 드론
  'monday_slime',       // Wave 7 Boss: 10 월요병 슬라임
  'endless_revision',   // Wave 8 Boss: 08 무한 수정
  'exec_director',      // Wave 9 Boss: 05 상무님
  'ceo_final_boss',     // Wave 10 Boss: 06 대표님
];

export function pickWaveBossOfficeSpec(waveNum = 1) {
  const idx = Math.max(0, (parseInt(waveNum, 10) || 1) - 1) % WAVE_BOSS_CYCLE.length;
  return OFFICE_ENEMY_BY_ID.get(WAVE_BOSS_CYCLE[idx]) || OFFICE_ENEMY_BY_ID.get('ceo_final_boss');
}

// Wave spawn order that guarantees all 10 enemies appear in an exciting mix
const REGULAR_SPAWN_CYCLE = [
  'paperwork_heap',     // 01 산더미 서류
  'messenger_bomb',     // 07 메신저 폭탄
  'overtime_clock',     // 02 야근 시계
  'endless_revision',   // 08 무한 수정
  'video_call_drone',   // 09 화상 회의 드론
  'monday_slime',       // 10 월요병 슬라임
  'team_leader',        // 03 팀장님
  'dept_manager',       // 04 부장님
  'exec_director',      // 05 상무님
];

export function pickSecretOfficeEnemySpec(roleKey = 'vanguard', isBoss = false, spawnSeq = 0, forcedId = null) {
  if (forcedId && OFFICE_ENEMY_BY_ID.has(forcedId)) {
    return OFFICE_ENEMY_BY_ID.get(forcedId);
  }
  if (isBoss) {
    return OFFICE_ENEMY_BY_ID.get('ceo_final_boss');
  }
  // If spawnSeq < 9, cycle directly through all 9 non-CEO enemies so the player sees every single character!
  const cycleId = REGULAR_SPAWN_CYCLE[spawnSeq % REGULAR_SPAWN_CYCLE.length];
  if (spawnSeq < 9) {
    return OFFICE_ENEMY_BY_ID.get(cycleId);
  }
  const byRole = {
    vanguard: ['paperwork_heap', 'messenger_bomb', 'team_leader'],
    shield_tank: ['dept_manager', 'endless_revision'],
    arcane_ranger: ['overtime_clock', 'video_call_drone'],
    support_shaman: ['monday_slime', 'exec_director'],
    boss: ['ceo_final_boss'],
  };
  const pool = byRole[roleKey] || REGULAR_SPAWN_CYCLE;
  const chosenId = pool[spawnSeq % pool.length];
  return OFFICE_ENEMY_BY_ID.get(chosenId) || SECRET_OFFICE_ENEMY_ROSTER[0];
}

// ============================================================================
// High-DPI Cached Canvas Textures for Office Stamps, Badges, Charts & Dials
// ============================================================================
const officeTexCache = new Map();

function getCachedCanvasTex(THREE, key, w, h, drawFn) {
  if (officeTexCache.has(key)) return officeTexCache.get(key);
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  drawFn(ctx, w, h);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  officeTexCache.set(key, tex);
  return tex;
}

function roundRectPath(ctx, x, y, w, h, r) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

export function getOfficeEnemyNameplateTexture(THREE, officeSpec, isBoss = false) {
  const key = `nameplate_v2_${officeSpec.id}_${isBoss ? 1 : 0}`;
  return getCachedCanvasTex(THREE, key, 320, 76, (ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    if (!isBoss) {
      // Compact simple minion label pill
      roundRectPath(ctx, 24, 14, w - 48, h - 28, 22);
      ctx.fillStyle = 'rgba(15, 23, 42, 0.84)';
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = officeSpec.accentCss || '#38bdf8';
      ctx.stroke();

      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = '800 22px "Pretendard", "Malgun Gothic", sans-serif';
      ctx.fillStyle = '#e2e8f0';
      const minionTitle = `${officeSpec.minionIcon || '👾'} ${officeSpec.minionNameKr || officeSpec.nameKr}`;
      ctx.fillText(minionTitle.slice(0, 14), w * 0.5, h * 0.52);
      return;
    }

    roundRectPath(ctx, 8, 8, w - 16, h - 16, 20);
    const g = ctx.createLinearGradient(0, 8, 0, h - 8);
    g.addColorStop(0, 'rgba(68, 28, 12, 0.94)');
    g.addColorStop(1, 'rgba(32, 12, 8, 0.96)');
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = 2.5;
    ctx.strokeStyle = '#facc15';
    ctx.stroke();

    // Number pill on left
    roundRectPath(ctx, 18, 17, 52, 42, 12);
    ctx.fillStyle = '#facc15';
    ctx.fill();
    ctx.font = '900 22px "Pretendard", "Malgun Gothic", sans-serif';
    ctx.fillStyle = '#0f172a';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(officeSpec.num, 44, 39);

    ctx.textAlign = 'left';
    ctx.font = '800 22px "Pretendard", "Malgun Gothic", sans-serif';
    ctx.fillStyle = '#fef08a';
    ctx.fillText(`👑 ${officeSpec.nameKr}`, 82, 31);

    ctx.font = '700 14px "Pretendard", "Malgun Gothic", sans-serif';
    ctx.fillStyle = '#fca5a5';
    ctx.fillText(`BOSS · ${officeSpec.nameEn}`, 82, 53);
  });
}

function getMinionIllustrationTexture(THREE, officeSpec) {
  const key = `minion_sprite_v1_${officeSpec.id}`;
  return getCachedCanvasTex(THREE, key, 160, 160, (ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    const accent = officeSpec.accentCss || '#38bdf8';
    const shape = officeSpec.minionShape || 'sheet';
    const cx = w * 0.5;
    const cy = h * 0.52;

    // Soft circular sticker glow border
    ctx.beginPath();
    ctx.arc(cx, cy, 62, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
    ctx.fill();
    ctx.lineWidth = 5;
    ctx.strokeStyle = accent;
    ctx.stroke();

    // Inner bright pastel sticker disc
    ctx.beginPath();
    ctx.arc(cx, cy, 52, 0, Math.PI * 2);
    const innerGrad = ctx.createLinearGradient(0, cy - 52, 0, cy + 52);
    innerGrad.addColorStop(0, '#1e293b');
    innerGrad.addColorStop(1, '#0f172a');
    ctx.fillStyle = innerGrad;
    ctx.fill();

    // Draw distinct simple minion cartoon body inside
    ctx.save();
    ctx.translate(cx, cy);
    if (shape === 'sheet' || shape === 'crumpled') {
      roundRectPath(ctx, -28, -34, 56, 68, 8);
      ctx.fillStyle = shape === 'crumpled' ? '#fee2e2' : '#f8fafc';
      ctx.fill();
      ctx.lineWidth = 3;
      ctx.strokeStyle = accent;
      ctx.stroke();
      ctx.fillStyle = shape === 'crumpled' ? '#ef4444' : '#94a3b8';
      ctx.fillRect(-18, -22, 36, 5);
      ctx.fillRect(-18, 18, 28, 4);
    } else if (shape === 'clock') {
      ctx.beginPath();
      ctx.arc(0, 2, 32, 0, Math.PI * 2);
      ctx.fillStyle = '#fefce8';
      ctx.fill();
      ctx.lineWidth = 5;
      ctx.strokeStyle = '#64748b';
      ctx.stroke();
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, 2);
      ctx.lineTo(-10, -16);
      ctx.moveTo(0, 2);
      ctx.lineTo(14, -8);
      ctx.stroke();
    } else if (shape === 'sticky') {
      roundRectPath(ctx, -30, -30, 60, 60, 6);
      ctx.fillStyle = '#fde047';
      ctx.fill();
      ctx.fillStyle = '#dc2626';
      ctx.fillRect(-30, -30, 60, 14);
    } else if (shape === 'bubble') {
      roundRectPath(ctx, -32, -26, 64, 50, 14);
      ctx.fillStyle = '#f97316';
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(-12, 22);
      ctx.lineTo(-22, 34);
      ctx.lineTo(0, 22);
      ctx.fill();
    } else if (shape === 'droplet') {
      ctx.beginPath();
      ctx.moveTo(0, -36);
      ctx.bezierCurveTo(32, -6, 34, 34, 0, 34);
      ctx.bezierCurveTo(-34, 34, -32, -6, 0, -36);
      ctx.fillStyle = '#38bdf8';
      ctx.fill();
      ctx.lineWidth = 3;
      ctx.strokeStyle = '#bae6fd';
      ctx.stroke();
    } else if (shape === 'drone_bit') {
      ctx.beginPath();
      ctx.arc(0, 0, 30, 0, Math.PI * 2);
      ctx.fillStyle = '#e2e8f0';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(0, 0, 17, 0, Math.PI * 2);
      ctx.fillStyle = '#0284c7';
      ctx.fill();
    } else if (shape === 'stamp' || shape === 'chart' || shape === 'envelope') {
      roundRectPath(ctx, -32, -26, 64, 52, 10);
      ctx.fillStyle = shape === 'stamp' ? '#d97706' : (shape === 'envelope' ? '#facc15' : '#0ea5e9');
      ctx.fill();
      ctx.lineWidth = 3;
      ctx.strokeStyle = '#f8fafc';
      ctx.stroke();
    }

    // Angry little chibi minion eyes & mouth across all minion badges
    ctx.fillStyle = '#0f172a';
    ctx.beginPath();
    ctx.arc(-11, -2, 4.5, 0, Math.PI * 2);
    ctx.arc(11, -2, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = '#0f172a';
    ctx.beginPath();
    ctx.moveTo(-17, -10);
    ctx.lineTo(-6, -6);
    ctx.moveTo(17, -10);
    ctx.lineTo(6, -6);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(0, 12, 7, Math.PI, 0, false);
    ctx.stroke();
    ctx.restore();

    // Bottom icon tag pill
    ctx.font = '700 18px "Segoe UI Emoji", "Pretendard", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#ffffff';
    ctx.fillText(officeSpec.minionIcon || '👾', cx, h - 18);
  });
}

function getOfficePropTexture(THREE, kind) {
  if (kind === 'clipboard_rejected') {
    return getCachedCanvasTex(THREE, kind, 256, 320, (ctx, w, h) => {
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#cbd5e1';
      for (let y = 44; y < 270; y += 26) {
        ctx.fillRect(28, y, w - 56, 7);
      }
      ctx.save();
      ctx.translate(w * 0.5, h * 0.54);
      ctx.rotate(-0.18);
      roundRectPath(ctx, -96, -54, 192, 108, 12);
      ctx.fillStyle = 'rgba(254, 226, 226, 0.92)';
      ctx.fill();
      ctx.lineWidth = 8;
      ctx.strokeStyle = '#dc2626';
      ctx.stroke();
      ctx.font = '900 54px "Pretendard", "Malgun Gothic", sans-serif';
      ctx.fillStyle = '#dc2626';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('반려', 0, -10);
      ctx.font = '900 23px "Pretendard", sans-serif';
      ctx.fillText('REJECTED', 0, 34);
      ctx.restore();
    });
  }
  if (kind === 'stamp_hold_on') {
    return getCachedCanvasTex(THREE, kind, 256, 128, (ctx, w, h) => {
      ctx.fillStyle = '#fef2f2';
      ctx.fillRect(0, 0, w, h);
      ctx.lineWidth = 12;
      ctx.strokeStyle = '#b91c1c';
      ctx.strokeRect(10, 10, w - 20, h - 20);
      ctx.font = '900 42px "Pretendard", Impact, sans-serif';
      ctx.fillStyle = '#b91c1c';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('HOLD ON!', w * 0.5, h * 0.52);
    });
  }
  if (kind === 'tablet_kpi') {
    return getCachedCanvasTex(THREE, kind, 256, 320, (ctx, w, h) => {
      const g = ctx.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, '#e0f2fe');
      g.addColorStop(1, '#bae6fd');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      // Bar chart
      ctx.fillStyle = '#0284c7';
      ctx.fillRect(42, 180, 36, 95);
      ctx.fillStyle = '#f59e0b';
      ctx.fillRect(104, 135, 36, 140);
      ctx.fillStyle = '#ef4444';
      ctx.fillRect(166, 82, 36, 193);
      // Upward red trend line
      ctx.strokeStyle = '#dc2626';
      ctx.lineWidth = 10;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(46, 152);
      ctx.lineTo(118, 108);
      ctx.lineTo(188, 48);
      ctx.stroke();
    });
  }
  if (kind === 'gavel_asap') {
    return getCachedCanvasTex(THREE, kind, 256, 128, (ctx, w, h) => {
      const g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, '#fef08a');
      g.addColorStop(0.5, '#facc15');
      g.addColorStop(1, '#ca8a04');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      ctx.lineWidth = 10;
      ctx.strokeStyle = '#713f12';
      ctx.strokeRect(8, 8, w - 16, h - 16);
      ctx.font = '900 58px "Pretendard", Impact, sans-serif';
      ctx.fillStyle = '#422006';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('ASAP!', w * 0.5, h * 0.52);
    });
  }
  if (kind === 'badge_99_plus') {
    return getCachedCanvasTex(THREE, kind, 300, 140, (ctx, w, h) => {
      ctx.clearRect(0, 0, w, h);
      roundRectPath(ctx, 10, 22, w - 34, h - 34, 24);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      ctx.lineWidth = 5;
      ctx.strokeStyle = '#fca5a5';
      ctx.stroke();

      ctx.font = '900 34px "Pretendard", "Malgun Gothic", sans-serif';
      ctx.fillStyle = '#991b1b';
      ctx.textAlign = 'center';
      ctx.fillText('확인 바람!', (w - 24) * 0.5, 66);
      ctx.font = '800 20px "Pretendard", sans-serif';
      ctx.fillStyle = '#dc2626';
      ctx.fillText('(CHECK ASAP!)', (w - 24) * 0.5, 98);

      // Red 99+ circle badge
      roundRectPath(ctx, w - 86, 4, 78, 44, 22);
      ctx.fillStyle = '#ef4444';
      ctx.fill();
      ctx.font = '900 25px "Pretendard", sans-serif';
      ctx.fillStyle = '#ffffff';
      ctx.fillText('99+', w - 47, 27);
    });
  }
  if (kind === 'tag_final_v2') {
    return getCachedCanvasTex(THREE, kind, 260, 160, (ctx, w, h) => {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#94a3b8';
      ctx.lineWidth = 6;
      ctx.strokeRect(4, 4, w - 8, h - 8);
      ctx.font = '900 31px "Pretendard", "Malgun Gothic", sans-serif';
      ctx.fillStyle = '#0f172a';
      ctx.textAlign = 'center';
      ctx.fillText('최종_진짜최종', w * 0.5, 68);
      ctx.font = '800 24px "Pretendard", sans-serif';
      ctx.fillStyle = '#dc2626';
      ctx.fillText('(Final_v2)', w * 0.5, 114);
    });
  }
  if (kind === 'page_x_mark') {
    return getCachedCanvasTex(THREE, kind, 180, 220, (ctx, w, h) => {
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#cbd5e1';
      for (let y = 28; y < 190; y += 22) ctx.fillRect(20, y, w - 40, 6);
      ctx.strokeStyle = '#dc2626';
      ctx.lineWidth = 14;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(36, 46);
      ctx.lineTo(w - 36, h - 46);
      ctx.moveTo(w - 36, 46);
      ctx.lineTo(36, h - 46);
      ctx.stroke();
    });
  }
  if (kind === 'badge_unmute') {
    return getCachedCanvasTex(THREE, kind, 260, 100, (ctx, w, h) => {
      ctx.clearRect(0, 0, w, h);
      roundRectPath(ctx, 8, 8, w - 16, h - 16, 22);
      ctx.fillStyle = '#e0f2fe';
      ctx.fill();
      ctx.lineWidth = 5;
      ctx.strokeStyle = '#38bdf8';
      ctx.stroke();
      ctx.font = '900 34px "Pretendard", "Malgun Gothic", sans-serif';
      ctx.fillStyle = '#0c4a6e';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('음소거 해제!', w * 0.5, h * 0.52);
    });
  }
  if (kind === 'id_card_badge') {
    return getCachedCanvasTex(THREE, kind, 128, 168, (ctx, w, h) => {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#0284c7';
      ctx.fillRect(0, 0, w, 34);
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(w * 0.5, 76, 22, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#64748b';
      ctx.fillRect(24, 114, w - 48, 10);
      ctx.fillRect(32, 134, w - 64, 8);
    });
  }
  if (kind === 'clock_dial') {
    return getCachedCanvasTex(THREE, kind, 256, 256, (ctx, w, h) => {
      const cx = w * 0.5;
      const cy = h * 0.5;
      ctx.fillStyle = '#f8f5ec';
      ctx.beginPath();
      ctx.arc(cx, cy, 122, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#334155';
      for (let i = 0; i < 12; i++) {
        const a = (i * Math.PI) / 6;
        ctx.lineWidth = i % 3 === 0 ? 7 : 4;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * 94, cy + Math.sin(a) * 94);
        ctx.lineTo(cx + Math.cos(a) * 114, cy + Math.sin(a) * 114);
        ctx.stroke();
      }
      // Clock hands at 11:55
      ctx.strokeStyle = '#0f172a';
      ctx.lineCap = 'round';
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx - 22, cy - 62);
      ctx.stroke();
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx - 10, cy - 88);
      ctx.stroke();
    });
  }
  return null;
}

// ============================================================================
// 3D Procedural Character Sculpting Helpers
// ============================================================================
function addChibiEyesAndBrows(THREE, parent, mats, opts = {}) {
  const y = opts.y ?? 0.08;
  const z = opts.z ?? 0.42;
  const sep = opts.sep ?? 0.16;
  const eyeR = opts.eyeR ?? 0.058;
  const browTilt = opts.browTilt ?? 0.30; // positive = angry V-brow

  for (let side = -1; side <= 1; side += 2) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(eyeR, 14, 12), mats.eyeBlack);
    eye.scale.set(0.95, 1.15, 0.65);
    eye.position.set(side * sep, y, z);
    parent.add(eye);

    const spec = new THREE.Mesh(new THREE.SphereGeometry(eyeR * 0.36, 8, 8), mats.pureWhite);
    spec.position.set(side * sep - side * eyeR * 0.25, y + eyeR * 0.32, z + eyeR * 0.48);
    parent.add(spec);

    const brow = new THREE.Mesh(new THREE.CapsuleGeometry(0.024, 0.11, 6, 8), mats.darkHair);
    brow.rotation.z = Math.PI * 0.5 - side * browTilt;
    brow.position.set(side * sep, y + eyeR * 1.48, z + 0.02);
    parent.add(brow);
  }
}

function addOpenShoutingMouth(THREE, parent, mats, y = -0.10, z = 0.43, sc = 1.0) {
  const mouthGrp = new THREE.Group();
  mouthGrp.position.set(0, y, z);
  mouthGrp.scale.setScalar(sc);

  const cavity = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 12), mats.mouthDark);
  cavity.scale.set(1.25, 0.95, 0.42);
  mouthGrp.add(cavity);

  const teeth = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.036, 0.04), mats.pureWhite);
  teeth.position.set(0, 0.055, 0.025);
  mouthGrp.add(teeth);

  const tongue = new THREE.Mesh(new THREE.SphereGeometry(0.065, 10, 8), mats.pinkTongue);
  tongue.scale.set(1.15, 0.65, 0.45);
  tongue.position.set(0, -0.042, 0.022);
  mouthGrp.add(tongue);

  parent.add(mouthGrp);
  return mouthGrp;
}

// ============================================================================
// Simple 2D-Illustrated Minion (졸개) Builder & Full 3D Boss Builder
// ============================================================================
function buildOfficeMinionEnemy3D(THREE, matHelpers, officeSpec) {
  const { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat } = matHelpers;
  const root = new THREE.Group();
  root.name = `OfficeMinion_${officeSpec.id}`;

  const bodyMats = [];
  const ownedPropMats = [];
  const rimCol = officeSpec.rimHex || 0x38bdf8;
  const footMat = makeSoftVinylMat({ color: 0x334155, sssColor: rimCol, rimColor: 0xe2e8f0, roughness: 0.48 });
  bodyMats.push(footMat);

  const hips = new THREE.Group();
  hips.position.y = 0.24;
  root.add(hips);

  const torso = new THREE.Group();
  hips.add(torso);

  const head = new THREE.Group();
  head.position.y = 0.34;
  torso.add(head);

  const leftArm = new THREE.Group();
  torso.add(leftArm);
  const rightArm = new THREE.Group();
  torso.add(rightArm);

  const leftLeg = new THREE.Group();
  leftLeg.position.set(-0.14, -0.10, 0);
  hips.add(leftLeg);
  const rightLeg = new THREE.Group();
  rightLeg.position.set(0.14, -0.10, 0);
  hips.add(rightLeg);

  const shoeGeo = new THREE.CapsuleGeometry(0.065, 0.09, 6, 8);
  const sL = new THREE.Mesh(shoeGeo, footMat);
  sL.rotation.x = Math.PI * 0.5;
  sL.position.y = -0.06;
  leftLeg.add(sL);
  const sR = new THREE.Mesh(shoeGeo, footMat);
  sR.rotation.x = Math.PI * 0.5;
  sR.position.y = -0.06;
  rightLeg.add(sR);

  // Simple compact 3D pedestal disc + 2D illustrated Minion Sticker Sprite
  const discMat = makeDefenseSatinMetalMat({ color: rimCol, roughness: 0.28, metalness: 0.72 });
  ownedPropMats.push(discMat);
  const baseDisc = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.33, 0.08, 16), discMat);
  baseDisc.position.y = 0.04;
  root.add(baseDisc);

  const tex = getMinionIllustrationTexture(THREE, officeSpec);
  if (tex) {
    const spMat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false });
    ownedPropMats.push(spMat);
    const sp = new THREE.Sprite(spMat);
    sp.scale.set(0.78, 0.78, 1);
    sp.position.set(0, 0.36, 0.02);
    sp.renderOrder = 14;
    torso.add(sp);
  }

  let shieldMesh = null;
  if (officeSpec.roleKey === 'shield_tank') {
    const shMat = makeDefenseCrystalMat({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.35, opacity: 0.40 });
    shMat.depthWrite = false;
    shieldMesh = new THREE.Mesh(new THREE.SphereGeometry(0.46, 12, 10), shMat);
    shieldMesh.position.set(0, 0.42, 0.16);
    torso.add(shieldMesh);
    ownedPropMats.push(shMat);
  }

  return {
    root,
    officeRig: {
      id: `minion_${officeSpec.id}`,
      hips,
      torso,
      head,
      leftArm,
      rightArm,
      leftLeg,
      rightLeg,
      extraAnimParts: [],
    },
    shieldMesh,
    bodyMats,
    ownedPropMats,
    actualHeight: 1.05,
  };
}

let sharedKingshotPool = null;
function getKingshotSoldierPool(THREE, matHelpers) {
  if (sharedKingshotPool) return sharedKingshotPool;
  const makeStd = (color, roughness = 0.48, metalness = 0.18, emissive = 0x000000, emissiveIntensity = 0) =>
    new THREE.MeshLambertMaterial({ color, emissive, emissiveIntensity });

  sharedKingshotPool = {
    geo: {
      torso: new THREE.BoxGeometry(0.46, 0.50, 0.30),
      chestArmor: new THREE.BoxGeometry(0.50, 0.34, 0.34),
      head: new THREE.SphereGeometry(0.21, 10, 8),
      helm: new THREE.CylinderGeometry(0.24, 0.25, 0.19, 10),
      visor: new THREE.BoxGeometry(0.28, 0.08, 0.10),
      arm: new THREE.BoxGeometry(0.14, 0.38, 0.14),
      leg: new THREE.BoxGeometry(0.16, 0.34, 0.16),
      shield: new THREE.BoxGeometry(0.08, 0.42, 0.32),
      sword: new THREE.BoxGeometry(0.07, 0.48, 0.09),
      // Brute Boss geometries
      bossTorso: new THREE.BoxGeometry(0.92, 0.96, 0.64),
      bossHead: new THREE.SphereGeometry(0.32, 12, 10),
      bossHorn: new THREE.ConeGeometry(0.09, 0.34, 8),
      bossArm: new THREE.BoxGeometry(0.32, 0.72, 0.32),
      bossLeg: new THREE.BoxGeometry(0.34, 0.58, 0.34),
      bossPauldron: new THREE.SphereGeometry(0.28, 10, 8),
      greatBlade: new THREE.BoxGeometry(0.22, 1.85, 0.09),
      greatEdge: new THREE.BoxGeometry(0.28, 1.75, 0.05),
      greatGuard: new THREE.BoxGeometry(0.56, 0.14, 0.22),
      greatHilt: new THREE.CylinderGeometry(0.06, 0.06, 0.40, 8),
    },
    mat: {
      redArmor: makeStd(0xef233c),
      darkRed: makeStd(0x991b1b),
      steel: makeStd(0xcbd5e1),
      darkBoot: makeStd(0x1e293b),
      skin: makeStd(0xf4bfa0),
      visorGold: makeStd(0xfacc15),
      glowBladeCore: new THREE.MeshBasicMaterial({ color: 0xff2a4b, toneMapped: false }),
      glowBladeHot: new THREE.MeshBasicMaterial({ color: 0xffb3c1, toneMapped: false }),
      hairDark: makeStd(0x271c19),
    },
  };
  return sharedKingshotPool;
}

function makeKsMesh(THREE, geo, mat) {
  const m = new THREE.Mesh(geo, mat);
  m.userData.sharedGeo = true;
  m.userData.sharedMat = true;
  return m;
}

export function buildKingshotRedSoldier3D(THREE, matHelpers, officeSpec) {
  const K = getKingshotSoldierPool(THREE, matHelpers);
  const root = new THREE.Group();
  root.name = `KingshotSoldier_${officeSpec?.id || 'red'}`;

  const hips = new THREE.Group();
  hips.position.y = 0.34;
  root.add(hips);

  const torso = new THREE.Group();
  const bodyMesh = makeKsMesh(THREE, K.geo.torso, K.mat.redArmor);
  bodyMesh.position.y = 0.25;
  const plateMesh = makeKsMesh(THREE, K.geo.chestArmor, K.mat.darkRed);
  plateMesh.position.y = 0.27;
  torso.add(bodyMesh, plateMesh);
  hips.add(torso);

  const head = new THREE.Group();
  head.position.set(0, 0.56, 0);
  const headMesh = makeKsMesh(THREE, K.geo.head, K.mat.skin);
  const helmMesh = makeKsMesh(THREE, K.geo.helm, K.mat.redArmor);
  helmMesh.position.y = 0.08;
  const visorMesh = makeKsMesh(THREE, K.geo.visor, K.mat.steel);
  visorMesh.position.set(0, 0.03, 0.18);
  head.add(headMesh, helmMesh, visorMesh);
  torso.add(head);

  const leftArm = new THREE.Group();
  leftArm.position.set(-0.30, 0.42, 0);
  const lArmM = makeKsMesh(THREE, K.geo.arm, K.mat.redArmor);
  lArmM.position.y = -0.15;
  const shieldM = makeKsMesh(THREE, K.geo.shield, K.mat.darkRed);
  shieldM.position.set(-0.08, -0.16, 0.08);
  leftArm.add(lArmM, shieldM);

  const rightArm = new THREE.Group();
  rightArm.position.set(0.30, 0.42, 0);
  const rArmM = makeKsMesh(THREE, K.geo.arm, K.mat.redArmor);
  rArmM.position.y = -0.15;
  const swordM = makeKsMesh(THREE, K.geo.sword, K.mat.steel);
  swordM.position.set(0.02, -0.34, 0.14);
  swordM.rotation.x = 0.65;
  rightArm.add(rArmM, swordM);

  torso.add(leftArm, rightArm);

  const leftLeg = new THREE.Group();
  leftLeg.position.set(-0.12, 0, 0);
  const lLegM = makeKsMesh(THREE, K.geo.leg, K.mat.darkBoot);
  lLegM.position.y = -0.17;
  leftLeg.add(lLegM);

  const rightLeg = new THREE.Group();
  rightLeg.position.set(0.12, 0, 0);
  const rLegM = makeKsMesh(THREE, K.geo.leg, K.mat.darkBoot);
  rLegM.position.y = -0.17;
  rightLeg.add(rLegM);

  hips.add(leftLeg, rightLeg);

  return {
    root,
    officeRig: {
      id: 'kingshot_red_soldier',
      hips,
      torso,
      head,
      leftArm,
      rightArm,
      leftLeg,
      rightLeg,
      extraAnimParts: [],
    },
    shieldMesh: officeSpec?.roleKey === 'shield_tank' ? shieldM : null,
    bodyMats: [],
    ownedPropMats: [],
    actualHeight: 1.15,
  };
}

export function buildKingshotRedBossBrute3D(THREE, matHelpers, officeSpec, isMiniBoss = false) {
  const K = getKingshotSoldierPool(THREE, matHelpers);
  const root = new THREE.Group();
  root.name = `KingshotBossBrute_${officeSpec?.id || 'boss'}`;

  const flashArmorMat = new THREE.MeshLambertMaterial({ color: 0xb91c1c });
  const bodyMats = [flashArmorMat];

  const hips = new THREE.Group();
  hips.position.y = 0.56;
  root.add(hips);

  const torso = new THREE.Group();
  const bodyM = new THREE.Mesh(K.geo.bossTorso, flashArmorMat);
  bodyM.userData.sharedGeo = true;
  bodyM.position.y = 0.48;
  torso.add(bodyM);

  for (const sx of [-1, 1]) {
    const pM = new THREE.Mesh(K.geo.bossPauldron, flashArmorMat);
    pM.userData.sharedGeo = true;
    pM.position.set(sx * 0.54, 0.86, 0);
    torso.add(pM);
  }
  hips.add(torso);

  const head = new THREE.Group();
  head.position.set(0, 1.06, 0.04);
  const headM = makeKsMesh(THREE, K.geo.bossHead, K.mat.skin);
  const hairM = makeKsMesh(THREE, K.geo.bossHead, K.mat.hairDark);
  hairM.scale.set(1.06, 0.72, 1.06);
  hairM.position.y = 0.10;
  head.add(headM, hairM);
  for (const sx of [-1, 1]) {
    const horn = makeKsMesh(THREE, K.geo.bossHorn, K.mat.visorGold);
    horn.position.set(sx * 0.24, 0.24, 0);
    horn.rotation.z = -sx * 0.42;
    head.add(horn);
  }
  torso.add(head);

  const leftArm = new THREE.Group();
  leftArm.position.set(-0.62, 0.82, 0);
  const lArmM = makeKsMesh(THREE, K.geo.bossArm, K.mat.skin);
  lArmM.position.y = -0.32;
  leftArm.add(lArmM);

  const rightArm = new THREE.Group();
  rightArm.position.set(0.62, 0.82, 0);
  const rArmM = makeKsMesh(THREE, K.geo.bossArm, K.mat.skin);
  rArmM.position.y = -0.32;
  rightArm.add(rArmM);

  // Oversized Glowing Crimson-Neon Greatsword (signature Kingshot boss weapon!)
  const swordPivot = new THREE.Group();
  swordPivot.position.set(0.06, -0.62, 0.14);
  swordPivot.rotation.x = 0.88;
  const hilt = makeKsMesh(THREE, K.geo.greatHilt, K.mat.darkBoot);
  const guard = makeKsMesh(THREE, K.geo.greatGuard, K.mat.visorGold);
  guard.position.y = 0.22;
  const blade = makeKsMesh(THREE, K.geo.greatBlade, K.mat.glowBladeCore);
  blade.position.y = 1.15;
  const edge = makeKsMesh(THREE, K.geo.greatEdge, K.mat.glowBladeHot);
  edge.position.y = 1.16;
  swordPivot.add(hilt, guard, blade, edge);
  rightArm.add(swordPivot);

  torso.add(leftArm, rightArm);

  const leftLeg = new THREE.Group();
  leftLeg.position.set(-0.24, 0, 0);
  const lLegM = makeKsMesh(THREE, K.geo.bossLeg, K.mat.darkBoot);
  lLegM.position.y = -0.28;
  leftLeg.add(lLegM);

  const rightLeg = new THREE.Group();
  rightLeg.position.set(0.24, 0, 0);
  const rLegM = makeKsMesh(THREE, K.geo.bossLeg, K.mat.darkBoot);
  rLegM.position.y = -0.28;
  rightLeg.add(rLegM);

  hips.add(leftLeg, rightLeg);

  return {
    root,
    officeRig: {
      id: 'kingshot_boss_brute',
      hips,
      torso,
      head,
      leftArm,
      rightArm,
      leftLeg,
      rightLeg,
      extraAnimParts: [],
    },
    shieldMesh: null,
    bodyMats,
    ownedPropMats: [],
    actualHeight: isMiniBoss ? 2.10 : 2.55,
  };
}

export function buildSecretOfficeEnemy3D(THREE, matHelpers, officeSpec, isBoss = false) {
  if (!officeSpec || !officeSpec.forceFullModel) {
    if (isBoss) {
      return buildKingshotRedBossBrute3D(THREE, matHelpers, officeSpec, Boolean(officeSpec && officeSpec.isMiniBoss));
    }
    return buildKingshotRedSoldier3D(THREE, matHelpers, officeSpec);
  }
  const { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat, makeAdditiveHaloMat } = matHelpers;
  const root = new THREE.Group();
  root.name = `OfficeEnemy_${officeSpec.id}`;

  const bodyMats = [];
  const ownedPropMats = [];
  const regVinyl = (opts) => {
    const m = makeSoftVinylMat(opts);
    bodyMats.push(m);
    return m;
  };
  const regMetal = (opts) => {
    const m = makeDefenseSatinMetalMat(opts);
    ownedPropMats.push(m);
    return m;
  };
  const regCrystal = (opts) => {
    const m = makeDefenseCrystalMat(opts);
    ownedPropMats.push(m);
    return m;
  };
  const regBasic = (opts) => {
    const m = new THREE.MeshBasicMaterial(opts);
    ownedPropMats.push(m);
    return m;
  };
  const regStd = (opts) => {
    const m = new THREE.MeshStandardMaterial(opts);
    ownedPropMats.push(m);
    return m;
  };

  // Shared high-craft palette materials per instance
  const mats = {
    skinPeach: regVinyl({ color: 0xffcbb0, sssColor: 0xff8a65, rimColor: 0xfff7ed, roughness: 0.50 }),
    shirtWhite: regVinyl({ color: 0xf8fafc, sssColor: 0xcbd5e1, rimColor: 0xffffff, roughness: 0.52 }),
    paperCream: regVinyl({ color: 0xfefce8, sssColor: 0xfde68a, rimColor: 0xffffff, roughness: 0.58 }),
    slacksDark: regVinyl({ color: 0x1e293b, sssColor: 0x334155, rimColor: 0x94a3b8, roughness: 0.60 }),
    suitNavy: regVinyl({ color: 0x172033, sssColor: 0x1e3a8a, rimColor: 0x93c5fd, roughness: 0.48 }),
    jacketBeige: regVinyl({ color: 0xd6c1a3, sssColor: 0xb4926c, rimColor: 0xfef3c7, roughness: 0.56 }),
    woodWarm: regVinyl({ color: 0x9a5828, sssColor: 0xc27838, rimColor: 0xfde68a, roughness: 0.52 }),
    leatherBrown: regVinyl({ color: 0x4a2e22, sssColor: 0x7c4a32, rimColor: 0xfde68a, roughness: 0.46 }),
    redAlert: regVinyl({ color: 0xdc2626, sssColor: 0xf87171, rimColor: 0xfecaca, roughness: 0.42 }),
    yellowPost: regVinyl({ color: 0xfde047, sssColor: 0xf59e0b, rimColor: 0xffffff, roughness: 0.48 }),
    pinkPost: regVinyl({ color: 0xf472b6, sssColor: 0xdb2777, rimColor: 0xffffff, roughness: 0.48 }),
    blueBinder: regVinyl({ color: 0x2563eb, sssColor: 0x60a5fa, rimColor: 0xdbeafe, roughness: 0.50 }),
    greenBinder: regVinyl({ color: 0x16a34a, sssColor: 0x4ade80, rimColor: 0xdcfce7, roughness: 0.50 }),
    darkHair: regVinyl({ color: 0x3b2416, sssColor: 0x5c3a21, rimColor: 0xd6c1a3, roughness: 0.55 }),
    execHair: regVinyl({ color: 0x1f242d, sssColor: 0x475569, rimColor: 0xe2e8f0, roughness: 0.46 }),
    eyeBlack: regStd({ color: 0x111827, roughness: 0.16, metalness: 0.15 }),
    pureWhite: regBasic({ color: 0xffffff, toneMapped: false }),
    mouthDark: regBasic({ color: 0x450a0a }),
    pinkTongue: regVinyl({ color: 0xf472b6, sssColor: 0xe11d48 }),
    silverMetal: regMetal({ color: 0xd1d9e6, roughness: 0.24, metalness: 0.82 }),
    goldMetal: regMetal({ color: 0xfacc15, roughness: 0.22, metalness: 0.85 }),
  };

  // Articulated rig pivots for procedural 60fps animation
  const hips = new THREE.Group();
  hips.position.y = 0.45;
  root.add(hips);

  const torso = new THREE.Group();
  hips.add(torso);

  const head = new THREE.Group();
  head.position.y = 0.55;
  torso.add(head);

  const leftArm = new THREE.Group();
  leftArm.position.set(-0.46, 0.28, 0.05);
  torso.add(leftArm);

  const rightArm = new THREE.Group();
  rightArm.position.set(0.46, 0.28, 0.05);
  torso.add(rightArm);

  const leftLeg = new THREE.Group();
  leftLeg.position.set(-0.20, -0.22, 0.0);
  hips.add(leftLeg);

  const rightLeg = new THREE.Group();
  rightLeg.position.set(0.20, -0.22, 0.0);
  hips.add(rightLeg);

  const extraAnimParts = [];
  let shieldMesh = null;

  const id = officeSpec.id;

  // --------------------------------------------------------------------------
  // 01 산더미 서류 (Paperwork Heap)
  // --------------------------------------------------------------------------
  if (id === 'paperwork_heap') {
    hips.position.y = 0.34;
    // 3 Ring Binders at Base
    const binderConfigs = [
      { x: -0.20, y: -0.18, z: 0.02, w: 0.34, h: 0.24, d: 0.56, mat: mats.blueBinder, rotY: 0.10 },
      { x: 0.08, y: -0.20, z: -0.02, w: 0.36, h: 0.20, d: 0.54, mat: mats.woodWarm, rotY: -0.08 },
      { x: 0.22, y: -0.14, z: 0.04, w: 0.32, h: 0.22, d: 0.52, mat: mats.greenBinder, rotY: 0.14 },
    ];
    binderConfigs.forEach((bc) => {
      const bMesh = new THREE.Mesh(new THREE.BoxGeometry(bc.w, bc.h, bc.d), bc.mat);
      bMesh.position.set(bc.x, bc.y, bc.z);
      bMesh.rotation.y = bc.rotY;
      hips.add(bMesh);
      const hole = new THREE.Mesh(new THREE.TorusGeometry(0.035, 0.012, 8, 16), mats.silverMetal);
      hole.position.set(bc.x, bc.y - 0.02, bc.z + bc.d * 0.5 + 0.01);
      hips.add(hole);
    });

    // 12 Messy Tilted Document Stack Layers
    for (let i = 0; i < 12; i++) {
      const sheet = new THREE.Mesh(
        new THREE.BoxGeometry(0.84 - (i % 3) * 0.03, 0.068, 0.68 - (i % 2) * 0.03),
        i % 2 === 0 ? mats.shirtWhite : mats.paperCream
      );
      sheet.position.set(
        Math.sin(i * 1.9) * 0.035,
        -0.02 + i * 0.066,
        Math.cos(i * 1.5) * 0.025
      );
      sheet.rotation.y = Math.sin(i * 2.3) * 0.22;
      sheet.rotation.z = Math.cos(i * 1.7) * 0.04;
      torso.add(sheet);

      if (i % 3 === 1) {
        const tab = new THREE.Mesh(
          new THREE.BoxGeometry(0.18, 0.018, 0.14),
          i % 2 === 0 ? mats.yellowPost : mats.pinkPost
        );
        tab.position.set((i % 2 === 0 ? 1 : -1) * 0.44, sheet.position.y, 0.16);
        tab.rotation.y = 0.25;
        torso.add(tab);
      }
    }

    // Angry cartoon face on the front paper stack
    addChibiEyesAndBrows(THREE, torso, mats, { y: 0.36, z: 0.36, sep: 0.16, eyeR: 0.062, browTilt: 0.38 });
    const frown = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.020, 8, 16, Math.PI * 0.85), mats.eyeBlack);
    frown.rotation.z = Math.PI * 0.08;
    frown.position.set(0, 0.20, 0.36);
    torso.add(frown);

    // Bent Silver Paperclip Arms
    for (let side = -1; side <= 1; side += 2) {
      const armGrp = side < 0 ? leftArm : rightArm;
      armGrp.position.set(side * 0.48, 0.42, 0.04);
      const outerClip = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.026, 10, 24), mats.silverMetal);
      outerClip.scale.set(0.55, 1.45, 0.80);
      outerClip.rotation.z = side * 0.65;
      armGrp.add(outerClip);
      const innerClip = new THREE.Mesh(new THREE.TorusGeometry(0.11, 0.020, 8, 20), mats.silverMetal);
      innerClip.scale.set(0.50, 1.30, 0.80);
      innerClip.rotation.z = side * 0.65;
      innerClip.position.x = side * 0.03;
      armGrp.add(innerClip);
    }

    // Giant Wooden Approval Stamp (결재 도장) on Top
    head.position.set(0.02, 0.82, 0.0);
    head.rotation.z = -0.10;
    const stampBase = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.14, 0.34), mats.woodWarm);
    const stampInk = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.04, 0.32), mats.redAlert);
    stampInk.position.y = -0.08;
    const stampStem = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 0.22, 16), mats.woodWarm);
    stampStem.position.y = 0.16;
    const stampKnob = new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 14), mats.woodWarm);
    stampKnob.scale.set(1.0, 1.15, 1.0);
    stampKnob.position.y = 0.30;
    head.add(stampBase, stampInk, stampStem, stampKnob);

    // 3 Orbiting Sticky Notes
    for (let k = 0; k < 3; k++) {
      const note = new THREE.Mesh(
        new THREE.BoxGeometry(0.22, 0.22, 0.018),
        k === 0 ? mats.yellowPost : (k === 1 ? mats.pinkPost : mats.shirtWhite)
      );
      const ang = (k * Math.PI * 2) / 3 + 0.4;
      note.position.set(Math.cos(ang) * 0.68, 0.45 + k * 0.22, Math.sin(ang) * 0.35);
      note.rotation.set(0.25, ang, 0.35 * (k - 1));
      torso.add(note);
      extraAnimParts.push({ mesh: note, kind: 'orbit_note', phase: k * 2.1, baseY: note.position.y, rad: 0.68 });
    }
  }

  // --------------------------------------------------------------------------
  // 02 야근 시계 (Overtime Clock)
  // --------------------------------------------------------------------------
  else if (id === 'overtime_clock') {
    hips.position.y = 0.44;
    const slipperMat = regVinyl({ color: 0x60a5fa, sssColor: 0x2563eb, rimColor: 0xe0f2fe });
    for (let side = -1; side <= 1; side += 2) {
      const legG = side < 0 ? leftLeg : rightLeg;
      const shin = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.26, 12), mats.silverMetal);
      shin.position.y = -0.06;
      const sole = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.055, 0.28), slipperMat);
      sole.position.set(0, -0.20, 0.04);
      const strap = new THREE.Mesh(new THREE.TorusGeometry(0.082, 0.032, 8, 16, Math.PI), mats.shirtWhite);
      strap.position.set(0, -0.17, 0.05);
      legG.add(shin, sole, strap);
    }

    // Brushed Silver Alarm Clock Case + Dial
    const drum = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.56, 0.34, 32), mats.silverMetal);
    drum.rotation.x = Math.PI * 0.5;
    drum.position.y = 0.32;
    const bezel = new THREE.Mesh(new THREE.TorusGeometry(0.55, 0.052, 14, 36), mats.silverMetal);
    bezel.position.set(0, 0.32, 0.16);
    const dialTex = getOfficePropTexture(THREE, 'clock_dial');
    const dialMat = regStd({ map: dialTex, roughness: 0.42, metalness: 0.05 });
    const dial = new THREE.Mesh(new THREE.CircleGeometry(0.52, 32), dialMat);
    dial.position.set(0, 0.32, 0.18);
    torso.add(drum, bezel, dial);

    // Exhausted Dark-Circled Bloodshot Eyes on the Clock Face
    const bagMat = regVinyl({ color: 0x881337, sssColor: 0x4c0519 });
    const lidMat = regVinyl({ color: 0x64748b, sssColor: 0x334155 });
    for (let side = -1; side <= 1; side += 2) {
      const bag = new THREE.Mesh(new THREE.SphereGeometry(0.115, 14, 12), bagMat);
      bag.scale.set(1.15, 0.95, 0.32);
      bag.position.set(side * 0.19, 0.30, 0.185);
      const sclera = new THREE.Mesh(new THREE.SphereGeometry(0.092, 14, 12), mats.pureWhite);
      sclera.scale.set(1.05, 0.92, 0.40);
      sclera.position.set(side * 0.19, 0.33, 0.195);
      const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.036, 10, 10), mats.eyeBlack);
      pupil.position.set(side * 0.19, 0.32, 0.232);
      const lid = new THREE.Mesh(new THREE.SphereGeometry(0.096, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.52), lidMat);
      lid.scale.set(1.08, 0.95, 0.46);
      lid.rotation.z = side * 0.14;
      lid.position.set(side * 0.19, 0.335, 0.198);
      torso.add(bag, sclera, pupil, lid);
    }
    addOpenShoutingMouth(THREE, torso, mats, 0.11, 0.20, 0.62);

    // Twin Alarm Bells & Hammer on Top
    head.position.set(0, 0.90, 0);
    for (let side = -1; side <= 1; side += 2) {
      const bell = new THREE.Mesh(
        new THREE.SphereGeometry(0.21, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.58),
        mats.silverMetal
      );
      bell.position.set(side * 0.38, 0.04, 0);
      bell.rotation.z = -side * 0.56;
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.14, 10), mats.silverMetal);
      post.position.set(side * 0.28, -0.05, 0);
      post.rotation.z = -side * 0.52;
      head.add(bell, post);
    }
    const loop = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.022, 8, 24, Math.PI), mats.silverMetal);
    loop.position.y = 0.08;
    const hammer = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.18, 10), mats.goldMetal);
    hammer.position.y = 0.02;
    head.add(loop, hammer);
    extraAnimParts.push({ mesh: head, kind: 'bell_ring' });

    // Right Arm: Energy Drink Can ("⚡")
    rightArm.position.set(0.58, 0.32, 0.10);
    const canMat = regVinyl({ color: 0x6d28d9, sssColor: 0x3b82f6, rimColor: 0xfde047 });
    const can = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.32, 16), canMat);
    can.position.set(0.10, 0.04, 0.12);
    can.rotation.z = -0.25;
    const bolt = new THREE.Mesh(new THREE.OctahedronGeometry(0.065, 0), mats.yellowPost);
    bolt.scale.set(0.7, 1.6, 0.4);
    bolt.position.set(0.10, 0.04, 0.23);
    rightArm.add(can, bolt);

    // Left Arm: Glowing Cyan Fluorescent Tube Saber (형광등)
    leftArm.position.set(-0.58, 0.30, 0.12);
    const tubeGrp = new THREE.Group();
    tubeGrp.position.set(-0.14, 0.22, 0.12);
    tubeGrp.rotation.z = 0.18;
    const tubeMat = regCrystal({ color: 0xe0f2fe, emissive: 0x22d3ee, emissiveIntensity: 1.15, opacity: 0.96 });
    const tubeCore = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.052, 1.05, 16), tubeMat);
    const tubeHalo = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 1.08, 14), makeAdditiveHaloMat(0x22d3ee, 0.52, 1.9));
    for (let end = -1; end <= 1; end += 2) {
      const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.056, 0.056, 0.07, 14), mats.silverMetal);
      cap.position.y = end * 0.52;
      tubeGrp.add(cap);
    }
    tubeGrp.add(tubeCore, tubeHalo);
    leftArm.add(tubeGrp);
  }

  // --------------------------------------------------------------------------
  // 03 팀장님 (Team Leader)
  // --------------------------------------------------------------------------
  else if (id === 'team_leader') {
    hips.position.y = 0.38;
    for (let side = -1; side <= 1; side += 2) {
      const legG = side < 0 ? leftLeg : rightLeg;
      const legM = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.16, 8, 12), mats.slacksDark);
      legM.position.y = -0.06;
      const shoe = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 10), mats.eyeBlack);
      shoe.scale.set(0.95, 0.65, 1.35);
      shoe.position.set(0, -0.19, 0.04);
      legG.add(legM, shoe);
    }

    // Chubby Egg Chibi Body (White dress shirt lower + Tie + Slacks belt)
    const shirtBody = new THREE.Mesh(new THREE.SphereGeometry(0.52, 24, 20), mats.shirtWhite);
    shirtBody.scale.set(1.06, 0.92, 0.96);
    shirtBody.position.y = 0.24;
    const tie = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.36, 0.05), mats.slacksDark);
    tie.position.set(0, 0.24, 0.49);
    torso.add(shirtBody, tie);

    // Plump Egg Chibi Head seamlessly topping the shirt
    head.position.set(0, 0.56, 0);
    const face = new THREE.Mesh(new THREE.SphereGeometry(0.46, 24, 20), mats.skinPeach);
    face.scale.set(1.08, 0.98, 0.98);
    head.add(face);

    // Wavy Brown Parted Hair & Tuft
    const hairMain = new THREE.Mesh(
      new THREE.SphereGeometry(0.47, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.50),
      mats.darkHair
    );
    hairMain.position.set(0, 0.06, -0.03);
    hairMain.rotation.x = -0.18;
    const tuft1 = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.24, 8, 12), mats.darkHair);
    tuft1.position.set(0.08, 0.44, 0.12);
    tuft1.rotation.set(0.35, 0, -0.55);
    const tuft2 = new THREE.Mesh(new THREE.CapsuleGeometry(0.09, 0.18, 8, 12), mats.darkHair);
    tuft2.position.set(-0.16, 0.40, 0.10);
    tuft2.rotation.set(0.28, 0, 0.48);
    head.add(hairMain, tuft1, tuft2);

    addChibiEyesAndBrows(THREE, head, mats, { y: 0.04, z: 0.43, sep: 0.16, eyeR: 0.056, browTilt: 0.42 });
    addOpenShoutingMouth(THREE, head, mats, -0.13, 0.44, 1.08);

    // Angry White Steam Puffs above Head
    const puffGrp = new THREE.Group();
    puffGrp.position.set(0.42, 0.42, 0);
    const p1 = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 10), mats.shirtWhite);
    const p2 = new THREE.Mesh(new THREE.SphereGeometry(0.08, 10, 8), mats.shirtWhite);
    p2.position.set(0.10, 0.08, 0);
    puffGrp.add(p1, p2);
    head.add(puffGrp);
    extraAnimParts.push({ mesh: puffGrp, kind: 'steam_puff', baseY: 0.42 });

    // Right Arm: Holding "반려 REJECTED" Clipboard
    rightArm.position.set(0.46, 0.24, 0.18);
    const rSleeve = new THREE.Mesh(new THREE.CapsuleGeometry(0.10, 0.18, 8, 10), mats.shirtWhite);
    rSleeve.rotation.z = -0.45;
    const board = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.56, 0.04), mats.woodWarm);
    board.position.set(-0.06, -0.10, 0.26);
    board.rotation.z = 0.14;
    const rejTex = getOfficePropTexture(THREE, 'clipboard_rejected');
    const rejPage = new THREE.Mesh(
      new THREE.PlaneGeometry(0.38, 0.48),
      regStd({ map: rejTex, roughness: 0.45 })
    );
    rejPage.position.set(0, -0.02, 0.025);
    board.add(rejPage);
    rightArm.add(rSleeve, board);

    // Left Arm: Pointing Accusingly Outward
    leftArm.position.set(-0.52, 0.34, 0.14);
    const lSleeve = new THREE.Mesh(new THREE.CapsuleGeometry(0.10, 0.22, 8, 10), mats.shirtWhite);
    lSleeve.rotation.z = 1.15;
    const lHand = new THREE.Mesh(new THREE.SphereGeometry(0.095, 12, 10), mats.skinPeach);
    lHand.position.set(-0.22, 0.08, 0.06);
    const finger = new THREE.Mesh(new THREE.CapsuleGeometry(0.032, 0.14, 6, 8), mats.skinPeach);
    finger.rotation.z = 1.35;
    finger.position.set(-0.32, 0.11, 0.08);
    leftArm.add(lSleeve, lHand, finger);
  }

  // --------------------------------------------------------------------------
  // 04 부장님 (Department Manager)
  // --------------------------------------------------------------------------
  else if (id === 'dept_manager') {
    hips.position.y = 0.38;
    for (let side = -1; side <= 1; side += 2) {
      const legG = side < 0 ? leftLeg : rightLeg;
      const legM = new THREE.Mesh(new THREE.CapsuleGeometry(0.12, 0.16, 8, 12), mats.leatherBrown);
      legM.position.y = -0.06;
      legG.add(legM);
    }

    // Portly Beige Work Jacket Torso + Lanyard ID Card Badge
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.56, 24, 20), mats.jacketBeige);
    body.scale.set(1.14, 0.94, 1.02);
    body.position.y = 0.24;
    const lanyard = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.018, 8, 24), mats.blueBinder);
    lanyard.scale.set(0.85, 1.35, 0.5);
    lanyard.position.set(0, 0.34, 0.50);
    const idTex = getOfficePropTexture(THREE, 'id_card_badge');
    const idCard = new THREE.Mesh(
      new THREE.BoxGeometry(0.18, 0.24, 0.025),
      regStd({ map: idTex, roughness: 0.35 })
    );
    idCard.position.set(0, 0.12, 0.57);
    torso.add(body, lanyard, idCard);

    // Balding Dome Head + Side Hair Fringe + Big Brown Mustache
    head.position.set(0, 0.58, 0);
    const face = new THREE.Mesh(new THREE.SphereGeometry(0.47, 24, 20), mats.skinPeach);
    face.scale.set(1.10, 0.96, 0.98);
    const hairFringe = new THREE.Mesh(
      new THREE.TorusGeometry(0.44, 0.11, 12, 24, Math.PI * 1.18),
      mats.darkHair
    );
    hairFringe.rotation.x = Math.PI * 0.5;
    hairFringe.rotation.z = Math.PI * 0.91;
    hairFringe.position.set(0, 0.04, -0.02);
    head.add(face, hairFringe);

    addChibiEyesAndBrows(THREE, head, mats, { y: 0.06, z: 0.44, sep: 0.16, eyeR: 0.056, browTilt: 0.40 });
    // Big Sculpted Handlebar Mustache
    for (let side = -1; side <= 1; side += 2) {
      const stache = new THREE.Mesh(new THREE.CapsuleGeometry(0.055, 0.14, 8, 12), mats.darkHair);
      stache.rotation.z = Math.PI * 0.5 + side * 0.34;
      stache.position.set(side * 0.08, -0.05, 0.46);
      head.add(stache);
    }
    addOpenShoutingMouth(THREE, head, mats, -0.14, 0.43, 0.92);

    // Right Arm: Red & White Megaphone (확성기)
    rightArm.position.set(0.54, 0.42, 0.18);
    const megaGrp = new THREE.Group();
    megaGrp.position.set(0.22, 0.12, 0.16);
    megaGrp.rotation.z = -0.38;
    megaGrp.rotation.y = 0.35;
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.42, 20, 1, false), mats.shirtWhite);
    cone.rotation.z = Math.PI * 0.5;
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.036, 10, 24), mats.redAlert);
    rim.rotation.y = Math.PI * 0.5;
    rim.position.x = 0.21;
    const mouthCap = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.10, 14), mats.redAlert);
    mouthCap.rotation.z = Math.PI * 0.5;
    mouthCap.position.x = -0.20;
    megaGrp.add(cone, rim, mouthCap);
    rightArm.add(megaGrp);

    // Left Arm: Huge Wooden "HOLD ON!" Block Stamp Shield
    leftArm.position.set(-0.56, 0.22, 0.18);
    const holdGrp = new THREE.Group();
    holdGrp.position.set(-0.14, -0.12, 0.22);
    holdGrp.rotation.z = 0.18;
    const stampBlock = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.24, 0.34), mats.woodWarm);
    const holdTex = getOfficePropTexture(THREE, 'stamp_hold_on');
    const holdPlate = new THREE.Mesh(
      new THREE.PlaneGeometry(0.48, 0.18),
      regStd({ map: holdTex, roughness: 0.4 })
    );
    holdPlate.position.z = 0.175;
    const knob = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.11, 0.22, 14), mats.woodWarm);
    knob.position.y = 0.20;
    holdGrp.add(stampBlock, holdPlate, knob);
    leftArm.add(holdGrp);
    shieldMesh = holdGrp;
  }

  // --------------------------------------------------------------------------
  // 05 상무님 (Executive Director)
  // --------------------------------------------------------------------------
  else if (id === 'exec_director') {
    hips.position.y = 0.46;
    // Rolling Brown Leather Executive Office Chair
    const chairGrp = new THREE.Group();
    chairGrp.position.y = -0.10;
    const seat = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.14, 0.82), mats.leatherBrown);
    seat.position.y = -0.02;
    const back = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.96, 0.16), mats.leatherBrown);
    back.position.set(0, 0.46, -0.34);
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.08, 0.26, 12), mats.slacksDark);
    post.position.y = -0.18;
    chairGrp.add(seat, back, post);
    for (let w = 0; w < 5; w++) {
      const a = (w * Math.PI * 2) / 5;
      const spoke = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.04, 0.06), mats.silverMetal);
      spoke.position.set(Math.cos(a) * 0.20, -0.28, Math.sin(a) * 0.20);
      spoke.rotation.y = -a;
      const wheel = new THREE.Mesh(new THREE.SphereGeometry(0.055, 10, 8), mats.eyeBlack);
      wheel.position.set(Math.cos(a) * 0.38, -0.32, Math.sin(a) * 0.38);
      chairGrp.add(spoke, wheel);
    }
    hips.add(chairGrp);

    // Charcoal Pinstripe Vest & White Shirt Torso
    const vest = new THREE.Mesh(new THREE.SphereGeometry(0.50, 22, 18), mats.slacksDark);
    vest.scale.set(1.12, 0.88, 0.94);
    vest.position.y = 0.22;
    const tie = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.30, 0.05), mats.blueBinder);
    tie.position.set(0, 0.26, 0.46);
    torso.add(vest, tie);

    // Slicked-Back Hair + Rectangular Glasses + Smug Executive Face
    head.position.set(0, 0.56, 0.04);
    const face = new THREE.Mesh(new THREE.SphereGeometry(0.45, 22, 18), mats.skinPeach);
    face.scale.set(1.12, 0.94, 0.96);
    const hair = new THREE.Mesh(
      new THREE.SphereGeometry(0.46, 20, 14, 0, Math.PI * 2, 0, Math.PI * 0.50),
      mats.execHair
    );
    hair.position.set(0, 0.06, -0.04);
    hair.rotation.x = -0.22;
    head.add(face, hair);

    addChibiEyesAndBrows(THREE, head, mats, { y: 0.05, z: 0.42, sep: 0.16, eyeR: 0.048, browTilt: 0.15 });
    // Rectangular Eyeglasses
    for (let side = -1; side <= 1; side += 2) {
      const frame = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.13, 0.03), mats.eyeBlack);
      frame.position.set(side * 0.16, 0.05, 0.44);
      const lens = new THREE.Mesh(
        new THREE.PlaneGeometry(0.16, 0.09),
        regCrystal({ color: 0xe0f2fe, emissive: 0x38bdf8, emissiveIntensity: 0.25, opacity: 0.55 })
      );
      lens.position.set(side * 0.16, 0.05, 0.458);
      head.add(frame, lens);
    }
    const bridge = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.025, 0.03), mats.eyeBlack);
    bridge.position.set(0, 0.06, 0.44);
    const smirk = new THREE.Mesh(new THREE.CapsuleGeometry(0.018, 0.12, 6, 8), mats.eyeBlack);
    smirk.rotation.z = Math.PI * 0.5 + 0.18;
    smirk.position.set(0.02, -0.10, 0.43);
    head.add(bridge, smirk);

    // Left Arm: Glowing KPI Chart Tablet
    leftArm.position.set(-0.54, 0.34, 0.18);
    const tabCase = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.48, 0.04), mats.slacksDark);
    tabCase.position.set(-0.18, 0.18, 0.18);
    tabCase.rotation.z = 0.12;
    const kpiTex = getOfficePropTexture(THREE, 'tablet_kpi');
    const screen = new THREE.Mesh(
      new THREE.PlaneGeometry(0.32, 0.42),
      regBasic({ map: kpiTex, toneMapped: false })
    );
    screen.position.z = 0.024;
    tabCase.add(screen);
    leftArm.add(tabCase);
    extraAnimParts.push({ mesh: tabCase, kind: 'tablet_pulse' });
  }

  // --------------------------------------------------------------------------
  // 06 대표님 (The CEO - FINAL BOSS)
  // --------------------------------------------------------------------------
  else if (id === 'ceo_final_boss') {
    hips.position.y = 0.48;
    // Ornate Royal Gold-Trimmed Tufted Leather Executive Throne
    const throneGrp = new THREE.Group();
    throneGrp.position.y = -0.08;
    const seat = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.18, 0.92), mats.leatherBrown);
    const seatTrim = new THREE.Mesh(new THREE.BoxGeometry(1.12, 0.08, 0.98), mats.goldMetal);
    seatTrim.position.y = -0.10;
    const backrest = new THREE.Mesh(new THREE.BoxGeometry(1.02, 1.24, 0.18), mats.leatherBrown);
    backrest.position.set(0, 0.58, -0.38);
    const goldFrame = new THREE.Mesh(new THREE.TorusGeometry(0.56, 0.065, 12, 28), mats.goldMetal);
    goldFrame.scale.set(1.05, 1.22, 0.55);
    goldFrame.position.set(0, 0.60, -0.36);
    const crownCrest = new THREE.Mesh(new THREE.OctahedronGeometry(0.14, 0), mats.goldMetal);
    crownCrest.position.set(0, 1.28, -0.34);
    throneGrp.add(seat, seatTrim, backrest, goldFrame, crownCrest);
    for (let side = -1; side <= 1; side += 2) {
      const armRest = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.24, 0.72), mats.goldMetal);
      armRest.position.set(side * 0.52, 0.16, -0.02);
      throneGrp.add(armRest);
    }
    hips.add(throneGrp);

    // Portly Luxury Double-Breasted Navy Suit + Red Power Tie + Gold Crown Pin
    const suit = new THREE.Mesh(new THREE.SphereGeometry(0.56, 24, 20), mats.suitNavy);
    suit.scale.set(1.16, 0.95, 1.00);
    suit.position.y = 0.26;
    const shirtV = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.30, 4), mats.shirtWhite);
    shirtV.rotation.x = Math.PI;
    shirtV.position.set(0, 0.42, 0.48);
    const redTie = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.34, 0.06), mats.redAlert);
    redTie.position.set(0, 0.30, 0.52);
    const goldPin = new THREE.Mesh(new THREE.OctahedronGeometry(0.048, 0), mats.goldMetal);
    goldPin.position.set(-0.22, 0.38, 0.52);
    torso.add(suit, shirtV, redTie, goldPin);

    // Commanding CEO Head
    head.position.set(0, 0.62, 0.04);
    const face = new THREE.Mesh(new THREE.SphereGeometry(0.47, 24, 20), mats.skinPeach);
    face.scale.set(1.12, 0.96, 0.98);
    const hair = new THREE.Mesh(
      new THREE.SphereGeometry(0.48, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.48),
      mats.darkHair
    );
    hair.position.set(0, 0.06, -0.04);
    hair.rotation.x = -0.20;
    head.add(face, hair);
    addChibiEyesAndBrows(THREE, head, mats, { y: 0.06, z: 0.44, sep: 0.16, eyeR: 0.056, browTilt: 0.28 });
    const grin = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.022, 8, 16, Math.PI), mats.mouthDark);
    grin.rotation.x = Math.PI;
    grin.position.set(0, -0.07, 0.45);
    head.add(grin);

    // Left Arm: Solid-Gold "ASAP!" Gavel / Hammer
    leftArm.position.set(-0.56, 0.38, 0.16);
    const gavelGrp = new THREE.Group();
    gavelGrp.position.set(-0.18, 0.26, 0.18);
    gavelGrp.rotation.z = 0.22;
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.052, 0.58, 14), mats.goldMetal);
    const headBlock = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.26, 0.26), mats.goldMetal);
    headBlock.position.y = 0.30;
    const asapTex = getOfficePropTexture(THREE, 'gavel_asap');
    const asapPlate = new THREE.Mesh(
      new THREE.PlaneGeometry(0.44, 0.22),
      regBasic({ map: asapTex, toneMapped: false })
    );
    asapPlate.position.set(0, 0.30, 0.135);
    const halo = new THREE.Mesh(new THREE.SphereGeometry(0.36, 14, 12), makeAdditiveHaloMat(0xfacc15, 0.48, 2.0));
    halo.position.y = 0.30;
    gavelGrp.add(handle, headBlock, asapPlate, halo);
    leftArm.add(gavelGrp);
    shieldMesh = throneGrp;
  }

  // --------------------------------------------------------------------------
  // 07 메신저 폭탄 (Messenger Bomb)
  // --------------------------------------------------------------------------
  else if (id === 'messenger_bomb') {
    hips.position.y = 0.38;
    const amberMat = regVinyl({ color: 0xf59e0b, sssColor: 0xea580c, rimColor: 0xfef08a, roughness: 0.38 });
    for (let side = -1; side <= 1; side += 2) {
      const legG = side < 0 ? leftLeg : rightLeg;
      const legM = new THREE.Mesh(new THREE.CapsuleGeometry(0.085, 0.18, 8, 12), amberMat);
      legM.position.y = -0.06;
      legG.add(legM);

      const armG = side < 0 ? leftArm : rightArm;
      armG.position.set(side * 0.52, 0.22, 0.04);
      const armM = new THREE.Mesh(new THREE.CapsuleGeometry(0.075, 0.22, 8, 12), amberMat);
      armM.rotation.z = side * 0.65;
      armG.add(armM);
    }

    // Rounded-Square Chat-Bubble Body + Bottom-Left Speech Tail
    const boxBody = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.78, 0.56), amberMat);
    boxBody.position.y = 0.26;
    const bubbleTail = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.26, 12), amberMat);
    bubbleTail.position.set(-0.28, -0.14, 0.04);
    bubbleTail.rotation.z = 2.55;
    torso.add(boxBody, bubbleTail);

    // Recessed Dark LED Screen Face + Glowing Angry Orange Eyes & Mouth
    const screenFace = new THREE.Mesh(
      new THREE.BoxGeometry(0.68, 0.54, 0.06),
      regVinyl({ color: 0x27130a, sssColor: 0x451a03, roughness: 0.25 })
    );
    screenFace.position.set(0, 0.26, 0.27);
    torso.add(screenFace);

    const glowEyeMat = regBasic({ color: 0xfde047, toneMapped: false });
    for (let side = -1; side <= 1; side += 2) {
      const eye = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.09, 0.02), glowEyeMat);
      eye.rotation.z = -side * 0.28;
      eye.position.set(side * 0.16, 0.32, 0.31);
      torso.add(eye);
    }
    const mouth = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.08, 0.02), regBasic({ color: 0xf97316, toneMapped: false }));
    mouth.position.set(0, 0.14, 0.31);
    torso.add(mouth);

    // Top Red Emergency Siren Beacon
    head.position.set(0, 0.70, 0);
    const sirenBase = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.21, 0.08, 18), mats.silverMetal);
    const sirenDome = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, 0.17, 0.22, 18),
      regCrystal({ color: 0xef4444, emissive: 0xdc2626, emissiveIntensity: 1.25, opacity: 0.92 })
    );
    sirenDome.position.y = 0.14;
    const sirenHalo = new THREE.Mesh(new THREE.SphereGeometry(0.28, 14, 12), makeAdditiveHaloMat(0xef4444, 0.62, 1.8));
    sirenHalo.position.y = 0.15;
    head.add(sirenBase, sirenDome, sirenHalo);
    extraAnimParts.push({ mesh: sirenHalo, kind: 'siren_pulse' });

    // Floating "확인 바람! 99+" Badge on Top-Right
    const b99Tex = getOfficePropTexture(THREE, 'badge_99_plus');
    const b99Card = new THREE.Mesh(
      new THREE.PlaneGeometry(0.76, 0.36),
      regBasic({ map: b99Tex, transparent: true, side: THREE.DoubleSide, toneMapped: false })
    );
    b99Card.position.set(0.56, 0.84, 0.20);
    torso.add(b99Card);
    extraAnimParts.push({ mesh: b99Card, kind: 'float_badge', baseY: 0.84 });
  }

  // --------------------------------------------------------------------------
  // 08 무한 수정 (Endless Revision)
  // --------------------------------------------------------------------------
  else if (id === 'endless_revision') {
    hips.position.y = 0.38;
    for (let side = -1; side <= 1; side += 2) {
      const legG = side < 0 ? leftLeg : rightLeg;
      const legM = new THREE.Mesh(new THREE.CapsuleGeometry(0.08, 0.18, 8, 10), mats.shirtWhite);
      legM.position.y = -0.06;
      legG.add(legM);
    }

    // Sculpted Faceted Crumpled White Paper-Ball Monster Body
    const crinkleGeo = new THREE.IcosahedronGeometry(0.58, 2);
    const posAttr = crinkleGeo.attributes.position;
    for (let i = 0; i < posAttr.count; i++) {
      const vx = posAttr.getX(i);
      const vy = posAttr.getY(i);
      const vz = posAttr.getZ(i);
      const n = 0.92 + 0.14 * Math.sin(vx * 9.0 + vy * 7.0) * Math.cos(vz * 8.0 - vy * 6.0);
      posAttr.setXYZ(i, vx * n, vy * n, vz * n);
    }
    crinkleGeo.computeVertexNormals();
    const paperBall = new THREE.Mesh(
      crinkleGeo,
      regVinyl({ color: 0xf8fafc, sssColor: 0xcbd5e1, rimColor: 0xffffff, roughness: 0.62 })
    );
    paperBall.position.y = 0.30;
    torso.add(paperBall);

    // Swirling Crimson Correction Ribbons & X-Marked Pages
    for (let r = 0; r < 3; r++) {
      const rib = new THREE.Mesh(new THREE.TorusGeometry(0.59, 0.036, 8, 28), mats.redAlert);
      rib.position.y = 0.30;
      rib.rotation.set(0.45 + r * 0.7, r * 0.9, -0.5 + r * 0.6);
      torso.add(rib);
    }
    const xTex = getOfficePropTexture(THREE, 'page_x_mark');
    const xPage = new THREE.Mesh(new THREE.PlaneGeometry(0.28, 0.34), regStd({ map: xTex, side: THREE.DoubleSide }));
    xPage.position.set(-0.34, 0.16, 0.48);
    xPage.rotation.z = 0.25;
    const finTex = getOfficePropTexture(THREE, 'tag_final_v2');
    const finPage = new THREE.Mesh(new THREE.PlaneGeometry(0.48, 0.30), regBasic({ map: finTex, side: THREE.DoubleSide, toneMapped: false }));
    finPage.position.set(0.38, 0.02, 0.48);
    finPage.rotation.z = -0.22;
    torso.add(xPage, finPage);

    // Fierce Angry Face & Clenched Gritted Teeth
    addChibiEyesAndBrows(THREE, torso, mats, { y: 0.38, z: 0.54, sep: 0.16, eyeR: 0.062, browTilt: 0.44 });
    const grit = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.10, 0.05), mats.pureWhite);
    grit.position.set(0, 0.19, 0.54);
    const gritLine = new THREE.Mesh(new THREE.BoxGeometry(0.27, 0.02, 0.06), mats.eyeBlack);
    gritLine.position.set(0, 0.19, 0.545);
    torso.add(grit, gritLine);

    // Right Arm: Giant Red Editing Pencil Spear (빨간 첨삭 연필 창)
    rightArm.position.set(0.54, 0.30, 0.14);
    const pencilGrp = new THREE.Group();
    pencilGrp.position.set(0.14, 0.06, 0.12);
    pencilGrp.rotation.z = -0.34;
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.068, 0.068, 0.92, 6), mats.redAlert);
    const woodTip = new THREE.Mesh(new THREE.ConeGeometry(0.068, 0.18, 12), mats.jacketBeige);
    woodTip.position.y = 0.55;
    const leadTip = new THREE.Mesh(new THREE.ConeGeometry(0.028, 0.08, 10), mats.redAlert);
    leadTip.position.y = 0.65;
    const ferrule = new THREE.Mesh(new THREE.CylinderGeometry(0.070, 0.070, 0.09, 14), mats.silverMetal);
    ferrule.position.y = -0.50;
    const eraser = new THREE.Mesh(new THREE.CylinderGeometry(0.066, 0.066, 0.10, 14), mats.pinkPost);
    eraser.position.y = -0.59;
    pencilGrp.add(shaft, woodTip, leadTip, ferrule, eraser);
    rightArm.add(pencilGrp);
    shieldMesh = finPage;
  }

  // --------------------------------------------------------------------------
  // 09 화상 회의 드론 (Video Call Drone)
  // --------------------------------------------------------------------------
  else if (id === 'video_call_drone') {
    hips.position.y = 0.62; // Hovering airborne
    // Spherical White Webcam Body + Dark Equatorial Ring
    const bodySphere = new THREE.Mesh(new THREE.SphereGeometry(0.46, 24, 20), mats.shirtWhite);
    const seamRing = new THREE.Mesh(new THREE.TorusGeometry(0.45, 0.032, 10, 28), mats.slacksDark);
    torso.add(bodySphere, seamRing);

    // Large Glowing Sapphire Camera Lens Eye
    const lensRim = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.042, 12, 28), mats.silverMetal);
    lensRim.position.z = 0.39;
    const lensDark = new THREE.Mesh(new THREE.CircleGeometry(0.23, 24), mats.eyeBlack);
    lensDark.position.z = 0.40;
    const lensGlass = new THREE.Mesh(
      new THREE.SphereGeometry(0.16, 18, 14),
      regCrystal({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.95, opacity: 0.92 })
    );
    lensGlass.scale.set(1.0, 1.0, 0.45);
    lensGlass.position.z = 0.40;
    const spec = new THREE.Mesh(new THREE.SphereGeometry(0.038, 8, 8), mats.pureWhite);
    spec.position.set(-0.06, 0.06, 0.48);
    torso.add(lensRim, lensDark, lensGlass, spec);

    // Over-Ear Headphones & Boom Microphone
    const band = new THREE.Mesh(new THREE.TorusGeometry(0.49, 0.045, 10, 28, Math.PI), mats.slacksDark);
    torso.add(band);
    for (let side = -1; side <= 1; side += 2) {
      const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.12, 16), mats.slacksDark);
      cup.rotation.z = Math.PI * 0.5;
      cup.position.set(side * 0.48, 0.0, 0.0);
      torso.add(cup);
    }
    const boom = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.018, 8, 20, Math.PI * 0.55), mats.slacksDark);
    boom.position.set(-0.18, -0.16, 0.22);
    boom.rotation.set(0.4, 0.4, 2.2);
    torso.add(boom);

    // Flapping Feathered White Wings on Left & Right
    for (let side = -1; side <= 1; side += 2) {
      const wingGrp = side < 0 ? leftArm : rightArm;
      wingGrp.position.set(side * 0.50, 0.12, -0.05);
      for (let f = 0; f < 3; f++) {
        const feather = new THREE.Mesh(new THREE.CapsuleGeometry(0.055 - f * 0.008, 0.26 - f * 0.04, 6, 10), mats.shirtWhite);
        feather.rotation.z = side * (1.05 + f * 0.22);
        feather.position.set(side * (0.16 + f * 0.04), 0.08 - f * 0.07, 0);
        wingGrp.add(feather);
      }
    }

    // 3 Dangling USB / HDMI Cable Tentacles Underneath
    for (let c = -1; c <= 1; c++) {
      const cableGrp = c < 0 ? leftLeg : (c > 0 ? rightLeg : new THREE.Group());
      if (c === 0) {
        cableGrp.position.set(0, -0.44, 0.05);
        hips.add(cableGrp);
      } else {
        cableGrp.position.set(c * 0.20, -0.42, 0);
      }
      const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.34, 8), mats.slacksDark);
      cord.position.y = -0.14;
      cord.rotation.z = c * 0.22;
      const usbPlug = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.10, 0.04), mats.silverMetal);
      usbPlug.position.set(-c * 0.04, -0.32, 0.02);
      cableGrp.add(cord, usbPlug);
    }

    // Floating "음소거 해제!" Pill Badge
    const unTex = getOfficePropTexture(THREE, 'badge_unmute');
    const unBadge = new THREE.Mesh(
      new THREE.PlaneGeometry(0.68, 0.26),
      regBasic({ map: unTex, transparent: true, side: THREE.DoubleSide, toneMapped: false })
    );
    unBadge.position.set(0.54, 0.56, 0.16);
    torso.add(unBadge);
    extraAnimParts.push({ mesh: unBadge, kind: 'float_badge', baseY: 0.56 });
  }

  // --------------------------------------------------------------------------
  // 10 월요병 슬라임 (Monday Blues Slime)
  // --------------------------------------------------------------------------
  else {
    hips.position.y = 0.05;
    const slimeJellyMat = regCrystal({
      color: 0x38bdf8,
      emissive: 0x0284c7,
      emissiveIntensity: 0.35,
      opacity: 0.86,
    });
    const slimeCoreMat = regVinyl({
      color: 0x7dd3fc,
      sssColor: 0x0284c7,
      rimColor: 0xe0f2fe,
      roughness: 0.25,
    });

    // Sculpted Melted Jelly Slime Lathe Dome + Base Puddles
    const slimePts = [
      new THREE.Vector2(0.0, 0.0),
      new THREE.Vector2(0.66, 0.0),
      new THREE.Vector2(0.68, 0.06),
      new THREE.Vector2(0.52, 0.16),
      new THREE.Vector2(0.48, 0.48),
      new THREE.Vector2(0.45, 0.86),
      new THREE.Vector2(0.35, 1.14),
      new THREE.Vector2(0.18, 1.28),
      new THREE.Vector2(0.0, 1.32),
    ];
    const slimeOuter = new THREE.Mesh(new THREE.LatheGeometry(slimePts, 28), slimeJellyMat);
    const slimeInner = new THREE.Mesh(new THREE.SphereGeometry(0.36, 18, 16), slimeCoreMat);
    slimeInner.scale.set(1.0, 1.35, 0.95);
    slimeInner.position.y = 0.58;
    torso.add(slimeOuter, slimeInner);

    // Melted puddle droplets around the base
    for (let d = 0; d < 3; d++) {
      const drop = new THREE.Mesh(new THREE.SphereGeometry(0.10 - d * 0.015, 12, 10), slimeJellyMat);
      drop.scale.set(1.4, 0.35, 1.2);
      drop.position.set(0.55 + d * 0.16, 0.03, 0.18 + d * 0.10);
      torso.add(drop);
    }

    // Exhausted Droopy Half-Closed Eyes & Groaning Mouth
    const lidMat = regVinyl({ color: 0x0284c7, sssColor: 0x0369a1 });
    for (let side = -1; side <= 1; side += 2) {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.056, 12, 10), mats.eyeBlack);
      eye.position.set(side * 0.16, 0.88, 0.43);
      const lid = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.055, 0.06), lidMat);
      lid.rotation.z = side * 0.16;
      lid.position.set(side * 0.16, 0.91, 0.45);
      const brow = new THREE.Mesh(new THREE.CapsuleGeometry(0.016, 0.09, 6, 8), lidMat);
      brow.rotation.z = Math.PI * 0.5 + side * 0.26; // Sad droopy brow
      brow.position.set(side * 0.16, 1.01, 0.42);
      torso.add(eye, lid, brow);
    }
    const groan = new THREE.Mesh(new THREE.CapsuleGeometry(0.036, 0.08, 8, 10), mats.mouthDark);
    groan.rotation.z = Math.PI * 0.5 - 0.12;
    groan.position.set(0, 0.72, 0.45);
    torso.add(groan);

    // Blue Office Lanyard & Employee ID Card on Belly
    const lanyard = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.018, 8, 28), mats.blueBinder);
    lanyard.scale.set(1.05, 0.85, 1.0);
    lanyard.rotation.x = 0.62;
    lanyard.position.set(0, 0.62, 0.14);
    const idTex = getOfficePropTexture(THREE, 'id_card_badge');
    const idCard = new THREE.Mesh(
      new THREE.BoxGeometry(0.18, 0.24, 0.025),
      regStd({ map: idTex, roughness: 0.35 })
    );
    idCard.position.set(0, 0.36, 0.49);
    torso.add(lanyard, idCard);

    // Right Arm: Holding Iced Americano Take-Out Coffee Cup with Ice & Straw
    rightArm.position.set(0.46, 0.56, 0.16);
    const slimeArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.075, 0.18, 8, 10), slimeJellyMat);
    slimeArm.rotation.z = -0.85;
    const cupGrp = new THREE.Group();
    cupGrp.position.set(0.18, 0.02, 0.14);
    cupGrp.rotation.z = -0.12;
    const coffeeLiquid = new THREE.Mesh(
      new THREE.CylinderGeometry(0.105, 0.082, 0.26, 16),
      regVinyl({ color: 0x3b1d0e, sssColor: 0x78350f, roughness: 0.22 })
    );
    const cupShell = new THREE.Mesh(
      new THREE.CylinderGeometry(0.118, 0.090, 0.32, 16),
      regCrystal({ color: 0xffffff, emissive: 0xe0f2fe, emissiveIntensity: 0.15, opacity: 0.42 })
    );
    for (let ic = 0; ic < 3; ic++) {
      const ice = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.055, 0.055), mats.pureWhite);
      ice.position.set((ic - 1) * 0.04, 0.08, 0.03);
      ice.rotation.set(0.4 * ic, 0.6 * ic, 0.3);
      cupGrp.add(ice);
    }
    const straw = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.26, 8), mats.woodWarm);
    straw.position.set(0.02, 0.18, 0.0);
    straw.rotation.z = -0.18;
    cupGrp.add(coffeeLiquid, cupShell, straw);
    rightArm.add(slimeArm, cupGrp);
  }

  return {
    root,
    officeRig: {
      id: officeSpec.id,
      hips,
      torso,
      head,
      leftArm,
      rightArm,
      leftLeg,
      rightLeg,
      extraAnimParts,
    },
    shieldMesh,
    bodyMats,
    ownedPropMats,
    actualHeight: officeSpec.targetHeight || 1.60,
  };
}

// ============================================================================
// 60fps Procedural Skeletal Animation System for the 10 Office Enemies
// ============================================================================
export function updateSecretOfficeEnemyAnimation(e, dt, elapsed, isMoving, spdMult, lookDx, lookDy, lookDist) {
  const rig = e.officeRig;
  if (!rig) return;

  // Trigger pending attack impact callback reliably at strike apex
  if (e.pendingAttackHit) {
    e.attackFallbackTimer -= dt;
    if (e.attackFallbackTimer <= 0) {
      e.pendingAttackHit = false;
      if (typeof e.onAttackHitCallback === 'function') {
        e.onAttackHitCallback();
      }
    }
  }

  // Death topple animation
  if (e.dyingTimer >= 0) {
    const uDie = 1.0 - Math.max(0, Math.min(1, e.dyingTimer / 0.78));
    rig.hips.rotation.x = -uDie * 1.35;
    rig.hips.rotation.z = uDie * 0.45;
    rig.hips.position.y = Math.max(0.10, 0.40 * (1.0 - uDie * 0.65));
    return;
  }

  const phase = elapsed * (isMoving ? 8.5 * Math.max(0.45, spdMult) : 2.8) + (e.stridePhase || 0);
  const swing = isMoving ? Math.sin(phase) : Math.sin(phase) * 0.15;
  const bob = isMoving ? Math.abs(Math.cos(phase)) * 0.075 : Math.sin(phase) * 0.025;

  // Base locomotion pose per character archetype
  if (rig.id === 'video_call_drone') {
    rig.hips.position.y = 0.64 + Math.sin(elapsed * 4.2 + e.stridePhase) * 0.08;
    rig.torso.rotation.z = Math.sin(elapsed * 3.0 + e.stridePhase) * 0.08;
    rig.torso.rotation.x = isMoving ? 0.16 : 0.04;
    const flap = Math.sin(elapsed * 18.0 + e.stridePhase) * 0.48;
    rig.leftArm.rotation.z = flap;
    rig.rightArm.rotation.z = -flap;
    rig.leftLeg.rotation.x = Math.sin(elapsed * 5.5) * 0.25;
    rig.rightLeg.rotation.x = -Math.sin(elapsed * 5.5) * 0.25;
  } else if (rig.id === 'monday_slime') {
    const sq = Math.sin(phase * 0.85) * (isMoving ? 0.11 : 0.05);
    rig.hips.position.y = 0.05;
    rig.torso.scale.set(1.0 - sq * 0.55, 1.0 + sq, 1.0 - sq * 0.55);
    rig.torso.rotation.z = Math.sin(phase * 0.5) * 0.06;
    rig.rightArm.rotation.x = Math.sin(phase * 0.7) * 0.18;
  } else if (rig.id === 'exec_director' || rig.id === 'ceo_final_boss') {
    // Rolling executive swivel chair glide + upper body command gestures
    rig.hips.position.y = (rig.id === 'ceo_final_boss' ? 0.48 : 0.46) + Math.sin(phase * 1.4) * 0.03;
    rig.torso.rotation.y = Math.sin(phase * 0.6) * 0.12;
    rig.torso.rotation.z = Math.cos(phase * 0.6) * 0.04;
    rig.leftArm.rotation.x = -0.20 + Math.sin(phase * 0.9) * 0.18;
  } else if (rig.id === 'paperwork_heap') {
    rig.hips.position.y = 0.34 + bob * 1.15;
    rig.torso.rotation.z = swing * 0.12;
    rig.torso.rotation.y = Math.cos(phase * 0.7) * 0.14;
    rig.leftArm.rotation.z = 0.2 + swing * 0.32;
    rig.rightArm.rotation.z = -0.2 - swing * 0.32;
  } else {
    const runAmp = rig.id === 'kingshot_boss_brute' ? 0.48 : (rig.id === 'messenger_bomb' ? 0.85 : 0.68);
    rig.hips.position.y = (rig.id === 'kingshot_boss_brute' ? 0.56 : 0.34) + bob;
    rig.leftLeg.rotation.x = swing * runAmp;
    rig.rightLeg.rotation.x = -swing * runAmp;
    rig.leftArm.rotation.x = -swing * runAmp * 0.75;
    rig.rightArm.rotation.x = swing * runAmp * 0.75;
    rig.torso.rotation.z = -swing * 0.08;
    rig.torso.rotation.x = isMoving ? 0.14 : 0.0;
  }

  // Attack windup & strike animation overlay
  if (e.attackWindup > 0) {
    const atkWave = Math.sin(e.attackWindup * Math.PI);
    rig.torso.rotation.x += 0.32 * atkWave;
    rig.rightArm.rotation.x -= 1.15 * atkWave;
    rig.leftArm.rotation.x -= 0.85 * atkWave;
  }

  // Hit recoil & stun wobble
  if (e.hitFlashTimer > 0) {
    const hitEnv = e.hitFlashTimer / 0.16;
    rig.torso.rotation.x -= 0.38 * hitEnv;
    rig.head.rotation.z = Math.sin(elapsed * 32.0) * 0.22 * hitEnv;
  } else if (e.stunTimer > 0) {
    rig.head.rotation.z = Math.sin(elapsed * 12.0) * 0.24;
    rig.torso.rotation.z += Math.cos(elapsed * 10.0) * 0.15;
  } else {
    const desiredYaw = Math.max(-0.45, Math.min(0.45, Math.atan2(lookDx, Math.max(0.5, lookDist)) * 0.28));
    rig.head.rotation.y += (desiredYaw - rig.head.rotation.y) * Math.min(1, dt * 8.0);
    rig.head.rotation.z *= 0.85;
  }

  // Animate extra props (orbiting sticky notes, ringing alarm bells, siren pulse, floating badges)
  const extras = rig.extraAnimParts || [];
  for (let i = 0; i < extras.length; i++) {
    const ex = extras[i];
    if (ex.kind === 'orbit_note') {
      const a = elapsed * 2.4 + ex.phase;
      ex.mesh.position.x = Math.cos(a) * ex.rad;
      ex.mesh.position.z = Math.sin(a) * 0.38;
      ex.mesh.position.y = ex.baseY + Math.sin(a * 1.7) * 0.08;
      ex.mesh.rotation.y = -a;
    } else if (ex.kind === 'bell_ring') {
      ex.mesh.rotation.z = Math.sin(elapsed * 36.0) * 0.12;
    } else if (ex.kind === 'steam_puff') {
      const s = 0.88 + Math.sin(elapsed * 7.0) * 0.18;
      ex.mesh.scale.setScalar(s);
      ex.mesh.position.y = ex.baseY + Math.sin(elapsed * 5.0) * 0.05;
    } else if (ex.kind === 'siren_pulse') {
      const s = 0.90 + Math.sin(elapsed * 14.0) * 0.25;
      ex.mesh.scale.setScalar(s);
    } else if (ex.kind === 'float_badge') {
      ex.mesh.position.y = ex.baseY + Math.sin(elapsed * 4.5) * 0.05;
    }
  }
}

// ============================================================================
// Desktop Icon / Folder / Document 3D Barricade Maze & S-Curve Corridor Path
// ============================================================================
export const MAZE_CORRIDOR_WAYPOINTS = [
  { nx: 0.14, ny: 0.94 }, // WP0: Upper-Left Mountain Road Entry
  { nx: 0.21, ny: 0.78 }, // WP1
  { nx: 0.28, ny: 0.61 }, // WP2
  { nx: 0.38, ny: 0.46 }, // WP3
  { nx: 0.51, ny: 0.35 }, // WP4
  { nx: 0.65, ny: 0.27 }, // WP5
  { nx: 0.76, ny: 0.25 }, // WP6: Gate before Royal Blue-Roofed Keep
];

export const DEFAULT_DESKTOP_ICON_BARRICADES = [
  // Baffle Wall 1 (Right-Center Upper Wall: x = 0.72, y = 0.40..0.84)
  { id: 'ico_0', nx: 0.72, ny: 0.84, kind: 'folder', label: '📁 업무폴더', aura: 'range' },
  { id: 'ico_1', nx: 0.72, ny: 0.69, kind: 'docx',   label: '📄 기획서_최종.docx', aura: 'wall' },
  { id: 'ico_2', nx: 0.72, ny: 0.54, kind: 'xlsx',   label: '📊 2026_예산안.xlsx', aura: 'slow' },
  { id: 'ico_3', nx: 0.72, ny: 0.39, kind: 'pdf',    label: '📑 감사보고서.pdf', aura: 'wall' },

  // Baffle Wall 2 (Center Lower Wall: x = 0.48, y = 0.18..0.61)
  { id: 'ico_4', nx: 0.48, ny: 0.18, kind: 'folder', label: '📁 프로젝트_백업', aura: 'range' },
  { id: 'ico_5', nx: 0.48, ny: 0.32, kind: 'xlsx',   label: '📊 야근수당_정산.xlsx', aura: 'slow' },
  { id: 'ico_6', nx: 0.48, ny: 0.46, kind: 'docx',   label: '📄 시말서_양식.docx', aura: 'wall' },
  { id: 'ico_7', nx: 0.48, ny: 0.60, kind: 'trash',  label: '🗑️ 휴지통', aura: 'gold' },

  // Baffle Wall 3 (Left-Center Upper Wall: x = 0.25, y = 0.39..0.84)
  { id: 'ico_8',  nx: 0.25, ny: 0.84, kind: 'pc',     label: '💻 내 PC', aura: 'range' },
  { id: 'ico_9',  nx: 0.25, ny: 0.69, kind: 'folder', label: '📁 칼퇴근_보안폴더', aura: 'range' },
  { id: 'ico_10', nx: 0.25, ny: 0.54, kind: 'pdf',    label: '📑 연차신청서.pdf', aura: 'wall' },
  { id: 'ico_11', nx: 0.25, ny: 0.39, kind: 'docx',   label: '📮 사내메신저.lnk', aura: 'slow' },
];

function getDesktopIconLabelTexture(THREE, labelText, kind) {
  const key = `desk_ico_lbl_${kind}_${labelText}`;
  return getCachedCanvasTex(THREE, key, 280, 74, (ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    roundRectPath(ctx, 6, 6, w - 12, h - 12, 16);
    ctx.fillStyle = 'rgba(12, 18, 32, 0.86)';
    ctx.fill();
    ctx.lineWidth = 2;
    const borderCol = kind === 'folder' ? '#fbbf24'
      : kind === 'xlsx' ? '#4ade80'
      : kind === 'pdf' ? '#f87171'
      : kind === 'trash' ? '#c084fc'
      : '#38bdf8';
    ctx.strokeStyle = borderCol;
    ctx.stroke();

    ctx.font = '800 22px "Pretendard", "Malgun Gothic", sans-serif';
    ctx.fillStyle = '#f8fafc';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const clean = String(labelText || '📁 폴더').slice(0, 14);
    ctx.fillText(clean, w * 0.5, 29);

    const subTxt = kind === 'xlsx' ? '❄️ 주변 감속 방어막'
      : kind === 'trash' ? '💰 코너 골드+15% 방어막'
      : kind === 'folder' || kind === 'pc' ? '🔭 인접 타워 사거리+18%'
      : '🛡️ 문서 바리케이드 벽';
    ctx.font = '700 13.5px "Pretendard", "Malgun Gothic", sans-serif';
    ctx.fillStyle = borderCol;
    ctx.fillText(subTxt, w * 0.5, 53);
  });
}

export function buildDesktopIconBarricade3D(THREE, matHelpers, itemSpec) {
  const { makeSoftVinylMat, makeDefenseSatinMetalMat, makeDefenseCrystalMat } = matHelpers;
  const grp = new THREE.Group();
  grp.name = `DesktopIconBarricade_${itemSpec.id}`;

  const kind = itemSpec.kind || 'folder';

  // Compact tactical base plate sized tightly to the desktop icon barricade
  const baseCol = kind === 'folder' ? 0xf59e0b
    : kind === 'xlsx' ? 0x16a34a
    : kind === 'pdf' ? 0xdc2626
    : kind === 'trash' ? 0x9333ea
    : 0x0284c7;
  const plinthMat = makeSoftVinylMat({ color: 0x1e293b, sssColor: baseCol, rimColor: 0x93c5fd, roughness: 0.55 });
  const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.37, 0.08, 16), plinthMat);
  plinth.position.y = 0.04;
  grp.add(plinth);

  const rimRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.34, 0.022, 8, 20),
    makeDefenseSatinMetalMat({ color: baseCol, roughness: 0.25, metalness: 0.78 })
  );
  rimRing.rotation.x = Math.PI * 0.5;
  rimRing.position.y = 0.085;
  grp.add(rimRing);

  const iconBody = new THREE.Group();
  iconBody.position.y = 0.12;
  grp.add(iconBody);

  if (kind === 'folder') {
    // 3D Golden Windows Folder Block with Tab & White Papers Inside
    const folderMat = makeSoftVinylMat({ color: 0xfbbf24, sssColor: 0xd97706, rimColor: 0xfef08a, roughness: 0.42 });
    const folderBack = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.52, 0.12), folderMat);
    folderBack.position.set(0, 0.26, -0.06);
    const tab = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.12, 0.12), folderMat);
    tab.position.set(-0.18, 0.54, -0.06);
    const paperInside = new THREE.Mesh(
      new THREE.BoxGeometry(0.60, 0.46, 0.10),
      makeSoftVinylMat({ color: 0xf8fafc, sssColor: 0xe2e8f0, rimColor: 0xffffff })
    );
    paperInside.position.set(0, 0.27, 0.01);
    const folderFront = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.44, 0.12), folderMat);
    folderFront.position.set(0, 0.22, 0.08);
    folderFront.rotation.x = 0.12;
    iconBody.add(folderBack, tab, paperInside, folderFront);
  } else if (kind === 'xlsx') {
    // 3D Emerald Excel Spreadsheet Block with Grid Cells
    const xlMat = makeSoftVinylMat({ color: 0x16a34a, sssColor: 0x15803d, rimColor: 0x86efac, roughness: 0.42 });
    const whiteMat = makeSoftVinylMat({ color: 0xf8fafc, sssColor: 0xdcfce7, rimColor: 0xffffff });
    const slab = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.62, 0.22), whiteMat);
    slab.position.y = 0.31;
    const header = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.16, 0.24), xlMat);
    header.position.y = 0.55;
    const sideBadge = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.32, 0.26), xlMat);
    sideBadge.position.set(-0.18, 0.30, 0.02);
    iconBody.add(slab, header, sideBadge);
    for (let r = 0; r < 3; r++) {
      const cell = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.06, 0.24), xlMat);
      cell.position.set(0.14, 0.18 + r * 0.12, 0);
      iconBody.add(cell);
    }
  } else if (kind === 'pdf') {
    // 3D Crimson PDF Document Binder
    const pdfMat = makeSoftVinylMat({ color: 0xdc2626, sssColor: 0x991b1b, rimColor: 0xfca5a5, roughness: 0.44 });
    const whiteMat = makeSoftVinylMat({ color: 0xf8fafc, sssColor: 0xfee2e2, rimColor: 0xffffff });
    const doc = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.64, 0.22), whiteMat);
    doc.position.y = 0.32;
    const band = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.22, 0.25), pdfMat);
    band.position.y = 0.42;
    iconBody.add(doc, band);
  } else if (kind === 'trash') {
    // 3D Translucent Metallic Mesh Recycle Bin with Crumpled Paper Balls Inside
    const binMat = makeDefenseCrystalMat({ color: 0xc084fc, emissive: 0x7e22ce, emissiveIntensity: 0.35, opacity: 0.78 });
    const bin = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.26, 0.58, 18), binMat);
    bin.position.y = 0.29;
    const binRim = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.032, 8, 20), makeDefenseSatinMetalMat({ color: 0xe2e8f0 }));
    binRim.rotation.x = Math.PI * 0.5;
    binRim.position.y = 0.58;
    iconBody.add(bin, binRim);
    const paperMat = makeSoftVinylMat({ color: 0xf8fafc, sssColor: 0xcbd5e1 });
    for (let p = 0; p < 3; p++) {
      const ball = new THREE.Mesh(new THREE.DodecahedronGeometry(0.13, 0), paperMat);
      ball.position.set((p - 1) * 0.11, 0.42 + (p % 2) * 0.12, (p % 2) * 0.06);
      iconBody.add(ball);
    }
  } else if (kind === 'pc') {
    // 3D Desktop Monitor Barricade
    const monMat = makeSoftVinylMat({ color: 0x1e293b, sssColor: 0x0f172a, rimColor: 0x38bdf8 });
    const scrMat = makeDefenseCrystalMat({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.75, opacity: 0.95 });
    const frame = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.52, 0.16), monMat);
    frame.position.y = 0.38;
    const scr = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.42, 0.17), scrMat);
    scr.position.y = 0.38;
    const stand = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.14, 0.16, 12), makeDefenseSatinMetalMat({ color: 0x94a3b8 }));
    stand.position.y = 0.08;
    iconBody.add(frame, scr, stand);
  } else {
    // 3D Royal Blue Word Document (.docx) Barricade
    const docBlue = makeSoftVinylMat({ color: 0x2563eb, sssColor: 0x1d4ed8, rimColor: 0x93c5fd, roughness: 0.42 });
    const whiteMat = makeSoftVinylMat({ color: 0xf8fafc, sssColor: 0xdbeafe, rimColor: 0xffffff });
    const page = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.64, 0.22), whiteMat);
    page.position.y = 0.32;
    const topBar = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.16, 0.24), docBlue);
    topBar.position.y = 0.56;
    iconBody.add(page, topBar);
    for (let l = 0; l < 3; l++) {
      const line = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.045, 0.24), docBlue);
      line.position.set(0, 0.18 + l * 0.11, 0);
      iconBody.add(line);
    }
  }

  // Floating Desktop Icon Filename & Aura Label Sprite
  const lblTex = getDesktopIconLabelTexture(THREE, itemSpec.label, kind);
  if (lblTex) {
    const spMat = new THREE.SpriteMaterial({ map: lblTex, transparent: true, depthTest: false, depthWrite: false });
    const sp = new THREE.Sprite(spMat);
    sp.scale.set(1.18, 0.32, 1);
    sp.position.set(0, 0.96, 0.12);
    sp.renderOrder = 22;
    grp.add(sp);
  }

  return grp;
}
