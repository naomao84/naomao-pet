/**
 * Ambient Camp Props 3D Catalog — High-Fidelity Clay/Vinyl Sculptures (Round 2)
 * 8 Props x 2 Themes (TREE & PONGPONG), 100% offline Three.js procedural geometry
 * (LatheGeometry, beveled ExtrudeGeometry stars/petals/wings, CatmullRomCurve3
 * TubeGeometry, and offline procedural CanvasTextures) with 4-tier 8-slot layout.
 */

export function createCampPropsSubsystem(ctx) {
  const {
    THREE,
    campPropsGroup,
    disposeSceneObject,
    getActiveTheme,
    applyVariantFinish,
  } = ctx;

  // Wide collision-free 4-tier semicircular sanctuary layout around origin (0,0,0):
  // Guarantees min pairwise spacing >= 0.48 units and min pet clearance >= 0.88 units
  // so up to 8 simultaneously placed 3D props never clip or overlap from front camera.
  const CAMP_PROP_SLOTS = [
    { id: 0, tier: 1, pos: [-0.78, 0.0, 0.56], rotY: 0.42 },
    { id: 1, tier: 1, pos: [0.78, 0.0, 0.56], rotY: -0.42 },
    { id: 2, tier: 2, pos: [1.06, 0.0, 0.14], rotY: -0.56 },
    { id: 3, tier: 2, pos: [-1.06, 0.0, 0.14], rotY: 0.56 },
    { id: 4, tier: 3, pos: [-1.12, 0.0, -0.34], rotY: 0.34 },
    { id: 5, tier: 3, pos: [1.12, 0.0, -0.34], rotY: -0.34 },
    { id: 6, tier: 4, pos: [0.56, 0.0, -0.68], rotY: -0.18 },
    { id: 7, tier: 4, pos: [-0.56, 0.0, -0.68], rotY: 0.18 },
  ];

  const PROP_META = {
    potted_plant:        { tier: 1, scale: 1.04, rarity: 'Common' },
    warm_teacup:         { tier: 1, scale: 1.04, rarity: 'Common' },
    snack_plate:         { tier: 1, scale: 1.04, rarity: 'Uncommon' },
    camp_lantern:        { tier: 2, scale: 1.10, rarity: 'Rare' },
    mini_bonsai:         { tier: 2, scale: 1.10, rarity: 'Uncommon' },
    wooden_windchime:    { tier: 2, scale: 1.08, rarity: 'Uncommon' },
    cherry_blossom_lamp: { tier: 2, scale: 1.10, rarity: 'Rare' },
    music_box:           { tier: 3, scale: 1.14, rarity: 'Epic' },
    star_telescope:      { tier: 3, scale: 1.14, rarity: 'Epic' },
    snowglobe_shrine:    { tier: 3, scale: 1.14, rarity: 'Epic' },
    golden_fountain:     { tier: 4, scale: 1.20, rarity: 'Legendary' },
    aurora_prism_tree:   { tier: 4, scale: 1.18, rarity: 'Legendary' },
  };

  const PAL = {
    // TREE theme palette (warm soft clay forest & radiant gold)
    forest: 0x3b8f59,
    forestDark: 0x2b6d43,
    pine: 0x4ea96b,
    moss: 0x5c9644,
    succulent: 0x76b865,
    succulentLight: 0x9cd17e,
    wood: 0x8d5b34,
    woodDark: 0x693f20,
    woodLight: 0xb9824f,
    wicker: 0xb88452,
    wickerCream: 0xefe3d2,
    terracotta: 0xa66343,
    terracottaDark: 0x82482c,
    gold: 0xffd25a,
    goldDeep: 0xe3a830,
    champagne: 0xffe28f,
    berry: 0xe85656,
    skyBead: 0x5cc4e8,
    amber: 0xf59e0b,
    tea: 0xb45f24,
    // PONGPONG theme palette (soft pastel vinyl unicorn-cat)
    cream: 0xfdfaf6,
    creamWarm: 0xf4ece2,
    coral: 0xf06e60,
    coralLight: 0xf9a49c,
    coralDeep: 0xe25b50,
    tealEye: 0x36b5b0,
    latte: 0xc68553,
    darkInk: 0x2a1d1a,
    cheek: 0xf799a6,
    rainbow: [0xf79bb5, 0xfce08b, 0x9ce8c7, 0x9cd3f7, 0xc9b4f7],
  };

  let activeCampProps = [];
  let animatedEntries = [];
  let placedAssignments = [];
  let lastPropsSig = '';
  const texCache = new Map();
  const sharedGeoCache = new Map();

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

  function resolveTheme(explicitTheme) {
    if (explicitTheme === 'PONGPONG' || explicitTheme === 'ppong') return 'PONGPONG';
    if (explicitTheme === 'TREE' || explicitTheme === 'tree') return 'TREE';
    const cur = typeof getActiveTheme === 'function' ? String(getActiveTheme() || 'ppong') : 'ppong';
    return cur.toLowerCase() === 'tree' ? 'TREE' : 'PONGPONG';
  }

  // Offline procedural CanvasTexture generator (cached & shared across rebuilds)
  function makeCanvasTex(size, drawFn, repeatX = 1, repeatY = 1, cacheKey = '') {
    if (cacheKey && texCache.has(cacheKey)) return texCache.get(cacheKey);
    if (typeof document === 'undefined') return null;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const c = canvas.getContext('2d');
    if (c) drawFn(c, size);
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    if (repeatX !== 1 || repeatY !== 1) {
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(repeatX, repeatY);
    }
    if (cacheKey) {
      tex.userData = tex.userData || {};
      tex.userData.shared = true;
      texCache.set(cacheKey, tex);
    }
    tex.needsUpdate = true;
    return tex;
  }

  function makeWickerTex(baseHex, darkHex, hiHex) {
    return makeCanvasTex(128, (c, s) => {
      c.fillStyle = baseHex;
      c.fillRect(0, 0, s, s);
      const step = 16;
      for (let y = 0; y < s; y += step) {
        for (let x = 0; x < s; x += step) {
          const alt = ((x / step) + (y / step)) % 2 === 0;
          c.fillStyle = alt ? hiHex : darkHex;
          c.fillRect(x + 1, y + 2, step - 2, step - 5);
          c.fillStyle = darkHex;
          c.fillRect(x, y + step - 2, step, 2);
          c.fillRect(x + step - 2, y, 2, step);
        }
      }
    }, 3, 2, `wicker_${baseHex}_${darkHex}_${hiHex}`);
  }

  function makeWoodRingTex() {
    return makeCanvasTex(128, (c, s) => {
      c.fillStyle = '#c99768';
      c.fillRect(0, 0, s, s);
      const cx = s / 2;
      const cy = s / 2;
      for (let r = 56; r >= 6; r -= 7) {
        c.beginPath();
        c.arc(cx, cy, r, 0, Math.PI * 2);
        c.strokeStyle = r % 14 === 0 ? '#9c6638' : '#b27c4c';
        c.lineWidth = 2.6;
        c.stroke();
      }
    }, 1, 1, 'wood_ring');
  }

  function makeWoodBarkTex() {
    return makeCanvasTex(128, (c, s) => {
      c.fillStyle = '#8b5a33';
      c.fillRect(0, 0, s, s);
      for (let x = 0; x < s; x += 8) {
        c.fillStyle = (x % 16 === 0) ? '#734522' : '#9c693e';
        c.fillRect(x, 0, 4, s);
      }
    }, 2, 1, 'wood_bark');
  }

  function makeSucculentPetalTex() {
    return makeCanvasTex(128, (c, s) => {
      const grad = c.createLinearGradient(0, s, 0, 0);
      grad.addColorStop(0.00, '#5a9448');
      grad.addColorStop(0.45, '#82be68');
      grad.addColorStop(0.80, '#b7da87');
      grad.addColorStop(0.92, '#e3a5a1');
      grad.addColorStop(1.00, '#dc7b84');
      c.fillStyle = grad;
      c.fillRect(0, 0, s, s);
    }, 1, 1, 'succulent_petal');
  }

  function makeRainbowGradTex(vertical = true, pastel = true) {
    return makeCanvasTex(128, (c, s) => {
      const grad = vertical
        ? c.createLinearGradient(0, s, 0, 0)
        : c.createLinearGradient(0, 0, s, 0);
      if (pastel) {
        grad.addColorStop(0.00, '#ff9ebb');
        grad.addColorStop(0.25, '#fde68a');
        grad.addColorStop(0.50, '#a7f3d0');
        grad.addColorStop(0.75, '#93c5fd');
        grad.addColorStop(1.00, '#d8b4fe');
      } else {
        grad.addColorStop(0.00, '#f472b6');
        grad.addColorStop(0.25, '#fbbf24');
        grad.addColorStop(0.50, '#34d399');
        grad.addColorStop(0.75, '#38bdf8');
        grad.addColorStop(1.00, '#a78bfa');
      }
      c.fillStyle = grad;
      c.fillRect(0, 0, s, s);
    }, 1, 1, `rainbow_${vertical ? 1 : 0}_${pastel ? 1 : 0}`);
  }

  function makeRadialRainbowTex() {
    return makeCanvasTex(128, (c, s) => {
      const cx = s / 2;
      const grad = c.createRadialGradient(cx, cx, 4, cx, cx, cx);
      grad.addColorStop(0.00, '#ffffff');
      grad.addColorStop(0.22, '#fef08a');
      grad.addColorStop(0.45, '#fbcfe8');
      grad.addColorStop(0.68, '#a5f3fc');
      grad.addColorStop(0.86, '#ddd6fe');
      grad.addColorStop(1.00, '#fde68a');
      c.fillStyle = grad;
      c.fillRect(0, 0, s, s);
    }, 1, 1, 'radial_rainbow');
  }

  function makeSwirlCandyTex() {
    return makeCanvasTex(128, (c, s) => {
      const cx = s / 2;
      c.fillStyle = '#fff5f7';
      c.fillRect(0, 0, s, s);
      const colors = ['#f9a8d4', '#fde68a', '#a7f3d0', '#93c5fd', '#d8b4fe'];
      for (let i = 0; i < 5; i++) {
        c.strokeStyle = colors[i];
        c.lineWidth = 10;
        c.beginPath();
        const a0 = (i / 5) * Math.PI * 2;
        for (let t = 0; t <= 40; t++) {
          const r = (t / 40) * (s * 0.46);
          const a = a0 + t * 0.22;
          const x = cx + Math.cos(a) * r;
          const y = cx + Math.sin(a) * r;
          if (t === 0) c.moveTo(x, y);
          else c.lineTo(x, y);
        }
        c.stroke();
      }
    }, 1, 1, 'swirl_candy');
  }

  function makeSpiralHornTex() {
    return makeCanvasTex(128, (c, s) => {
      const grad = c.createLinearGradient(0, s, 0, 0);
      grad.addColorStop(0.0, '#60a5fa');
      grad.addColorStop(0.28, '#6ee7b7');
      grad.addColorStop(0.56, '#fde047');
      grad.addColorStop(0.82, '#fb923c');
      grad.addColorStop(1.0, '#f472b6');
      c.fillStyle = grad;
      c.fillRect(0, 0, s, s);
      c.strokeStyle = 'rgba(255,255,255,0.48)';
      c.lineWidth = 4.5;
      for (let i = -s; i < s * 2; i += 20) {
        c.beginPath();
        c.moveTo(0, i);
        c.lineTo(s, i - 34);
        c.stroke();
      }
    }, 1, 1, 'spiral_horn');
  }

  function makeBuilderHelpers() {
    const clay = (color, extra = {}) =>
      new THREE.MeshStandardMaterial({ color, roughness: 0.56, metalness: 0.0, ...extra });
    const vinyl = (color, extra = {}) =>
      new THREE.MeshStandardMaterial({ color, roughness: 0.25, metalness: 0.0, ...extra });
    const eye = (color) =>
      new THREE.MeshStandardMaterial({ color, roughness: 0.12, metalness: 0.0 });
    // Radiant studio gold (stays bright golden even without HDR envMap)
    const brass = (color = PAL.gold, extra = {}) =>
      new THREE.MeshStandardMaterial({
        color,
        roughness: 0.24,
        metalness: 0.48,
        emissive: 0x6b4400,
        emissiveIntensity: 0.26,
        ...extra,
      });
    const glow = (color, emColor, intensity = 0.65, opacity = 0.84) =>
      new THREE.MeshStandardMaterial({
        color,
        emissive: emColor,
        emissiveIntensity: intensity,
        roughness: 0.20,
        metalness: 0.0,
        transparent: true,
        opacity,
      });

    const addMesh = (parent, geo, mat, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) => {
      const m = new THREE.Mesh(geo, mat);
      m.position.set(x, y, z);
      if (rx || ry || rz) m.rotation.set(rx, ry, rz);
      parent.add(m);
      return m;
    };

    // True beveled 5-pointed rounded star geometry
    const makeStarGeo = (outerR = 0.032, innerR = 0.015, depth = 0.012) => {
      const shape = new THREE.Shape();
      for (let i = 0; i < 10; i++) {
        const a = (i * Math.PI) / 5 + Math.PI / 2;
        const r = i % 2 === 0 ? outerR : innerR;
        const x = Math.cos(a) * r;
        const y = Math.sin(a) * r;
        if (i === 0) shape.moveTo(x, y);
        else shape.lineTo(x, y);
      }
      shape.closePath();
      const geo = new THREE.ExtrudeGeometry(shape, {
        depth,
        bevelEnabled: true,
        bevelThickness: depth * 0.42,
        bevelSize: outerR * 0.09,
        bevelSegments: 2,
      });
      geo.center();
      return geo;
    };

    const addStar = (parent, x, y, z, r = 0.032, color = PAL.gold, em = 0.34) => {
      const mat = new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: em,
        roughness: 0.24,
        metalness: 0.36,
      });
      return addMesh(parent, makeStarGeo(r, r * 0.48, r * 0.36), mat, x, y, z);
    };

    // Plump pointed teardrop leaf/petal geometry (base at y=0, tip at y=length)
    const makeTeardropPetalGeo = (width = 0.026, length = 0.068, thickness = 0.010) => {
      const s = new THREE.Shape();
      s.moveTo(0, 0);
      s.bezierCurveTo(width * 0.95, length * 0.22, width * 0.72, length * 0.72, 0, length);
      s.bezierCurveTo(-width * 0.72, length * 0.72, -width * 0.95, length * 0.22, 0, 0);
      const geo = new THREE.ExtrudeGeometry(s, {
        depth: thickness,
        bevelEnabled: true,
        bevelThickness: thickness * 0.48,
        bevelSize: width * 0.12,
        bevelSegments: 2,
      });
      // Normalize UVs 0..1 along length so gradient textures map cleanly base->tip
      const pos = geo.attributes.position;
      const uv = geo.attributes.uv;
      for (let i = 0; i < pos.count; i++) {
        const px = pos.getX(i);
        const py = pos.getY(i);
        uv.setXY(i, (px / (width * 2)) + 0.5, Math.min(1, Math.max(0, py / length)));
      }
      uv.needsUpdate = true;
      geo.translate(0, 0, -thickness * 0.5);
      return geo;
    };

    // Sculpted beveled butterfly fairy wing (extends outward along +X from origin)
    const makeButterflyWingGeo = (len = 0.055, wid = 0.034, depth = 0.004) => {
      const s = new THREE.Shape();
      s.moveTo(0, 0);
      s.bezierCurveTo(len * 0.22, wid * 0.95, len * 0.85, wid * 0.92, len, wid * 0.25);
      s.bezierCurveTo(len * 0.98, -wid * 0.22, len * 0.48, -wid * 0.48, 0, -wid * 0.08);
      s.closePath();
      const geo = new THREE.ExtrudeGeometry(s, {
        depth,
        bevelEnabled: true,
        bevelThickness: depth * 0.4,
        bevelSize: depth * 0.4,
        bevelSegments: 2,
      });
      geo.translate(0, 0, -depth * 0.5);
      return geo;
    };

    const makeTube = (parent, pts, radius, mat, tubularSegs = 16, radialSegs = 8) => {
      const curve = new THREE.CatmullRomCurve3(pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)));
      const geo = new THREE.TubeGeometry(curve, tubularSegs, radius, radialSegs, false);
      return addMesh(parent, geo, mat);
    };

    // Sculpted scalloped pine-tree LatheGeometry body
    const makeScallopedPineGeo = (baseR = 0.108, topR = 0.068, height = 0.162, tiers = 3) => {
      const pts = [];
      const steps = 30;
      pts.push(new THREE.Vector2(0.001, 0));
      pts.push(new THREE.Vector2(baseR * 0.86, 0));
      for (let i = 0; i <= steps; i++) {
        const t = i / steps;
        const y = t * height;
        const baseProfile = baseR + (topR - baseR) * t;
        const wave = Math.sin(t * tiers * Math.PI * 2 - Math.PI * 0.5) * 0.012;
        const r = Math.max(0.008, baseProfile + wave);
        pts.push(new THREE.Vector2(r, y));
      }
      pts.push(new THREE.Vector2(topR * 0.78, height));
      return new THREE.LatheGeometry(pts, 20);
    };

    // Sculpted scalloped ruffled pine ring collar
    const addPineRuffleRing = (parent, y, ringR, lobeR, count, mat, pitchDown = 0.22) => {
      for (let i = 0; i < count; i++) {
        const a = (i / count) * Math.PI * 2;
        const lobe = addMesh(parent, new THREE.SphereGeometry(lobeR, 8, 7), mat, Math.cos(a) * ringR, y, Math.sin(a) * ringR);
        lobe.scale.set(1.06, 0.72, 1.06);
        lobe.rotation.set(Math.sin(a) * pitchDown, 0, -Math.cos(a) * pitchDown);
      }
    };

    // Fluffy multi-lobed cumulus foliage/cloud cluster (replaces smooth flat discs)
    const addCumulusPad = (parent, x, y, z, r, mat, altMat = null) => {
      const cg = new THREE.Group();
      cg.position.set(x, y, z);
      const core = addMesh(cg, new THREE.SphereGeometry(r * 0.82, 10, 9), mat, 0, r * 0.12, 0);
      core.scale.set(1.18, 0.72, 0.95);
      const lobes = [
        [-r * 0.68, -r * 0.08, 0.008, 0.62],
        [r * 0.68, -r * 0.08, 0.008, 0.62],
        [-r * 0.34, r * 0.16, r * 0.34, 0.56],
        [r * 0.34, r * 0.16, r * 0.34, 0.56],
        [0, -r * 0.06, -r * 0.42, 0.58],
        [0, r * 0.28, -r * 0.06, 0.52],
      ];
      for (let i = 0; i < lobes.length; i++) {
        const [lx, ly, lz, sc] = lobes[i];
        const m = (altMat && i % 2 === 1) ? altMat : mat;
        const p = addMesh(cg, new THREE.SphereGeometry(r * sc, 9, 8), m, lx, ly, lz);
        p.scale.set(1.12, 0.78, 1.05);
      }
      parent.add(cg);
      return cg;
    };

    // Vertical S-curved rising steam wisps (replaces flat horizontal bars)
    const addSteamWisps = (parent, startY) => {
      const steams = [];
      const steamM = glow(0xffffff, 0xfff8eb, 0.24, 0.36);
      const configs = [
        { x: -0.022, z: 0.006, h: 0.072, phase: 0.0 },
        { x: 0.004, z: -0.008, h: 0.088, phase: 0.35 },
        { x: 0.026, z: 0.008, h: 0.064, phase: 0.68 },
      ];
      for (const cfg of configs) {
        const wg = new THREE.Group();
        wg.position.set(cfg.x, startY, cfg.z);
        const pts = [
          [0, 0, 0],
          [0.010, cfg.h * 0.33, 0.004],
          [-0.011, cfg.h * 0.68, -0.003],
          [0.007, cfg.h, 0.002],
        ];
        makeTube(wg, pts, 0.0042, steamM, 12, 6);
        parent.add(wg);
        steams.push({ mesh: wg, baseY: startY, offset: cfg.phase });
      }
      return steams;
    };

    // High-craft kawaii face (cat with teal eyes+lashes, cat with dark eyes+whiskers, or smiling tree)
    const addCuteFace = (parent, y, z, scale = 0.08, isCat = false, opts = {}) => {
      const darkM = eye(PAL.darkInk);
      const hiM = vinyl(0xffffff);
      const cheekM = eye(PAL.cheek);
      const sp = scale * 0.47;
      const darkCatEyes = Boolean(opts.darkCatEyes);
      const whiskers = Boolean(opts.whiskers);

      for (const s of [-1, 1]) {
        if (isCat && !darkCatEyes) {
          const iris = addMesh(parent, new THREE.SphereGeometry(scale * 0.19, 10, 10), eye(PAL.tealEye), s * sp, y, z);
          iris.scale.set(1.0, 1.08, 0.55);
          const pupil = addMesh(parent, new THREE.SphereGeometry(scale * 0.115, 8, 8), darkM, s * sp, y, z + scale * 0.075);
          pupil.scale.set(1.0, 1.08, 0.55);
          addMesh(parent, new THREE.SphereGeometry(scale * 0.056, 6, 6), hiM, s * sp + scale * 0.05, y + scale * 0.055, z + scale * 0.115);
          addMesh(parent, new THREE.SphereGeometry(scale * 0.028, 6, 6), hiM, s * sp - scale * 0.04, y - scale * 0.05, z + scale * 0.11);
          // Delicate eyelashes
          for (let li = 0; li < 2; li++) {
            addMesh(
              parent,
              new THREE.CapsuleGeometry(scale * 0.014, scale * 0.058, 3, 5),
              darkM,
              s * (sp + scale * (0.14 + li * 0.06)),
              y + scale * (0.14 - li * 0.06),
              z + scale * 0.05,
              0,
              0,
              -s * (0.55 + li * 0.35)
            );
          }
        } else {
          const rEye = isCat ? scale * 0.145 : scale * 0.135;
          const e = addMesh(parent, new THREE.SphereGeometry(rEye, 8, 8), darkM, s * sp, y, z);
          e.scale.set(1.0, 1.08, 0.6);
          addMesh(parent, new THREE.SphereGeometry(scale * 0.048, 6, 6), hiM, s * sp + scale * 0.036, y + scale * 0.045, z + scale * 0.082);
        }
        const ck = addMesh(parent, new THREE.SphereGeometry(scale * 0.135, 8, 6), cheekM, s * (sp + scale * 0.25), y - scale * 0.16, z - scale * 0.02);
        ck.scale.set(1.35, 0.72, 0.45);

        if (whiskers) {
          for (let wi = 0; wi < 2; wi++) {
            addMesh(
              parent,
              new THREE.CapsuleGeometry(scale * 0.014, scale * 0.12, 3, 5),
              darkM,
              s * (sp + scale * 0.46),
              y - scale * (0.04 + wi * 0.12),
              z - scale * 0.04,
              0,
              s * 0.25,
              Math.PI / 2 + s * (wi === 0 ? -0.14 : 0.12)
            );
          }
        }
      }

      if (isCat) {
        const nose = addMesh(parent, new THREE.SphereGeometry(scale * 0.065, 8, 6), eye(PAL.coralDeep), 0, y - scale * 0.09, z + scale * 0.088);
        nose.scale.set(1.25, 0.85, 0.7);
        for (const s of [-1, 1]) {
          addMesh(
            parent,
            new THREE.TorusGeometry(scale * 0.075, scale * 0.022, 6, 8, Math.PI),
            darkM,
            s * scale * 0.072,
            y - scale * 0.18,
            z + scale * 0.068,
            0,
            0,
            Math.PI
          );
        }
      } else {
        const smile = addMesh(
          parent,
          new THREE.TorusGeometry(scale * 0.115, scale * 0.026, 6, 10, Math.PI),
          darkM,
          0,
          y - scale * 0.09,
          z + scale * 0.048,
          0,
          0,
          Math.PI
        );
        smile.scale.set(1.0, 0.78, 1.0);
      }
    };

    // Smooth spiral rainbow unicorn horn with procedural gradient texture
    const addRainbowHorn = (parent, x, y, z, scale = 1.0, rx = 0.12) => {
      const hg = new THREE.Group();
      hg.position.set(x, y, z);
      hg.rotation.x = rx;
      const hornTex = makeSpiralHornTex();
      const hornMat = vinyl(0xffffff, { map: hornTex, roughness: 0.24 });
      const pts = [];
      for (let i = 0; i <= 14; i++) {
        const t = i / 14;
        const r = Math.max(0.002, (1 - t) * 0.025 * scale + Math.sin(t * Math.PI * 8) * 0.0025 * scale);
        pts.push(new THREE.Vector2(r, t * 0.088 * scale));
      }
      addMesh(hg, new THREE.LatheGeometry(pts, 14), hornMat);
      parent.add(hg);
      return hg;
    };

    const addCatEars = (parent, y, z, spreadX, earScale = 1.0, outerCol = PAL.cream, innerCol = PAL.coralLight) => {
      const oMat = vinyl(outerCol);
      const iMat = vinyl(innerCol);
      for (const s of [-1, 1]) {
        const ear = addMesh(parent, new THREE.ConeGeometry(0.035 * earScale, 0.068 * earScale, 10), oMat, s * spreadX, y, z, 0, 0, -s * 0.24);
        ear.scale.set(1.0, 1.0, 0.68);
        const inn = addMesh(parent, new THREE.ConeGeometry(0.021 * earScale, 0.044 * earScale, 8), iMat, s * spreadX * 0.98, y - 0.004 * earScale, z + 0.014 * earScale, 0, 0, -s * 0.24);
        inn.scale.set(1.0, 1.0, 0.55);
      }
    };

    const addCloudRing = (parent, y, ringR, puffR, count, mat) => {
      for (let i = 0; i < count; i++) {
        const a = (i / count) * Math.PI * 2;
        const puff = addMesh(parent, new THREE.SphereGeometry(puffR, 10, 8), mat, Math.cos(a) * ringR, y, Math.sin(a) * ringR);
        puff.scale.set(1.12, 0.72, 1.12);
      }
    };

    return {
      clay, vinyl, eye, brass, glow,
      addMesh, makeStarGeo, addStar, makeTeardropPetalGeo, makeButterflyWingGeo,
      makeTube, makeScallopedPineGeo, addPineRuffleRing, addCumulusPad, addSteamWisps,
      addCuteFace, addRainbowHorn, addCatEars, addCloudRing,
    };
  }

  // =========================================================================
  // 1. potted_plant (미니 화분)
  // =========================================================================
  function buildPottedPlant(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    if (theme === 'TREE') {
      // Thicker rounded terracotta saucer base
      h.addMesh(g, new THREE.CylinderGeometry(0.098, 0.088, 0.034, 18), h.clay(PAL.terracotta), 0, 0.017, 0);
      h.addMesh(g, new THREE.TorusGeometry(0.096, 0.010, 8, 18), h.clay(PAL.terracottaDark), 0, 0.026, 0, Math.PI / 2, 0, 0);
      // Taller, gently tapered 3-tier scalloped pine-tree pot
      const pineMat = h.clay(PAL.forest);
      const pineHiMat = h.clay(PAL.pine);
      h.addMesh(g, h.makeScallopedPineGeo(0.108, 0.068, 0.172, 3), pineMat, 0, 0.030, 0);
      h.addPineRuffleRing(g, 0.056, 0.094, 0.023, 10, pineMat, 0.18);
      h.addPineRuffleRing(g, 0.106, 0.082, 0.020, 10, pineHiMat, 0.18);
      h.addPineRuffleRing(g, 0.156, 0.068, 0.018, 9, pineMat, 0.15);
      // Cleanly proud cute smiling face on smooth frontal middle tier (zero clipping)
      const facePad = h.addMesh(g, new THREE.SphereGeometry(0.044, 12, 10), pineHiMat, 0, 0.106, 0.072);
      facePad.scale.set(1.15, 0.85, 0.62);
      h.addCuteFace(g, 0.106, 0.104, 0.064, false);
      // Colorful round ornament beads tucked around tiers
      const beads = [
        [-0.082, 0.062, 0.066, PAL.berry],
        [0.082, 0.062, 0.064, PAL.gold],
        [-0.062, 0.146, 0.056, PAL.gold],
        [0.064, 0.146, 0.054, PAL.berry],
        [0.0, 0.058, 0.106, PAL.skyBead],
        [-0.088, 0.108, 0.035, PAL.skyBead],
        [0.088, 0.108, 0.035, PAL.berry],
      ];
      for (const [bx, by, bz, col] of beads) {
        h.addMesh(g, new THREE.SphereGeometry(0.0115, 8, 8), h.vinyl(col), bx, by, bz);
      }
      // Open 3-ring succulent rosette of pointed rosy-tipped teardrop petals
      const crown = new THREE.Group();
      crown.position.set(0, 0.194, 0);
      const sucTex = makeSucculentPetalTex();
      const petalM = h.clay(0xffffff, { map: sucTex, roughness: 0.46 });
      const petalRings = [
        { count: 8, tilt: 0.96, r: 0.022, y: 0.002, w: 0.026, len: 0.074, th: 0.012, phase: 0.0 },
        { count: 6, tilt: 0.56, r: 0.014, y: 0.010, w: 0.023, len: 0.068, th: 0.011, phase: 0.42 },
        { count: 5, tilt: 0.24, r: 0.006, y: 0.016, w: 0.019, len: 0.056, th: 0.010, phase: 0.2 },
      ];
      for (const ring of petalRings) {
        const pGeo = h.makeTeardropPetalGeo(ring.w, ring.len, ring.th);
        for (let i = 0; i < ring.count; i++) {
          const a = (i / ring.count) * Math.PI * 2 + ring.phase;
          const holder = new THREE.Group();
          holder.position.set(Math.cos(a) * ring.r, ring.y, Math.sin(a) * ring.r);
          holder.rotation.y = -a + Math.PI / 2;
          const leaf = h.addMesh(holder, pGeo, petalM, 0, 0, 0, ring.tilt, 0, 0);
          leaf.rotation.x = ring.tilt;
          crown.add(holder);
        }
      }
      g.add(crown);
      refs.swayTop = crown;
    } else {
      // Chubby white cat-head pot resting on puffy white cloud paws
      const creamM = h.vinyl(PAL.cream);
      const cloudM = h.clay(PAL.cream);
      h.addCloudRing(g, 0.024, 0.080, 0.032, 6, cloudM);
      for (const s of [-1, 1]) {
        const paw = h.addMesh(g, new THREE.SphereGeometry(0.038, 10, 8), cloudM, s * 0.082, 0.028, 0.058);
        paw.scale.set(1.18, 0.72, 1.12);
      }
      const body = h.addMesh(g, new THREE.SphereGeometry(0.106, 18, 16), creamM, 0, 0.104, 0);
      body.scale.set(1.12, 0.88, 0.96);
      h.addCatEars(g, 0.186, 0.004, 0.072, 1.06);
      // Raised true mid-face position with teal eyes & eyelashes
      h.addCuteFace(g, 0.112, 0.098, 0.078, true);
      h.addRainbowHorn(g, 0, 0.158, 0.066, 0.98, 0.14);
      // 1 slender upright green stem branching Y-style into 3 upward-angled pastel teardrop leaves
      const sprout = new THREE.Group();
      sprout.position.set(0, 0.178, -0.008);
      const stemM = h.clay(0x74c69d);
      const rainbowLeafTex = makeRainbowGradTex(false, true);
      const leafM = h.vinyl(0xffffff, { map: rainbowLeafTex, roughness: 0.30 });
      // Central upright main stem
      h.makeTube(sprout, [[0, 0, 0], [0.003, 0.048, 0], [0.002, 0.082, 0]], 0.0068, stemM, 8, 6);
      // Y-branch stems
      h.makeTube(sprout, [[0.002, 0.058, 0], [-0.024, 0.082, 0.005]], 0.0052, stemM, 6, 6);
      h.makeTube(sprout, [[0.002, 0.062, 0], [0.026, 0.088, -0.004]], 0.0052, stemM, 6, 6);
      h.makeTube(sprout, [[0.002, 0.080, 0], [0.012, 0.105, -0.006]], 0.0048, stemM, 6, 6);
      // 3 upward-pitched pointed teardrop rainbow leaves
      const leafGeo = h.makeTeardropPetalGeo(0.032, 0.082, 0.008);
      const leafSpecs = [
        { pos: [-0.022, 0.078, 0.006], rot: [0.16, 0.25, 0.96] },   // left leaf angled upward-left
        { pos: [0.024, 0.084, -0.004], rot: [0.12, -0.22, -0.92] }, // right leaf angled upward-right
        { pos: [0.008, 0.098, -0.008], rot: [-0.15, 0.10, -0.34] }, // top center-right leaf reaching up
      ];
      for (const ls of leafSpecs) {
        h.addMesh(sprout, leafGeo, leafM, ls.pos[0], ls.pos[1], ls.pos[2], ls.rot[0], ls.rot[1], ls.rot[2]);
      }
      g.add(sprout);
      refs.swayTop = sprout;
    }
    return { g, refs };
  }

  // =========================================================================
  // 2. warm_teacup (따스한 찻잔)
  // =========================================================================
  function buildWarmTeacup(theme, h) {
    const g = new THREE.Group();
    const refs = { steams: [] };
    if (theme === 'TREE') {
      // Rustic wood-slice coaster with concentric rings + dark bark rim
      const woodTex = makeWoodRingTex();
      h.addMesh(g, new THREE.CylinderGeometry(0.142, 0.148, 0.026, 20), h.clay(PAL.woodDark), 0, 0.013, 0);
      h.addMesh(g, new THREE.CylinderGeometry(0.130, 0.130, 0.028, 20), h.clay(0xffffff, { map: woodTex }), 0, 0.014, 0);
      // Deeper, rounder chubby 3-tier pine-tree mug (~1:1 aspect)
      const pineM = h.clay(PAL.forest);
      const pineHi = h.clay(PAL.pine);
      h.addMesh(g, h.makeScallopedPineGeo(0.096, 0.098, 0.144, 3), pineM, 0, 0.026, 0);
      h.addPineRuffleRing(g, 0.056, 0.088, 0.019, 10, pineM, 0.15);
      h.addPineRuffleRing(g, 0.104, 0.089, 0.018, 10, pineHi, 0.15);
      h.addPineRuffleRing(g, 0.146, 0.090, 0.016, 10, pineM, 0.12);
      h.addMesh(g, new THREE.TorusGeometry(0.092, 0.011, 8, 20), pineHi, 0, 0.168, 0, Math.PI / 2, 0, 0);
      // Raised glossy warm-amber tea surface right near rim
      h.addMesh(g, new THREE.CircleGeometry(0.086, 18), h.vinyl(PAL.tea, { roughness: 0.12 }), 0, 0.164, 0, -Math.PI / 2, 0, 0);
      // Outward-sweeping C-handle + bold 5-pt gold star on outer apex
      h.makeTube(g, [[0.088, 0.144, 0], [0.146, 0.134, 0], [0.148, 0.078, 0], [0.086, 0.062, 0]], 0.013, pineM, 14, 8);
      h.addStar(g, 0.154, 0.134, 0.010, 0.032, PAL.gold, 0.36);
      // Ornament beads
      const dots = [
        [-0.058, 0.086, 0.084, PAL.gold],
        [0.018, 0.122, 0.096, PAL.berry],
        [0.068, 0.076, 0.074, PAL.gold],
        [-0.024, 0.058, 0.098, PAL.berry],
        [-0.072, 0.126, 0.068, PAL.skyBead],
      ];
      for (const [dx, dy, dz, col] of dots) {
        h.addMesh(g, new THREE.SphereGeometry(0.0095, 6, 6), h.vinyl(col), dx, dy, dz);
      }
      refs.steams = h.addSteamWisps(g, 0.172);
    } else {
      // Puffy 8-puff white cloud saucer
      const cloudM = h.clay(PAL.cream);
      h.addCloudRing(g, 0.022, 0.106, 0.042, 8, cloudM);
      h.addMesh(g, new THREE.CylinderGeometry(0.10, 0.095, 0.024, 16), cloudM, 0, 0.022, 0);
      // Chubby rounded-belly two-tone cat mug (lower ~38% coral-salmon + dots, upper cream)
      const lowerPts = [
        new THREE.Vector2(0.001, 0),
        new THREE.Vector2(0.066, 0),
        new THREE.Vector2(0.092, 0.024),
        new THREE.Vector2(0.102, 0.056),
      ];
      h.addMesh(g, new THREE.LatheGeometry(lowerPts, 20), h.vinyl(PAL.coral), 0, 0.030, 0);
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2 + 0.35;
        h.addMesh(g, new THREE.SphereGeometry(0.0095, 7, 7), h.vinyl(PAL.cream), Math.cos(a) * 0.094, 0.060, Math.sin(a) * 0.094);
      }
      const upperPts = [
        new THREE.Vector2(0.102, 0.054),
        new THREE.Vector2(0.103, 0.092),
        new THREE.Vector2(0.098, 0.122),
        new THREE.Vector2(0.092, 0.138),
      ];
      h.addMesh(g, new THREE.LatheGeometry(upperPts, 20), h.vinyl(PAL.cream), 0, 0.030, 0);
      h.addMesh(g, new THREE.TorusGeometry(0.090, 0.0085, 8, 20), h.vinyl(PAL.cream), 0, 0.168, 0, Math.PI / 2, 0, 0);
      // Raised glossy caramel-latte tea surface
      h.addMesh(g, new THREE.CircleGeometry(0.086, 18), h.vinyl(PAL.latte, { roughness: 0.14 }), 0, 0.163, 0, -Math.PI / 2, 0, 0);
      h.addCatEars(g, 0.180, 0.026, 0.062, 0.80);
      // Cute dark glossy eyes + delicate whiskers + coral nose + 'w' mouth
      h.addCuteFace(g, 0.118, 0.098, 0.066, true, { darkCatEyes: true, whiskers: true });
      // Smooth semicircular C-curve 3-stripe rainbow handle
      for (let i = 0; i < 3; i++) {
        const rad = 0.044 + i * 0.011;
        const pts = [];
        for (let k = 0; k <= 10; k++) {
          const ang = Math.PI * 0.44 - (k / 10) * Math.PI * 0.88;
          pts.push([0.092 + Math.cos(ang) * rad, 0.108 + Math.sin(ang) * rad, 0]);
        }
        h.makeTube(g, pts, 0.0068, h.vinyl(PAL.rainbow[i]), 14, 7);
      }
      refs.steams = h.addSteamWisps(g, 0.172);
    }
    return { g, refs };
  }

  // =========================================================================
  // 3. snack_plate (간식 바구니)
  // =========================================================================
  function buildSnackPlate(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const isTree = theme === 'TREE';
    const wickerTex = isTree
      ? makeWickerTex('#b8814a', '#7f4f24', '#d4a36e')
      : makeWickerTex('#f2e8da', '#d7c8b6', '#ffffff');
    const basketMat = h.clay(0xffffff, { map: wickerTex, roughness: 0.72 });

    // Rounded bulging woven basket body (LatheGeometry)
    const bPts = [
      new THREE.Vector2(0.001, 0),
      new THREE.Vector2(0.086, 0),
      new THREE.Vector2(0.118, 0.032),
      new THREE.Vector2(0.132, 0.072),
      new THREE.Vector2(0.128, 0.108),
      new THREE.Vector2(0.112, 0.108),
    ];
    const body = h.addMesh(g, new THREE.LatheGeometry(bPts, 20), basketMat, 0, 0, 0);
    body.scale.set(1.08, 1.0, 0.94);

    // Smooth woven braided torus rim lip (no chunky bead spheres)
    const rim = h.addMesh(g, new THREE.TorusGeometry(0.128, 0.015, 10, 26), basketMat, 0, 0.108, 0, Math.PI / 2, 0, 0);
    rim.scale.set(1.06, 0.94, 0.92);
    // Inner filler mound so basket looks brimming full
    h.addMesh(g, new THREE.CylinderGeometry(0.112, 0.10, 0.028, 16), h.clay(isTree ? PAL.woodLight : PAL.creamWarm), 0, 0.095, 0);

    if (isTree) {
      // Braided arched brown handle
      h.makeTube(
        g,
        [[-0.134, 0.108, 0], [-0.120, 0.220, 0], [0, 0.274, 0], [0.120, 0.220, 0], [0.134, 0.108, 0]],
        0.0145,
        basketMat,
        22,
        8
      );
      // Pine garland across front rim + bright 5-pt gold star badge
      const badge = new THREE.Group();
      badge.position.set(0, 0.084, 0.120);
      for (let i = -4; i <= 4; i++) {
        h.addMesh(badge, new THREE.ConeGeometry(0.013, 0.044, 6), h.clay(i % 2 === 0 ? PAL.forest : PAL.pine), i * 0.024, 0.018 - Math.abs(i) * 0.0035, -Math.abs(i) * 0.006, 0.22, 0, i * 0.32);
      }
      h.addStar(badge, 0, -0.014, 0.016, 0.028, PAL.gold, 0.36);
      g.add(badge);
      refs.swayTop = badge;

      // Packed rustic treats: 2 iced star cookies, 2 iced pine-tree cookies, 2 glossy acorns
      const cookieM = h.clay(0xdfa25e);
      const creamIceM = h.vinyl(0xfef7e6);
      const greenIceM = h.clay(0x75b25b);
      const starPositions = [
        [-0.048, 0.156, 0.010, -0.22, 0.18, 0.24],
        [-0.012, 0.132, 0.042, -0.35, -0.10, -0.18],
      ];
      for (const [sx, sy, sz, rx, ry, rz] of starPositions) {
        const sc = new THREE.Group();
        sc.position.set(sx, sy, sz);
        sc.rotation.set(rx, ry, rz);
        h.addMesh(sc, h.makeStarGeo(0.044, 0.022, 0.013), cookieM);
        h.addMesh(sc, h.makeStarGeo(0.036, 0.018, 0.006), creamIceM, 0, 0, 0.006);
        h.addMesh(sc, new THREE.SphereGeometry(0.005, 5, 5), h.vinyl(PAL.berry), -0.010, 0.008, 0.011);
        h.addMesh(sc, new THREE.SphereGeometry(0.005, 5, 5), h.vinyl(PAL.forest), 0.011, -0.006, 0.011);
        g.add(sc);
      }
      const treePositions = [
        [0.052, 0.114, 0.006, -0.18, -0.12, -0.22],
        [0.016, 0.122, -0.032, -0.12, 0.15, 0.10],
      ];
      for (const [tx, ty, tz, rx, ry, rz] of treePositions) {
        const tc = new THREE.Group();
        tc.position.set(tx, ty, tz);
        tc.rotation.set(rx, ry, rz);
        const bodyT = h.addMesh(tc, h.makeScallopedPineGeo(0.038, 0.008, 0.090, 3), greenIceM);
        bodyT.scale.set(1.0, 1.0, 0.34);
        h.addMesh(tc, new THREE.SphereGeometry(0.0055, 5, 5), h.vinyl(PAL.berry), -0.012, 0.036, 0.014);
        h.addMesh(tc, new THREE.SphereGeometry(0.0055, 5, 5), h.vinyl(PAL.gold), 0.012, 0.054, 0.012);
        g.add(tc);
      }
      for (const [ax, ay, az, rz] of [[0.034, 0.130, 0.046, 0.25], [-0.078, 0.128, 0.022, -0.32]]) {
        const ac = new THREE.Group();
        ac.position.set(ax, ay, az);
        ac.rotation.z = rz;
        h.addMesh(ac, new THREE.SphereGeometry(0.024, 9, 8), h.vinyl(0x8d5228, { roughness: 0.22 }), 0, 0, 0);
        h.addMesh(ac, new THREE.SphereGeometry(0.027, 10, 6, 0, Math.PI * 2, 0, Math.PI * 0.48), h.clay(PAL.woodDark), 0, 0.009, 0);
        h.addMesh(ac, new THREE.CylinderGeometry(0.004, 0.004, 0.018, 5), h.clay(PAL.woodDark), 0, 0.036, 0);
        g.add(ac);
      }
    } else {
      // Pastel rainbow arch handle
      const rbTex = makeRainbowGradTex(false, true);
      h.makeTube(
        g,
        [[-0.134, 0.108, 0], [-0.120, 0.220, 0], [0, 0.274, 0], [0.120, 0.220, 0], [0.134, 0.108, 0]],
        0.015,
        h.vinyl(0xffffff, { map: rbTex }),
        22,
        8
      );
      // Big pastel bow ribbon on upper-right of handle
      const bow = new THREE.Group();
      bow.position.set(0.078, 0.246, 0.022);
      bow.rotation.z = -0.52;
      const bowM = h.vinyl(PAL.coralLight);
      for (const s of [-1, 1]) {
        const loop = h.addMesh(bow, new THREE.SphereGeometry(0.034, 9, 8), bowM, s * 0.028, 0.004, 0);
        loop.scale.set(1.22, 0.74, 0.42);
        h.addMesh(bow, new THREE.BoxGeometry(0.016, 0.044, 0.008), h.vinyl(PAL.rainbow[s > 0 ? 1 : 2]), s * 0.016, -0.026, 0, 0, 0, -s * 0.35);
      }
      h.addMesh(bow, new THREE.SphereGeometry(0.014, 8, 8), h.vinyl(PAL.rainbow[1]), 0, 0, 0.008);
      g.add(bow);
      refs.swayTop = bow;

      // 2 Tabby Cat-Face Cookies (with 3 forehead tabby stripes, ears, cute eyes & nose)
      const catCookieM = h.clay(0xe5a86b);
      const tabbyM = h.clay(0x7c4a21);
      for (const [cx, cy, cz, rz] of [[-0.056, 0.140, 0.028, 0.18], [-0.022, 0.168, -0.018, -0.14]]) {
        const ck = new THREE.Group();
        ck.position.set(cx, cy, cz);
        ck.rotation.set(-0.20, 0, rz);
        const disc = h.addMesh(ck, new THREE.CylinderGeometry(0.036, 0.036, 0.014, 14), catCookieM, 0, 0, 0, Math.PI / 2, 0, 0);
        disc.scale.set(1.12, 1.0, 0.92);
        for (const s of [-1, 1]) {
          h.addMesh(ck, new THREE.ConeGeometry(0.014, 0.028, 6), catCookieM, s * 0.024, 0.033, 0, 0, 0, -s * 0.25);
          h.addMesh(ck, new THREE.SphereGeometry(0.0052, 6, 6), h.eye(PAL.darkInk), s * 0.013, 0.003, 0.009);
        }
        // 3 tabby forehead stripes
        for (let ti = -1; ti <= 1; ti++) {
          h.addMesh(ck, new THREE.BoxGeometry(0.004, 0.013, 0.004), tabbyM, ti * 0.009, 0.020, 0.008);
        }
        h.addMesh(ck, new THREE.SphereGeometry(0.004, 5, 5), h.eye(PAL.coralDeep), 0, -0.004, 0.009);
        g.add(ck);
      }

      // 3 Vibrant Pastel Swirled Lollipops/Candies (using offline swirl CanvasTexture)
      const swirlTex = makeSwirlCandyTex();
      const swirlM = h.vinyl(0xffffff, { map: swirlTex, roughness: 0.22 });
      const swirlSpecs = [
        [0.016, 0.136, 0.044, -0.25, 0.10, -0.20, 0.028],
        [0.056, 0.134, 0.024, -0.18, -0.20, 0.25, 0.025],
        [-0.008, 0.126, 0.062, -0.35, 0.0, 0.12, 0.022],
      ];
      for (const [lx, ly, lz, rx, ry, rz, lr] of swirlSpecs) {
        const lp = new THREE.Group();
        lp.position.set(lx, ly, lz);
        lp.rotation.set(rx, ry, rz);
        h.addMesh(lp, new THREE.CylinderGeometry(lr, lr, 0.012, 16), swirlM, 0, 0, 0, Math.PI / 2, 0, 0);
        h.addMesh(lp, new THREE.CylinderGeometry(0.0035, 0.0035, 0.036, 6), h.vinyl(PAL.cream), 0, -lr - 0.012, 0);
        g.add(lp);
      }

      // Smiling white cloud cookies/meringues on upper-right
      const cloudCookie = new THREE.Group();
      cloudCookie.position.set(0.058, 0.162, -0.012);
      h.addCloudRing(cloudCookie, 0, 0.018, 0.022, 5, h.vinyl(PAL.cream));
      h.addMesh(cloudCookie, new THREE.SphereGeometry(0.024, 10, 8), h.vinyl(PAL.cream), 0, 0.004, 0.006);
      for (const s of [-1, 1]) {
        h.addMesh(cloudCookie, new THREE.TorusGeometry(0.006, 0.002, 5, 8, Math.PI), h.eye(PAL.darkInk), s * 0.012, 0.004, 0.028);
        h.addMesh(cloudCookie, new THREE.SphereGeometry(0.0045, 5, 5), h.eye(PAL.cheek), s * 0.020, -0.002, 0.024);
      }
      g.add(cloudCookie);
    }
    return { g, refs };
  }

  // =========================================================================
  // 4. camp_lantern (캠핑 랜턴)
  // =========================================================================
  function buildCampLantern(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    if (theme === 'TREE') {
      // Flared tree-stump wooden base with bark grain & 6 smooth flaring root ridges
      const barkTex = makeWoodBarkTex();
      const stumpM = h.clay(0xffffff, { map: barkTex, roughness: 0.70 });
      const stumpPts = [
        new THREE.Vector2(0.001, 0),
        new THREE.Vector2(0.118, 0),
        new THREE.Vector2(0.104, 0.022),
        new THREE.Vector2(0.088, 0.060),
        new THREE.Vector2(0.095, 0.070),
      ];
      h.addMesh(g, new THREE.LatheGeometry(stumpPts, 18), stumpM, 0, 0, 0);
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        const c = Math.cos(a), s = Math.sin(a);
        h.makeTube(g, [[c * 0.072, 0.056, s * 0.072], [c * 0.098, 0.026, s * 0.098], [c * 0.122, 0.009, s * 0.122]], 0.014, h.clay(PAL.woodDark), 8, 6);
      }
      h.addMesh(g, new THREE.TorusGeometry(0.084, 0.012, 8, 18), h.clay(PAL.forest), 0, 0.072, 0, Math.PI / 2, 0, 0);
      // Warm glowing glass chamber + floating bright 5-pt star
      const glassMat = h.glow(0xfef9c3, PAL.amber, 0.62, 0.52);
      const chamber = h.addMesh(g, new THREE.SphereGeometry(0.078, 16, 14), glassMat, 0, 0.148, 0);
      chamber.scale.set(1.0, 1.12, 1.0);
      refs.glowMat = glassMat;
      refs.floatCore = h.addStar(g, 0, 0.148, 0, 0.038, 0xfef08a, 0.98);
      // 4 curved organic green ribs
      const ribM = h.clay(PAL.forest);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
        const c = Math.cos(a), s = Math.sin(a);
        h.makeTube(g, [[c * 0.078, 0.072, s * 0.078], [c * 0.096, 0.148, s * 0.096], [c * 0.078, 0.222, s * 0.078]], 0.0115, ribM, 12, 7);
      }
      // 3 distinct stacked ruffled scalloped pine-tree roof tiers + 10 ornament beads + 5-pt gold star
      const pineM = h.clay(PAL.forest);
      const pineHi = h.clay(PAL.pine);
      h.addMesh(g, h.makeScallopedPineGeo(0.126, 0.012, 0.152, 3), pineM, 0, 0.214, 0);
      h.addPineRuffleRing(g, 0.224, 0.112, 0.023, 10, pineM, 0.28);
      h.addPineRuffleRing(g, 0.270, 0.084, 0.020, 9, pineHi, 0.25);
      h.addPineRuffleRing(g, 0.312, 0.054, 0.016, 8, pineM, 0.22);
      const ornColors = [PAL.berry, PAL.gold, PAL.skyBead];
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        h.addMesh(g, new THREE.SphereGeometry(0.010, 6, 6), h.vinyl(ornColors[i % 3]), Math.cos(a) * 0.098, 0.244, Math.sin(a) * 0.098);
      }
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2 + 0.4;
        h.addMesh(g, new THREE.SphereGeometry(0.009, 6, 6), h.vinyl(ornColors[(i + 1) % 3]), Math.cos(a) * 0.068, 0.292, Math.sin(a) * 0.068);
      }
      h.addStar(g, 0, 0.376, 0, 0.034, PAL.gold, 0.48);
    } else {
      // Puffy white cloud base + coral collar with crisp white polka dots
      h.addCloudRing(g, 0.022, 0.080, 0.036, 7, h.clay(PAL.cream));
      h.addMesh(g, new THREE.CylinderGeometry(0.084, 0.096, 0.038, 18), h.vinyl(PAL.coral), 0, 0.056, 0);
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        h.addMesh(g, new THREE.SphereGeometry(0.009, 6, 6), h.vinyl(PAL.cream), Math.cos(a) * 0.091, 0.056, Math.sin(a) * 0.091);
      }
      // Warm peach-amber glowing glass chamber + inner warm aura + floating white cloud + 4 gold sparkles
      const glassMat = h.glow(0xffdfb8, 0xff9f45, 0.68, 0.48);
      const chamber = h.addMesh(g, new THREE.SphereGeometry(0.078, 16, 14), glassMat, 0, 0.148, 0);
      chamber.scale.set(1.0, 1.12, 1.0);
      h.addMesh(g, new THREE.SphereGeometry(0.062, 12, 10), h.glow(0xffc985, 0xffaa44, 0.85, 0.34), 0, 0.146, 0);
      refs.glowMat = glassMat;
      const coreCloud = new THREE.Group();
      coreCloud.position.set(0, 0.142, 0);
      h.addCloudRing(coreCloud, 0, 0.019, 0.022, 5, h.glow(0xffffff, 0xfef3c7, 0.90, 0.96));
      h.addMesh(coreCloud, new THREE.SphereGeometry(0.022, 10, 8), h.glow(0xffffff, 0xfef3c7, 0.95, 0.98), 0, 0.006, 0);
      const sparkles = [
        [0.032, 0.034, 0.018],
        [-0.034, 0.026, 0.022],
        [0.026, -0.028, 0.024],
        [-0.024, 0.042, -0.012],
      ];
      for (const [sx, sy, sz] of sparkles) {
        h.addStar(coreCloud, sx, sy, sz, 0.010, 0xfef08a, 1.0);
      }
      g.add(coreCloud);
      refs.floatCore = coreCloud;
      // 4 slightly thicker curved coral frame ribs (+15%)
      const ribM = h.vinyl(PAL.coral);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
        const c = Math.cos(a), s = Math.sin(a);
        h.makeTube(g, [[c * 0.078, 0.074, s * 0.078], [c * 0.098, 0.148, s * 0.098], [c * 0.080, 0.222, s * 0.080]], 0.0128, ribM, 12, 7);
      }
      // White dome roof + slightly wider cat ears + pastel mane curls + tall spiral rainbow horn
      h.addMesh(g, new THREE.TorusGeometry(0.088, 0.014, 8, 18), h.vinyl(PAL.cream), 0, 0.226, 0, Math.PI / 2, 0, 0);
      const dome = h.addMesh(g, new THREE.SphereGeometry(0.089, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.56), h.vinyl(PAL.cream), 0, 0.226, 0);
      dome.scale.set(1.06, 0.90, 1.06);
      h.addCatEars(g, 0.298, 0.0, 0.068, 1.04);
      for (let i = 0; i < 3; i++) {
        h.makeTube(g, [[-0.050, 0.258 + i * 0.010, 0.064], [0, 0.278 + i * 0.010, 0.078], [0.050, 0.258 + i * 0.010, 0.064]], 0.009, h.vinyl(PAL.rainbow[i]), 10, 6);
      }
      h.addRainbowHorn(g, 0, 0.294, 0.018, 1.08, 0.08);
    }
    return { g, refs };
  }

  // =========================================================================
  // 5. mini_bonsai (미니 분재 소나무)
  // =========================================================================
  function buildMiniBonsai(theme, h) {
    const g = new THREE.Group();
    const refs = { pads: [] };
    if (theme === 'TREE') {
      // Rounded terracotta footed bonsai bowl with lip + bumpy green moss mound
      const potPts = [
        new THREE.Vector2(0.001, 0.012),
        new THREE.Vector2(0.080, 0.012),
        new THREE.Vector2(0.118, 0.036),
        new THREE.Vector2(0.122, 0.072),
        new THREE.Vector2(0.128, 0.082),
        new THREE.Vector2(0.108, 0.082),
      ];
      const pot = h.addMesh(g, new THREE.LatheGeometry(potPts, 18), h.clay(PAL.terracotta), 0, 0, 0);
      pot.scale.set(1.16, 1.0, 0.90);
      for (const sx of [-1, 1]) {
        for (const sz of [-1, 1]) {
          h.addMesh(g, new THREE.SphereGeometry(0.016, 6, 6), h.clay(PAL.terracottaDark), sx * 0.078, 0.012, sz * 0.055);
        }
      }
      // Bumpy moss dome filling pot rim
      const mossM = h.clay(PAL.moss);
      const moss = h.addMesh(g, new THREE.SphereGeometry(0.108, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.5), mossM, 0, 0.070, 0);
      moss.scale.set(1.12, 0.32, 0.86);
      h.addCloudRing(g, 0.082, 0.068, 0.022, 7, mossM);

      // Visible S-curved brown trunk with explicit branches connecting INTO every foliage pad
      const tMat = h.clay(0x7d4c27);
      h.makeTube(g, [[-0.012, 0.078, 0], [-0.044, 0.142, 0.010], [0.024, 0.202, -0.008], [-0.006, 0.296, 0]], 0.022, tMat, 16, 8);
      h.makeTube(g, [[-0.032, 0.144, 0.008], [-0.098, 0.184, 0.016]], 0.014, tMat, 8, 7);  // -> lower-left pad
      h.makeTube(g, [[0.018, 0.184, -0.004], [0.096, 0.204, 0.010]], 0.014, tMat, 8, 7);   // -> lower-right pad
      h.makeTube(g, [[-0.010, 0.222, 0.002], [-0.062, 0.252, 0.010]], 0.012, tMat, 8, 6);  // -> mid-left pad
      h.makeTube(g, [[0.014, 0.232, -0.004], [0.058, 0.258, -0.008]], 0.012, tMat, 8, 6);  // -> mid-right pad

      // 5 fluffy multi-lobed cumulus pine pads + colorful ornament beads + 5-pt gold star
      const pineM = h.clay(PAL.forest);
      const pineHi = h.clay(PAL.pine);
      const padSpecs = [
        [-0.098, 0.190, 0.018, 0.052, pineM, pineHi],
        [0.096, 0.210, 0.010, 0.054, pineHi, pineM],
        [-0.060, 0.256, 0.010, 0.050, pineHi, pineM],
        [0.058, 0.262, -0.008, 0.048, pineM, pineHi],
        [0.0, 0.304, 0.0, 0.060, pineM, pineHi],
      ];
      for (let i = 0; i < padSpecs.length; i++) {
        const [px, py, pz, pr, m1, m2] = padSpecs[i];
        const padGroup = h.addCumulusPad(g, px, py, pz, pr, m1, m2);
        h.addMesh(padGroup, new THREE.SphereGeometry(0.0115, 6, 6), h.vinyl(i % 3 === 0 ? PAL.berry : i % 3 === 1 ? PAL.gold : PAL.skyBead), 0.024, 0.006, 0.036);
        h.addMesh(padGroup, new THREE.SphereGeometry(0.0095, 6, 6), h.vinyl(i % 2 === 0 ? PAL.gold : PAL.berry), -0.026, 0.002, 0.032);
        refs.pads.push({ mesh: padGroup, baseX: px, phase: i * 1.1 });
      }
      refs.topStar = h.addStar(g, 0, 0.368, 0, 0.034, PAL.gold, 0.48);
    } else {
      // Deeper rounded white ceramic cat bowl pot (not flat oval!) with crisp ears above rim
      const potPts = [
        new THREE.Vector2(0.001, 0),
        new THREE.Vector2(0.072, 0),
        new THREE.Vector2(0.102, 0.026),
        new THREE.Vector2(0.108, 0.064),
        new THREE.Vector2(0.102, 0.098),
        new THREE.Vector2(0.090, 0.104),
      ];
      const pot = h.addMesh(g, new THREE.LatheGeometry(potPts, 20), h.vinyl(PAL.cream), 0, 0, 0);
      pot.scale.set(1.08, 1.0, 0.96);
      // Crisp white+pink cat ears rising cleanly above the pot rim
      h.addCatEars(g, 0.118, 0.026, 0.072, 0.88);
      h.addCuteFace(g, 0.058, 0.102, 0.066, true);
      // Curved pastel rainbow tail on right
      const rbTex = makeRainbowGradTex(true, true);
      h.makeTube(g, [[0.105, 0.044, -0.01], [0.148, 0.068, -0.015], [0.158, 0.118, -0.01]], 0.014, h.vinyl(0xffffff, { map: rbTex }), 12, 7);

      // Creamy pale gnarled curved trunk with explicit branches connecting into all 5 cloud pads
      const tMat = h.clay(0xebe2d6);
      h.makeTube(g, [[-0.008, 0.094, 0], [-0.040, 0.156, 0.008], [0.024, 0.214, -0.008], [-0.004, 0.304, 0]], 0.019, tMat, 16, 8);
      h.makeTube(g, [[-0.030, 0.158, 0.006], [-0.096, 0.194, 0.014]], 0.012, tMat, 8, 7);
      h.makeTube(g, [[0.018, 0.198, -0.004], [0.096, 0.214, 0.010]], 0.012, tMat, 8, 7);
      h.makeTube(g, [[-0.008, 0.236, 0.002], [-0.058, 0.262, 0.010]], 0.011, tMat, 8, 6);
      h.makeTube(g, [[0.014, 0.244, -0.004], [0.056, 0.266, -0.008]], 0.011, tMat, 8, 6);

      // 5 fluffy multi-lobed pastel rainbow cumulus cloud pads
      const cloudTex = makeRainbowGradTex(false, true);
      const cloudMat = h.clay(0xffffff, { map: cloudTex, roughness: 0.52 });
      const creamCloudM = h.clay(PAL.cream, { roughness: 0.52 });
      const cloudPads = [
        [-0.096, 0.200, 0.014, 0.052, cloudMat, creamCloudM],
        [0.096, 0.218, 0.010, 0.052, cloudMat, creamCloudM],
        [-0.056, 0.266, 0.010, 0.048, creamCloudM, cloudMat],
        [0.056, 0.270, -0.008, 0.048, creamCloudM, cloudMat],
        [0.0, 0.312, 0.0, 0.058, creamCloudM, cloudMat],
      ];
      for (let i = 0; i < cloudPads.length; i++) {
        const [px, py, pz, pr, m1, m2] = cloudPads[i];
        const cg = h.addCumulusPad(g, px, py, pz, pr, m1, m2);
        refs.pads.push({ mesh: cg, baseX: px, phase: i * 1.1 });
      }
      // Prominent cat-ear cloud crown + pastel forehead wave + spiral rainbow horn
      h.addCatEars(g, 0.358, 0.006, 0.056, 0.96);
      for (let i = 0; i < 2; i++) {
        h.makeTube(g, [[-0.036, 0.326 + i * 0.009, 0.046], [0, 0.340 + i * 0.009, 0.054], [0.036, 0.326 + i * 0.009, 0.046]], 0.007, h.vinyl(PAL.rainbow[i * 2]), 8, 6);
      }
      refs.topStar = h.addRainbowHorn(g, 0, 0.346, 0.022, 1.02, 0.08);
    }
    return { g, refs };
  }

  // =========================================================================
  // 6. music_box (태엽 오르골)
  // =========================================================================
  function buildMusicBox(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const isTree = theme === 'TREE';
    const baseCol = isTree ? PAL.forest : PAL.cream;
    const trimCol = isTree ? PAL.wood : PAL.coralLight;
    const postCol = isTree ? PAL.woodLight : PAL.coral;

    // Compact vintage wooden/cream chest + corner posts + feet
    h.addMesh(g, new THREE.BoxGeometry(0.204, 0.100, 0.166), h.clay(baseCol), 0, 0.068, 0);
    h.addMesh(g, new THREE.BoxGeometry(0.228, 0.022, 0.190), h.clay(trimCol), 0, 0.019, 0);
    h.addMesh(g, new THREE.BoxGeometry(0.226, 0.020, 0.188), h.clay(trimCol), 0, 0.118, 0);
    for (const sx of [-1, 1]) {
      for (const sz of [-1, 1]) {
        h.addMesh(g, new THREE.CylinderGeometry(0.014, 0.014, 0.108, 8), h.clay(postCol), sx * 0.098, 0.068, sz * 0.080);
        h.addMesh(g, new THREE.SphereGeometry(0.014, 6, 6), h.clay(trimCol), sx * 0.092, 0.008, sz * 0.072);
      }
    }
    // Front emblem (gold star vs pastel rainbow + star)
    if (isTree) {
      h.addStar(g, 0, 0.068, 0.086, 0.027, PAL.gold, 0.36);
      for (const s of [-1, 1]) {
        h.addMesh(g, new THREE.BoxGeometry(0.038, 0.012, 0.010), h.brass(PAL.gold), s * 0.048, 0.068, 0.084);
      }
    } else {
      for (let i = 0; i < 3; i++) {
        h.addMesh(g, new THREE.TorusGeometry(0.032 + i * 0.008, 0.0055, 6, 14, Math.PI), h.vinyl(PAL.rainbow[i]), 0, 0.050, 0.086);
      }
      h.addStar(g, 0, 0.066, 0.090, 0.019, PAL.gold, 0.38);
    }

    // Radiant brass wind-up key on right side
    const keyGroup = new THREE.Group();
    keyGroup.position.set(0.110, 0.068, 0);
    const goldM = h.brass(PAL.gold);
    h.addMesh(keyGroup, new THREE.CylinderGeometry(0.009, 0.009, 0.048, 8), goldM, 0.024, 0, 0, 0, 0, Math.PI / 2);
    h.addMesh(keyGroup, new THREE.TorusGeometry(0.021, 0.0065, 8, 12), goldM, 0.052, 0.017, 0);
    h.addMesh(keyGroup, new THREE.TorusGeometry(0.021, 0.0065, 8, 12), goldM, 0.052, -0.017, 0);
    g.add(keyGroup);
    refs.windKey = keyGroup;

    // Thicker circular turntable + adorable spinning figurine
    const stage = new THREE.Group();
    stage.position.set(0, 0.130, 0.008);
    h.addMesh(stage, new THREE.CylinderGeometry(0.074, 0.078, 0.022, 20), h.vinyl(isTree ? PAL.woodLight : PAL.cream), 0, 0.011, 0);
    h.addMesh(stage, new THREE.TorusGeometry(0.075, 0.0075, 6, 20), goldM, 0, 0.019, 0, Math.PI / 2, 0, 0);

    if (isTree) {
      // Arched wooden frame + 5 bright golden stars/gems evenly along arch
      h.makeTube(g, [[-0.092, 0.126, -0.018], [-0.094, 0.258, -0.018], [0, 0.340, -0.018], [0.094, 0.258, -0.018], [0.092, 0.126, -0.018]], 0.0145, h.clay(PAL.wood), 22, 8);
      h.addStar(g, 0, 0.352, -0.010, 0.030, PAL.gold, 0.48);
      h.addStar(g, -0.086, 0.278, -0.006, 0.018, PAL.gold, 0.40);
      h.addStar(g, 0.086, 0.278, -0.006, 0.018, PAL.gold, 0.40);
      h.addMesh(g, new THREE.SphereGeometry(0.011, 8, 8), goldM, -0.092, 0.205, -0.006);
      h.addMesh(g, new THREE.SphereGeometry(0.011, 8, 8), goldM, 0.092, 0.205, -0.006);
      // Chubbier (+15%) smiling mini pine-tree figurine on turntable
      const pineM = h.clay(PAL.forest);
      h.addMesh(stage, h.makeScallopedPineGeo(0.064, 0.009, 0.136, 3), pineM, 0, 0.020, 0);
      h.addPineRuffleRing(stage, 0.036, 0.054, 0.014, 9, pineM, 0.15);
      h.addCuteFace(stage, 0.086, 0.050, 0.040, false);
      h.addMesh(stage, new THREE.SphereGeometry(0.009, 6, 6), h.vinyl(PAL.berry), -0.036, 0.052, 0.042);
      h.addMesh(stage, new THREE.SphereGeometry(0.009, 6, 6), h.vinyl(PAL.gold), 0.038, 0.058, 0.040);
      h.addMesh(stage, new THREE.SphereGeometry(0.0085, 6, 6), h.vinyl(PAL.skyBead), 0.0, 0.042, 0.056);
      h.addStar(stage, 0, 0.164, 0, 0.022, PAL.gold, 0.48);
    } else {
      // Thick 3-band pastel rainbow arch + puffy clouds + left star & pink 8th note + right mini rainbow/star
      for (let i = 0; i < 3; i++) {
        const rr = 0.090 + i * 0.013;
        h.makeTube(
          g,
          [[-rr, 0.136, -0.018], [-rr, 0.250 + i * 0.008, -0.018], [0, 0.324 + i * 0.013, -0.018], [rr, 0.250 + i * 0.008, -0.018], [rr, 0.136, -0.018]],
          0.0085,
          h.vinyl(PAL.rainbow[i]),
          22,
          7
        );
      }
      for (const s of [-1, 1]) {
        const cl = new THREE.Group();
        cl.position.set(s * 0.102, 0.158, -0.006);
        h.addCloudRing(cl, 0, 0.016, 0.022, 4, h.clay(PAL.cream));
        g.add(cl);
      }
      // Left golden star + cute pink 8th music note
      h.addStar(g, -0.092, 0.284, -0.004, 0.022, PAL.gold, 0.48);
      const note = new THREE.Group();
      note.position.set(-0.088, 0.205, 0.008);
      const noteM = h.vinyl(PAL.coralLight);
      h.addMesh(note, new THREE.SphereGeometry(0.010, 8, 8), noteM, 0, 0, 0).scale.set(1.2, 0.9, 0.7);
      h.addMesh(note, new THREE.CylinderGeometry(0.003, 0.003, 0.032, 6), noteM, 0.008, 0.016, 0);
      h.addMesh(note, new THREE.BoxGeometry(0.016, 0.007, 0.005), noteM, 0.015, 0.030, 0, 0, 0, -0.35);
      g.add(note);
      // Right mini pastel rainbow/star accent
      h.addStar(g, 0.096, 0.222, 0.004, 0.016, PAL.gold, 0.42);
      h.makeTube(g, [[0.084, 0.184, 0.006], [0.104, 0.206, 0.006], [0.122, 0.194, 0.006]], 0.005, h.vinyl(PAL.rainbow[2]), 8, 5);

      // Standing white unicorn-cat figurine with distinct stubby arms, legs, forehead bangs & peeking rainbow tail
      const cM = h.vinyl(PAL.cream);
      h.addMesh(stage, new THREE.SphereGeometry(0.036, 12, 10), cM, 0, 0.058, 0).scale.set(1.0, 1.08, 0.92);
      for (const s of [-1, 1]) {
        // Stubby legs
        h.addMesh(stage, new THREE.CapsuleGeometry(0.012, 0.018, 5, 8), cM, s * 0.018, 0.028, 0.006);
        // Outstretched stubby arms
        h.addMesh(stage, new THREE.CapsuleGeometry(0.010, 0.018, 5, 8), cM, s * 0.040, 0.068, 0.012, 0, 0, -s * 0.65);
      }
      // Peeking rainbow tail behind figurine
      const rbTex = makeRainbowGradTex(true, true);
      h.makeTube(stage, [[0.012, 0.044, -0.028], [0.044, 0.056, -0.022], [0.056, 0.082, -0.012]], 0.0085, h.vinyl(0xffffff, { map: rbTex }), 8, 6);
      const head = h.addMesh(stage, new THREE.SphereGeometry(0.046, 14, 12), cM, 0, 0.112, 0);
      head.scale.set(1.08, 0.94, 0.96);
      h.addCatEars(stage, 0.152, 0, 0.030, 0.60);
      // Rainbow forehead bangs
      for (let i = 0; i < 2; i++) {
        h.makeTube(stage, [[-0.022, 0.136 + i * 0.006, 0.036], [0, 0.144 + i * 0.006, 0.042], [0.022, 0.136 + i * 0.006, 0.036]], 0.005, h.vinyl(PAL.rainbow[i * 2]), 8, 5);
      }
      h.addCuteFace(stage, 0.112, 0.042, 0.036, true);
      h.addRainbowHorn(stage, 0, 0.148, 0.018, 0.64, 0.12);
    }
    g.add(stage);
    refs.turntable = stage;
    return { g, refs };
  }

  // =========================================================================
  // 7. star_telescope (별빛 망원경)
  // =========================================================================
  function buildStarTelescope(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const isTree = theme === 'TREE';
    const legMat = isTree ? h.clay(PAL.wood) : h.vinyl(PAL.cream);
    const cuffMat = isTree ? h.clay(PAL.forest) : h.vinyl(PAL.coral);
    const footMat = isTree ? h.brass(PAL.gold) : h.vinyl(PAL.coral);

    // 3-legged tripod with distinct mid-leg green/coral collar rings & metallic/coral feet
    for (let i = 0; i < 3; i++) {
      const a = (i / 3) * Math.PI * 2 + 0.52;
      const leg = new THREE.Group();
      leg.position.set(0, 0.205, 0);
      leg.rotation.set(Math.sin(a) * 0.36, 0, -Math.cos(a) * 0.36);
      h.addMesh(leg, new THREE.CylinderGeometry(0.013, 0.016, 0.215, 10), legMat, 0, -0.105, 0);
      // Mid-leg collar ring (green for TREE, coral for PONGPONG)
      h.addMesh(leg, new THREE.CylinderGeometry(0.019, 0.019, 0.026, 10), cuffMat, 0, -0.105, 0);
      if (isTree) {
        h.addMesh(leg, new THREE.TorusGeometry(0.019, 0.0035, 6, 12), h.brass(PAL.gold), 0, -0.092, 0, Math.PI / 2, 0, 0);
      }
      h.addMesh(leg, new THREE.SphereGeometry(0.018, 8, 8), footMat, 0, -0.21, 0);
      g.add(leg);
    }
    h.addMesh(g, new THREE.CylinderGeometry(0.034, 0.030, 0.044, 14), h.brass(PAL.gold), 0, 0.21, 0);

    // Tilted optical tube assembly (thickened ~12% barrel for chunky toy silhouette)
    const head = new THREE.Group();
    head.position.set(0, 0.258, 0);
    const tube = new THREE.Group();
    tube.rotation.z = -0.34;

    const bodyCol = isTree ? PAL.forest : PAL.cream;
    const bandM = isTree ? h.brass(PAL.gold) : h.vinyl(PAL.coral);
    const tubePts = [
      new THREE.Vector2(0.026, -0.138),
      new THREE.Vector2(0.036, -0.095),
      new THREE.Vector2(0.050, 0.035),
      new THREE.Vector2(0.063, 0.125),
      new THREE.Vector2(0.065, 0.148),
    ];
    const mainTube = h.addMesh(tube, new THREE.LatheGeometry(tubePts, 20), isTree ? h.clay(bodyCol) : h.vinyl(bodyCol), 0, 0, 0, 0, 0, -Math.PI / 2);
    mainTube.rotation.z = Math.PI / 2; // Objective on -X (left)
    // Decorative bands + thick radiant gold front lens bezel
    h.addMesh(tube, new THREE.TorusGeometry(0.064, 0.011, 8, 20), h.brass(PAL.gold), -0.142, 0, 0, 0, Math.PI / 2, 0);
    for (const [bx, br] of [[-0.044, 0.053], [0.058, 0.040], [0.124, 0.030]]) {
      h.addMesh(tube, new THREE.TorusGeometry(br, 0.0095, 8, 18), bandM, bx, 0, 0, 0, Math.PI / 2, 0);
    }
    // Reflective objective lens (deep blue vs radial iridescent pastel-rainbow)
    const lensMat = isTree
      ? h.glow(0x3b82f6, 0x1d4ed8, 0.50, 0.94)
      : h.glow(0xffffff, 0xc4b5fd, 0.58, 0.95);
    if (!isTree) lensMat.map = makeRadialRainbowTex();
    h.addMesh(tube, new THREE.CircleGeometry(0.056, 18), lensMat, -0.150, 0, 0, 0, -Math.PI / 2, 0);

    // Parallel mini finder scope mounted on upper-right
    h.addMesh(tube, new THREE.CylinderGeometry(0.016, 0.013, 0.094, 10), isTree ? h.clay(PAL.pine) : h.vinyl(PAL.cream), 0.055, 0.066, 0, 0, 0, Math.PI / 2);
    h.addMesh(tube, new THREE.TorusGeometry(0.017, 0.005, 6, 12), bandM, 0.012, 0.066, 0, 0, Math.PI / 2, 0);
    h.addMesh(tube, new THREE.CylinderGeometry(0.0065, 0.0065, 0.032, 6), bandM, 0.045, 0.042, 0);

    if (isTree) {
      // Fuller 3-tier ruffled pine-tree topper atop objective barrel + star badges
      const pineTop = new THREE.Group();
      pineTop.position.set(-0.080, 0.054, 0);
      h.addMesh(pineTop, h.makeScallopedPineGeo(0.040, 0.006, 0.082, 3), h.clay(PAL.pine));
      h.addPineRuffleRing(pineTop, 0.014, 0.032, 0.011, 8, h.clay(PAL.forest), 0.2);
      h.addStar(pineTop, 0, 0.088, 0, 0.017, PAL.gold, 0.48);
      tube.add(pineTop);
      h.addStar(tube, 0.012, 0.0, 0.050, 0.020, PAL.gold, 0.40);
    } else {
      // Larger clearly separated white+pink cat ears flanking prominent spiral unicorn horn
      h.addCatEars(tube, 0.080, 0.0, 0.032, 0.80);
      h.addRainbowHorn(tube, -0.082, 0.062, 0, 0.96, 0.0);
      // Dangling white cloud charm under rear of barrel (matching catalog!)
      const cloudCharm = new THREE.Group();
      cloudCharm.position.set(0.082, -0.042, 0);
      h.addMesh(cloudCharm, new THREE.CylinderGeometry(0.003, 0.003, 0.034, 5), h.brass(PAL.gold), 0, -0.017, 0);
      h.addCloudRing(cloudCharm, -0.042, 0.014, 0.018, 5, h.clay(PAL.cream));
      tube.add(cloudCharm);
      // Curly pastel rainbow tail off rear eyepiece
      const rbTex = makeRainbowGradTex(false, true);
      h.makeTube(tube, [[0.136, 0.0, 0], [0.170, 0.022, 0], [0.194, 0.004, 0]], 0.013, h.vinyl(0xffffff, { map: rbTex }), 8, 6);
    }

    // Dangling 5-pt gold star charm
    const charm = new THREE.Group();
    charm.position.set(isTree ? 0.090 : -0.078, -0.050, 0);
    h.addMesh(charm, new THREE.CylinderGeometry(0.003, 0.003, 0.056, 5), h.brass(PAL.gold), 0, -0.028, 0);
    h.addStar(charm, 0, -0.064, 0, 0.025, PAL.gold, 0.48);
    tube.add(charm);
    refs.charm = charm;

    head.add(tube);
    g.add(head);
    refs.scopeHead = head;
    return { g, refs };
  }

  // =========================================================================
  // 8. golden_fountain (황금 요정 분수)
  // =========================================================================
  function buildGoldenFountain(theme, h) {
    const g = new THREE.Group();
    const refs = { streams: [], fairies: [] };
    const isTree = theme === 'TREE';
    const goldM = h.brass(isTree ? PAL.gold : PAL.champagne);
    const goldDeepM = h.brass(PAL.goldDeep, { roughness: 0.28, metalness: 0.50 });
    const pearlBowlM = isTree ? goldM : h.brass(0xffe9a6, { roughness: 0.22, metalness: 0.36 });

    // Base pedestal (sculpted gold cylinder with embossed pine emblems vs puffy golden cloud ring)
    if (isTree) {
      h.addMesh(g, new THREE.CylinderGeometry(0.184, 0.200, 0.058, 22), goldM, 0, 0.029, 0);
      h.addMesh(g, new THREE.TorusGeometry(0.188, 0.016, 8, 22), goldDeepM, 0, 0.060, 0, Math.PI / 2, 0, 0);
      h.addMesh(g, new THREE.TorusGeometry(0.198, 0.012, 8, 22), goldDeepM, 0, 0.008, 0, Math.PI / 2, 0, 0);
      // 8 tiny embossed 2-tier pine-tree emblems around base cylinder
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2;
        const emb = new THREE.Group();
        emb.position.set(Math.cos(a) * 0.192, 0.026, Math.sin(a) * 0.192);
        emb.rotation.y = -a + Math.PI / 2;
        h.addMesh(emb, new THREE.ConeGeometry(0.015, 0.022, 6), goldDeepM, 0, -0.004, 0).scale.set(1, 1, 0.45);
        h.addMesh(emb, new THREE.ConeGeometry(0.011, 0.018, 6), goldDeepM, 0, 0.010, 0).scale.set(1, 1, 0.45);
        g.add(emb);
      }
    } else {
      h.addCloudRing(g, 0.036, 0.158, 0.054, 10, goldM);
      h.addMesh(g, new THREE.CylinderGeometry(0.158, 0.170, 0.054, 20), goldM, 0, 0.028, 0);
    }

    // Lower water pool (glowing warm gold vs iridescent concentric pastel-rainbow)
    const radialRbTex = !isTree ? makeRadialRainbowTex() : null;
    const poolMat = isTree
      ? h.glow(0xfff0a8, 0xffc845, 0.56, 0.88)
      : h.glow(0xffffff, 0xc4b5fd, 0.50, 0.90);
    if (radialRbTex) poolMat.map = radialRbTex;
    h.addMesh(g, new THREE.CylinderGeometry(0.160, 0.160, 0.016, 20), poolMat, 0, 0.060, 0);

    // Tier 1 pedestal + mid scalloped/cloud bowl
    h.addMesh(g, new THREE.CylinderGeometry(0.034, 0.054, 0.122, 14), goldM, 0, 0.116, 0);
    const midBowlPts = [
      new THREE.Vector2(0.034, 0),
      new THREE.Vector2(0.092, 0.016),
      new THREE.Vector2(0.120, 0.044),
      new THREE.Vector2(0.108, 0.048),
    ];
    h.addMesh(g, new THREE.LatheGeometry(midBowlPts, 20), pearlBowlM, 0, 0.148, 0);
    if (isTree) {
      // 14 overlapping golden scalloped lobes around mid bowl rim
      for (let i = 0; i < 14; i++) {
        const a = (i / 14) * Math.PI * 2;
        const sc = h.addMesh(g, new THREE.SphereGeometry(0.022, 8, 7), goldM, Math.cos(a) * 0.112, 0.186, Math.sin(a) * 0.112);
        sc.scale.set(1.0, 0.72, 1.0);
      }
    } else {
      // Matching golden cloud-sphere ring around mid bowl rim
      h.addCloudRing(g, 0.188, 0.110, 0.026, 10, goldM);
    }
    h.addMesh(g, new THREE.CylinderGeometry(0.106, 0.106, 0.012, 18), poolMat, 0, 0.192, 0);

    // Tier 2 upper pedestal + upper scalloped/cloud bowl
    h.addMesh(g, new THREE.CylinderGeometry(0.024, 0.034, 0.090, 12), goldM, 0, 0.234, 0);
    h.addMesh(g, new THREE.LatheGeometry(midBowlPts, 18), pearlBowlM, 0, 0.258, 0).scale.setScalar(0.64);
    if (isTree) {
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2;
        const sc = h.addMesh(g, new THREE.SphereGeometry(0.016, 7, 6), goldM, Math.cos(a) * 0.072, 0.284, Math.sin(a) * 0.072);
        sc.scale.set(1.0, 0.72, 1.0);
      }
    } else {
      h.addCloudRing(g, 0.286, 0.072, 0.020, 8, goldM);
    }
    h.addMesh(g, new THREE.CylinderGeometry(0.064, 0.064, 0.010, 14), poolMat, 0, 0.288, 0);

    // Top finial (radiant 5-pt gold star vs sculpted golden winged unicorn-cat with face & V-wings)
    if (isTree) {
      h.addMesh(g, new THREE.CylinderGeometry(0.016, 0.024, 0.046, 10), goldM, 0, 0.308, 0);
      refs.crown = h.addStar(g, 0, 0.354, 0, 0.048, PAL.gold, 0.68);
    } else {
      const catTop = new THREE.Group();
      catTop.position.set(0, 0.332, 0);
      h.addMesh(catTop, new THREE.SphereGeometry(0.050, 16, 14), goldM, 0, 0, 0).scale.set(1.08, 0.94, 0.96);
      h.addCatEars(catTop, 0.046, 0, 0.032, 0.78, PAL.champagne, PAL.coralLight);
      h.addCuteFace(catTop, 0.002, 0.046, 0.038, true, { darkCatEyes: true });
      h.addRainbowHorn(catTop, 0, 0.042, 0.020, 0.88, 0.08);
      // 2 large upward-swept beveled fairy wings (V-shape behind head)
      const finialWingGeo = h.makeButterflyWingGeo(0.086, 0.048, 0.006);
      const finialWingM = h.glow(0xf5e8ff, 0xd8b4fe, 0.56, 0.82);
      for (const s of [-1, 1]) {
        const wg = new THREE.Group();
        wg.position.set(s * 0.024, 0.018, -0.026);
        wg.rotation.set(0.10, -s * 0.36, s * 0.72);
        const wm = h.addMesh(wg, finialWingGeo, finialWingM);
        if (s < 0) wm.scale.x = -1;
        catTop.add(wg);
      }
      g.add(catTop);
      refs.crown = catTop;
    }

    // Thick 2-tier arched waterfalls (6 cascades per tier) + splash foam rings
    const vertRbTex = !isTree ? makeRainbowGradTex(true, true) : null;
    const foamMat = h.glow(0xffffff, isTree ? 0xffe88a : 0xe9d5ff, 0.65, 0.78);
    h.addMesh(g, new THREE.TorusGeometry(0.096, 0.009, 6, 20), foamMat, 0, 0.196, 0, Math.PI / 2, 0, 0);
    h.addMesh(g, new THREE.TorusGeometry(0.144, 0.011, 6, 24), foamMat, 0, 0.068, 0, Math.PI / 2, 0, 0);

    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2 + Math.PI / 6;
      const c = Math.cos(a), s = Math.sin(a);
      const stCol = isTree ? 0xffe885 : PAL.rainbow[i % 5];
      const stMat = h.glow(stCol, isTree ? 0xffc83d : stCol, 0.62, 0.86);
      if (vertRbTex) stMat.map = vertRbTex;
      // Upper stream (upper bowl -> mid bowl)
      const uArc = h.makeTube(
        g,
        [[c * 0.056, 0.290, s * 0.056], [c * 0.088, 0.270, s * 0.088], [c * 0.098, 0.194, s * 0.098]],
        0.0135,
        stMat,
        10,
        7
      );
      // Lower stream (mid bowl -> lower pool)
      const lArc = h.makeTube(
        g,
        [[c * 0.106, 0.194, s * 0.106], [c * 0.138, 0.158, s * 0.138], [c * 0.146, 0.064, s * 0.146]],
        0.0155,
        stMat,
        10,
        7
      );
      refs.streams.push({ mat: stMat, mesh: uArc, phase: i * 1.1 });
      refs.streams.push({ mat: stMat, mesh: lArc, phase: i * 1.1 + 0.55 });
    }

    // 2 True Miniature Fairies (head + flared dress + 4 angled beveled butterfly wings each!)
    const fairyBodyMat = isTree
      ? h.brass(PAL.champagne, { emissive: 0x8a5a00, emissiveIntensity: 0.36 })
      : h.glow(0xfff5fa, 0xe9d5ff, 0.45, 0.96);
    const fairyWingMat = isTree
      ? h.glow(0xfff4b0, 0xffd24d, 0.65, 0.82)
      : h.glow(0xf3e8ff, 0xc4b5fd, 0.62, 0.82);
    const upperWingGeo = h.makeButterflyWingGeo(0.054, 0.032, 0.004);
    const lowerWingGeo = h.makeButterflyWingGeo(0.036, 0.022, 0.004);

    for (let i = 0; i < 2; i++) {
      const side = i === 0 ? -1 : 1;
      const baseY = i === 0 ? 0.155 : 0.262;
      const fg = new THREE.Group();
      fg.position.set(side * 0.206, baseY, 0.048);
      fg.rotation.y = -side * 0.25;
      // Head + hair bun + flared fairy dress
      h.addMesh(fg, new THREE.SphereGeometry(0.018, 10, 10), fairyBodyMat, 0, 0.024, 0);
      h.addMesh(fg, new THREE.SphereGeometry(0.009, 7, 7), goldM, 0, 0.040, -0.004);
      h.addMesh(fg, new THREE.ConeGeometry(0.022, 0.044, 10), fairyBodyMat, 0, -0.014, 0);

      // Left & Right 2-part butterfly wing groups (upper + lower wings angled gracefully)
      const wl = new THREE.Group();
      wl.position.set(-0.008, 0.012, -0.012);
      wl.rotation.y = 0.52;
      const lu = h.addMesh(wl, upperWingGeo, fairyWingMat, 0, 0.004, 0, 0, 0, -0.45);
      lu.scale.x = -1;
      const ll = h.addMesh(wl, lowerWingGeo, fairyWingMat, 0, -0.008, 0, 0, 0, 0.32);
      ll.scale.x = -1;
      fg.add(wl);

      const wr = new THREE.Group();
      wr.position.set(0.008, 0.012, -0.012);
      wr.rotation.y = -0.52;
      h.addMesh(wr, upperWingGeo, fairyWingMat, 0, 0.004, 0, 0, 0, 0.45);
      h.addMesh(wr, lowerWingGeo, fairyWingMat, 0, -0.008, 0, 0, 0, -0.32);
      fg.add(wr);

      g.add(fg);
      refs.fairies.push({ group: fg, wl, wr, side, baseY, phase: i * Math.PI });
    }
    return { g, refs };
  }

  // -------------------------------------------------------------------------
  // 9. WOODEN WINDCHIME (Uncommon, Summer theme, <= 200 tris)
  // -------------------------------------------------------------------------
  function buildWoodenWindchime(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const isTree = theme === 'TREE';
    const woodMat = h.clay(isTree ? PAL.wood : PAL.latte, { map: makeWoodBarkTex() });
    const baseMat = h.clay(isTree ? PAL.woodDark : PAL.creamWarm);

    h.addMesh(g, getSharedGeo('wc_base', () => new THREE.CylinderGeometry(0.11, 0.125, 0.032, 10)), baseMat, 0, 0.016, 0);
    h.addMesh(g, getSharedGeo('wc_post', () => new THREE.CylinderGeometry(0.012, 0.015, 0.30, 6)), woodMat, -0.075, 0.165, 0);
    h.addMesh(g, getSharedGeo('wc_post', () => new THREE.CylinderGeometry(0.012, 0.015, 0.30, 6)), woodMat, 0.075, 0.165, 0);
    h.addMesh(g, getSharedGeo('wc_bar', () => new THREE.CylinderGeometry(0.012, 0.012, 0.19, 6)), woodMat, 0, 0.31, 0, 0, 0, Math.PI / 2);

    const charm = new THREE.Group();
    charm.position.set(0, 0.30, 0);
    const glassMat = new THREE.MeshStandardMaterial({
      color: isTree ? 0x7dd3fc : 0xf9a8d4,
      emissive: isTree ? 0x0284c7 : 0xec4899,
      emissiveIntensity: 0.22,
      roughness: 0.15,
      metalness: 0.1,
      transparent: true,
      opacity: 0.72,
    });
    h.addMesh(charm, getSharedGeo('wc_bell', () => new THREE.SphereGeometry(0.062, 10, 6, 0, Math.PI * 2, 0, Math.PI * 0.62)), glassMat, 0, -0.068, 0);
    const stripMat = h.clay(isTree ? 0xfef3c7 : 0xf472b6, { roughness: 0.65 });
    h.addMesh(charm, getSharedGeo('wc_strip', () => new THREE.BoxGeometry(0.034, 0.095, 0.004)), stripMat, 0, -0.15, 0);
    g.add(charm);
    refs.charm = charm;
    return { g, refs };
  }

  // -------------------------------------------------------------------------
  // 10. CHERRY BLOSSOM LAMP (Rare, Spring theme, <= 210 tris)
  // -------------------------------------------------------------------------
  function buildCherryBlossomLamp(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const isTree = theme === 'TREE';
    const potMat = h.clay(isTree ? PAL.terracotta : PAL.cream, { roughness: 0.5 });
    const branchMat = h.clay(isTree ? PAL.woodDark : PAL.wood);
    const glowMat = h.glow(0xf9a8d4, 0xf472b6, 0.58, 0.92);

    h.addMesh(g, getSharedGeo('cb_pot', () => new THREE.CylinderGeometry(0.082, 0.064, 0.072, 10)), potMat, 0, 0.036, 0);
    const swayTop = new THREE.Group();
    swayTop.position.set(0, 0.068, 0);
    h.addMesh(swayTop, getSharedGeo('cb_stem', () => new THREE.CylinderGeometry(0.011, 0.020, 0.24, 6)), branchMat, 0, 0.11, 0, 0, 0, 0.14);
    h.addMesh(swayTop, getSharedGeo('cb_twig', () => new THREE.CylinderGeometry(0.008, 0.013, 0.14, 6)), branchMat, 0.045, 0.16, 0.01, 0, 0, -0.62);

    const budGeo = getSharedGeo('cb_bud', () => new THREE.IcosahedronGeometry(0.028, 0));
    const budPos = [
      [-0.035, 0.23, 0.015],
      [0.018, 0.25, -0.018],
      [0.095, 0.21, 0.02],
      [0.055, 0.18, -0.028],
      [-0.015, 0.16, 0.038],
    ];
    for (const [bx, by, bz] of budPos) {
      h.addMesh(swayTop, budGeo, glowMat, bx, by, bz);
    }
    g.add(swayTop);
    refs.swayTop = swayTop;
    refs.glowMat = glowMat;
    return { g, refs };
  }

  // -------------------------------------------------------------------------
  // 11. SNOWGLOBE SHRINE (Epic, Winter theme, <= 360 tris)
  // -------------------------------------------------------------------------
  function buildSnowglobeShrine(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const isTree = theme === 'TREE';
    const baseMat = h.clay(isTree ? 0x3b2618 : 0x334155, { roughness: 0.45, metalness: 0.2 });
    const trimMat = h.brass(PAL.gold);
    const pineMat = h.clay(0x22c55e, { roughness: 0.6 });
    const trunkMat = h.clay(PAL.woodDark);
    const domeMat = new THREE.MeshStandardMaterial({
      color: 0xe0f2fe,
      emissive: 0x38bdf8,
      emissiveIntensity: 0.26,
      roughness: 0.12,
      metalness: 0.1,
      transparent: true,
      opacity: 0.42,
    });
    const flakeMat = h.glow(0xf8fafc, 0xbae6fd, 0.75, 0.95);

    h.addMesh(g, getSharedGeo('sg_base', () => new THREE.CylinderGeometry(0.105, 0.122, 0.062, 10)), baseMat, 0, 0.031, 0);
    h.addMesh(g, getSharedGeo('sg_trim', () => new THREE.TorusGeometry(0.106, 0.009, 5, 12)), trimMat, 0, 0.062, 0, Math.PI / 2, 0, 0);
    h.addMesh(g, getSharedGeo('sg_trunk', () => new THREE.CylinderGeometry(0.010, 0.014, 0.042, 6)), trunkMat, 0, 0.082, 0);
    h.addMesh(g, getSharedGeo('sg_pine', () => new THREE.ConeGeometry(0.046, 0.098, 6)), pineMat, 0, 0.142, 0);
    h.addMesh(g, getSharedGeo('sg_dome', () => new THREE.SphereGeometry(0.108, 10, 8)), domeMat, 0, 0.155, 0);

    const orbitGroup = new THREE.Group();
    orbitGroup.position.set(0, 0.165, 0);
    const flakeGeo = getSharedGeo('sg_flake', () => new THREE.OctahedronGeometry(0.011, 0));
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2;
      h.addMesh(orbitGroup, flakeGeo, flakeMat, Math.cos(a) * 0.068, (i % 2 === 0 ? 0.022 : -0.018), Math.sin(a) * 0.068);
    }
    g.add(orbitGroup);
    refs.orbitGroup = orbitGroup;
    refs.glowMat = flakeMat;
    return { g, refs };
  }

  // -------------------------------------------------------------------------
  // 12. AURORA PRISM TREE (Legendary, <= 260 tris)
  // -------------------------------------------------------------------------
  function buildAuroraPrismTree(theme, h) {
    const g = new THREE.Group();
    const refs = {};
    const baseMat = h.brass(PAL.champagne);
    const trunkMat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      map: makeRainbowGradTex(true, true),
      roughness: 0.3,
      metalness: 0.25,
    });
    const crystalMat = new THREE.MeshPhysicalMaterial({
      color: 0xc4b5fd,
      emissive: 0x38bdf8,
      emissiveIntensity: 0.78,
      roughness: 0.16,
      metalness: 0.2,
      clearcoat: 1.0,
      iridescence: 0.65,
      iridescenceIOR: 1.3,
    });
    const haloMat = h.glow(0xfef08a, 0xfbbf24, 0.85, 0.88);

    h.addMesh(g, getSharedGeo('ap_base', () => new THREE.CylinderGeometry(0.098, 0.116, 0.042, 10)), baseMat, 0, 0.021, 0);
    h.addMesh(g, getSharedGeo('ap_trunk', () => new THREE.CylinderGeometry(0.020, 0.040, 0.17, 8)), trunkMat, 0, 0.125, 0);

    const leafGeo = getSharedGeo('ap_leaf', () => new THREE.OctahedronGeometry(0.078, 0));
    const c1 = h.addMesh(g, leafGeo, crystalMat, 0, 0.26, 0);
    c1.scale.set(1.0, 1.15, 1.0);
    const c2 = h.addMesh(g, leafGeo, crystalMat, -0.055, 0.22, 0.028, 0, 0.5, 0.25);
    c2.scale.setScalar(0.76);
    const c3 = h.addMesh(g, leafGeo, crystalMat, 0.058, 0.215, -0.025, 0, -0.5, -0.25);
    c3.scale.setScalar(0.72);

    const crown = h.addMesh(g, getSharedGeo('ap_halo', () => new THREE.TorusGeometry(0.125, 0.008, 4, 12)), haloMat, 0, 0.255, 0, Math.PI / 2, 0, 0);

    const orbitGroup = new THREE.Group();
    orbitGroup.position.set(0, 0.255, 0);
    const sparkGeo = getSharedGeo('ap_spark', () => new THREE.OctahedronGeometry(0.012, 0));
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2;
      h.addMesh(orbitGroup, sparkGeo, haloMat, Math.cos(a) * 0.135, Math.sin(i * 1.4) * 0.045, Math.sin(a) * 0.135);
    }
    g.add(orbitGroup);
    refs.crown = crown;
    refs.orbitGroup = orbitGroup;
    refs.glowMat = crystalMat;
    return { g, refs };
  }

  function buildCampPropMesh(pk, explicitTheme, variantKey = 'normal') {
    const theme = resolveTheme(explicitTheme);
    const h = makeBuilderHelpers();
    let built;
    if (pk === 'potted_plant') built = buildPottedPlant(theme, h);
    else if (pk === 'warm_teacup') built = buildWarmTeacup(theme, h);
    else if (pk === 'snack_plate') built = buildSnackPlate(theme, h);
    else if (pk === 'camp_lantern') built = buildCampLantern(theme, h);
    else if (pk === 'mini_bonsai') built = buildMiniBonsai(theme, h);
    else if (pk === 'wooden_windchime') built = buildWoodenWindchime(theme, h);
    else if (pk === 'cherry_blossom_lamp') built = buildCherryBlossomLamp(theme, h);
    else if (pk === 'music_box') built = buildMusicBox(theme, h);
    else if (pk === 'star_telescope') built = buildStarTelescope(theme, h);
    else if (pk === 'snowglobe_shrine') built = buildSnowglobeShrine(theme, h);
    else if (pk === 'golden_fountain') built = buildGoldenFountain(theme, h);
    else if (pk === 'aurora_prism_tree') built = buildAuroraPrismTree(theme, h);
    else built = { g: new THREE.Group(), refs: {} };

    const meta = PROP_META[pk] || { tier: 1, scale: 1.0 };
    built.g.scale.setScalar(meta.scale);
    built.g.name = `CampProp_${pk}_${theme}`;
    built.g.userData.propKey = pk;
    built.g.userData.theme = theme;
    built.g.userData.variantKey = variantKey || 'normal';
    built.g.userData.animRefs = built.refs;
    if (variantKey && variantKey !== 'normal' && typeof applyVariantFinish === 'function') {
      applyVariantFinish(built.g, variantKey);
    }
    return built.g;
  }

  function pickBestSlot(propKey, usedSlotIds) {
    const prefTier = (PROP_META[propKey] || { tier: 1 }).tier;
    let best = null;
    let bestDist = 999;
    for (const sl of CAMP_PROP_SLOTS) {
      if (usedSlotIds.has(sl.id)) continue;
      const d = Math.abs(sl.tier - prefTier);
      if (d < bestDist) {
        bestDist = d;
        best = sl;
      }
    }
    return best;
  }

  function setCampProps(propList, explicitTheme, variantMap = null) {
    const list = Array.isArray(propList) ? propList.filter(Boolean) : [];
    const theme = resolveTheme(explicitTheme);
    const capped = list.slice(0, CAMP_PROP_SLOTS.length);
    const vMap = (variantMap && typeof variantMap === 'object') ? variantMap : null;
    const vSig = vMap ? capped.map((pk) => `${pk}:${vMap[pk] || 'normal'}`).join(',') : '';
    const nextSig = `${theme}|${capped.join(',')}|${vSig}`;
    if (nextSig === lastPropsSig && campPropsGroup.children.length === capped.length) {
      return activeCampProps.length;
    }
    lastPropsSig = nextSig;
    activeCampProps = list.slice();
    animatedEntries = [];
    placedAssignments = [];

    while (campPropsGroup.children.length > 0) {
      const child = campPropsGroup.children[0];
      campPropsGroup.remove(child);
      if (typeof disposeSceneObject === 'function') {
        disposeSceneObject(child);
      }
    }

    const ordered = capped
      .map((pk, idx) => ({ pk, idx, tier: (PROP_META[pk] || { tier: 1 }).tier }))
      .sort((a, b) => (b.tier - a.tier) || (a.idx - b.idx));

    const usedSlots = new Set();
    const crowdScale = capped.length >= 6 ? 0.92 : 1.0;
    for (const item of ordered) {
      const slot = pickBestSlot(item.pk, usedSlots);
      if (!slot) break;
      usedSlots.add(slot.id);
      const variantKey = vMap ? (vMap[item.pk] || 'normal') : 'normal';
      const prop = buildCampPropMesh(item.pk, theme, variantKey);
      if (crowdScale !== 1.0) {
        prop.scale.multiplyScalar(crowdScale);
      }
      prop.position.set(slot.pos[0], slot.pos[1], slot.pos[2]);
      prop.rotation.y = slot.rotY;
      campPropsGroup.add(prop);
      animatedEntries.push({
        pk: item.pk,
        refs: prop.userData.animRefs || {},
        phase: slot.id * 0.85,
      });
      placedAssignments.push({
        pk: item.pk,
        theme,
        slotId: slot.id,
        tier: slot.tier,
        pos: slot.pos.slice(),
      });
    }
    return activeCampProps.length;
  }

  function updateCampProps(elapsedSec) {
    const t = Number(elapsedSec) || 0;
    for (let i = 0; i < animatedEntries.length; i++) {
      const entry = animatedEntries[i];
      const r = entry.refs;
      const ph = entry.phase;
      if (r.swayTop) {
        r.swayTop.rotation.z = Math.sin(t * 1.6 + ph) * 0.045;
      }
      if (r.steams) {
        for (const s of r.steams) {
          const prog = ((t * 0.25 + s.offset) % 1.0);
          s.mesh.position.y = s.baseY + prog * 0.048;
          s.mesh.rotation.y = Math.sin(t * 1.8 + s.offset * 6.0) * 0.25;
          const sc = 0.85 + Math.sin(prog * Math.PI) * 0.25;
          s.mesh.scale.set(sc, 0.9 + prog * 0.25, sc);
        }
      }
      if (r.floatCore) {
        r.floatCore.position.y = 0.146 + Math.sin(t * 2.2 + ph) * 0.014;
        r.floatCore.rotation.y = t * 0.9 + ph;
      }
      if (r.glowMat) {
        r.glowMat.emissiveIntensity = 0.56 + Math.sin(t * 3.0 + ph) * 0.18;
      }
      if (r.pads) {
        for (const p of r.pads) {
          p.mesh.position.x = p.baseX + Math.sin(t * 1.4 + p.phase) * 0.005;
        }
      }
      if (r.topStar) {
        r.topStar.rotation.y = t * 0.7 + ph;
      }
      if (r.turntable) {
        r.turntable.rotation.y = t * 1.05 + ph;
      }
      if (r.windKey) {
        r.windKey.rotation.x = -t * 2.1;
      }
      if (r.scopeHead) {
        r.scopeHead.rotation.y = Math.sin(t * 0.65 + ph) * 0.09;
      }
      if (r.charm) {
        r.charm.rotation.z = Math.sin(t * 2.5 + ph) * 0.14;
      }
      if (r.crown) {
        r.crown.rotation.y = t * 0.8 + ph;
      }
      if (r.orbitGroup) {
        r.orbitGroup.rotation.y = t * 1.15 + ph;
        r.orbitGroup.position.y = (r.orbitGroup.userData?.baseY ?? r.orbitGroup.position.y);
      }
      if (r.streams) {
        for (const st of r.streams) {
          st.mat.emissiveIntensity = 0.54 + Math.sin(t * 3.8 + st.phase) * 0.22;
        }
      }
      if (r.fairies) {
        for (const f of r.fairies) {
          f.group.position.y = f.baseY + Math.sin(t * 2.8 + f.phase) * 0.022;
          f.group.position.z = 0.048 + Math.cos(t * 1.6 + f.phase) * 0.03;
          const flap = Math.sin(t * 14.0 + f.phase) * 0.36;
          f.wl.rotation.z = flap;
          f.wr.rotation.z = -flap;
        }
      }
    }
  }

  return {
    buildCampPropMesh,
    setCampProps,
    updateCampProps,
    getCatalogKeys: () => Object.keys(PROP_META),
    getCount: () => campPropsGroup.children.length,
    getActiveProps: () => activeCampProps.slice(),
    getDiagnostics: () => ({
      theme: resolveTheme(),
      count: campPropsGroup.children.length,
      activeProps: activeCampProps.slice(),
      assignments: placedAssignments.slice(),
    }),
  };
}
