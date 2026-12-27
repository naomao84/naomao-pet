/**
 * Workday Cairn 3D Asset & Assembly Engine — Round 2 High-Contrast PBR Edition
 * 100% Offline Three.js PBR/Physical sculptures (zero external CDN/textures).
 * High-contrast jewelry studio PMREM environment + 512px procedural CanvasTextures
 * + bumpMaps + flush Box3 contact stacking with inter-stone AO shadow discs.
 */

export function createCairn3DSubsystem(ctx) {
  const { THREE, renderer, scene, disposeSceneObject } = ctx;

  let studioEnvMap = null;
  let lastStateSig = '';
  let lastTopStoneMesh = null;
  let lastTopStoneTargetY = 0;
  const texCache = new Map();
  let rootGroup = new THREE.Group();
  rootGroup.name = 'WorkdayCairn3DRoot';
  if (scene) scene.add(rootGroup);

  let animRefs = {
    sparkles: [],
    crystals: [],
    fish: [],
    kelp: [],
    pellets: [],
    feedBoostLeft: 0.0,
    dropLayer: null,
    dropProgress: 1.0,
    completed: false,
  };
  let currentDiagnostics = {
    mode: 'idle',
    stoneCount: 0,
    stones: [],
    completed: false,
    hasEnvMap: false,
    hasAquarium: false,
    fishCount: 0,
  };

  // =========================================================================
  // 1. High-Contrast Jewelry Photography Studio PMREM Environment (100% Offline)
  //    Dark negative-fill walls + bright softbox strips create true 24K gold
  //    contrast, crisp crystal facets, and luminous clearcoat gem highlights.
  // =========================================================================
  function ensureStudioEnvMap() {
    if (studioEnvMap || !renderer || !THREE.PMREMGenerator) return studioEnvMap;
    try {
      const pmrem = new THREE.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();

      const canvas = document.createElement('canvas');
      canvas.width = 256;
      canvas.height = 128;
      const c = canvas.getContext('2d');
      c.scale(0.5, 0.5);
      // Warm sunlit studio light-tent (bright warm tabletop bounce prevents black/burnt-copper bottoms!)
      const bg = c.createLinearGradient(0, 0, 0, 256);
      bg.addColorStop(0.00, '#ffffff');
      bg.addColorStop(0.24, '#dce6f2');
      bg.addColorStop(0.44, '#8d8a86');
      bg.addColorStop(0.58, '#756f68');
      bg.addColorStop(0.76, '#d8cbbe');
      bg.addColorStop(1.00, '#ede4d8');
      c.fillStyle = bg;
      c.fillRect(0, 0, 512, 256);

      // Bright warm overhead softbox
      const topBox = c.createRadialGradient(256, 28, 8, 256, 28, 155);
      topBox.addColorStop(0.0, '#ffffff');
      topBox.addColorStop(0.58, 'rgba(255,251,244,0.90)');
      topBox.addColorStop(1.0, 'rgba(255,251,244,0.0)');
      c.fillStyle = topBox;
      c.fillRect(0, 0, 512, 136);

      // Crisp key softbox window (upper front-left)
      c.fillStyle = '#fffef9';
      c.fillRect(62, 40, 92, 66);
      // Warm champagne-gold bounce reflector (front-right)
      c.fillStyle = '#ffebad';
      c.fillRect(348, 54, 86, 56);
      // Cool sky fill strip
      c.fillStyle = '#bfe3ff';
      c.fillRect(212, 64, 70, 46);
      // Pastel prism accent bars (creates natural spectral glints on crystal & opal)
      c.fillStyle = '#7bf2ff';
      c.fillRect(156, 108, 38, 26);
      c.fillStyle = '#ffa6e0';
      c.fillRect(302, 104, 38, 26);
      // Soft medium-warm contrast cards (gentle satin contrast without pitch-black!)
      c.fillStyle = '#6c645c';
      c.fillRect(16, 118, 106, 42);
      c.fillRect(386, 124, 98, 42);

      const eqTex = new THREE.CanvasTexture(canvas);
      eqTex.mapping = THREE.EquirectangularReflectionMapping;
      eqTex.colorSpace = THREE.SRGBColorSpace;
      const rt = pmrem.fromEquirectangular(eqTex);
      studioEnvMap = rt.texture;
      if (scene) scene.environment = studioEnvMap;
      eqTex.dispose();
      pmrem.dispose();
      currentDiagnostics.hasEnvMap = true;
    } catch (_e) {
      studioEnvMap = null;
    }
    return studioEnvMap;
  }

  // =========================================================================
  // 2. Deterministic PRNG & High-Res Offline Procedural CanvasTextures
  // =========================================================================
  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function makeCanvasTex(size, drawFn, opts = {}) {
    if (typeof document === 'undefined') return null;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const c = canvas.getContext('2d');
    if (c) {
      if (opts.logicalSize && opts.logicalSize !== size) {
        const sc = size / opts.logicalSize;
        c.save();
        c.scale(sc, sc);
        drawFn(c, opts.logicalSize);
        c.restore();
      } else {
        drawFn(c, size);
      }
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = opts.linear ? THREE.NoColorSpace : THREE.SRGBColorSpace;
    const rx = opts.repeatX || 1, ry = opts.repeatY || 1;
    if (rx !== 1 || ry !== 1) {
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(rx, ry);
    }
    if (opts.shared) {
      tex.userData = tex.userData || {};
      tex.userData.shared = true;
    }
    tex.needsUpdate = true;
    return tex;
  }

  function getCachedTex(key, factoryFn) {
    if (texCache.has(key)) return texCache.get(key);
    const val = factoryFn();
    texCache.set(key, val);
    return val;
  }

  function makeAOContactTex() {
    return getCachedTex('ao_contact', () => makeCanvasTex(128, (c, s) => {
      const cx = s / 2;
      const g = c.createRadialGradient(cx, cx, 4, cx, cx, cx);
      g.addColorStop(0.0, 'rgba(18, 24, 38, 0.56)');
      g.addColorStop(0.55, 'rgba(18, 24, 38, 0.28)');
      g.addColorStop(1.0, 'rgba(18, 24, 38, 0.0)');
      c.fillStyle = g;
      c.fillRect(0, 0, s, s);
    }, { shared: true }));
  }

  function makeMineralStoneTex(baseHex, midHex, darkHex, lightHex, seed = 11) {
    return getCachedTex(`mineral_${baseHex}_${midHex}_${darkHex}_${lightHex}_${seed}`, () => {
      const colorTex = makeCanvasTex(192, (c, s) => {
        const rnd = mulberry32(seed);
        const grad = c.createLinearGradient(0, 0, 0, s);
        grad.addColorStop(0.0, lightHex);
        grad.addColorStop(0.45, baseHex);
        grad.addColorStop(1.0, midHex);
        c.fillStyle = grad;
        c.fillRect(0, 0, s, s);
        for (let i = 0; i < 65; i++) {
          const x = rnd() * s, y = rnd() * s, r = 8 + rnd() * 26;
          c.fillStyle = rnd() > 0.5 ? `${lightHex}2c` : `${darkHex}30`;
          c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
        }
        for (let i = 0; i < 650; i++) {
          const x = rnd() * s, y = rnd() * s, r = 0.7 + rnd() * 1.9;
          c.fillStyle = rnd() > 0.42 ? `${darkHex}68` : `${lightHex}54`;
          c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
        }
      }, { logicalSize: 256, shared: true });
      const bumpTex = makeCanvasTex(192, (c, s) => {
        const rnd = mulberry32(seed + 99);
        c.fillStyle = '#808080';
        c.fillRect(0, 0, s, s);
        for (let i = 0; i < 700; i++) {
          const v = Math.floor(96 + rnd() * 64);
          c.fillStyle = `rgb(${v},${v},${v})`;
          c.beginPath(); c.arc(rnd() * s, rnd() * s, 1.0 + rnd() * 2.2, 0, Math.PI * 2); c.fill();
        }
      }, { linear: true, logicalSize: 256, shared: true });
      return { colorTex, bumpTex };
    });
  }

  function makeRoseQuartzTexPair() {
    return getCachedTex('rose_quartz_pair', () => {
      // Crisp angular branching crystalline quartz fracture planes (no smooth airbrushed arcs)
      const veins = [
        [[24, 108], [136, 162], [218, 198], [308, 268], [414, 336], [492, 368]],
        [[58, 404], [142, 334], [218, 256], [286, 178], [374, 112], [462, 44]],
        [[218, 198], [244, 122], [272, 32]],
        [[218, 256], [192, 342], [224, 464]],
        [[142, 334], [64, 294], [18, 278]],
        [[308, 268], [392, 232], [478, 204]],
        [[136, 162], [112, 88], [146, 26]],
      ];
      const drawVeins = (c, outerCol, innerCol, outerW, innerW) => {
        c.lineCap = 'butt';
        c.lineJoin = 'miter';
        for (const v of veins) {
          c.strokeStyle = outerCol;
          c.lineWidth = outerW;
          c.beginPath();
          v.forEach(([x, y], idx) => (idx === 0 ? c.moveTo(x, y) : c.lineTo(x, y)));
          c.stroke();
          c.strokeStyle = innerCol;
          c.lineWidth = innerW;
          c.beginPath();
          v.forEach(([x, y], idx) => (idx === 0 ? c.moveTo(x, y) : c.lineTo(x, y)));
          c.stroke();
        }
      };
      const colorTex = makeCanvasTex(256, (c, s) => {
        const rnd = mulberry32(42);
        // Warm backlit translucent blush rose quartz (soft luminous rose, never muddy maroon)
        const grad = c.createRadialGradient(s * 0.46, s * 0.38, 26, s * 0.5, s * 0.5, s * 0.64);
        grad.addColorStop(0.00, '#fbdce0');
        grad.addColorStop(0.45, '#f0b6be');
        grad.addColorStop(0.80, '#df939e');
        grad.addColorStop(1.00, '#cd7e8a');
        c.fillStyle = grad;
        c.fillRect(0, 0, s, s);
        // Soft misty crystalline internal planes
        for (let i = 0; i < 65; i++) {
          const x = rnd() * s, y = rnd() * s, r = 18 + rnd() * 54;
          c.fillStyle = rnd() > 0.42 ? 'rgba(255,244,246,0.24)' : 'rgba(204,118,132,0.14)';
          c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
        }
        // Subtle translucent angular crystal facets
        c.fillStyle = 'rgba(255,248,250,0.18)';
        c.beginPath(); c.moveTo(136, 162); c.lineTo(286, 178); c.lineTo(218, 256); c.closePath(); c.fill();
        c.beginPath(); c.moveTo(218, 256); c.lineTo(308, 268); c.lineTo(224, 380); c.closePath(); c.fill();
        // Crisp thin hairline crystalline quartz cracks
        drawVeins(c, 'rgba(255,246,248,0.34)', 'rgba(255,253,254,0.92)', 6.5, 1.8);
      }, { logicalSize: 512, shared: true });
      const bumpTex = makeCanvasTex(256, (c, s) => {
        c.fillStyle = '#808080';
        c.fillRect(0, 0, s, s);
        drawVeins(c, '#747474', '#585858', 4.5, 1.6);
      }, { linear: true, logicalSize: 512, shared: true });
      return { colorTex, bumpTex };
    });
  }

  function makeOpalAuroraTex() {
    return getCachedTex('opal_aurora', () => makeCanvasTex(256, (c, s) => {
      const rnd = mulberry32(88);
      // Dreamy translucent lavender-periwinkle opal body (zero parallel Easter-egg stripes!)
      const bg = c.createRadialGradient(s * 0.48, s * 0.44, 24, s * 0.5, s * 0.5, s * 0.64);
      bg.addColorStop(0.00, '#d2ccf8');
      bg.addColorStop(0.44, '#a69ee4');
      bg.addColorStop(0.80, '#8882cf');
      bg.addColorStop(1.00, '#726ec0');
      c.fillStyle = bg;
      c.fillRect(0, 0, s, s);

      // Soft overlapping organic radial aurora mist clouds (feathered wisps of cyan, mint, peach-gold, magenta)
      const auroraClouds = [
        [152, 210, 148, 'rgba(116, 244, 255, 0.52)'],
        [278, 178, 138, 'rgba(150, 250, 220, 0.46)'],
        [296, 286, 152, 'rgba(255, 228, 140, 0.54)'],
        [192, 326, 144, 'rgba(255, 154, 222, 0.48)'],
        [372, 236, 126, 'rgba(148, 206, 255, 0.46)'],
        [114, 294, 118, 'rgba(182, 162, 255, 0.45)'],
        [244, 252, 112, 'rgba(255, 248, 220, 0.36)'],
      ];
      for (const [ax, ay, ar, col] of auroraClouds) {
        const g = c.createRadialGradient(ax, ay, 8, ax, ay, ar);
        g.addColorStop(0.0, col);
        g.addColorStop(0.58, col.replace(/0\.\d+\)/, '0.20)'));
        g.addColorStop(1.0, 'rgba(255,255,255,0.0)');
        c.fillStyle = g;
        c.beginPath(); c.arc(ax, ay, ar, 0, Math.PI * 2); c.fill();
      }

      // Fine twinkling white & golden-pastel stardust scattered organically throughout opal
      for (let i = 0; i < 200; i++) {
        const x = rnd() * s, y = rnd() * s, r = 0.8 + rnd() * 2.4;
        const pick = rnd();
        c.fillStyle = pick > 0.45 ? 'rgba(255,255,255,0.92)' : pick > 0.18 ? 'rgba(255,244,168,0.92)' : 'rgba(186,246,255,0.88)';
        c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
      }

      // 5 crisp bright white-gold internal 4-point star flares
      const stars = [
        [146, 266, 22], [312, 228, 25], [238, 324, 17],
        [374, 296, 15], [198, 174, 14],
      ];
      for (const [sx, sy, sr] of stars) {
        const sg = c.createRadialGradient(sx, sy, 1, sx, sy, sr * 1.25);
        sg.addColorStop(0, 'rgba(255,252,224,0.95)');
        sg.addColorStop(1, 'rgba(255,252,224,0.0)');
        c.fillStyle = sg;
        c.beginPath(); c.arc(sx, sy, sr * 1.25, 0, Math.PI * 2); c.fill();

        c.fillStyle = '#ffffff';
        c.beginPath();
        c.moveTo(sx, sy - sr);
        c.quadraticCurveTo(sx, sy, sx + sr, sy);
        c.quadraticCurveTo(sx, sy, sx, sy + sr);
        c.quadraticCurveTo(sx, sy, sx - sr, sy);
        c.quadraticCurveTo(sx, sy, sx, sy - sr);
        c.fill();
      }
    }, { logicalSize: 512, shared: true }));
  }

  function makeMossAgateBodyTex() {
    return getCachedTex('moss_agate_body', () => makeCanvasTex(256, (c, s) => {
      const rnd = mulberry32(314);
      // Rich celadon-jade-emerald glassy agate body with darker emerald edges
      const bg = c.createRadialGradient(s * 0.48, s * 0.42, 24, s * 0.5, s * 0.5, s * 0.58);
      bg.addColorStop(0.00, '#c7e2c8');
      bg.addColorStop(0.45, '#8bb893');
      bg.addColorStop(0.80, '#4f865d');
      bg.addColorStop(1.00, '#2e5d3c');
      c.fillStyle = bg;
      c.fillRect(0, 0, s, s);

      // Milky translucent chalcedony swirls
      for (let i = 0; i < 48; i++) {
        const x = rnd() * s, y = rnd() * s, r = 18 + rnd() * 52;
        c.fillStyle = rnd() > 0.5 ? 'rgba(232,248,232,0.22)' : 'rgba(38,88,48,0.20)';
        c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
      }
      // Feathery organic branching dendritic moss fronds suspended inside the stone
      const clusters = [
        [156, 316, 48], [324, 304, 52], [244, 244, 42],
        [98, 246, 38], [398, 256, 40], [220, 366, 36],
      ];
      for (const [cx, cy, spread] of clusters) {
        for (let b = 0; b < 26; b++) {
          const ang = rnd() * Math.PI * 2;
          const dist = Math.pow(rnd(), 0.7) * spread;
          const fx = cx + Math.cos(ang) * dist;
          const fy = cy + Math.sin(ang) * dist;
          c.strokeStyle = rnd() > 0.45 ? 'rgba(24, 74, 28, 0.74)' : 'rgba(54, 114, 44, 0.65)';
          c.lineWidth = 2.0 + rnd() * 3.5;
          c.lineCap = 'round';
          c.beginPath();
          c.moveTo(cx, cy);
          c.quadraticCurveTo((cx + fx) * 0.5 + (rnd() - 0.5) * 18, (cy + fy) * 0.5 + (rnd() - 0.5) * 18, fx, fy);
          c.stroke();
          // Tiny feathery moss tips
          c.fillStyle = 'rgba(28, 86, 30, 0.72)';
          c.beginPath();
          c.arc(fx, fy, 2.2 + rnd() * 4.2, 0, Math.PI * 2);
          c.fill();
        }
      }
    }, { logicalSize: 512, shared: true }));
  }

  function makeGoldenPebbleTexPair() {
    return getCachedTex('golden_pebble_pair', () => {
      // Paint rich 24K brushed hammered gold + recessed dark-bronze engraved 4-pt stars!
      const starCoords = [
        [94, 246, 22], [122, 284, 14],
        [188, 214, 24], [214, 258, 15],
        [356, 232, 20], [386, 266, 13],
      ];
      const drawEngravedStars = (c, col, lw) => {
        c.strokeStyle = col;
        c.lineWidth = lw;
        c.lineJoin = 'round';
        for (const [sx, sy, sr] of starCoords) {
          c.beginPath();
          c.moveTo(sx, sy - sr);
          c.quadraticCurveTo(sx, sy, sx + sr, sy);
          c.quadraticCurveTo(sx, sy, sx, sy + sr);
          c.quadraticCurveTo(sx, sy, sx - sr, sy);
          c.quadraticCurveTo(sx, sy, sx, sy - sr);
          c.closePath();
          c.stroke();
        }
      };
      const colorTex = makeCanvasTex(256, (c, s) => {
        const rnd = mulberry32(77);
        const grad = c.createLinearGradient(0, 0, 0, s);
        grad.addColorStop(0.00, '#fff2ba');
        grad.addColorStop(0.38, '#f4ca5c');
        grad.addColorStop(0.75, '#ddb03b');
        grad.addColorStop(1.00, '#ba8b26');
        c.fillStyle = grad;
        c.fillRect(0, 0, s, s);
        for (let i = 0; i < 240; i++) {
          const x = rnd() * s, y = rnd() * s, r = 3 + rnd() * 14;
          c.fillStyle = rnd() > 0.5 ? 'rgba(255,248,210,0.12)' : 'rgba(155,112,30,0.09)';
          c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
        }
        drawEngravedStars(c, 'rgba(255,248,204,0.68)', 4.2);
        drawEngravedStars(c, 'rgba(152,108,28,0.78)', 2.0);
      }, { logicalSize: 512, shared: true });
      const bumpTex = makeCanvasTex(256, (c, s) => {
        const rnd = mulberry32(177);
        c.fillStyle = '#808080';
        c.fillRect(0, 0, s, s);
        for (let i = 0; i < 160; i++) {
          const v = Math.floor(116 + rnd() * 24);
          c.fillStyle = `rgb(${v},${v},${v})`;
          c.beginPath(); c.arc(rnd() * s, rnd() * s, 4 + rnd() * 14, 0, Math.PI * 2); c.fill();
        }
        drawEngravedStars(c, '#3a3a3a', 3.4);
      }, { linear: true, logicalSize: 512, shared: true });
      return { colorTex, bumpTex };
    });
  }

  function makeCrystalPrismTex() {
    return getCachedTex('crystal_prism', () => makeCanvasTex(256, (c, s) => {
      // Airy luminous ice-white / pale-sky crystal base with concentrated lower-right rainbow caustics
      const grad = c.createLinearGradient(0, 0, s, s);
      grad.addColorStop(0.00, '#f7fbff');
      grad.addColorStop(0.24, '#e3f0ff');
      grad.addColorStop(0.48, '#c6dcf6');
      grad.addColorStop(0.68, '#b9e8fa');
      grad.addColorStop(0.84, '#ffd2ed');
      grad.addColorStop(1.00, '#fff0b3');
      c.fillStyle = grad;
      c.fillRect(0, 0, s, s);

      // Crisp internal translucent ice & prismatic rainbow refraction facets
      const shards = [
        { pts: [[0, 40], [210, 0], [280, 180], [80, 240]], col: 'rgba(255,255,255,0.72)' },
        { pts: [[180, 190], [380, 120], [470, 280], [260, 350]], col: 'rgba(104, 236, 255, 0.56)' },
        { pts: [[230, 270], [450, 210], [512, 380], [300, 440]], col: 'rgba(255, 148, 216, 0.54)' },
        { pts: [[130, 310], [330, 260], [380, 460], [170, 500]], col: 'rgba(255, 228, 122, 0.56)' },
        { pts: [[10, 220], [160, 170], [190, 370], [35, 430]], col: 'rgba(148, 178, 218, 0.38)' },
        { pts: [[330, 10], [500, 30], [480, 190], [310, 140]], col: 'rgba(166, 196, 234, 0.34)' },
      ];
      for (const sh of shards) {
        c.fillStyle = sh.col;
        c.beginPath();
        sh.pts.forEach(([x, y], i) => (i === 0 ? c.moveTo(x, y) : c.lineTo(x, y)));
        c.closePath();
        c.fill();
      }
    }, { logicalSize: 512, shared: true }));
  }

  function makeWoodRingTex() {
    return getCachedTex('wood_ring', () => makeCanvasTex(192, (c, s) => {
      c.fillStyle = '#bd9062';
      c.fillRect(0, 0, s, s);
      const cx = s / 2, cy = s / 2;
      for (let r = 118; r >= 8; r -= 9) {
        c.beginPath();
        c.arc(cx, cy, r, 0, Math.PI * 2);
        c.strokeStyle = r % 18 === 0 ? '#8c5d32' : '#a67647';
        c.lineWidth = 3.2;
        c.stroke();
      }
      c.strokeStyle = 'rgba(96,58,26,0.22)';
      c.lineWidth = 1.6;
      for (let i = 0; i < 16; i++) {
        const a = (i / 16) * Math.PI * 2;
        c.beginPath(); c.moveTo(cx, cy);
        c.lineTo(cx + Math.cos(a) * 120, cy + Math.sin(a) * 120);
        c.stroke();
      }
    }, { logicalSize: 256, shared: true }));
  }

  function makeWoodBarkTex() {
    return getCachedTex('wood_bark', () => makeCanvasTex(192, (c, s) => {
      const rnd = mulberry32(71);
      c.fillStyle = '#684226';
      c.fillRect(0, 0, s, s);
      for (let x = 0; x < s; x += 5) {
        c.fillStyle = rnd() > 0.5 ? '#4c2e18' : '#7f5433';
        c.fillRect(x, 0, 2 + rnd() * 4, s);
      }
      for (let i = 0; i < 65; i++) {
        c.fillStyle = 'rgba(38,20,8,0.48)';
        c.fillRect(rnd() * s, rnd() * s, 2.2, 16 + rnd() * 38);
      }
    }, { repeatX: 3, repeatY: 1, logicalSize: 256, shared: true }));
  }

  // =========================================================================
  // 3. Organic Asymmetrical Ovoid Pebble & Faceted Crystal Geometries
  // =========================================================================

  function makeRiverPebbleGeo(rx = 0.52, ry = 0.32, rz = 0.42, opts = {}) {
    const segsW = opts.segsW || 28;
    const segsH = opts.segsH || 20;
    const flatContact = opts.flatContact !== undefined ? opts.flatContact : 0.16;
    const asym = opts.asym !== undefined ? opts.asym : 0.06;
    const ovoidTaper = opts.ovoidTaper !== undefined ? opts.ovoidTaper : 0.11;
    const dimples = opts.dimples || null;
    const seed = opts.seed || 1;

    const geo = new THREE.SphereGeometry(1.0, segsW, segsH);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      let x = pos.getX(i);
      let y = pos.getY(i);
      let z = pos.getZ(i);

      // Gentle ovoid egg-taper (narrower on +X or -X end, eliminates boxy pill/capsule look!)
      const taperScale = 1.0 - ovoidTaper * x;
      const organic =
        1.0 +
        asym * Math.sin(x * 2.2 + seed) * Math.cos(z * 1.9 - seed * 0.5) +
        asym * 0.45 * Math.cos(y * 2.5 + x * 1.4 + seed);
      x *= rx * organic;
      z *= rz * organic * taperScale;

      let sy = y * (0.94 + 0.06 * taperScale);
      if (flatContact > 0) {
        const thresh = 1.0 - flatContact * 2.0;
        const ay = Math.abs(sy);
        if (ay > thresh) {
          const excess = (ay - thresh) / (flatContact * 2.0);
          sy = Math.sign(sy) * (thresh + excess * flatContact * 1.12);
        }
      }
      y = sy * ry;

      if (dimples) {
        for (const d of dimples) {
          const dx = x - d.x, dy = y - d.y, dz = z - d.z;
          const dist2 = dx * dx + dy * dy + dz * dz;
          const r2 = d.r * d.r;
          if (dist2 < r2) {
            const falloff = Math.cos((Math.sqrt(dist2) / d.r) * Math.PI * 0.5);
            const push = d.depth * falloff * falloff;
            const len = Math.max(0.001, Math.hypot(x, y, z));
            x -= (x / len) * push;
            y -= (y / len) * push;
            z -= (z / len) * push;
          }
        }
      }
      pos.setXYZ(i, x, y, z);
    }
    geo.computeVertexNormals();
    return geo;
  }

  function makeCrystalQuartzGeo(radius = 0.36, halfLen = 0.52, sides = 8) {
    const rings = [
      { y: -halfLen, r: 0.001 },
      { y: -halfLen * 0.78, r: radius * 0.60 },
      { y: -halfLen * 0.34, r: radius * 0.99 },
      { y: halfLen * 0.34, r: radius * 0.94 },
      { y: halfLen * 0.78, r: radius * 0.56 },
      { y: halfLen, r: 0.001 },
    ];
    const pts = rings.map((rg) => new THREE.Vector2(rg.r, rg.y));
    const lathe = new THREE.LatheGeometry(pts, sides);
    const pos = lathe.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
      pos.setXYZ(i, x * 1.08, y, z * 0.84);
    }
    const faceted = lathe.toNonIndexed();
    lathe.dispose();
    faceted.computeVertexNormals();
    return faceted;
  }

  function makeSparkle4Geo(r = 0.06, depth = 0.012) {
    const s = new THREE.Shape();
    const inn = r * 0.24;
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4;
      const rad = i % 2 === 0 ? r : inn;
      const x = Math.cos(a) * rad, y = Math.sin(a) * rad;
      if (i === 0) s.moveTo(x, y);
      else s.lineTo(x, y);
    }
    s.closePath();
    const geo = new THREE.ExtrudeGeometry(s, {
      depth,
      bevelEnabled: true,
      bevelThickness: depth * 0.35,
      bevelSize: r * 0.04,
      bevelSegments: 1,
    });
    geo.center();
    return geo;
  }

  function addSparkleStar(parent, x, y, z, r = 0.055, color = 0xffc845, em = 0.45) {
    const mat = new THREE.MeshStandardMaterial({
      color,
      emissive: color,
      emissiveIntensity: em,
      roughness: 0.22,
      metalness: 0.10,
    });
    const m = new THREE.Mesh(makeSparkle4Geo(r, r * 0.22), mat);
    m.position.set(x, y, z);
    m.userData.isSparkle = true;
    parent.add(m);
    return m;
  }

  // =========================================================================
  // 4. Individual 6 Cairn Stones + Rustic Velvet-Moss Wood Base
  // =========================================================================

  function buildWoodBaseMesh(opts = {}) {
    const radius = opts.radius || 0.72;
    const height = opts.height || 0.14;
    const withFlowers = Boolean(opts.withFlowers);
    const g = new THREE.Group();
    g.name = 'CairnWoodBase';

    const barkTex = makeWoodBarkTex();
    const ringTex = makeWoodRingTex();
    const barkMat = new THREE.MeshStandardMaterial({ map: barkTex, roughness: 0.90, metalness: 0.0, envMapIntensity: 0.35 });
    const topMat = new THREE.MeshStandardMaterial({ map: ringTex, roughness: 0.78, metalness: 0.0, envMapIntensity: 0.40 });

    const cylGeo = new THREE.CylinderGeometry(radius, radius * 1.03, height, 36, 2);
    const pos = cylGeo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
      if (Math.hypot(x, z) > radius * 0.5) {
        const a = Math.atan2(z, x);
        const wave = 1.0 + Math.sin(a * 7) * 0.022 + Math.cos(a * 11) * 0.015;
        pos.setXYZ(i, x * wave, y, z * wave);
      }
    }
    cylGeo.computeVertexNormals();
    const slice = new THREE.Mesh(cylGeo, [barkMat, topMat, barkMat]);
    slice.position.y = height * 0.5;
    g.add(slice);

    // Fine plush velvety green moss cushion hugging left & right rim arcs (120 tufts in 1 InstancedMesh!)
    const mossCols = [0x3c691e, 0x4f8226, 0x629930, 0x2f5416];
    const mossInstGeo = new THREE.DodecahedronGeometry(1.0, 0);
    const mossInstMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.96, metalness: 0.0, envMapIntensity: 0.25 });
    const mossInst = new THREE.InstancedMesh(mossInstGeo, mossInstMat, 120);
    const dummy = new THREE.Object3D();
    const tmpCol = new THREE.Color();
    const rnd = mulberry32(204);
    for (let i = 0; i < 120; i++) {
      const sideBias = (i % 2 === 0) ? 0.0 : Math.PI;
      const a = sideBias + (rnd() - 0.5) * 1.75;
      const dist = radius * (0.74 + rnd() * 0.24);
      const mr = 0.016 + rnd() * 0.022;
      dummy.position.set(Math.cos(a) * dist, height + mr * 0.26, Math.sin(a) * dist);
      dummy.scale.set(mr * 1.2, mr * (0.55 + rnd() * 0.35), mr * 1.15);
      dummy.rotation.set(rnd() * 3, rnd() * 3, rnd() * 3);
      dummy.updateMatrix();
      mossInst.setMatrixAt(i, dummy.matrix);
      mossInst.setColorAt(i, tmpCol.setHex(mossCols[i % mossCols.length]));
    }
    mossInst.instanceMatrix.needsUpdate = true;
    if (mossInst.instanceColor) mossInst.instanceColor.needsUpdate = true;
    g.add(mossInst);

    if (withFlowers) {
      const flCols = [0xf472b6, 0xfacc15, 0xffffff, 0x60a5fa];
      const grassMat = new THREE.MeshStandardMaterial({ color: 0x4e8626, roughness: 0.88 });
      const centerMat = new THREE.MeshStandardMaterial({ color: 0xeab308, roughness: 0.45 });
      const petalMats = flCols.map((col) => new THREE.MeshStandardMaterial({ color: col, roughness: 0.52 }));
      const bladeGeo = new THREE.ConeGeometry(0.011, 0.072, 5);
      const petalGeo = new THREE.SphereGeometry(0.015, 6, 5);
      const centerGeo = new THREE.SphereGeometry(0.011, 6, 5);
      const flowerSpots = [
        [-0.58, 0.28], [-0.46, 0.44], [0.56, 0.28], [0.44, 0.46],
        [-0.62, -0.16], [0.60, -0.14], [0.20, 0.60], [-0.22, 0.58],
      ];
      for (let i = 0; i < flowerSpots.length; i++) {
        const [fx, fz] = flowerSpots[i];
        const fg = new THREE.Group();
        fg.position.set(fx * (radius / 0.72), height + 0.012, fz * (radius / 0.72));
        for (let b = -1; b <= 1; b++) {
          const blade = new THREE.Mesh(bladeGeo, grassMat);
          blade.position.set(b * 0.014, 0.032, 0);
          blade.rotation.z = -b * 0.28;
          fg.add(blade);
        }
        const petalM = petalMats[i % petalMats.length];
        for (let p = 0; p < 5; p++) {
          const pa = (p / 5) * Math.PI * 2;
          const pet = new THREE.Mesh(petalGeo, petalM);
          pet.position.set(Math.cos(pa) * 0.019, 0.068, Math.sin(pa) * 0.019);
          pet.scale.set(1.0, 0.55, 1.0);
          fg.add(pet);
        }
        const center = new THREE.Mesh(centerGeo, centerMat);
        center.position.y = 0.072;
        fg.add(center);
        g.add(fg);
      }
    }
    g.userData.topY = height;
    return g;
  }

  function buildBaseRiverStone(variant = 'terracotta', opts = {}) {
    const rx = opts.rx || 0.56;
    const ry = opts.ry || 0.24;
    const rz = opts.rz || 0.46;
    const palettes = {
      terracotta: ['#b87966', '#945b4a', '#63382c', '#d19886', 17],
      taupe:      ['#9f8670', '#7e6753', '#544233', '#bc9f89', 23],
      grey:       ['#8e938f', '#6d726e', '#484d49', '#adb2ae', 31],
      cream:      ['#cec3ad', '#afa38c', '#7d725e', '#e3dac8', 47],
    };
    const [base, mid, dark, light, seed] = palettes[variant] || palettes.terracotta;
    const { colorTex, bumpTex } = makeMineralStoneTex(base, mid, dark, light, seed);
    const geo = makeRiverPebbleGeo(rx, ry, rz, { flatContact: 0.22, asym: 0.045, ovoidTaper: 0.06, seed });
    const mat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      map: colorTex,
      bumpMap: bumpTex,
      bumpScale: 0.012,
      roughness: 0.84,
      metalness: 0.0,
      envMapIntensity: 0.35,
    });
    const g = new THREE.Group();
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.y = ry;
    g.add(mesh);
    return g;
  }

  function buildCrystalQuartz(opts = {}) {
    ensureStudioEnvMap();
    const upright = Boolean(opts.upright);
    const scale = opts.scale || 1.0;
    const g = new THREE.Group();
    g.name = 'Stone_crystal_quartz';

    const crystalGrp = new THREE.Group();
    const radius = upright ? 0.29 * scale : 0.38 * scale;
    const halfLen = upright ? 0.48 * scale : 0.54 * scale;
    const outerGeo = makeCrystalQuartzGeo(radius, halfLen, 8);
    const prismTex = makeCrystalPrismTex();

    // Seamless single faceted crystal quartz (zero double-shell border halo!)
    const crystalMat = new THREE.MeshPhysicalMaterial({
      color: 0xf1f7ff,
      map: prismTex,
      emissive: 0xc2e2ff,
      emissiveMap: prismTex,
      emissiveIntensity: 0.18,
      roughness: 0.05,
      metalness: 0.10,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      iridescence: 1.0,
      iridescenceIOR: 1.45,
      iridescenceThicknessRange: [180, 560],
      flatShading: true,
      transparent: true,
      opacity: 0.88,
      envMapIntensity: 1.65,
    });
    const crystalMesh = new THREE.Mesh(outerGeo, crystalMat);
    crystalGrp.add(crystalMesh);

    // Subtle crisp ice-white facet ridge glints (zero dark grey wireframe box!)
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(outerGeo, 18),
      new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.40 })
    );
    crystalGrp.add(edges);

    if (upright) {
      crystalGrp.position.y = halfLen * 0.92;
    } else {
      crystalGrp.rotation.set(0.18, 0.26, -0.78);
      crystalGrp.position.y = radius * 1.12;
    }
    g.add(crystalGrp);

    // Vivid pastel pink/cyan/gold 4-pt sparkle stars clearly visible against white
    const spCoords = upright
      ? [[-0.38, halfLen * 1.25, 0.12, 0.070, 0xfbbf24], [0.38, halfLen * 1.42, 0.10, 0.064, 0xf472b6], [0.0, halfLen * 2.12, 0.08, 0.060, 0x38bdf8], [-0.30, halfLen * 0.65, 0.20, 0.048, 0xfbbf24]]
      : [[-0.50, 0.64, 0.12, 0.068, 0xf472b6], [0.50, 0.18, 0.18, 0.054, 0xf59e0b], [0.36, 0.68, 0.06, 0.048, 0x38bdf8]];
    for (const [sx, sy, sz, sr, col] of spCoords) {
      const sp = addSparkleStar(g, sx * scale, sy, sz * scale, sr * scale, col, 0.45);
      animRefs.sparkles.push({ mesh: sp, baseScale: 1.0, phase: sx * 5.0 });
    }
    animRefs.crystals.push({ mesh: crystalGrp, baseY: crystalGrp.position.y });
    return g;
  }

  function buildMossAgate(opts = {}) {
    ensureStudioEnvMap();
    const stacked = Boolean(opts.stacked);
    const rx = opts.rx || 0.50;
    const ry = opts.ry || (stacked ? 0.24 : 0.36);
    const rz = opts.rz || 0.42;
    const g = new THREE.Group();
    g.name = 'Stone_moss_agate';

    const bodyGrp = new THREE.Group();
    const flatC = stacked ? 0.20 : 0.08;
    const taper = stacked ? 0.06 : 0.13;

    // 1. Seamless glossy celadon-jade moss agate pebble (ZERO outer bubble-halo gap!)
    const agateTex = makeMossAgateBodyTex();
    const stoneGeo = makeRiverPebbleGeo(rx, ry, rz, { flatContact: flatC, asym: 0.05, ovoidTaper: taper, seed: 5 });
    const stoneMat = new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      map: agateTex,
      emissive: 0x22442a,
      emissiveIntensity: 0.08,
      roughness: 0.07,
      metalness: 0.0,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      envMapIntensity: 1.45,
    });
    const stoneMesh = new THREE.Mesh(stoneGeo, stoneMat);
    stoneMesh.position.y = ry;
    bodyGrp.add(stoneMesh);

    const rnd = mulberry32(419);

    // 2. Plush velvety green moss cushion draped asymmetrically on upper-right shoulder (130 tufts in 1 InstancedMesh!)
    const capCols = [0x3c6b1a, 0x528822, 0x6ba62d, 0x2f5714];
    const capInstGeo = new THREE.DodecahedronGeometry(1.0, 0);
    const capInstMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.96, metalness: 0.0, envMapIntensity: 0.25 });
    const capInst = new THREE.InstancedMesh(capInstGeo, capInstMat, 130);
    const dummy = new THREE.Object3D();
    const tmpCol = new THREE.Color();
    for (let i = 0; i < 130; i++) {
      const ang = rnd() * Math.PI * 2;
      const rad = Math.sqrt(rnd()) * rx * 0.54;
      const mx = rx * 0.22 + Math.cos(ang) * rad;
      const mz = rz * 0.06 + Math.sin(ang) * rad * 0.72;
      const normD = Math.min(0.92, Math.hypot(mx / rx, mz / rz));
      const domeY = ry + Math.sqrt(Math.max(0.08, 1.0 - normD * normD)) * ry * (stacked ? 0.88 : 0.96);
      // Thicker plush cushion mound near center of moss cap
      const cushionLift = Math.max(0, 1.0 - rad / (rx * 0.54)) * (stacked ? 0.020 : 0.046);
      const tr = (stacked ? 0.015 : 0.020) + rnd() * 0.016;
      dummy.position.set(mx, domeY + cushionLift, mz);
      dummy.scale.set(tr * 1.12, tr * (0.82 + rnd() * 0.42), tr * 1.06);
      dummy.rotation.set(rnd() * 3, rnd() * 3, rnd() * 3);
      dummy.updateMatrix();
      capInst.setMatrixAt(i, dummy.matrix);
      capInst.setColorAt(i, tmpCol.setHex(capCols[i % capCols.length]));
    }
    capInst.instanceMatrix.needsUpdate = true;
    if (capInst.instanceColor) capInst.instanceColor.needsUpdate = true;
    bodyGrp.add(capInst);

    // 3. Crystal-clear glistening water dewdrop perched prominently on moss cushion (zero milky grey!)
    if (!stacked) {
      const dropR = ry * 0.34;
      const dropGrp = new THREE.Group();
      dropGrp.position.set(rx * 0.24, ry * 2.02, rz * 0.14);
      // Faint green moss refraction crescent inside lower rim of clear dewdrop
      const dRim = new THREE.Mesh(
        new THREE.TorusGeometry(dropR * 0.80, dropR * 0.11, 10, 22),
        new THREE.MeshBasicMaterial({ color: 0x3b7330, transparent: true, opacity: 0.42 })
      );
      dRim.rotation.x = Math.PI / 2;
      dRim.position.y = -dropR * 0.24;
      dropGrp.add(dRim);

      const dropShell = new THREE.Mesh(
        new THREE.SphereGeometry(dropR, 22, 18),
        new THREE.MeshPhysicalMaterial({
          color: 0xf4fff8,
          roughness: 0.01,
          metalness: 0.02,
          clearcoat: 1.0,
          clearcoatRoughness: 0.01,
          transparent: true,
          opacity: 0.36,
          envMapIntensity: 2.2,
          depthWrite: false,
        })
      );
      dropShell.scale.set(1.10, 0.82, 1.06);
      dropGrp.add(dropShell);

      // Crisp bright white specular highlight pinpoint + secondary bounce dot
      const dHi = new THREE.Mesh(new THREE.SphereGeometry(dropR * 0.24, 10, 10), new THREE.MeshBasicMaterial({ color: 0xffffff }));
      dHi.position.set(-dropR * 0.34, dropR * 0.38, dropR * 0.62);
      dHi.scale.set(1.35, 0.65, 0.35);
      dropGrp.add(dHi);
      const dHi2 = new THREE.Mesh(new THREE.SphereGeometry(dropR * 0.12, 8, 8), new THREE.MeshBasicMaterial({ color: 0xffffff }));
      dHi2.position.set(dropR * 0.34, -dropR * 0.16, dropR * 0.68);
      dropGrp.add(dHi2);
      bodyGrp.add(dropGrp);

      // Tiny secondary glistening droplet on front slope
      const miniDrop = new THREE.Mesh(new THREE.SphereGeometry(dropR * 0.26, 12, 10), dropShell.material);
      miniDrop.position.set(-rx * 0.04, ry * 1.62, rz * 0.64);
      bodyGrp.add(miniDrop);
      bodyGrp.rotation.z = 0.12;
    }

    g.add(bodyGrp);
    return g;
  }

  function buildGoldenPebble(opts = {}) {
    ensureStudioEnvMap();
    const stacked = Boolean(opts.stacked);
    const rx = opts.rx || 0.54;
    const ry = opts.ry || (stacked ? 0.19 : 0.36);
    const rz = opts.rz || 0.42;
    const g = new THREE.Group();
    g.name = 'Stone_golden_pebble';

    const dimples = [
      { x: -rx * 0.06, y: ry * 0.46, z: rz * 0.68, r: rx * 0.40, depth: 0.065 },
      { x: rx * 0.28, y: -ry * 0.08, z: rz * 0.74, r: rx * 0.36, depth: 0.058 },
      { x: -rx * 0.44, y: -ry * 0.14, z: rz * 0.52, r: rx * 0.32, depth: 0.040 },
      { x: rx * 0.10, y: ry * 0.74, z: -rz * 0.12, r: rx * 0.36, depth: 0.042 },
    ];
    const geo = makeRiverPebbleGeo(rx, ry, rz, {
      flatContact: stacked ? 0.20 : 0.07,
      asym: 0.07,
      ovoidTaper: stacked ? 0.06 : 0.13,
      dimples,
      seed: 9,
    });
    const { colorTex, bumpTex } = makeGoldenPebbleTexPair();
    const goldMat = new THREE.MeshPhysicalMaterial({
      color: 0xf7cf65,
      map: colorTex,
      bumpMap: bumpTex,
      bumpScale: 0.022,
      metalness: 0.76,
      roughness: 0.28,
      clearcoat: 0.26,
      clearcoatRoughness: 0.18,
      emissive: 0x3b2606,
      emissiveIntensity: 0.16,
      envMapIntensity: 1.45,
    });
    const mesh = new THREE.Mesh(geo, goldMat);
    mesh.position.y = ry;
    if (!stacked) mesh.rotation.set(0.06, 0.10, 0.16);
    g.add(mesh);
    return g;
  }

  function buildStarlightOpal(opts = {}) {
    ensureStudioEnvMap();
    const stacked = Boolean(opts.stacked);
    const rx = opts.rx || 0.50;
    const ry = opts.ry || (stacked ? 0.18 : 0.35);
    const rz = opts.rz || 0.41;
    const g = new THREE.Group();
    g.name = 'Stone_starlight_opal';

    const opalTex = makeOpalAuroraTex();
    const geo = makeRiverPebbleGeo(rx, ry, rz, {
      flatContact: stacked ? 0.20 : 0.06,
      asym: 0.045,
      ovoidTaper: stacked ? 0.05 : 0.14,
      seed: 13,
    });
    // Single-pass saturated iridescent cabochon opal (opaque -> NEVER washes out on white!)
    const mat = new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      map: opalTex,
      emissive: 0xffffff,
      emissiveMap: opalTex,
      emissiveIntensity: 0.16,
      roughness: 0.07,
      metalness: 0.04,
      clearcoat: 1.0,
      clearcoatRoughness: 0.03,
      iridescence: 1.0,
      iridescenceIOR: 1.44,
      iridescenceThicknessRange: [200, 620],
      envMapIntensity: 1.65,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.y = ry;
    if (!stacked) mesh.rotation.set(0.08, -0.10, 0.34);
    g.add(mesh);
    return g;
  }

  function buildRoseRiverstone(opts = {}) {
    ensureStudioEnvMap();
    const stacked = Boolean(opts.stacked);
    const rx = opts.rx || 0.52;
    const ry = opts.ry || (stacked ? 0.19 : 0.35);
    const rz = opts.rz || 0.42;
    const g = new THREE.Group();
    g.name = 'Stone_rose_riverstone';

    const { colorTex, bumpTex } = makeRoseQuartzTexPair();
    const geo = makeRiverPebbleGeo(rx, ry, rz, {
      flatContact: stacked ? 0.20 : 0.07,
      asym: 0.05,
      ovoidTaper: stacked ? 0.06 : 0.13,
      seed: 21,
    });
    // Single-pass polished warm rose-quartz (opaque -> rich rose depth & crisp white veins!)
    const mat = new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      map: colorTex,
      bumpMap: bumpTex,
      bumpScale: 0.008,
      roughness: 0.12,
      metalness: 0.0,
      clearcoat: 1.0,
      clearcoatRoughness: 0.06,
      envMapIntensity: 1.25,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.y = ry;
    if (!stacked) mesh.rotation.set(0.06, 0.08, 0.22);
    g.add(mesh);
    return g;
  }

  // Helper: Flush Box3 vertical stacking with inter-stone AO shadow disc (ZERO air gaps!)
  function stackStoneFlush(parent, st, curTopY, aoTex, contactR, overlapFrac = 0.08) {
    parent.add(st);
    st.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(st);
    const h = Math.max(0.12, box.max.y - box.min.y);
    const overlap = h * overlapFrac;
    st.position.y += (curTopY - box.min.y) - overlap;
    st.updateMatrixWorld(true);
    const placedBox = new THREE.Box3().setFromObject(st);

    // Subtle dark AO contact disc right at the stone interface
    if (aoTex && contactR > 0.05) {
      const aoDisc = new THREE.Mesh(
        new THREE.PlaneGeometry(contactR * 2.1, contactR * 1.8),
        new THREE.MeshBasicMaterial({ map: aoTex, transparent: true, opacity: 0.42, depthWrite: false })
      );
      aoDisc.rotation.x = -Math.PI / 2;
      aoDisc.position.y = curTopY + 0.004;
      parent.add(aoDisc);
    }
    return placedBox.max.y;
  }

  function buildBaseCairnSet() {
    const g = new THREE.Group();
    g.name = 'Stone_base_cairn_stones';
    const aoTex = makeAOContactTex();
    const base = buildWoodBaseMesh({ radius: 0.72, height: 0.14, withFlowers: false });
    g.add(base);

    let topY = base.userData.topY;
    const specs = [
      { v: 'terracotta', rx: 0.60, ry: 0.21, rz: 0.50, rotY: 0.15 },
      { v: 'grey',       rx: 0.46, ry: 0.18, rz: 0.39, rotY: -0.35 },
      { v: 'cream',      rx: 0.34, ry: 0.16, rz: 0.30, rotY: 0.42 },
    ];
    for (const sp of specs) {
      const st = buildBaseRiverStone(sp.v, sp);
      st.rotation.y = sp.rotY;
      topY = stackStoneFlush(g, st, topY, aoTex, sp.rx * 0.88, 0.08);
    }
    return g;
  }

  function buildAmberFossil(opts = {}) {
    const g = new THREE.Group();
    const rx = opts.rx || 0.34, ry = opts.ry || 0.24, rz = opts.rz || 0.28;
    const mat = new THREE.MeshPhysicalMaterial({
      color: 0xd97706, emissive: 0x78350f, emissiveIntensity: 0.22,
      roughness: 0.14, metalness: 0.05, transmission: 0.42, thickness: 0.5, clearcoat: 0.9,
      envMap: studioEnvMap, envMapIntensity: 1.5,
    });
    const body = new THREE.Mesh(new THREE.DodecahedronGeometry(1, 0), mat);
    body.scale.set(rx, ry, rz);
    body.castShadow = true; body.receiveShadow = true;
    g.add(body);
    const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.11, 0), new THREE.MeshStandardMaterial({ color: 0x451a03, roughness: 0.5 }));
    core.position.set(0.02, 0.02, 0);
    g.add(core);
    g.userData.height = ry * 1.9;
    return g;
  }

  function buildAuroraFluorite(opts = {}) {
    const g = new THREE.Group();
    const rx = opts.rx || 0.33, ry = opts.ry || 0.30, rz = opts.rz || 0.28;
    const mat = new THREE.MeshPhysicalMaterial({
      color: 0x2dd4bf, emissive: 0x6d28d9, emissiveIntensity: 0.28,
      roughness: 0.12, metalness: 0.1, transmission: 0.48, iridescence: 0.8, clearcoat: 1.0,
      envMap: studioEnvMap, envMapIntensity: 1.7,
    });
    const crystal = new THREE.Mesh(new THREE.OctahedronGeometry(1, 0), mat);
    crystal.scale.set(rx, ry, rz);
    crystal.castShadow = true; crystal.receiveShadow = true;
    g.add(crystal);
    g.userData.height = ry * 1.95;
    return g;
  }

  function buildCelestialMeteorite(opts = {}) {
    const g = new THREE.Group();
    const rx = opts.rx || 0.36, ry = opts.ry || 0.27, rz = opts.rz || 0.32;
    const mat = new THREE.MeshStandardMaterial({
      color: 0x312e81, emissive: 0xfbbf24, emissiveIntensity: 0.32,
      roughness: 0.35, metalness: 0.72, envMap: studioEnvMap, envMapIntensity: 1.6,
    });
    const rock = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 0), mat);
    rock.scale.set(rx, ry, rz);
    rock.castShadow = true; rock.receiveShadow = true;
    g.add(rock);
    g.userData.height = ry * 1.9;
    return g;
  }

  function buildStoneMesh(stoneId, opts = {}) {
    ensureStudioEnvMap();
    if (stoneId === 'crystal_quartz') return buildCrystalQuartz(opts);
    if (stoneId === 'moss_agate') return buildMossAgate(opts);
    if (stoneId === 'golden_pebble') return buildGoldenPebble(opts);
    if (stoneId === 'starlight_opal') return buildStarlightOpal(opts);
    if (stoneId === 'rose_riverstone') return buildRoseRiverstone(opts);
    if (stoneId === 'amber_fossil') return buildAmberFossil(opts);
    if (stoneId === 'aurora_fluorite') return buildAuroraFluorite(opts);
    if (stoneId === 'celestial_meteorite') return buildCelestialMeteorite(opts);
    if (stoneId === 'base_cairn_stones') return buildBaseCairnSet();
    if (stoneId === 'base_terracotta' || stoneId === 'terracotta') return buildBaseRiverStone('terracotta', opts);
    if (stoneId === 'base_taupe' || stoneId === 'taupe') return buildBaseRiverStone('taupe', opts);
    if (stoneId === 'base_grey' || stoneId === 'grey') return buildBaseRiverStone('grey', opts);
    if (stoneId === 'base_cream' || stoneId === 'cream') return buildBaseRiverStone('cream', opts);
    return buildBaseRiverStone('grey', opts);
  }

  // =========================================================================
  // 5. Progressive 3-Stage Cairn Assembly & Live Workday State Mapping
  // =========================================================================

  const PRESET_SPECS = {
    starter: {
      withFlowers: false,
      baseRadius: 0.72,
      stones: [
        { id: 'base_taupe',      rx: 0.58, ry: 0.21, rz: 0.48, rotY: 0.10, stacked: true },
        { id: 'rose_riverstone', rx: 0.45, ry: 0.18, rz: 0.38, rotY: -0.18, stacked: true },
      ],
      extraSparkles: [[-0.56, 0.72, 0.15, 0.055, 0xfbbf24], [0.54, 0.48, 0.12, 0.044, 0xfbbf24]],
    },
    mid: {
      withFlowers: false,
      baseRadius: 0.76,
      stones: [
        { id: 'base_terracotta', rx: 0.62, ry: 0.22, rz: 0.52, rotY: 0.12, stacked: true },
        { id: 'base_grey',       rx: 0.51, ry: 0.19, rz: 0.43, rotY: -0.25, stacked: true },
        { id: 'moss_agate',      rx: 0.44, ry: 0.20, rz: 0.37, rotY: 0.10, stacked: true },
        { id: 'golden_pebble',   rx: 0.37, ry: 0.17, rz: 0.31, rotY: -0.08, stacked: true },
      ],
      extraSparkles: [[0.48, 1.38, 0.16, 0.058, 0xfbbf24], [-0.46, 0.98, 0.14, 0.045, 0xfbbf24]],
    },
    complete: {
      withFlowers: true,
      baseRadius: 0.82,
      stones: [
        { id: 'base_terracotta', rx: 0.68, ry: 0.22, rz: 0.56, rotY: 0.08, stacked: true },
        { id: 'base_grey',       rx: 0.56, ry: 0.19, rz: 0.47, rotY: -0.20, stacked: true },
        { id: 'moss_agate',      rx: 0.49, ry: 0.20, rz: 0.40, rotY: 0.08, stacked: true },
        { id: 'rose_riverstone', rx: 0.42, ry: 0.17, rz: 0.35, rotY: -0.14, stacked: true },
        { id: 'golden_pebble',   rx: 0.36, ry: 0.15, rz: 0.30, rotY: 0.06, stacked: true },
        { id: 'starlight_opal',  rx: 0.31, ry: 0.15, rz: 0.26, rotY: -0.10, stacked: true },
        { id: 'crystal_quartz',  upright: true, scale: 0.74, rotY: 0.18, stacked: true },
      ],
      extraSparkles: [
        [-0.38, 2.34, 0.16, 0.070, 0xfbbf24],
        [0.38, 2.44, 0.14, 0.064, 0xf472b6],
        [0.0, 2.84, 0.12, 0.058, 0x38bdf8],
      ],
    },
  };

  function buildCairnAssembly(presetOrSpec) {
    ensureStudioEnvMap();
    const spec = typeof presetOrSpec === 'string'
      ? (PRESET_SPECS[presetOrSpec] || PRESET_SPECS.complete)
      : (presetOrSpec || PRESET_SPECS.complete);

    const g = new THREE.Group();
    g.name = `CairnAssembly_${typeof presetOrSpec === 'string' ? presetOrSpec : 'custom'}`;
    const aoTex = makeAOContactTex();

    const base = buildWoodBaseMesh({
      radius: spec.baseRadius || 0.78,
      height: 0.14,
      withFlowers: Boolean(spec.withFlowers),
    });
    g.add(base);

    let topY = base.userData.topY;
    const stoneMeshes = [];
    const list = Array.isArray(spec.stones) ? spec.stones : [];
    for (let i = 0; i < list.length; i++) {
      const sCfg = list[i];
      const st = buildStoneMesh(sCfg.id, sCfg);
      st.position.x = sCfg.ox || 0;
      st.position.z = sCfg.oz || 0;
      st.rotation.y = sCfg.rotY || 0;
      const contactR = sCfg.rx ? sCfg.rx * 0.85 : 0.24;
      const overlap = sCfg.id === 'crystal_quartz' ? 0.10 : 0.09;
      topY = stackStoneFlush(g, st, topY, aoTex, contactR, overlap);
      stoneMeshes.push(st);
    }

    if (Array.isArray(spec.extraSparkles)) {
      for (const [sx, sy, sz, sr, col] of spec.extraSparkles) {
        const sp = addSparkleStar(g, sx, sy, sz, sr, col, 0.48);
        animRefs.sparkles.push({ mesh: sp, baseScale: 1.0, phase: sx * 4.2 + sy });
      }
    }

    g.userData.totalHeight = topY;
    g.userData.stoneMeshes = stoneMeshes;
    return g;
  }

  function clearRoot() {
    const disposedGeos = new Set();
    const disposedMats = new Set();
    const disposedTex = new Set();
    const texSlots = ['map', 'bumpMap', 'emissiveMap', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'alphaMap'];
    while (rootGroup.children.length > 0) {
      const ch = rootGroup.children[0];
      rootGroup.remove(ch);
      if (typeof disposeSceneObject === 'function') {
        disposeSceneObject(ch);
      } else {
        ch.traverse((o) => {
          if (o.geometry && !disposedGeos.has(o.geometry)) {
            disposedGeos.add(o.geometry);
            o.geometry.dispose();
          }
          if (o.material) {
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            for (const m of mats) {
              if (!m || disposedMats.has(m)) continue;
              disposedMats.add(m);
              for (let k = 0; k < texSlots.length; k++) {
                const t = m[texSlots[k]];
                if (t && !disposedTex.has(t) && !(t.userData && t.userData.shared) && typeof t.dispose === 'function') {
                  disposedTex.add(t);
                  t.dispose();
                }
              }
              m.dispose();
            }
          }
        });
      }
    }
    animRefs.sparkles = [];
    animRefs.crystals = [];
    animRefs.fish = [];
    animRefs.kelp = [];
    animRefs.pellets = [];
    animRefs.dropLayer = null;
    lastTopStoneMesh = null;
    lastTopStoneTargetY = 0;
  }

  // =========================================================================
  // 6. Option B: 3D Zen Pond / Mini Aquarium Ring & Procedural Swimming Fish
  //    Wraps low around the mossy wood-slice island so all 7 cairn stones
  //    stay 100% unobstructed while caught fish swim around the base!
  // =========================================================================
  function buildSwimmingFishMesh(spec = {}) {
    const fg = new THREE.Group();
    const sc = Number(spec.size || 1.0) * 0.068;
    const bodyCol = new THREE.Color(spec.color || '#fb923c');
    const accCol = new THREE.Color(spec.accent || '#fde047');
    const bodyMat = new THREE.MeshPhysicalMaterial({
      color: bodyCol,
      roughness: 0.22,
      metalness: 0.12,
      clearcoat: 0.85,
      emissive: bodyCol,
      emissiveIntensity: spec.rarity === 'Legendary' || spec.rarity === 'Epic' ? 0.26 : 0.08,
    });
    const finMat = new THREE.MeshStandardMaterial({
      color: accCol,
      roughness: 0.30,
      transparent: true,
      opacity: 0.86,
      side: THREE.DoubleSide,
    });
    const eyeMat = new THREE.MeshBasicMaterial({ color: 0x111827 });

    // Streamlined body pointing along +Z
    const body = new THREE.Mesh(new THREE.SphereGeometry(sc, 10, 8), bodyMat);
    body.scale.set(0.62, 0.78, 1.55);
    fg.add(body);

    // Cute dot eyes
    for (const s of [-1, 1]) {
      const e = new THREE.Mesh(new THREE.SphereGeometry(sc * 0.18, 6, 6), eyeMat);
      e.position.set(s * sc * 0.44, sc * 0.20, sc * 0.95);
      fg.add(e);
    }

    // Dorsal fin
    const dorsal = new THREE.Mesh(new THREE.ConeGeometry(sc * 0.45, sc * 0.95, 4), finMat);
    dorsal.position.set(0, sc * 0.78, -sc * 0.15);
    dorsal.rotation.x = -0.55;
    dorsal.scale.set(0.28, 1.0, 1.0);
    fg.add(dorsal);

    // Animated wagging tail pivot at rear (-Z)
    const tailPivot = new THREE.Group();
    tailPivot.position.set(0, 0, -sc * 1.28);
    const tail = new THREE.Mesh(new THREE.ConeGeometry(sc * 0.68, sc * 1.25, 4), finMat);
    tail.rotation.x = Math.PI / 2;
    tail.position.z = -sc * 0.42;
    tail.scale.set(0.24, 1.0, 1.0);
    tailPivot.add(tail);
    fg.add(tailPivot);

    fg.userData.tailPivot = tailPivot;
    return fg;
  }

  function buildAquariumPondRing(fishList = [], islandRadius = 0.80) {
    const aq = new THREE.Group();
    aq.name = 'CairnZenAquariumRing';
    const outerR = Math.max(1.18, islandRadius + 0.38);
    const wallH = 0.24;

    // Warm river-sand bottom bed
    const sandMat = new THREE.MeshStandardMaterial({ color: 0xdccaa8, roughness: 0.90, metalness: 0.0 });
    const bed = new THREE.Mesh(new THREE.CylinderGeometry(outerR - 0.02, outerR - 0.04, 0.045, 36), sandMat);
    bed.position.y = 0.022;
    aq.add(bed);

    // Subtle river pebbles & swaying emerald kelp fronds around moat floor
    const kelpMat = new THREE.MeshStandardMaterial({ color: 0x2e8b57, roughness: 0.65 });
    const pebbleMat = new THREE.MeshStandardMaterial({ color: 0x9ca3af, roughness: 0.85 });
    const pebbleGeo = new THREE.SphereGeometry(0.036, 7, 6);
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2 + 0.25;
      const kr = islandRadius + 0.20 + (i % 2) * 0.07;
      const kelp = new THREE.Mesh(new THREE.ConeGeometry(0.026, 0.14 + (i % 3) * 0.025, 5), kelpMat);
      kelp.position.set(Math.cos(a) * kr, 0.10, Math.sin(a) * kr);
      aq.add(kelp);
      animRefs.kelp.push({ mesh: kelp, phase: i * 0.9 });

      const peb = new THREE.Mesh(pebbleGeo, pebbleMat);
      peb.position.set(Math.cos(a + 0.35) * (islandRadius + 0.24), 0.048, Math.sin(a + 0.35) * (islandRadius + 0.24));
      peb.scale.set(1.2, 0.55, 1.0);
      aq.add(peb);
    }

    // Translucent aqua water moat volume
    const waterMat = new THREE.MeshPhysicalMaterial({
      color: 0x7dd3fc,
      emissive: 0x0ea5e9,
      emissiveIntensity: 0.12,
      roughness: 0.08,
      metalness: 0.0,
      clearcoat: 1.0,
      transparent: true,
      opacity: 0.30,
      depthWrite: false,
    });
    const water = new THREE.Mesh(new THREE.CylinderGeometry(outerR - 0.025, outerR - 0.035, wallH * 0.80, 36), waterMat);
    water.position.y = 0.042 + wallH * 0.40;
    aq.add(water);

    // Crystal-clear circular glass bowl wall + smooth rim lip
    const glassMat = new THREE.MeshPhysicalMaterial({
      color: 0xe0f2fe,
      roughness: 0.04,
      metalness: 0.05,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      transparent: true,
      opacity: 0.24,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    const wall = new THREE.Mesh(new THREE.CylinderGeometry(outerR, outerR - 0.02, wallH, 36, 1, true), glassMat);
    wall.position.y = 0.03 + wallH * 0.5;
    aq.add(wall);

    const rimLip = new THREE.Mesh(
      new THREE.TorusGeometry(outerR, 0.017, 10, 36),
      new THREE.MeshPhysicalMaterial({ color: 0xf0f9ff, roughness: 0.06, clearcoat: 1.0, transparent: true, opacity: 0.62 })
    );
    rimLip.rotation.x = Math.PI / 2;
    rimLip.position.y = 0.03 + wallH;
    aq.add(rimLip);

    // Swimming 3D fish orbiting around the central Cairn island
    const list = Array.isArray(fishList) ? fishList.slice(0, 12) : [];
    for (let i = 0; i < list.length; i++) {
      const fMesh = buildSwimmingFishMesh(list[i]);
      const angle = (i / Math.max(1, list.length)) * Math.PI * 2;
      const orbitR = islandRadius + 0.15 + (i % 3) * 0.075;
      const baseY = 0.10 + (i % 3) * 0.038;
      const dir = i % 2 === 0 ? 1 : -1;
      const speed = (0.36 + (i % 4) * 0.09) * dir;
      fMesh.position.set(Math.cos(angle) * orbitR, baseY, Math.sin(angle) * orbitR);
      fMesh.rotation.y = -angle + (dir > 0 ? 0 : Math.PI);
      aq.add(fMesh);
      animRefs.fish.push({ mesh: fMesh, tail: fMesh.userData.tailPivot, angle, orbitR, baseY, speed, dir, phase: i * 1.3 });
    }

    // Floating golden food pellets (hidden until feedFish() is triggered)
    const pelMat = new THREE.MeshStandardMaterial({ color: 0xfde047, emissive: 0xfacc15, emissiveIntensity: 0.45, roughness: 0.3 });
    const pelGeo = new THREE.SphereGeometry(0.016, 6, 6);
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2 + 0.4;
      const pel = new THREE.Mesh(pelGeo, pelMat);
      pel.position.set(Math.cos(a) * (islandRadius + 0.22), 0.23, Math.sin(a) * (islandRadius + 0.22));
      pel.visible = false;
      aq.add(pel);
      animRefs.pellets.push({ mesh: pel, baseY: 0.23, phase: i * 0.8 });
    }
    return aq;
  }

  function feedFish() {
    animRefs.feedBoostLeft = 3.2;
    for (const p of animRefs.pellets) {
      p.mesh.visible = true;
    }
    return { fed: true, fishCount: animRefs.fish.length };
  }

  function setCairnState(payload = {}) {
    const layers = Array.isArray(payload.layers) ? payload.layers : [];
    const completed = Boolean(payload.completed_today);
    const animateDrop = Boolean(payload.animate_drop);
    const stonesPlaced = Number(payload.stones_placed || 0);

    const heroSequence = [
      'base_terracotta',
      'base_grey',
      'moss_agate',
      'rose_riverstone',
      'golden_pebble',
      'starlight_opal',
      'crystal_quartz',
    ];
    let visibleCount = layers.length;
    if (visibleCount === 0 && stonesPlaced > 0) visibleCount = 1;
    if (completed) visibleCount = Math.max(visibleCount, 7);
    visibleCount = Math.min(7, visibleCount);

    const stones = [];
    const radii = [
      [0.68, 0.22, 0.56],
      [0.56, 0.19, 0.47],
      [0.49, 0.20, 0.40],
      [0.42, 0.17, 0.35],
      [0.36, 0.15, 0.30],
      [0.31, 0.15, 0.26],
      [0.28, 0.34, 0.26],
    ];
    for (let i = 0; i < visibleCount; i++) {
      const layerObj = layers[i] || {};
      const rareKey = String(layerObj.rare_key || '');
      let id = heroSequence[i];
      if (i >= 2 && i < 6 && rareKey && ['moss_agate', 'rose_riverstone', 'golden_pebble', 'starlight_opal', 'crystal_quartz'].includes(rareKey)) {
        id = rareKey;
      }
      const [rx, ry, rz] = radii[i];
      if (i === 6) {
        stones.push({ id: 'crystal_quartz', upright: true, scale: 0.74, rotY: 0.18, stacked: true });
      } else {
        stones.push({ id, rx, ry, rz, rotY: (i % 2 === 0 ? 0.10 : -0.16), stacked: true });
      }
    }

    const enableAquarium = payload.enable_aquarium !== false;
    const fishList = Array.isArray(payload.aquarium_fish)
      ? payload.aquarium_fish
      : [
          { id: 'killifish', color: '#fb923c', accent: '#fed7aa', size: 0.90, rarity: 'Common' },
          { id: 'goldfish', color: '#ef4444', accent: '#fde047', size: 1.05, rarity: 'Common' },
        ];
    const fishSig = enableAquarium
      ? fishList.slice(0, 12).map((f) => `${f.id || ''}:${f.color || ''}:${f.size || ''}`).join(',')
      : 'off';
    const nextSig = `${completed ? 1 : 0}|${stones.map((s) => s.id).join(',')}|${fishSig}`;

    // Skip expensive full scene teardown/rebuild when visual composition is unchanged
    if (nextSig === lastStateSig && rootGroup.children.length > 0) {
      if (animateDrop && lastTopStoneMesh) {
        animRefs.dropLayer = { mesh: lastTopStoneMesh, targetY: lastTopStoneTargetY };
        animRefs.dropProgress = 0.0;
      }
      return currentDiagnostics;
    }

    clearRoot();
    lastStateSig = nextSig;

    const assembly = buildCairnAssembly({
      withFlowers: completed || visibleCount >= 5,
      baseRadius: 0.80,
      stones,
      extraSparkles: completed ? PRESET_SPECS.complete.extraSparkles : [],
    });

    if (enableAquarium) {
      // Elevate cairn wood-slice island slightly so it sits proudly inside the Zen aquarium moat
      assembly.position.y = 0.055;
      const aqRing = buildAquariumPondRing(fishList, 0.80);
      rootGroup.add(aqRing);
    }
    rootGroup.add(assembly);

    if (assembly.userData.stoneMeshes.length > 0) {
      lastTopStoneMesh = assembly.userData.stoneMeshes[assembly.userData.stoneMeshes.length - 1];
      lastTopStoneTargetY = lastTopStoneMesh.position.y;
    }
    if (animateDrop && lastTopStoneMesh) {
      animRefs.dropLayer = { mesh: lastTopStoneMesh, targetY: lastTopStoneTargetY };
      animRefs.dropProgress = 0.0;
    } else {
      animRefs.dropProgress = 1.0;
    }
    animRefs.completed = completed;

    currentDiagnostics = {
      mode: completed ? 'complete' : `layers_${visibleCount}`,
      stoneCount: visibleCount,
      stones: stones.map((s) => s.id),
      completed,
      hasEnvMap: Boolean(studioEnvMap),
      hasAquarium: enableAquarium,
      fishCount: enableAquarium ? animRefs.fish.length : 0,
    };
    return currentDiagnostics;
  }

  function update(elapsedSec, dt = 0.033) {
    const t = Number(elapsedSec) || 0;
    if (animRefs.dropLayer && animRefs.dropProgress < 1.0) {
      animRefs.dropProgress = Math.min(1.0, animRefs.dropProgress + dt * 2.4);
      const p = animRefs.dropProgress;
      const bounce = p < 0.75
        ? Math.pow(1.0 - p / 0.75, 2) * 0.55
        : Math.sin(((p - 0.75) / 0.25) * Math.PI) * 0.05;
      animRefs.dropLayer.mesh.position.y = animRefs.dropLayer.targetY + bounce;
    }
    for (let i = 0; i < animRefs.sparkles.length; i++) {
      const sp = animRefs.sparkles[i];
      const sc = 0.78 + Math.sin(t * 2.6 + sp.phase) * 0.24;
      sp.mesh.scale.setScalar(sc);
      sp.mesh.rotation.z = Math.sin(t * 1.4 + sp.phase) * 0.22;
    }
    for (let i = 0; i < animRefs.crystals.length; i++) {
      animRefs.crystals[i].mesh.rotation.y += dt * 0.35;
    }
    // Animate Zen aquarium kelp, swimming fish & feeding pellets
    const feeding = animRefs.feedBoostLeft > 0;
    if (feeding) {
      animRefs.feedBoostLeft = Math.max(0, animRefs.feedBoostLeft - dt);
      if (animRefs.feedBoostLeft <= 0) {
        for (const p of animRefs.pellets) p.mesh.visible = false;
      }
    }
    for (let i = 0; i < animRefs.kelp.length; i++) {
      const k = animRefs.kelp[i];
      k.mesh.rotation.z = Math.sin(t * 1.8 + k.phase) * 0.12;
    }
    for (let i = 0; i < animRefs.fish.length; i++) {
      const f = animRefs.fish[i];
      const spdMult = feeding ? 2.1 : 1.0;
      f.angle += dt * f.speed * spdMult;
      const rBob = f.orbitR + Math.sin(t * 1.6 + f.phase) * 0.024;
      const yLift = feeding ? 0.045 : 0.0;
      f.mesh.position.set(
        Math.cos(f.angle) * rBob,
        Math.min(0.21, f.baseY + yLift + Math.sin(t * 2.4 + f.phase) * 0.015),
        Math.sin(f.angle) * rBob
      );
      f.mesh.rotation.y = -f.angle + (f.dir > 0 ? 0 : Math.PI);
      if (f.tail) {
        f.tail.rotation.y = Math.sin(t * (feeding ? 16.0 : 8.5) + f.phase) * 0.42;
      }
    }
    if (feeding) {
      for (const p of animRefs.pellets) {
        p.mesh.position.y = p.baseY + Math.sin(t * 4.0 + p.phase) * 0.008;
      }
    }
  }

  function hasActiveMotion() {
    return Boolean(
      animRefs.fish.length > 0
      || animRefs.sparkles.length > 0
      || animRefs.crystals.length > 0
      || animRefs.feedBoostLeft > 0
      || (animRefs.dropLayer && animRefs.dropProgress < 1.0)
    );
  }

  return {
    ensureStudioEnvMap,
    buildWoodBaseMesh,
    buildStoneMesh,
    buildCairnAssembly,
    buildAquariumPondRing,
    feedFish,
    setCairnState,
    update,
    hasActiveMotion,
    getRoot: () => rootGroup,
    getDiagnostics: () => ({ ...currentDiagnostics }),
  };
}
