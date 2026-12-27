/**
 * naomao-pet v25 — Offline Juice, Audio (SFX + Procedural ASMR), Squash VFX,
 * Synergy Aura Halos, Cozy Vinyl Light Rig, Desk Poster, Cozy Companion & Adaptive FPS.
 * 100% offline (NFR-02): zero external URLs or CDN requests.
 */
(function initJuiceAudioV25Global() {
  'use strict';

  const DEFAULT_BALANCE = {
    adaptive_fps: {
      active_fps: 60,
      idle_fps: 30,
      deep_idle_fps: 15,
      idle_timeout_sec: 60,
      deep_idle_timeout_sec: 180,
      gacha_fps: 22,
      ultra_still_fps: 4,
      ultra_still_timeout_sec: 4,
    },
    audio: {
      default_sfx_volume: 0.65,
      default_asmr_volume: 0.35,
      sfx_catalog: {
        coin_insert: { file: 'assets/sfx/sfx_coin_insert.wav', gain: 0.8, cooldown_ms: 120, is_existing: true },
        capsule_rattle: { file: 'assets/sfx/sfx_capsule_rattle.wav', gain: 0.75, cooldown_ms: 200, is_existing: true },
        crack_tease: { file: 'assets/sfx/sfx_crack_tease.wav', gain: 0.8, cooldown_ms: 200, is_existing: true },
        pop_open: { file: 'assets/sfx/sfx_pop_open.wav', gain: 0.85, cooldown_ms: 180, is_existing: true },
        reveal_low: { file: 'assets/sfx/sfx_reveal_low.wav', gain: 0.8, cooldown_ms: 250, is_existing: true },
        reveal_high: { file: 'assets/sfx/sfx_reveal_high.wav', gain: 0.9, cooldown_ms: 300, is_existing: true },
        new_badge: { file: 'assets/sfx/sfx_new_badge.wav', gain: 0.85, cooldown_ms: 300, is_existing: true },
        pet_tap: { file: 'assets/sfx/sfx_pet_tap.wav', gain: 0.65, cooldown_ms: 150, is_existing: false },
        seed_pop: { file: 'assets/sfx/sfx_seed_pop.wav', gain: 0.55, cooldown_ms: 250, is_existing: false },
        bonus_capsule_chime: { file: 'assets/sfx/sfx_bonus_capsule_chime.wav', gain: 0.85, cooldown_ms: 500, is_existing: false },
        synergy_chime: { file: 'assets/sfx/sfx_synergy_chime.wav', gain: 0.75, cooldown_ms: 600, is_existing: false },
        visitor_bell: { file: 'assets/sfx/sfx_visitor_bell.wav', gain: 0.7, cooldown_ms: 1000, is_existing: false },
        whisper_soft: { file: 'assets/sfx/sfx_whisper_soft.wav', gain: 0.5, cooldown_ms: 1000, is_existing: false },
        diary_page: { file: 'assets/sfx/sfx_diary_page.wav', gain: 0.6, cooldown_ms: 400, is_existing: false },
        cairn_stack: { file: 'assets/sfx/sfx_cairn_stack.wav', gain: 0.7, cooldown_ms: 250, is_existing: false },
      },
    },
    synergies: [
      { id: 'camping_set', aura_color: '#FF9E57' },
      { id: 'stargazer_set', aura_color: '#7C8CFF' },
      { id: 'archivist_set', aura_color: '#B884FF' },
      { id: 'barista_set', aura_color: '#D98C4A' },
      { id: 'garden_fisher_set', aura_color: '#63D471' },
      { id: 'royal_melody_set', aura_color: '#FFD54F' },
    ],
  };

  // Extra daily interaction SFX metadata (pure offline WebAudio synthesis)
  const EXTRA_SFX_META = {
    pet: { gain: 0.65, cooldown_ms: 140 },
    click: { gain: 0.55, cooldown_ms: 90 },
    jump: { gain: 0.65, cooldown_ms: 180 },
    land: { gain: 0.60, cooldown_ms: 150 },
    window_tap: { gain: 0.60, cooldown_ms: 160 },
    grab: { gain: 0.65, cooldown_ms: 150 },
    drop: { gain: 0.65, cooldown_ms: 150 },
    stone_clack: { gain: 0.70, cooldown_ms: 180 },
    input_tap_1: { gain: 0.35, cooldown_ms: 65 },
    input_tap_2: { gain: 0.35, cooldown_ms: 65 },
    input_tap_3: { gain: 0.35, cooldown_ms: 65 },
    letter_arrive: { gain: 0.70, cooldown_ms: 400 },
    focus_start: { gain: 0.72, cooldown_ms: 400 },
    focus_end: { gain: 0.78, cooldown_ms: 400 },
  };

  const ASMR_LAYER_ALIASES = {
    rain: 'rain',
    rain_soft: 'rain',
    campfire: 'campfire',
    fireplace: 'campfire',
    white_noise: 'white_noise',
    forest_wind: 'forest_wind',
    cafe_hum: 'cafe_hum',
    none: 'none',
  };

  const VALID_LOCAL_POSTER_RE = /^\/assets\/[A-Za-z0-9_./-]+\.(png|jpg|jpeg|webp)$/i;
  const VALID_HEX_RE = /^#[0-9A-Fa-f]{6}$/;

  let balance = JSON.parse(JSON.stringify(DEFAULT_BALANCE));
  let sfxVolume = balance.audio.default_sfx_volume;
  let asmrVolume = balance.audio.default_asmr_volume;
  let audioMuted = false;
  let activeAsmrLayer = 'none';
  let asmrEnabled = false;
  let audioSuspended = false;

  // Single shared lazy AudioContext (zero per-call AudioContext leaks)
  let audioCtx = null;
  let sharedNoiseBuffer = null;
  const decodedWavCache = new Map();
  const wavLoadingPromises = new Map();
  const lastSfxTimeMs = new Map();
  const activeSfxVoices = new Set();
  const MAX_CONCURRENT_SFX = 12;

  let asmrNodes = [];
  let asmrGainNode = null;
  let asmrCrackleTimer = 0;

  // 3D scene context bound from index.html
  let sceneCtx = null;

  // Squash-and-stretch spring state (Y: 0.82 -> 1.12 -> 1.0 with 0.04s elastic recoil)
  const squashState = {
    active: false,
    elapsed: 0,
    durationSec: 0.42,
    recoilSec: 0.04,
    intensity: 0,
    scaleY: 1.0,
    velY: 0.0,
    kind: 'tap',
  };

  // Pooled burst particles (1 shared SphereGeometry + 1 shared MeshBasicMaterial)
  const PARTICLE_POOL_SIZE = 24;
  let particleGroup = null;
  let particleGeo = null;
  let particleMat = null;
  const particlePool = [];
  let activeParticles = 0;

  // Pooled synergy aura halos (1 shared TorusGeometry + reusable materials)
  const AURA_SLOT_COUNT = 4;
  let auraGroup = null;
  let auraGeo = null;
  const auraMeshes = [];
  const activeSynergies = new Map(); // id -> hexColor

  // Desk 3D poster frame
  let posterGroup = null;
  let posterPlane = null;
  let posterTex = null;
  let posterLoader = null;

  // Procedural cozy companion visitor/guest state
  let guestDismissTimer = 0;
  let guestBobTime = 0;

  // Adaptive FPS state (REQ-10.2)
  let adaptiveMode = 'auto';
  const adaptiveConfig = Object.assign({}, DEFAULT_BALANCE.adaptive_fps);

  // ---------------------------------------------------------------------------
  // 1. Offline Balance Loader (Loopback /assets/data/fun_balance_v25.json)
  // ---------------------------------------------------------------------------
  function loadLocalBalance() {
    if (typeof fetch !== 'function' || typeof window === 'undefined') return;
    if (window.location && window.location.protocol === 'file:') return;
    fetch('/assets/data/fun_balance_v25.json', { cache: 'force-cache' })
      .then((res) => (res && res.ok ? res.json() : null))
      .then((data) => {
        if (!data || typeof data !== 'object') return;
        balance = data;
        if (data.adaptive_fps && typeof data.adaptive_fps === 'object') {
          Object.assign(adaptiveConfig, data.adaptive_fps);
        }
        if (data.audio) {
          if (typeof data.audio.default_sfx_volume === 'number') sfxVolume = clamp01(data.audio.default_sfx_volume);
          if (typeof data.audio.default_asmr_volume === 'number') asmrVolume = clamp01(data.audio.default_asmr_volume);
        }
      })
      .catch(() => {
        // Offline fallback already populated in DEFAULT_BALANCE
      });
  }

  function clamp01(v) {
    const n = Number(v);
    if (!Number.isFinite(n)) return 0;
    return Math.max(0, Math.min(1, n));
  }

  // ---------------------------------------------------------------------------
  // 2. Single Shared Lazy AudioContext & Leak-Free Node Tracking
  // ---------------------------------------------------------------------------
  function ensureAudioContext() {
    if (audioCtx) {
      if (audioCtx.state === 'suspended' && !audioSuspended && !audioMuted) {
        audioCtx.resume().catch(() => {});
      }
      return audioCtx;
    }
    const Ctor = (typeof window !== 'undefined') && (window.AudioContext || window.webkitAudioContext);
    if (!Ctor) return null;
    try {
      audioCtx = new Ctor();
    } catch (_err) {
      return null;
    }
    return audioCtx;
  }

  function getSharedNoiseBuffer(ctx) {
    if (sharedNoiseBuffer && sharedNoiseBuffer.sampleRate === ctx.sampleRate) {
      return sharedNoiseBuffer;
    }
    const len = Math.floor(ctx.sampleRate * 2.0);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const ch = buf.getChannelData(0);
    let b0 = 0, b1 = 0, b2 = 0;
    for (let i = 0; i < len; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.997 * b0 + white * 0.029;
      b1 = 0.985 * b1 + white * 0.032;
      b2 = 0.950 * b2 + white * 0.048;
      ch[i] = Math.max(-1, Math.min(1, (b0 + b1 + b2 + white * 0.18) * 1.4));
    }
    sharedNoiseBuffer = buf;
    return sharedNoiseBuffer;
  }

  function disconnectNodeSafe(node) {
    if (!node) return;
    try { if (typeof node.stop === 'function') node.stop(); } catch (_e) {}
    try { if (typeof node.disconnect === 'function') node.disconnect(); } catch (_e) {}
  }

  function registerVoice(nodes, primarySource, maxLifeMs) {
    const voice = { nodes, timer: 0, cleaned: false };
    const cleanup = () => {
      if (voice.cleaned) return;
      voice.cleaned = true;
      if (voice.timer) {
        clearTimeout(voice.timer);
        voice.timer = 0;
      }
      for (let i = 0; i < voice.nodes.length; i++) {
        try { voice.nodes[i].disconnect(); } catch (_e) {}
      }
      activeSfxVoices.delete(voice);
    };
    if (primarySource) {
      primarySource.onended = cleanup;
    }
    voice.timer = setTimeout(cleanup, Math.max(120, maxLifeMs + 120));
    voice.cleanup = cleanup;
    activeSfxVoices.add(voice);
    while (activeSfxVoices.size > MAX_CONCURRENT_SFX) {
      const oldest = activeSfxVoices.values().next().value;
      if (!oldest) break;
      oldest.nodes.forEach(disconnectNodeSafe);
      oldest.cleanup();
    }
    return voice;
  }

  function getSfxMeta(sfxKey) {
    const cat = (balance.audio && balance.audio.sfx_catalog) || DEFAULT_BALANCE.audio.sfx_catalog;
    if (cat && Object.prototype.hasOwnProperty.call(cat, sfxKey)) {
      return cat[sfxKey];
    }
    if (Object.prototype.hasOwnProperty.call(EXTRA_SFX_META, sfxKey)) {
      return EXTRA_SFX_META[sfxKey];
    }
    return null;
  }

  function preloadExistingWav(sfxKey, meta) {
    if (!meta || !meta.is_existing || !meta.file) return null;
    if (decodedWavCache.has(sfxKey)) return Promise.resolve(decodedWavCache.get(sfxKey));
    if (wavLoadingPromises.has(sfxKey)) return wavLoadingPromises.get(sfxKey);
    const ctx = ensureAudioContext();
    if (!ctx || typeof fetch !== 'function') return null;
    const url = meta.file.startsWith('/') ? meta.file : `/${meta.file}`;
    if (!url.startsWith('/assets/sfx/')) return null;
    const p = fetch(url)
      .then((r) => (r && r.ok ? r.arrayBuffer() : null))
      .then((ab) => (ab ? ctx.decodeAudioData(ab) : null))
      .then((buf) => {
        if (buf) decodedWavCache.set(sfxKey, buf);
        wavLoadingPromises.delete(sfxKey);
        return buf;
      })
      .catch(() => {
        wavLoadingPromises.delete(sfxKey);
        return null;
      });
    wavLoadingPromises.set(sfxKey, p);
    return p;
  }

  function playToneSequence(ctx, notes, gainVal, waveType) {
    const now = ctx.currentTime;
    const nodes = [];
    const master = ctx.createGain();
    master.gain.setValueAtTime(gainVal, now);
    master.connect(ctx.destination);
    nodes.push(master);

    let lastOsc = null;
    let totalMs = 0;
    for (let i = 0; i < notes.length; i++) {
      const n = notes[i];
      const t0 = now + (n.delay || 0);
      const dur = n.dur || 0.12;
      const osc = ctx.createOscillator();
      const env = ctx.createGain();
      osc.type = n.type || waveType || 'sine';
      osc.frequency.setValueAtTime(n.f0, t0);
      if (n.f1 && n.f1 !== n.f0) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(40, n.f1), t0 + dur);
      }
      env.gain.setValueAtTime(0.0001, t0);
      env.gain.linearRampToValueAtTime(n.amp || 1.0, t0 + Math.min(0.015, dur * 0.25));
      env.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      osc.connect(env);
      env.connect(master);
      osc.start(t0);
      osc.stop(t0 + dur + 0.02);
      nodes.push(osc, env);
      lastOsc = osc;
      totalMs = Math.max(totalMs, ((n.delay || 0) + dur + 0.05) * 1000);
    }
    registerVoice(nodes, lastOsc, totalMs);
  }

  function playNoiseBurst(ctx, freq, q, dur, gainVal, filterType) {
    const now = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = getSharedNoiseBuffer(ctx);
    const filter = ctx.createBiquadFilter();
    filter.type = filterType || 'bandpass';
    filter.frequency.setValueAtTime(freq, now);
    filter.Q.setValueAtTime(q, now);
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, now);
    env.gain.linearRampToValueAtTime(gainVal, now + 0.008);
    env.gain.exponentialRampToValueAtTime(0.0001, now + dur);
    src.connect(filter);
    filter.connect(env);
    env.connect(ctx.destination);
    src.start(now, Math.random() * 1.2, dur + 0.03);
    registerVoice([src, filter, env], src, (dur + 0.05) * 1000);
  }

  function synthesizeJuiceSfx(ctx, sfxKey, gainVal) {
    switch (sfxKey) {
      case 'pet_tap':
      case 'pet':
        playToneSequence(ctx, [{ f0: 420, f1: 680, dur: 0.09, type: 'sine' }], gainVal);
        break;
      case 'click':
        playToneSequence(ctx, [{ f0: 760, f1: 520, dur: 0.045, type: 'triangle' }], gainVal);
        break;
      case 'input_tap_1':
        playToneSequence(ctx, [{ f0: 540, f1: 420, dur: 0.038, type: 'triangle' }], gainVal);
        break;
      case 'input_tap_2':
        playToneSequence(ctx, [{ f0: 610, f1: 480, dur: 0.038, type: 'triangle' }], gainVal);
        break;
      case 'input_tap_3':
        playToneSequence(ctx, [{ f0: 680, f1: 540, dur: 0.038, type: 'triangle' }], gainVal);
        break;
      case 'jump':
        playToneSequence(ctx, [{ f0: 280, f1: 620, dur: 0.14, type: 'sine' }], gainVal);
        break;
      case 'land':
        playToneSequence(ctx, [{ f0: 210, f1: 95, dur: 0.09, type: 'sine' }], gainVal);
        break;
      case 'window_tap':
        playToneSequence(ctx, [
          { f0: 920, f1: 740, dur: 0.05, type: 'triangle' },
          { f0: 1180, f1: 980, delay: 0.055, dur: 0.05, type: 'sine', amp: 0.7 },
        ], gainVal);
        break;
      case 'grab':
        playToneSequence(ctx, [{ f0: 340, f1: 510, dur: 0.08, type: 'sine' }], gainVal);
        break;
      case 'drop':
        playToneSequence(ctx, [{ f0: 490, f1: 240, dur: 0.11, type: 'sine' }], gainVal);
        break;
      case 'cairn_stack':
      case 'stone_clack':
        playNoiseBurst(ctx, 1350, 3.2, 0.055, gainVal * 0.9, 'bandpass');
        playToneSequence(ctx, [{ f0: 380, f1: 260, dur: 0.06, type: 'triangle', amp: 0.55 }], gainVal);
        break;
      case 'seed_pop':
        playToneSequence(ctx, [
          { f0: 520, f1: 880, dur: 0.07, type: 'sine' },
          { f0: 1046, f1: 1175, delay: 0.05, dur: 0.09, type: 'triangle', amp: 0.65 },
        ], gainVal);
        break;
      case 'bonus_capsule_chime':
        playToneSequence(ctx, [
          { f0: 523.25, dur: 0.12, type: 'sine' },
          { f0: 659.25, delay: 0.08, dur: 0.13, type: 'sine' },
          { f0: 783.99, delay: 0.16, dur: 0.18, type: 'triangle' },
          { f0: 1046.5, delay: 0.24, dur: 0.26, type: 'sine' },
        ], gainVal);
        break;
      case 'synergy_chime':
        playToneSequence(ctx, [
          { f0: 587.33, dur: 0.26, type: 'sine', amp: 0.7 },
          { f0: 880.0, delay: 0.05, dur: 0.28, type: 'sine', amp: 0.7 },
          { f0: 1174.66, delay: 0.10, dur: 0.34, type: 'triangle', amp: 0.6 },
        ], gainVal);
        break;
      case 'visitor_bell':
        playToneSequence(ctx, [
          { f0: 987.77, dur: 0.22, type: 'sine' },
          { f0: 1318.51, delay: 0.14, dur: 0.34, type: 'sine', amp: 0.85 },
        ], gainVal);
        break;
      case 'whisper_soft':
        playToneSequence(ctx, [{ f0: 660, f1: 740, dur: 0.16, type: 'sine', amp: 0.5 }], gainVal);
        break;
      case 'diary_page':
      case 'letter_arrive':
        playNoiseBurst(ctx, 2200, 1.4, 0.14, gainVal * 0.65, 'bandpass');
        playToneSequence(ctx, [{ f0: 740, f1: 880, delay: 0.06, dur: 0.14, type: 'sine', amp: 0.55 }], gainVal);
        break;
      case 'focus_start':
        playToneSequence(ctx, [
          { f0: 440, dur: 0.16, type: 'sine' },
          { f0: 659.25, delay: 0.12, dur: 0.24, type: 'sine' },
        ], gainVal);
        break;
      case 'focus_end':
        playToneSequence(ctx, [
          { f0: 523.25, dur: 0.14, type: 'sine' },
          { f0: 659.25, delay: 0.10, dur: 0.14, type: 'sine' },
          { f0: 783.99, delay: 0.20, dur: 0.28, type: 'sine' },
        ], gainVal);
        break;
      default:
        // Fallback synthesis for existing 7 gacha WAV keys if buffer not yet decoded
        playToneSequence(ctx, [
          { f0: 580, f1: 780, dur: 0.10, type: 'triangle' },
          { f0: 880, f1: 1040, delay: 0.06, dur: 0.12, type: 'sine', amp: 0.7 },
        ], gainVal);
        break;
    }
  }

  function playJuiceSfx(sfxKey, volumeOverride) {
    const key = String(sfxKey || '').trim();
    if (!key || audioMuted || audioSuspended) return false;
    const meta = getSfxMeta(key);
    if (!meta) return false;

    const nowMs = performance.now();
    const cd = Number(meta.cooldown_ms || 0);
    const prevMs = lastSfxTimeMs.get(key) || 0;
    if (cd > 0 && (nowMs - prevMs) < cd) return false;

    const vol = (volumeOverride !== null && volumeOverride !== undefined)
      ? clamp01(volumeOverride)
      : sfxVolume;
    const finalGain = clamp01(vol * Number(meta.gain ?? 0.7));
    if (finalGain <= 0.001) return false;

    const ctx = ensureAudioContext();
    if (!ctx) return false;
    lastSfxTimeMs.set(key, nowMs);

    if (meta.is_existing) {
      const buf = decodedWavCache.get(key);
      if (buf) {
        const src = ctx.createBufferSource();
        src.buffer = buf;
        const g = ctx.createGain();
        g.gain.setValueAtTime(finalGain, ctx.currentTime);
        src.connect(g);
        g.connect(ctx.destination);
        src.start(ctx.currentTime);
        registerVoice([src, g], src, buf.duration * 1000);
        return true;
      }
      preloadExistingWav(key, meta);
    }

    synthesizeJuiceSfx(ctx, key, finalGain);
    return true;
  }

  // ---------------------------------------------------------------------------
  // 3. Procedural Offline WebAudio ASMR Mixer (Zero Node Leaks)
  // ---------------------------------------------------------------------------
  function stopAsmrNodes() {
    if (asmrCrackleTimer) {
      clearInterval(asmrCrackleTimer);
      asmrCrackleTimer = 0;
    }
    for (let i = 0; i < asmrNodes.length; i++) {
      disconnectNodeSafe(asmrNodes[i]);
    }
    asmrNodes = [];
    asmrGainNode = null;
  }

  function startAsmrGraph(layerNorm, vol) {
    stopAsmrNodes();
    const ctx = ensureAudioContext();
    if (!ctx || audioMuted || audioSuspended || vol <= 0.001) return false;

    const now = ctx.currentTime;
    const master = ctx.createGain();
    master.gain.setValueAtTime(0.0001, now);
    master.gain.linearRampToValueAtTime(vol * 0.35, now + 0.25);
    master.connect(ctx.destination);
    asmrGainNode = master;

    const src = ctx.createBufferSource();
    src.buffer = getSharedNoiseBuffer(ctx);
    src.loop = true;

    const filter = ctx.createBiquadFilter();
    if (layerNorm === 'rain') {
      filter.type = 'bandpass';
      filter.frequency.setValueAtTime(1450, now);
      filter.Q.setValueAtTime(0.65, now);
      const hiShelf = ctx.createBiquadFilter();
      hiShelf.type = 'lowpass';
      hiShelf.frequency.setValueAtTime(3400, now);
      src.connect(filter);
      filter.connect(hiShelf);
      hiShelf.connect(master);
      src.start(now);
      asmrNodes = [src, filter, hiShelf, master];
    } else if (layerNorm === 'campfire') {
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(240, now);
      filter.Q.setValueAtTime(1.1, now);
      src.connect(filter);
      filter.connect(master);
      src.start(now);
      asmrNodes = [src, filter, master];
      // Soft fireplace crackle pops (bounded & cleaned on stop)
      asmrCrackleTimer = setInterval(() => {
        if (!asmrEnabled || audioMuted || audioSuspended || !audioCtx || audioCtx.state !== 'running') return;
        if (Math.random() < 0.45) {
          playNoiseBurst(audioCtx, 2800 + Math.random() * 1400, 4.0, 0.028, clamp01(asmrVolume * 0.22), 'bandpass');
        }
      }, 420);
    } else if (layerNorm === 'forest_wind') {
      filter.type = 'bandpass';
      filter.frequency.setValueAtTime(480, now);
      filter.Q.setValueAtTime(1.4, now);
      const lfo = ctx.createOscillator();
      const lfoGain = ctx.createGain();
      lfo.type = 'sine';
      lfo.frequency.setValueAtTime(0.14, now);
      lfoGain.gain.setValueAtTime(180, now);
      lfo.connect(lfoGain);
      lfoGain.connect(filter.frequency);
      src.connect(filter);
      filter.connect(master);
      src.start(now);
      lfo.start(now);
      asmrNodes = [src, lfo, lfoGain, filter, master];
    } else if (layerNorm === 'cafe_hum') {
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(620, now);
      filter.Q.setValueAtTime(0.7, now);
      src.connect(filter);
      filter.connect(master);
      src.start(now);
      asmrNodes = [src, filter, master];
    } else {
      // white_noise (velvet soft white/pink noise)
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(2600, now);
      filter.Q.setValueAtTime(0.5, now);
      src.connect(filter);
      filter.connect(master);
      src.start(now);
      asmrNodes = [src, filter, master];
    }
    return true;
  }

  function setAsmrLayer(layerId, volume, enabled) {
    const raw = String(layerId || 'none').trim().toLowerCase();
    const norm = ASMR_LAYER_ALIASES[raw] || 'none';
    if (volume !== undefined && volume !== null) {
      asmrVolume = clamp01(volume);
    }
    const wantEnabled = (enabled === undefined) ? (norm !== 'none') : Boolean(enabled);
    if (!wantEnabled || norm === 'none') {
      activeAsmrLayer = 'none';
      asmrEnabled = false;
      stopAsmrNodes();
      return false;
    }
    activeAsmrLayer = norm;
    asmrEnabled = true;
    if (audioMuted || audioSuspended) {
      stopAsmrNodes();
      return false;
    }
    return startAsmrGraph(norm, asmrVolume);
  }

  function setAudioConfig(cfg) {
    if (!cfg || typeof cfg !== 'object') {
      return { sfxVolume, asmrVolume, muted: audioMuted, asmrLayer: activeAsmrLayer, asmrEnabled };
    }
    if (cfg.sfxVolume !== undefined) sfxVolume = clamp01(cfg.sfxVolume);
    if (cfg.asmrVolume !== undefined) {
      asmrVolume = clamp01(cfg.asmrVolume);
      if (asmrGainNode && audioCtx && !audioMuted) {
        asmrGainNode.gain.setTargetAtTime(asmrVolume * 0.35, audioCtx.currentTime, 0.06);
      }
    }
    if (cfg.muted !== undefined) {
      audioMuted = Boolean(cfg.muted);
      if (audioMuted) {
        stopAsmrNodes();
        activeSfxVoices.forEach((v) => { v.nodes.forEach(disconnectNodeSafe); v.cleanup(); });
        if (audioCtx && audioCtx.state === 'running') {
          audioCtx.suspend().catch(() => {});
        }
      } else {
        if (audioCtx && audioCtx.state === 'suspended' && !audioSuspended) {
          audioCtx.resume().catch(() => {});
        }
        if (asmrEnabled && activeAsmrLayer !== 'none' && !audioSuspended) {
          startAsmrGraph(activeAsmrLayer, asmrVolume);
        }
      }
    }
    if (cfg.asmrLayer !== undefined) {
      setAsmrLayer(cfg.asmrLayer, asmrVolume, cfg.asmrLayer !== 'none' && cfg.asmrLayer !== '');
    }
    return { sfxVolume, asmrVolume, muted: audioMuted, asmrLayer: activeAsmrLayer, asmrEnabled };
  }

  // ---------------------------------------------------------------------------
  // 4. Cozy Vinyl Toy Light Rig & Unified Material Shading (REQ-03.2)
  // ---------------------------------------------------------------------------
  function applyCozyVinylLightRig(lights) {
    if (!lights) return;
    if (lights.hemiLight) {
      lights.hemiLight.color.setHex(0xfffaf2);
      lights.hemiLight.groundColor.setHex(0xd8dee9);
      lights.hemiLight.intensity = 1.42;
    }
    if (lights.keyLight) {
      lights.keyLight.color.setHex(0xfff3e0); // warm key
      lights.keyLight.intensity = 1.48;
      lights.keyLight.position.set(2.6, 4.8, 5.0);
    }
    if (lights.fillLight) {
      lights.fillLight.color.setHex(0xdbeafe); // cool fill
      lights.fillLight.intensity = 0.56;
      lights.fillLight.position.set(-3.2, 2.2, 3.6);
    }
    if (lights.backRimLight) {
      lights.backRimLight.color.setHex(0xe0f2fe); // soft rim
      lights.backRimLight.intensity = 0.72;
      lights.backRimLight.position.set(-2.0, 3.8, -4.2);
    }
  }

  function unifyVinylMaterials(rootObj) {
    if (!rootObj || typeof rootObj.traverse !== 'function') return;
    rootObj.traverse((child) => {
      if (!child || !child.isMesh || !child.material) return;
      const mats = Array.isArray(child.material) ? child.material : [child.material];
      for (let i = 0; i < mats.length; i++) {
        const m = mats[i];
        if (!m || (!m.isMeshStandardMaterial && !m.isMeshPhysicalMaterial)) continue;
        if (m.userData && m.userData.shinyVariant) continue;
        m.envMapIntensity = 0.24;
        if (typeof m.roughness === 'number') {
          m.roughness = Math.max(0.36, Math.min(0.82, m.roughness));
        }
        if (typeof m.metalness === 'number' && m.metalness < 0.5) {
          m.metalness = Math.min(0.18, m.metalness);
        }
      }
    });
  }

  // ---------------------------------------------------------------------------
  // 5. Squash-and-Stretch + Pooled Particle Burst (REQ-02.3)
  // ---------------------------------------------------------------------------
  function ensureParticlePool() {
    if (particleGroup || !sceneCtx || !sceneCtx.THREE || !sceneCtx.stageGroup) return;
    const { THREE, stageGroup } = sceneCtx;
    particleGroup = new THREE.Group();
    particleGroup.name = 'JuiceSquashParticlesV25';
    stageGroup.add(particleGroup);

    particleGeo = new THREE.SphereGeometry(0.036, 7, 6);
    particleGeo.userData = { shared: true };
    particleMat = new THREE.MeshBasicMaterial({
      color: 0xffe4b5,
      transparent: true,
      opacity: 0.9,
      depthWrite: false,
    });
    particleMat.userData = { shared: true };

    for (let i = 0; i < PARTICLE_POOL_SIZE; i++) {
      const m = new THREE.Mesh(particleGeo, particleMat);
      m.visible = false;
      particleGroup.add(m);
      particlePool.push({
        mesh: m,
        active: false,
        life: 0,
        maxLife: 0.45,
        vx: 0,
        vy: 0,
        vz: 0,
      });
    }
  }

  function spawnSquashParticles(count, intensity) {
    ensureParticlePool();
    if (!particlePool.length) return;
    let spawned = 0;
    for (let i = 0; i < particlePool.length && spawned < count; i++) {
      const p = particlePool[i];
      if (p.active) continue;
      const ang = (Math.PI * 2 * spawned) / Math.max(1, count) + (Math.random() - 0.5) * 0.4;
      const spd = (0.65 + Math.random() * 0.65) * (0.6 + 0.5 * intensity);
      p.active = true;
      p.life = 0;
      p.maxLife = 0.34 + Math.random() * 0.18;
      p.vx = Math.cos(ang) * spd;
      p.vy = (0.95 + Math.random() * 0.65) * (0.6 + 0.4 * intensity);
      p.vz = Math.sin(ang) * spd;
      p.mesh.position.set(Math.cos(ang) * 0.16, 0.55, Math.sin(ang) * 0.16);
      p.mesh.scale.setScalar(0.8 + intensity * 0.5);
      p.mesh.visible = true;
      activeParticles += 1;
      spawned += 1;
    }
  }

  function triggerSquash(arg1, arg2, arg3) {
    let kind = 'tap';
    let intensity = 0.85;
    let durationMs = 380;
    if (typeof arg1 === 'string') {
      kind = arg1 || 'tap';
      intensity = arg2 !== undefined ? clamp01(arg2) : 0.85;
      durationMs = arg3 !== undefined ? Math.max(80, Math.min(1500, Number(arg3) || 380)) : 380;
    } else {
      intensity = arg1 !== undefined ? clamp01(arg1) : 0.85;
      durationMs = arg2 !== undefined ? Math.max(80, Math.min(1500, Number(arg2) || 380)) : 380;
    }
    if (intensity <= 0.01) return false;

    squashState.active = true;
    squashState.elapsed = 0;
    squashState.durationSec = durationMs / 1000;
    squashState.recoilSec = 0.04;
    squashState.intensity = intensity;
    squashState.kind = kind;
    squashState.scaleY = 1.0;
    squashState.velY = 0.0;

    spawnSquashParticles(Math.max(5, Math.round(6 + intensity * 4)), intensity);
    if (sceneCtx && typeof sceneCtx.wakeRenderLoop === 'function') {
      sceneCtx.wakeRenderLoop();
    }
    return true;
  }

  // ---------------------------------------------------------------------------
  // 6. Pooled Synergy Aura Halos (REQ-05.1 / REQ-04.2)
  // ---------------------------------------------------------------------------
  function lookupSynergyColor(synergyId) {
    const list = Array.isArray(balance.synergies) ? balance.synergies : DEFAULT_BALANCE.synergies;
    for (let i = 0; i < list.length; i++) {
      if (list[i] && list[i].id === synergyId && list[i].aura_color) {
        return list[i].aura_color;
      }
    }
    return '#FFD54F';
  }

  function ensureAuraPool() {
    if (auraGroup || !sceneCtx || !sceneCtx.THREE || !sceneCtx.stageGroup) return;
    const { THREE, stageGroup } = sceneCtx;
    auraGroup = new THREE.Group();
    auraGroup.name = 'SynergyAuraHalosV25';
    stageGroup.add(auraGroup);

    auraGeo = new THREE.TorusGeometry(0.42, 0.022, 8, 28);
    auraGeo.userData = { shared: true };

    const defaultSlots = [
      [-1.24, 0.03, -0.56],
      [1.24, 0.03, -0.56],
      [-1.18, 0.03, 0.30],
      [1.18, 0.03, 0.30],
    ];
    for (let i = 0; i < AURA_SLOT_COUNT; i++) {
      const m = new THREE.MeshBasicMaterial({
        color: 0xffd54f,
        transparent: true,
        opacity: 0.28,
        depthWrite: false,
      });
      const ring = new THREE.Mesh(auraGeo, m);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(defaultSlots[i][0], defaultSlots[i][1], defaultSlots[i][2]);
      ring.visible = false;
      auraGroup.add(ring);
      auraMeshes.push(ring);
    }
  }

  function syncAuraVisuals() {
    if (activeSynergies.size === 0) {
      for (let i = 0; i < auraMeshes.length; i++) {
        auraMeshes[i].visible = false;
      }
      return false;
    }
    ensureAuraPool();
    const colors = Array.from(activeSynergies.values());
    for (let i = 0; i < auraMeshes.length; i++) {
      const ring = auraMeshes[i];
      const hex = colors[i % colors.length];
      ring.material.color.set(hex);
      ring.visible = true;
    }
    return true;
  }

  function applySynergyAura(arg1, auraHex, active) {
    if (Array.isArray(arg1)) {
      activeSynergies.clear();
      for (let i = 0; i < arg1.length; i++) {
        const sid = String(arg1[i] || '').trim();
        if (!sid || sid === 'none') continue;
        activeSynergies.set(sid, lookupSynergyColor(sid));
      }
      return syncAuraVisuals();
    }
    const sid = String(arg1 || '').trim();
    if (!sid || sid === 'none') {
      activeSynergies.clear();
      return syncAuraVisuals();
    }
    const isActive = (active === undefined) ? true : Boolean(active);
    if (!isActive) {
      activeSynergies.delete(sid);
    } else {
      const col = (typeof auraHex === 'string' && VALID_HEX_RE.test(auraHex))
        ? auraHex
        : lookupSynergyColor(sid);
      activeSynergies.set(sid, col);
    }
    return syncAuraVisuals();
  }

  // ---------------------------------------------------------------------------
  // 7. Local 3D Desk Poster Frame (REQ-09.1)
  // ---------------------------------------------------------------------------
  function setPosterImage(localAssetPath, enabled) {
    const wantEnabled = (enabled === undefined) ? true : Boolean(enabled);
    if (!wantEnabled) {
      if (posterGroup) posterGroup.visible = false;
      return true;
    }
    const p = String(localAssetPath || '').trim();
    if (!VALID_LOCAL_POSTER_RE.test(p) || p.includes('..')) {
      return false;
    }
    if (!sceneCtx || !sceneCtx.THREE || !sceneCtx.stageGroup) return true;
    const { THREE, stageGroup } = sceneCtx;
    if (!posterGroup) {
      posterGroup = new THREE.Group();
      posterGroup.name = 'DeskPosterFrameV25';
      posterGroup.position.set(0.92, 0.42, -0.62);
      posterGroup.rotation.y = -0.32;
      const frame = new THREE.Mesh(
        new THREE.BoxGeometry(0.46, 0.56, 0.03),
        new THREE.MeshStandardMaterial({ color: 0x8d6e63, roughness: 0.65, metalness: 0.05, envMapIntensity: 0.24 })
      );
      posterPlane = new THREE.Mesh(
        new THREE.PlaneGeometry(0.39, 0.49),
        new THREE.MeshBasicMaterial({ color: 0xffffff })
      );
      posterPlane.position.z = 0.017;
      posterGroup.add(frame, posterPlane);
      stageGroup.add(posterGroup);
    }
    if (!posterLoader) posterLoader = new THREE.TextureLoader();
    posterLoader.load(
      p,
      (tex) => {
        tex.colorSpace = THREE.SRGBColorSpace;
        if (posterTex) posterTex.dispose();
        posterTex = tex;
        posterPlane.material.map = tex;
        posterPlane.material.needsUpdate = true;
        posterGroup.visible = true;
      },
      undefined,
      () => {
        if (posterGroup) posterGroup.visible = false;
      }
    );
    return true;
  }

  // ---------------------------------------------------------------------------
  // 8. Procedural Cozy Vinyl Companion (Replaces Generic Sample GLBs — REQ-03.1)
  // ---------------------------------------------------------------------------
  const AXIS_ACCENT_COLORS = {
    focus: 0x7c8cff,
    night_owl: 0xb884ff,
    social: 0xff9e57,
    explorer: 0x63d471,
  };

  function hashColorFromKey(seedStr) {
    const palette = [0xfef3c7, 0xfbcfe8, 0xbae6fd, 0xd9f99d, 0xfed7aa, 0xe9d5ff];
    let h = 0;
    for (let i = 0; i < seedStr.length; i++) {
      h = ((h << 5) - h + seedStr.charCodeAt(i)) | 0;
    }
    return palette[Math.abs(h) % palette.length];
  }

  function buildProceduralCozyCompanion(opts) {
    if (!sceneCtx || !sceneCtx.THREE) return null;
    const { THREE, buildHatMesh } = sceneCtx;
    const root = new THREE.Group();
    root.name = 'ProceduralCozyCompanionV25';

    const axis = String(opts.evolution_axis || '').trim();
    const seedKey = String(opts.nickname || opts.visitor_file || 'cozy');
    const bodyColor = AXIS_ACCENT_COLORS[axis] || hashColorFromKey(seedKey);

    const bodyMat = new THREE.MeshStandardMaterial({
      color: bodyColor,
      roughness: 0.62,
      metalness: 0.04,
      envMapIntensity: 0.24,
    });
    const cheekMat = new THREE.MeshStandardMaterial({
      color: 0xfb7185,
      roughness: 0.68,
      metalness: 0.0,
      envMapIntensity: 0.24,
    });
    const eyeMat = new THREE.MeshStandardMaterial({
      color: 0x1e293b,
      roughness: 0.36,
      metalness: 0.05,
      envMapIntensity: 0.24,
    });

    const torso = new THREE.Mesh(new THREE.SphereGeometry(0.24, 16, 14), bodyMat);
    torso.scale.set(1.0, 1.08, 0.92);
    torso.position.y = 0.26;
    root.add(torso);

    const head = new THREE.Mesh(new THREE.SphereGeometry(0.21, 16, 14), bodyMat);
    head.position.y = 0.56;
    root.add(head);

    const earL = new THREE.Mesh(new THREE.SphereGeometry(0.07, 10, 8), bodyMat);
    earL.scale.set(0.75, 1.35, 0.7);
    earL.position.set(-0.14, 0.74, 0);
    const earR = earL.clone();
    earR.position.x = 0.14;
    root.add(earL, earR);

    const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.026, 8, 8), eyeMat);
    eyeL.position.set(-0.07, 0.58, 0.185);
    const eyeR = eyeL.clone();
    eyeR.position.x = 0.07;
    const cheekL = new THREE.Mesh(new THREE.SphereGeometry(0.028, 8, 8), cheekMat);
    cheekL.scale.set(1.2, 0.7, 0.5);
    cheekL.position.set(-0.11, 0.53, 0.175);
    const cheekR = cheekL.clone();
    cheekR.position.x = 0.11;
    root.add(eyeL, eyeR, cheekL, cheekR);

    const hatId = String(opts.hat_id || 'none').trim();
    if (hatId && hatId !== 'none' && typeof buildHatMesh === 'function') {
      try {
        const hat = buildHatMesh(hatId, 'normal');
        if (hat) {
          hat.scale.setScalar(0.78);
          hat.position.set(0, 0.74, 0);
          unifyVinylMaterials(hat);
          root.add(hat);
        }
      } catch (_e) {}
    }

    return root;
  }

  function clearGuestTimer() {
    if (guestDismissTimer) {
      clearTimeout(guestDismissTimer);
      guestDismissTimer = 0;
    }
  }

  function spawnCozyCompanion(opts) {
    clearGuestTimer();
    if (!sceneCtx || !sceneCtx.visitorStageGroup) return false;
    const { visitorStageGroup, dismissVisitorGLB, getUserScaleFactor } = sceneCtx;
    if (typeof dismissVisitorGLB === 'function') dismissVisitorGLB();

    const companion = buildProceduralCozyCompanion(opts || {});
    if (!companion) return false;

    const sc = typeof getUserScaleFactor === 'function' ? Math.max(0.18, getUserScaleFactor()) : 0.35;
    visitorStageGroup.position.set(0.65, 0, -0.18);
    visitorStageGroup.rotation.y = -0.35;
    visitorStageGroup.scale.setScalar(sc);
    visitorStageGroup.add(companion);
    visitorStageGroup.visible = true;
    guestBobTime = 0;

    if (typeof sceneCtx.setVisitorMeta === 'function') {
      sceneCtx.setVisitorMeta(companion, String((opts && (opts.nickname || opts.visitor_file)) || 'cozy_companion'));
    }
    const durSec = Number(opts && opts.duration_sec);
    if (Number.isFinite(durSec) && durSec > 0) {
      guestDismissTimer = setTimeout(() => {
        guestDismissTimer = 0;
        if (typeof dismissVisitorGLB === 'function') dismissVisitorGLB();
      }, Math.min(durSec, 1800) * 1000);
    }
    return true;
  }

  function spawnGuestPet(guestPayload) {
    if (!guestPayload || typeof guestPayload !== 'object') return false;
    if (!guestPayload.nickname || !guestPayload.evolution_axis) return false;
    const ok = spawnCozyCompanion(guestPayload);
    if (ok) {
      playJuiceSfx('visitor_bell');
      if (sceneCtx && typeof sceneCtx.wakeRenderLoop === 'function') {
        sceneCtx.wakeRenderLoop();
      }
    }
    return ok;
  }

  // ---------------------------------------------------------------------------
  // 9. Adaptive FPS Controller (REQ-10.2 & NFR-03)
  // ---------------------------------------------------------------------------
  function resolveAdaptiveIntervalMs(mode) {
    switch (mode) {
      case 'suspended':
        return -1;
      case 'ultra-still':
        return 1000 / Math.max(1, Number(adaptiveConfig.ultra_still_fps || 4));
      case 'deep-idle':
        return 1000 / Math.max(1, Number(adaptiveConfig.deep_idle_fps || 15));
      case 'idle':
        return 1000 / Math.max(1, Number(adaptiveConfig.idle_fps || 30));
      case 'gacha':
        return 1000 / Math.max(1, Number(adaptiveConfig.gacha_fps || 22));
      case 'active':
        return 1000 / Math.max(1, Number(adaptiveConfig.active_fps || 60));
      default:
        return null;
    }
  }

  function setAdaptiveFpsMode(mode, config) {
    if (config && typeof config === 'object') {
      Object.assign(adaptiveConfig, config);
    }
    const m = String(mode || 'auto').trim().toLowerCase();
    const validModes = ['active', 'idle', 'deep-idle', 'ultra-still', 'gacha', 'suspended', 'auto'];
    adaptiveMode = validModes.includes(m) ? m : 'auto';

    if (sceneCtx && typeof sceneCtx.setRenderSuspended === 'function') {
      if (adaptiveMode === 'suspended') {
        sceneCtx.setRenderSuspended(true);
      } else if (audioSuspended && adaptiveMode !== 'auto') {
        sceneCtx.setRenderSuspended(false);
      }
    }
    if (adaptiveMode !== 'suspended' && sceneCtx && typeof sceneCtx.wakeRenderLoop === 'function') {
      sceneCtx.wakeRenderLoop();
    }
    const resolved = resolveAdaptiveIntervalMs(adaptiveMode);
    return resolved === null ? (1000 / Math.max(1, Number(adaptiveConfig.idle_fps || 30))) : resolved;
  }

  function getOverrideFrameIntervalMs(baseTier, idleMs) {
    if (adaptiveMode === 'suspended') return -1;
    if (adaptiveMode === 'active') {
      const afps = Number(adaptiveConfig.active_fps || 60);
      return afps >= 60 ? 0 : (1000 / Math.max(1, afps));
    }
    if (adaptiveMode === 'idle') {
      return 1000 / Math.max(1, Number(adaptiveConfig.idle_fps || 30));
    }
    if (adaptiveMode === 'deep-idle') {
      if (baseTier === 'deep-idle' && idleMs > Number(adaptiveConfig.ultra_still_timeout_sec || 4) * 1000) {
        return 1000 / Math.max(1, Number(adaptiveConfig.ultra_still_fps || 4));
      }
      return 1000 / Math.max(1, Number(adaptiveConfig.deep_idle_fps || 15));
    }
    if (adaptiveMode === 'ultra-still') {
      return 1000 / Math.max(1, Number(adaptiveConfig.ultra_still_fps || 4));
    }
    if (adaptiveMode === 'gacha') {
      return 1000 / Math.max(1, Number(adaptiveConfig.gacha_fps || 22));
    }
    // 'auto': preserve existing index.html power tiers (60 active / 22 gacha / 15 ambient / 4 deep-idle / 0 suspended)
    if (baseTier === 'ambient' && idleMs >= Number(adaptiveConfig.idle_timeout_sec || 60) * 1000) {
      return 1000 / Math.min(15, Number(adaptiveConfig.deep_idle_fps || 15));
    }
    return null;
  }

  // ---------------------------------------------------------------------------
  // 10. Per-Frame Update & Lifecycle Teardown
  // ---------------------------------------------------------------------------
  function update(dt, elapsedSec) {
    // 1) Squash-and-stretch spring (0.82 -> 1.12 -> 1.0 with 0.04s elastic recoil)
    if (squashState.active && sceneCtx && sceneCtx.characterPivot) {
      squashState.elapsed += dt;
      const t = squashState.elapsed;
      const k = squashState.intensity;
      const minY = 1.0 - (1.0 - 0.82) * k;
      const maxY = 1.0 + (1.12 - 1.0) * k;

      let sy = 1.0;
      if (t < squashState.recoilSec) {
        const u = t / squashState.recoilSec;
        sy = 1.0 + (minY - 1.0) * (u * u);
      } else {
        const td = t - squashState.recoilSec;
        const decay = Math.exp(-5.2 * td);
        // Starts at minY (0.82), first overshoot peaks at maxY (1.12), then damps cleanly to 1.0
        const wave = -Math.cos(td * 24.0) * decay;
        sy = wave < 0 ? (1.0 + (1.0 - minY) * wave) : (1.0 + (maxY - 1.0) * Math.min(1.0, wave * 1.96));
      }

      const sxz = 1.0 / Math.sqrt(Math.max(0.5, sy));
      sceneCtx.characterPivot.scale.set(sxz, sy, sxz);

      if (t >= squashState.durationSec && Math.abs(sy - 1.0) < 0.004) {
        squashState.active = false;
        sceneCtx.characterPivot.scale.set(1, 1, 1);
      }
    }

    // 2) Pooled squash burst particles
    if (activeParticles > 0) {
      for (let i = 0; i < particlePool.length; i++) {
        const p = particlePool[i];
        if (!p.active) continue;
        p.life += dt;
        if (p.life >= p.maxLife) {
          p.active = false;
          p.mesh.visible = false;
          activeParticles = Math.max(0, activeParticles - 1);
          continue;
        }
        p.vy -= 3.2 * dt;
        p.mesh.position.x += p.vx * dt;
        p.mesh.position.y += p.vy * dt;
        p.mesh.position.z += p.vz * dt;
        const remain = 1.0 - (p.life / p.maxLife);
        p.mesh.scale.setScalar(Math.max(0.01, remain * 0.9));
      }
    }

    // 3) Subtle pulse on active synergy aura halos
    if (activeSynergies.size > 0 && auraMeshes.length > 0) {
      const pulse = 0.22 + Math.sin(elapsedSec * 2.4) * 0.08;
      const sc = 1.0 + Math.sin(elapsedSec * 2.0) * 0.04;
      for (let i = 0; i < auraMeshes.length; i++) {
        const r = auraMeshes[i];
        if (!r.visible) continue;
        r.material.opacity = pulse;
        r.scale.setScalar(sc);
      }
    }

    // 4) Gentle bob on procedural cozy companion visitor
    if (sceneCtx && sceneCtx.visitorStageGroup && sceneCtx.visitorStageGroup.visible) {
      guestBobTime += dt;
      const child = sceneCtx.visitorStageGroup.children[0];
      if (child && child.name === 'ProceduralCozyCompanionV25') {
        child.position.y = Math.sin(guestBobTime * 2.6) * 0.035;
      }
    }
  }

  function onRenderSuspended(suspended) {
    audioSuspended = Boolean(suspended);
    if (audioSuspended) {
      stopAsmrNodes();
      if (audioCtx && audioCtx.state === 'running') {
        audioCtx.suspend().catch(() => {});
      }
    } else if (!audioMuted) {
      if (audioCtx && audioCtx.state === 'suspended') {
        audioCtx.resume().catch(() => {});
      }
      if (asmrEnabled && activeAsmrLayer !== 'none') {
        startAsmrGraph(activeAsmrLayer, asmrVolume);
      }
    }
  }

  function dispose() {
    clearGuestTimer();
    stopAsmrNodes();
    activeSfxVoices.forEach((v) => {
      v.nodes.forEach(disconnectNodeSafe);
      v.cleanup();
    });
    activeSfxVoices.clear();
    if (audioCtx) {
      try { audioCtx.close().catch(() => {}); } catch (_e) {}
      audioCtx = null;
    }
    sharedNoiseBuffer = null;
    decodedWavCache.clear();
    if (particleGeo) { particleGeo.dispose(); particleGeo = null; }
    if (particleMat) { particleMat.dispose(); particleMat = null; }
    if (auraGeo) { auraGeo.dispose(); auraGeo = null; }
    for (let i = 0; i < auraMeshes.length; i++) {
      if (auraMeshes[i].material) auraMeshes[i].material.dispose();
    }
    auraMeshes.length = 0;
    if (posterTex) { posterTex.dispose(); posterTex = null; }
  }

  function bindSceneContext(ctx) {
    sceneCtx = ctx || null;
    if (sceneCtx && sceneCtx.lights) {
      applyCozyVinylLightRig(sceneCtx.lights);
    }
    if (sceneCtx && sceneCtx.campPropsGroup) {
      unifyVinylMaterials(sceneCtx.campPropsGroup);
    }
    syncAuraVisuals();
  }

  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', () => {
      onRenderSuspended(Boolean(document.hidden));
    });
  }

  loadLocalBalance();

  // Export all 7 contract window.* bridges + audio config & internal runtime hook
  if (typeof window !== 'undefined') {
    window.playJuiceSfx = playJuiceSfx;
    window.setAsmrLayer = setAsmrLayer;
    window.setAudioConfig = setAudioConfig;
    window.triggerSquash = triggerSquash;
    window.applySynergyAura = applySynergyAura;
    window.setAdaptiveFpsMode = setAdaptiveFpsMode;
    window.setPosterImage = setPosterImage;
    window.spawnGuestPet = spawnGuestPet;
    window.disposeJuiceAudioV25 = dispose;
    window.__initJuiceAudioV25 = bindSceneContext;
    window.__v25Juice = {
      update,
      onRenderSuspended,
      getOverrideFrameIntervalMs,
      spawnCozyCompanion,
      clearGuestTimer,
      unifyVinylMaterials,
      dispose,
      getDiagnostics: () => ({
        audioCtxState: audioCtx ? audioCtx.state : 'uninitialized',
        activeSfxVoices: activeSfxVoices.size,
        asmrLayer: activeAsmrLayer,
        asmrEnabled,
        asmrNodes: asmrNodes.length,
        muted: audioMuted,
        sfxVolume,
        asmrVolume,
        squashActive: squashState.active,
        particlePoolSize: PARTICLE_POOL_SIZE,
        activeParticles,
        activeSynergies: Array.from(activeSynergies.keys()),
        adaptiveMode,
      }),
    };
  }
})();
