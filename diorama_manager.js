/**
 * Interactive 3D Corner Diorama & Personality Signature Prop Subsystem
 * Pure offline Three.js procedural geometry with zero external dependencies.
 */

export function createDioramaSubsystem(ctx) {
  const {
    THREE,
    characterPivot,
    stageGroup,
    getRigBones,
    addBoneEulerOffset,
    playAnimation,
    triggerEmotionEmote,
    disposeSceneObject,
    applyVariantFinish,
  } = ctx;

  const dioramaGroup = new THREE.Group();
  dioramaGroup.name = 'CornerDioramaGroup';
  stageGroup.add(dioramaGroup);

  const personaPropGroup = new THREE.Group();
  personaPropGroup.name = 'PersonalityPropGroup';
  personaPropGroup.position.set(-0.58, 0.58, 0.18);
  stageGroup.add(personaPropGroup);

  const CORNER_SLOTS = [
    [-1.24, 0, -0.56],
    [1.24, 0, -0.56],
    [-1.18, 0, 0.30],
    [1.18, 0, 0.30],
  ];

  const DIORAMA_KEYS = [
    'plush_cushion',
    'cozy_hammock',
    'espresso_station',
    'corner_telescope',
    'watering_planter',
    'starlight_lamp',
    'mini_study_desk',
    'fishing_pond',
    'record_player',
    'kotatsu_table',
    'terrarium_dome',
    'moonlight_gazebo',
  ];

  const sharedGeoCache = new Map();
  const texCache = new Map();
  function getSharedGeo(key, factoryFn) {
    if (sharedGeoCache.has(key)) return sharedGeoCache.get(key);
    const geo = factoryFn();
    if (geo) {
      geo.userData = geo.userData || {};
      geo.userData.shared = true;
      sharedGeoCache.set(key, geo);
    }
    return geo;
  }
  function makeVinylTex() {
    if (texCache.has('vinyl_lp')) return texCache.get('vinyl_lp');
    if (typeof document === 'undefined') return null;
    const cv = document.createElement('canvas');
    cv.width = 128;
    cv.height = 128;
    const c = cv.getContext('2d');
    if (c) {
      const cx = 64;
      c.fillStyle = '#0f172a';
      c.fillRect(0, 0, 128, 128);
      for (let r = 58; r >= 22; r -= 5) {
        c.beginPath();
        c.arc(cx, cx, r, 0, Math.PI * 2);
        c.strokeStyle = r % 10 === 0 ? '#334155' : '#1e293b';
        c.lineWidth = 1.6;
        c.stroke();
      }
      c.beginPath();
      c.arc(cx, cx, 18, 0, Math.PI * 2);
      c.fillStyle = '#f59e0b';
      c.fill();
      c.beginPath();
      c.arc(cx, cx, 4, 0, Math.PI * 2);
      c.fillStyle = '#f8fafc';
      c.fill();
    }
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.userData = { shared: true };
    texCache.set('vinyl_lp', tex);
    return tex;
  }

  const mat = (color, rough = 0.62, metal = 0.06, extra = {}) =>
    new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, envMapIntensity: 0.24, ...extra });
  const mesh = (geo, m, x = 0, y = 0, z = 0) => {
    const o = new THREE.Mesh(geo, m);
    o.position.set(x, y, z);
    return o;
  };

  function buildFurniture(itemId, variantKey = 'normal') {
    const g = new THREE.Group();
    const parts = {};

    if (itemId === 'plush_cushion') {
      const base = mesh(new THREE.CylinderGeometry(0.28, 0.30, 0.09, 18), mat(0x38bdf8, 0.85), 0, 0.045, 0);
      base.scale.set(1.12, 1.0, 0.96);
      const trim = mesh(new THREE.TorusGeometry(0.26, 0.025, 8, 22), mat(0xfbbf24, 0.6), 0, 0.075, 0);
      trim.rotation.x = Math.PI / 2;
      const pillow = mesh(new THREE.SphereGeometry(0.11, 12, 10), mat(0xf472b6, 0.8), 0, 0.11, -0.05);
      pillow.scale.set(1.2, 0.65, 0.9);
      g.add(base, trim, pillow);
      parts.cushion = base;
      parts.pillow = pillow;
    } else if (itemId === 'cozy_hammock') {
      const postMat = mat(0x78350f, 0.8);
      const pL = mesh(new THREE.CylinderGeometry(0.024, 0.03, 0.42, 8), postMat, -0.26, 0.21, 0);
      const pR = mesh(new THREE.CylinderGeometry(0.024, 0.03, 0.42, 8), postMat, 0.26, 0.21, 0);
      pL.rotation.z = 0.15;
      pR.rotation.z = -0.15;
      const slingPivot = new THREE.Group();
      slingPivot.position.set(0, 0.34, 0);
      const sling = mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.46, 12, 1, false, 0, Math.PI), mat(0x38bdf8, 0.82, 0.02, { side: THREE.DoubleSide }), 0, -0.14, 0);
      sling.rotation.z = Math.PI / 2;
      sling.rotation.x = Math.PI / 2;
      const miniPillow = mesh(new THREE.BoxGeometry(0.11, 0.05, 0.14), mat(0xfef3c7, 0.85), -0.13, -0.11, 0);
      slingPivot.add(sling, miniPillow);
      g.add(pL, pR, slingPivot);
      parts.sling = slingPivot;
    } else if (itemId === 'espresso_station') {
      const counter = mesh(new THREE.BoxGeometry(0.42, 0.24, 0.28), mat(0x1e293b, 0.55, 0.2), 0, 0.12, 0);
      const body = mesh(new THREE.BoxGeometry(0.24, 0.26, 0.20), mat(0x334155, 0.35, 0.65), -0.05, 0.37, 0);
      const brewHead = mesh(new THREE.CylinderGeometry(0.045, 0.04, 0.05, 10), mat(0xfbbf24, 0.3, 0.75), -0.05, 0.30, 0.09);
      const cup = mesh(new THREE.CylinderGeometry(0.04, 0.032, 0.07, 10), mat(0xf8fafc, 0.4), 0.10, 0.275, 0.04);
      const steam = mesh(new THREE.SphereGeometry(0.032, 8, 8), mat(0xe2e8f0, 0.5, 0, { transparent: true, opacity: 0.55 }), 0.10, 0.35, 0.04);
      g.add(counter, body, brewHead, cup, steam);
      parts.steam = steam;
      parts.cup = cup;
    } else if (itemId === 'corner_telescope') {
      const tripod = new THREE.Group();
      for (let i = 0; i < 3; i++) {
        const ang = (i * Math.PI * 2) / 3;
        const leg = mesh(new THREE.CylinderGeometry(0.015, 0.018, 0.34, 6), mat(0x475569, 0.5, 0.5), Math.cos(ang) * 0.08, 0.16, Math.sin(ang) * 0.08);
        leg.rotation.z = Math.cos(ang) * 0.38;
        leg.rotation.x = -Math.sin(ang) * 0.38;
        tripod.add(leg);
      }
      const headPivot = new THREE.Group();
      headPivot.position.set(0, 0.32, 0);
      const tube = mesh(new THREE.CylinderGeometry(0.042, 0.058, 0.36, 12), mat(0xfbbf24, 0.28, 0.75), 0, 0, 0);
      tube.rotation.z = 0.85;
      const lens = mesh(new THREE.SphereGeometry(0.042, 10, 8), mat(0x38bdf8, 0.15, 0.1, { emissive: 0x0284c7, emissiveIntensity: 0.7 }), -0.14, 0.11, 0);
      headPivot.add(tube, lens);
      g.add(tripod, headPivot);
      parts.scope = headPivot;
      parts.lens = lens;
    } else if (itemId === 'watering_planter') {
      const box = mesh(new THREE.BoxGeometry(0.38, 0.16, 0.26), mat(0x92400e, 0.8), 0, 0.08, 0);
      const soil = mesh(new THREE.BoxGeometry(0.33, 0.04, 0.21), mat(0x451a03, 0.95), 0, 0.16, 0);
      const stem = mesh(new THREE.CylinderGeometry(0.014, 0.018, 0.18, 8), mat(0x22c55e, 0.6), -0.05, 0.25, 0);
      const bloom = mesh(new THREE.DodecahedronGeometry(0.07), mat(0xf472b6, 0.45, 0.05, { emissive: 0xbe185d, emissiveIntensity: 0.25 }), -0.05, 0.35, 0);
      const can = mesh(new THREE.CylinderGeometry(0.045, 0.055, 0.10, 10), mat(0x38bdf8, 0.4, 0.2), 0.10, 0.23, 0.04);
      g.add(box, soil, stem, bloom, can);
      parts.bloom = bloom;
      parts.can = can;
    } else if (itemId === 'starlight_lamp') {
      const base = mesh(new THREE.CylinderGeometry(0.11, 0.13, 0.06, 12), mat(0x1e293b, 0.45, 0.5), 0, 0.03, 0);
      const pole = mesh(new THREE.CylinderGeometry(0.018, 0.022, 0.36, 8), mat(0xfbbf24, 0.3, 0.7), 0, 0.22, 0);
      const star = mesh(new THREE.OctahedronGeometry(0.10), mat(0xfef08a, 0.2, 0.1, { emissive: 0xf59e0b, emissiveIntensity: 0.85 }), 0, 0.44, 0);
      const halo = mesh(new THREE.TorusGeometry(0.15, 0.014, 8, 22), mat(0x38bdf8, 0.3, 0.2, { emissive: 0x0284c7, emissiveIntensity: 0.6 }), 0, 0.44, 0);
      g.add(base, pole, star, halo);
      parts.star = star;
      parts.halo = halo;
    } else if (itemId === 'mini_study_desk') {
      const top = mesh(new THREE.BoxGeometry(0.46, 0.04, 0.28), mat(0xb45309, 0.7), 0, 0.24, 0);
      for (const sx of [-0.19, 0.19]) {
        for (const sz of [-0.10, 0.10]) {
          g.add(mesh(new THREE.CylinderGeometry(0.016, 0.014, 0.24, 6), mat(0x334155, 0.5, 0.4), sx, 0.12, sz));
        }
      }
      const book = mesh(new THREE.BoxGeometry(0.16, 0.025, 0.12), mat(0xf8fafc, 0.8), -0.05, 0.275, 0.02);
      const lamp = mesh(new THREE.ConeGeometry(0.06, 0.09, 10), mat(0x38bdf8, 0.3, 0.3, { emissive: 0x38bdf8, emissiveIntensity: 0.5 }), 0.14, 0.36, -0.05);
      const arm = mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.14, 6), mat(0xfbbf24, 0.3, 0.7), 0.14, 0.31, -0.05);
      g.add(top, book, arm, lamp);
      parts.lamp = lamp;
      parts.book = book;
    } else if (itemId === 'fishing_pond') {
      const rim = mesh(new THREE.TorusGeometry(0.24, 0.045, 8, 20), mat(0x64748b, 0.85), 0, 0.04, 0);
      rim.rotation.x = Math.PI / 2;
      const water = mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.03, 18), mat(0x0ea5e9, 0.2, 0.1, { emissive: 0x0369a1, emissiveIntensity: 0.4, transparent: true, opacity: 0.88 }), 0, 0.03, 0);
      const lily = mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.01, 10), mat(0x22c55e, 0.6), -0.08, 0.05, 0.05);
      const koi = mesh(new THREE.ConeGeometry(0.032, 0.09, 8), mat(0xf97316, 0.4), 0.06, 0.06, -0.02);
      koi.rotation.z = Math.PI / 2;
      g.add(rim, water, lily, koi);
      parts.water = water;
      parts.koi = koi;
    } else if (itemId === 'record_player') {
      const plinth = mesh(getSharedGeo('rp_plinth', () => new THREE.BoxGeometry(0.38, 0.10, 0.30)), mat(0x92400e, 0.65), 0, 0.05, 0);
      const platter = mesh(
        getSharedGeo('rp_platter', () => new THREE.CylinderGeometry(0.115, 0.115, 0.014, 12)),
        mat(0xf8fafc, 0.35, 0.25, { map: makeVinylTex() }),
        -0.04, 0.108, 0
      );
      const arm = mesh(getSharedGeo('rp_arm', () => new THREE.CylinderGeometry(0.007, 0.007, 0.15, 6)), mat(0xe2e8f0, 0.28, 0.75), 0.11, 0.125, -0.02);
      arm.rotation.z = 1.25;
      arm.rotation.y = 0.35;
      const horn = mesh(getSharedGeo('rp_horn', () => new THREE.ConeGeometry(0.045, 0.075, 8)), mat(0xfbbf24, 0.25, 0.75), 0.13, 0.15, -0.08);
      horn.rotation.z = -0.5;
      const halo = mesh(getSharedGeo('rp_halo', () => new THREE.TorusGeometry(0.145, 0.008, 4, 12)), mat(0xa78bfa, 0.25, 0.2, { emissive: 0x7c3aed, emissiveIntensity: 0.55 }), -0.04, 0.19, 0);
      halo.rotation.x = Math.PI / 2;
      g.add(plinth, platter, arm, horn, halo);
      parts.platter = platter;
      parts.halo = halo;
    } else if (itemId === 'kotatsu_table') {
      const futon = mesh(getSharedGeo('kt_futon', () => new THREE.BoxGeometry(0.46, 0.15, 0.46)), mat(0x9f1239, 0.85), 0, 0.075, 0);
      const top = mesh(getSharedGeo('kt_top', () => new THREE.BoxGeometry(0.38, 0.028, 0.38)), mat(0xb45309, 0.55), 0, 0.164, 0);
      const basket = mesh(getSharedGeo('kt_basket', () => new THREE.CylinderGeometry(0.068, 0.052, 0.042, 8)), mat(0xd97706, 0.75), 0, 0.198, 0);
      const tangGeo = getSharedGeo('kt_tang', () => new THREE.IcosahedronGeometry(0.024, 0));
      const tangMat = mat(0xf97316, 0.45);
      const t1 = mesh(tangGeo, tangMat, -0.022, 0.222, 0.012);
      const t2 = mesh(tangGeo, tangMat, 0.022, 0.222, 0.012);
      const t3 = mesh(tangGeo, tangMat, 0, 0.228, -0.02);
      const warmMat = mat(0xfb923c, 0.2, 0.1, { emissive: 0xf97316, emissiveIntensity: 0.72, transparent: true, opacity: 0.82 });
      const warmAura = mesh(getSharedGeo('kt_aura', () => new THREE.TorusGeometry(0.24, 0.011, 4, 12)), warmMat, 0, 0.02, 0);
      warmAura.rotation.x = Math.PI / 2;
      g.add(futon, top, basket, t1, t2, t3, warmAura);
      parts.warmAura = warmAura;
      parts.warmMat = warmMat;
    } else if (itemId === 'terrarium_dome') {
      const dish = mesh(getSharedGeo('td_dish', () => new THREE.CylinderGeometry(0.20, 0.175, 0.055, 12)), mat(0x92400e, 0.75), 0, 0.0275, 0);
      const moss = mesh(getSharedGeo('td_moss', () => new THREE.SphereGeometry(0.155, 10, 5, 0, Math.PI * 2, 0, Math.PI * 0.5)), mat(0x22c55e, 0.8), 0, 0.045, 0);
      moss.scale.y = 0.55;
      const stem = mesh(getSharedGeo('td_stem', () => new THREE.CylinderGeometry(0.010, 0.012, 0.05, 6)), mat(0xfef3c7, 0.7), -0.03, 0.115, 0.02);
      const cap = mesh(getSharedGeo('td_cap', () => new THREE.ConeGeometry(0.036, 0.038, 6)), mat(0xef4444, 0.55), -0.03, 0.15, 0.02);
      const dome = mesh(
        getSharedGeo('td_dome', () => new THREE.SphereGeometry(0.195, 10, 7, 0, Math.PI * 2, 0, Math.PI * 0.62)),
        mat(0xe0f2fe, 0.12, 0.1, { transparent: true, opacity: 0.36 }),
        0, 0.045, 0
      );
      const fireflies = new THREE.Group();
      fireflies.position.set(0, 0.155, 0);
      const ffGeo = getSharedGeo('td_ff', () => new THREE.OctahedronGeometry(0.015, 0));
      const ffMat = mat(0xfef08a, 0.15, 0.1, { emissive: 0xa3e635, emissiveIntensity: 0.85 });
      for (let i = 0; i < 3; i++) {
        const a = (i / 3) * Math.PI * 2;
        fireflies.add(mesh(ffGeo, ffMat, Math.cos(a) * 0.095, (i - 1) * 0.022, Math.sin(a) * 0.095));
      }
      g.add(dish, moss, stem, cap, dome, fireflies);
      parts.fireflies = fireflies;
    } else if (itemId === 'moonlight_gazebo') {
      const floor = mesh(getSharedGeo('mg_floor', () => new THREE.CylinderGeometry(0.25, 0.27, 0.038, 8)), mat(0xe2e8f0, 0.35, 0.2), 0, 0.019, 0);
      const pillarMat = new THREE.MeshPhysicalMaterial({
        color: 0xf8fafc,
        roughness: 0.2,
        metalness: 0.25,
        clearcoat: 1.0,
        iridescence: 0.65,
        iridescenceIOR: 1.3,
      });
      const pillarGeo = getSharedGeo('mg_pillar', () => new THREE.CylinderGeometry(0.016, 0.019, 0.33, 6));
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
        g.add(mesh(pillarGeo, pillarMat, Math.cos(a) * 0.18, 0.20, Math.sin(a) * 0.18));
      }
      const roof = mesh(getSharedGeo('mg_roof', () => new THREE.ConeGeometry(0.27, 0.125, 8)), mat(0x312e81, 0.35, 0.45, { emissive: 0x1e1b4b, emissiveIntensity: 0.3 }), 0, 0.425, 0);
      const moon = mesh(
        getSharedGeo('mg_moon', () => new THREE.TorusGeometry(0.068, 0.016, 5, 10, Math.PI * 1.35)),
        mat(0xfef08a, 0.18, 0.3, { emissive: 0xfbbf24, emissiveIntensity: 0.92 }),
        0, 0.24, 0
      );
      const sparkles = new THREE.Group();
      sparkles.position.set(0, 0.24, 0);
      const spGeo = getSharedGeo('mg_sp', () => new THREE.OctahedronGeometry(0.013, 0));
      const spMat = mat(0xbae6fd, 0.15, 0.2, { emissive: 0x38bdf8, emissiveIntensity: 0.85 });
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        sparkles.add(mesh(spGeo, spMat, Math.cos(a) * 0.15, Math.sin(i * 1.3) * 0.05, Math.sin(a) * 0.15));
      }
      g.add(floor, roof, moon, sparkles);
      parts.moon = moon;
      parts.sparkles = sparkles;
    }

    g.userData.itemId = itemId;
    g.userData.variantKey = variantKey || 'normal';
    g.userData.parts = parts;
    if (variantKey && variantKey !== 'normal' && typeof applyVariantFinish === 'function') {
      applyVariantFinish(g, variantKey);
    }
    return g;
  }

  function buildPersonaProp(personaKey) {
    const g = new THREE.Group();
    if (personaKey === 'archivist') {
      const book = mesh(new THREE.BoxGeometry(0.20, 0.04, 0.15), mat(0x1e3a8a, 0.6), 0, 0, 0);
      const pages = mesh(new THREE.BoxGeometry(0.18, 0.045, 0.13), mat(0xf8fafc, 0.85), 0, 0.01, 0);
      const quill = mesh(new THREE.ConeGeometry(0.025, 0.18, 6), mat(0xfbbf24, 0.35, 0.3, { emissive: 0xf59e0b, emissiveIntensity: 0.35 }), 0.06, 0.11, 0);
      quill.rotation.z = -0.35;
      g.add(book, pages, quill);
    } else if (personaKey === 'dreamer') {
      const orb = mesh(new THREE.OctahedronGeometry(0.085), mat(0xc084fc, 0.2, 0.2, { emissive: 0xa855f7, emissiveIntensity: 0.75 }), 0, 0.04, 0);
      const ring = mesh(new THREE.TorusGeometry(0.14, 0.012, 8, 22), mat(0xbae6fd, 0.3, 0.2, { emissive: 0x38bdf8, emissiveIntensity: 0.55 }), 0, 0.04, 0);
      ring.rotation.x = 1.1;
      g.add(orb, ring);
    } else if (personaKey === 'caffeine') {
      const cup = mesh(new THREE.CylinderGeometry(0.075, 0.058, 0.11, 12), mat(0xf8fafc, 0.4), 0, 0, 0);
      const coffee = mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.015, 12), mat(0x451a03, 0.3), 0, 0.052, 0);
      const steam = mesh(new THREE.SphereGeometry(0.03, 8, 8), mat(0xfef08a, 0.4, 0, { transparent: true, opacity: 0.65 }), 0, 0.13, 0);
      g.add(cup, coffee, steam);
    } else if (personaKey === 'clockout_guardian') {
      const watch = mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.032, 16), mat(0xfbbf24, 0.25, 0.8), 0, 0.03, 0);
      watch.rotation.x = Math.PI / 2;
      const face = mesh(new THREE.CircleGeometry(0.076, 16), mat(0xf8fafc, 0.5), 0, 0.03, 0.018);
      const hand = mesh(new THREE.BoxGeometry(0.012, 0.05, 0.01), mat(0x0f172a, 0.5), 0, 0.05, 0.025);
      g.add(watch, face, hand);
    }
    return g;
  }

  const ORIGIN_VEC = new THREE.Vector3(0, 0, 0);
  let placedItems = [];
  let lastDioramaSig = '';
  const placedMap = new Map();
  let currentPersonaKey = 'balanced';
  let interactionCompletedCount = 0;

  const inter = {
    active: false,
    itemId: '',
    phase: 'idle',
    t: 0,
    approachDur: 0.75,
    interactDur: 2.35,
    returnDur: 0.75,
    targetPos: new THREE.Vector3(),
    targetYaw: 0,
  };

  function syncDioramaState(state) {
    const placed = Array.isArray(state?.placed_items) ? state.placed_items.slice(0, 4) : [];
    const persona = String(state?.personality || currentPersonaKey || 'balanced');
    const variants = (state && typeof state.variants === 'object' && state.variants)
      || (state && typeof state.item_variants === 'object' && state.item_variants)
      || null;
    if (persona !== currentPersonaKey) {
      setPersonalityVisual(persona);
    }
    const nextSig = placed.map((id) => `${id}:${variants?.[id] || 'normal'}`).join(',');
    if (nextSig === lastDioramaSig && dioramaGroup.children.length === placed.length) {
      return placedItems.length;
    }
    lastDioramaSig = nextSig;
    placedItems = placed;
    placedMap.clear();
    while (dioramaGroup.children.length > 0) {
      const child = dioramaGroup.children[0];
      dioramaGroup.remove(child);
      if (disposeSceneObject) disposeSceneObject(child);
    }
    placed.forEach((itemId, idx) => {
      const slot = CORNER_SLOTS[idx % CORNER_SLOTS.length];
      const vKey = variants ? (variants[itemId] || 'normal') : 'normal';
      const obj = buildFurniture(itemId, vKey);
      obj.position.set(slot[0], slot[1], slot[2]);
      obj.rotation.y = slot[0] < 0 ? 0.35 : -0.35;
      dioramaGroup.add(obj);
      placedMap.set(itemId, { obj, slot: [...slot] });
    });
    return placedItems.length;
  }

  function setPersonalityVisual(personaKey) {
    const pk = String(personaKey || 'balanced');
    if (pk === currentPersonaKey && (pk === 'balanced' || personaPropGroup.children.length > 0)) {
      personaPropGroup.visible = pk !== 'balanced';
      return pk;
    }
    currentPersonaKey = pk;
    while (personaPropGroup.children.length > 0) {
      const child = personaPropGroup.children[0];
      personaPropGroup.remove(child);
      if (disposeSceneObject) disposeSceneObject(child);
    }
    if (pk === 'balanced') {
      personaPropGroup.visible = false;
      return pk;
    }
    personaPropGroup.add(buildPersonaProp(pk));
    personaPropGroup.visible = true;
    return pk;
  }

  function stopDioramaInteraction() {
    if (!inter.active) return;
    inter.active = false;
    inter.phase = 'idle';
    inter.t = 0;
    characterPivot.position.set(0, 0, 0);
    characterPivot.rotation.y = 0;
    playAnimation && playAnimation('Idle');
  }

  function interactWithDiorama(itemId, customDurationSec) {
    const keys = Array.from(placedMap.keys());
    if (keys.length === 0) return false;
    const chosenId = (itemId && placedMap.has(itemId)) ? itemId : keys[Math.floor(Math.random() * keys.length)];
    const rec = placedMap.get(chosenId);
    if (!rec) return false;

    const totalScale = customDurationSec && customDurationSec > 0 ? Number(customDurationSec) / 3.85 : 1.0;
    inter.active = true;
    inter.itemId = chosenId;
    inter.phase = 'approach';
    inter.t = 0;
    inter.approachDur = 0.75 * totalScale;
    inter.interactDur = 2.35 * totalScale;
    inter.returnDur = 0.75 * totalScale;
    inter.targetPos.set(rec.slot[0] * 0.64, 0, rec.slot[2] * 0.64);
    inter.targetYaw = Math.atan2(rec.slot[0], rec.slot[2]);
    playAnimation && playAnimation('Walk');
    triggerEmotionEmote && triggerEmotionEmote('curious');
    return chosenId;
  }

  function updateDiorama(dt, elapsedSec) {
    const tNow = Number(elapsedSec || 0);
    if (personaPropGroup.visible) {
      personaPropGroup.position.y = 0.58 + Math.sin(tNow * 2.2) * 0.045;
      personaPropGroup.rotation.y = tNow * 1.1;
    }

    // Gentle ambient idle animation on placed furniture
    placedMap.forEach(({ obj }, id) => {
      const parts = obj.userData.parts || {};
      if (id === 'starlight_lamp' && parts.star) {
        parts.star.rotation.y = tNow * 0.9;
        if (parts.halo) parts.halo.rotation.z = tNow * 0.7;
      } else if (id === 'espresso_station' && parts.steam) {
        parts.steam.position.y = 0.34 + ((tNow * 0.14) % 0.09);
      } else if (id === 'cozy_hammock' && parts.sling) {
        parts.sling.rotation.z = Math.sin(tNow * 1.3) * 0.04;
      } else if (id === 'fishing_pond' && parts.koi) {
        parts.koi.position.y = 0.055 + Math.max(0, Math.sin(tNow * 1.8)) * 0.03;
      } else if (id === 'record_player') {
        if (parts.platter) parts.platter.rotation.y = tNow * 2.1;
        if (parts.halo) {
          parts.halo.position.y = 0.19 + Math.sin(tNow * 2.4) * 0.018;
          parts.halo.rotation.z = tNow * 0.9;
        }
      } else if (id === 'kotatsu_table' && parts.warmMat) {
        parts.warmMat.emissiveIntensity = 0.62 + Math.sin(tNow * 2.2) * 0.18;
      } else if (id === 'terrarium_dome' && parts.fireflies) {
        parts.fireflies.rotation.y = tNow * 1.25;
        parts.fireflies.position.y = 0.155 + Math.sin(tNow * 2.0) * 0.015;
      } else if (id === 'moonlight_gazebo') {
        if (parts.moon) {
          parts.moon.position.y = 0.24 + Math.sin(tNow * 1.8) * 0.022;
          parts.moon.rotation.y = tNow * 0.75;
        }
        if (parts.sparkles) {
          parts.sparkles.rotation.y = -tNow * 1.1;
        }
      }
    });

    if (!inter.active) return;
    inter.t += dt;

    if (inter.phase === 'approach') {
      const k = Math.min(1, inter.t / Math.max(0.05, inter.approachDur));
      characterPivot.position.lerpVectors(ORIGIN_VEC, inter.targetPos, k);
      characterPivot.rotation.y = inter.targetYaw * k;
      if (k >= 1) {
        inter.phase = 'interact';
        inter.t = 0;
        const animMap = {
          cozy_hammock: 'Sleepy',
          plush_cushion: 'Sit',
          espresso_station: 'HappySpin',
          corner_telescope: 'Curious',
          watering_planter: 'Wave',
          starlight_lamp: 'Love',
          mini_study_desk: 'Sit',
          fishing_pond: 'Curious',
          record_player: 'HappySpin',
          kotatsu_table: 'Sit',
          terrarium_dome: 'Curious',
          moonlight_gazebo: 'Love',
        };
        playAnimation && playAnimation(animMap[inter.itemId] || 'HappySpin');
        triggerEmotionEmote && triggerEmotionEmote('happy');
      }
    } else if (inter.phase === 'interact') {
      const k = Math.min(1, inter.t / Math.max(0.05, inter.interactDur));
      const rec = placedMap.get(inter.itemId);
      if (rec) {
        const parts = rec.obj.userData.parts || {};
        if (inter.itemId === 'cozy_hammock' && parts.sling) {
          parts.sling.rotation.z = Math.sin(k * Math.PI * 4) * 0.18;
        } else if (inter.itemId === 'corner_telescope' && parts.scope) {
          parts.scope.rotation.y = Math.sin(k * Math.PI * 2) * 0.45;
        } else if (inter.itemId === 'watering_planter' && parts.can && parts.bloom) {
          parts.can.rotation.z = 0.55 * Math.sin(k * Math.PI);
          parts.bloom.scale.setScalar(1.0 + 0.45 * Math.sin(k * Math.PI));
        } else if (inter.itemId === 'fishing_pond' && parts.koi) {
          parts.koi.position.y = 0.06 + Math.abs(Math.sin(k * Math.PI * 3)) * 0.15;
        } else if (inter.itemId === 'plush_cushion' && parts.cushion) {
          parts.cushion.scale.y = 1.0 - 0.25 * Math.sin(k * Math.PI);
        } else if (inter.itemId === 'record_player' && parts.platter) {
          parts.platter.rotation.y += dt * 5.0;
        } else if (inter.itemId === 'terrarium_dome' && parts.fireflies) {
          parts.fireflies.rotation.y += dt * 3.0;
        } else if (inter.itemId === 'moonlight_gazebo' && parts.moon) {
          parts.moon.rotation.y += dt * 2.4;
        }
      }
      const headBone = getRigBones && getRigBones()?.head;
      if (addBoneEulerOffset && headBone) {
        addBoneEulerOffset(headBone, Math.sin(k * Math.PI * 3) * 0.12, Math.cos(k * Math.PI * 2) * 0.15, 0);
      }
      if (k >= 1) {
        inter.phase = 'return';
        inter.t = 0;
        playAnimation && playAnimation('Walk');
      }
    } else if (inter.phase === 'return') {
      const k = Math.min(1, inter.t / Math.max(0.05, inter.returnDur));
      characterPivot.position.lerpVectors(inter.targetPos, ORIGIN_VEC, k);
      characterPivot.rotation.y = inter.targetYaw * (1 - k);
      if (k >= 1) {
        const finishedId = inter.itemId;
        inter.active = false;
        inter.phase = 'idle';
        inter.t = 0;
        characterPivot.position.set(0, 0, 0);
        characterPivot.rotation.y = 0;
        interactionCompletedCount += 1;
        playAnimation && playAnimation('Idle');
        if (typeof window.emitPpongSync === 'function') {
          window.emitPpongSync({ type: 'diorama_interaction_done', itemId: finishedId });
        }
      }
    }
  }

  return {
    buildFurniture,
    getCatalogKeys: () => DIORAMA_KEYS.slice(),
    syncDioramaState,
    setPersonalityVisual,
    interactWithDiorama,
    stopDioramaInteraction,
    updateDiorama,
    getDioramaGroup: () => dioramaGroup,
    getCornerSlots: () => CORNER_SLOTS,
    isInteracting: () => Boolean(inter.active),
    getDioramaDiagnostics: () => ({
      placedItems: placedItems.slice(),
      placedCount: placedItems.length,
      activeInteraction: inter.active ? { itemId: inter.itemId, phase: inter.phase } : null,
      personalityVisual: currentPersonaKey,
      interactionCompletedCount,
    }),
  };
}
