// SHINOBI LIVE — Mobil Tam Ekran Canlı Kamera AR Jutsu & Alan Açılımı Motoru (live.py mobil sürümü!)
// Özellikler:
//  - PC ile %100 birebir aynalanmış 4:3 (320x240) MediaPipe HandLandmarker + 20 sınıflı %99.34 MLP
//  - Gerçek zamanlı MediaPipe ImageSegmenter (selfie_segmenter) ile Infinite Void & Malevolent Shrine arka plan değişimi + Kage Bunshin gerçek klonların!
//  - Mikrofon üfleme algılama (Dev Katon ağzından ateş püskürtme!)
//  - El kapatma/açma algılama (Chidori sağ elini kapatınca başlar, açınca biter; Rasengan yumrukla patlar!)
//  - Gerçek anime VFX dokuları (katon, chidori, rasengan, hollow purple, void, shrine) + Web Audio SFX!

import { extractFeatures } from './features.js';
import { SealMLP } from './mlp.js';
import { WebGameAudio } from './audio.js';

const SEAL_TR = {
  idle: 'Serbest (Idle)', kage_bunshin: 'Kage Bunshin', ox: 'Öküz (Ushi)', hare: 'Tavşan (U)',
  monkey: 'Maymun (Saru)', tiger: 'Kaplan (Tora)', snake: 'Yılan (Mi)', ram: 'Koç (Hitsuji)',
  boar: 'Domuz (I)', horse: 'At (Uma)', dragon: 'Ejderha (Tatsu)', rat: 'Fare (Ne)',
  bird: 'Kuş (Tori)', dog: 'Köpek (Inu)', rasengan: 'Rasengan', shinra_tensei: 'Shinra Tensei',
  infinite_void: 'Infinite Void', malevolent_shrine: 'Malevolent Shrine',
  hollow_purple: 'Hollow Purple', black_flash: 'Black Flash',
};

const JUTSUS = [
  { name: 'Katon: Goukakyuu no Jutsu', seq: ['snake', 'ram', 'monkey', 'boar', 'horse', 'tiger'], kanji: '火遁・豪火球の術', color: '#ff6422', desc: 'Mühürleri yap, ardından ağzından üfle — kamerandan dev ateş küresi fışkırsın!' },
  { name: 'Kuchiyose no Jutsu', seq: ['boar', 'dog', 'bird', 'monkey', 'ram'], kanji: '口寄せの術', color: '#ffc848', desc: 'Altın-kızıl ninja çağrı mührü ve şok dalgası!' },
  { name: 'Suiton: Suiryuudan no Jutsu', seq: ['ox', 'dragon', 'bird', 'tiger'], kanji: '水遁・水龍弾の術', color: '#38b8ff', desc: 'Kamerada dalgalanan dev Su Ejderhası!' },
  { name: 'Chidori', seq: ['ox', 'hare', 'monkey'], kanji: '千鳥', color: '#4ee0ff', desc: 'Mühürden sonra sağ elini KAPAT = şimşek küresi avucunda parlar! Açınca biter.' },
  { name: 'Kawarimi no Jutsu', seq: ['ram', 'boar', 'tiger'], kanji: '替身の術', color: '#e6bc72', desc: 'Duman patlaması ve dönen ahşap kütük efekti!' },
  { name: 'Katon: Housenka', seq: ['snake', 'tiger'], kanji: '火遁・鳳仙火の術', color: '#ff8832', desc: 'Hızlı anka ateş topları!' },
  { name: 'Kage Bunshin no Jutsu', seq: ['kage_bunshin'], kanji: '影分身の術', color: '#6ee6ff', desc: 'Yanında dumanla birlikte SENİN 2 adet canlı gölge klonun belirir!' },
  { name: 'Rasengan', seq: ['rasengan'], kanji: '螺旋丸', color: '#40c8ff', desc: 'Avucunda dönen gerçekçi Rasengan çakra küresi! Yumruk yaparsan patlar.' },
  { name: 'Shinra Tensei', seq: ['shinra_tensei'], kanji: '神羅天征', color: '#b4f0ff', desc: 'Ekranı sarsan yerçekimi itme şok halkaları!' },
  { name: 'Kage Mane no Jutsu', seq: ['rat'], kanji: '影真似の術', color: '#9c78ff', desc: 'Karanlık gölge kolları ve mühür halkası!' },
  { name: 'Hollow Purple', seq: ['hollow_purple'], kanji: '虚式・茈', color: '#cc52ff', desc: 'İki elin arasında büyüyen dev mor boşluk küresi!' },
  { name: 'Black Flash', seq: ['black_flash'], kanji: '黒閃', color: '#ff2854', desc: 'İkonik JJK siyah-kızıl uzay kırılması ve şimşek ağı!' },
  { name: 'Infinite Void', seq: ['infinite_void'], kanji: '領域展開・無量空処', color: '#64e6ff', desc: 'Arka planın Gojo\'nun Sonsuz Boşluk kara deliğine dönüşür!' },
  { name: 'Malevolent Shrine', seq: ['malevolent_shrine'], kanji: '領域展開・伏魔御廚子', color: '#ff2c4a', desc: 'Arka planın Sukuna\'nın Kötücül Tapınağına dönüşür ve kesikler yağar!' },
];

const HAND_CONNECTIONS = [
  [0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],
  [9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17],
];

const PROC_W = 320;
const PROC_H = 240; // PC eğitim kamerasıyla birebir 4:3 oran!
const $ = (id) => document.getElementById(id);

function loadImg(src) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function handOpenRatio(lm) {
  if (!lm) return 1.0;
  const dist = (a, b) => Math.hypot(lm[a][0] - lm[b][0], lm[a][1] - lm[b][1], lm[a][2] - lm[b][2]);
  const trips = [[5,6,8],[9,10,12],[13,14,16],[17,18,20]];
  let sum = 0;
  for (const [m, p, t] of trips) {
    sum += dist(m, t) / (dist(m, p) + dist(p, t) + 1e-5);
  }
  return sum / 4.0;
}

class ShinobiLiveAR {
  constructor() {
    this.video = $('cam-video');
    this.canvas = $('ar-canvas');
    this.ctx = this.canvas.getContext('2d');
    this.audio = new WebGameAudio();

    this.procCanvas = document.createElement('canvas');
    this.procCanvas.width = PROC_W;
    this.procCanvas.height = PROC_H;
    this.procCtx = this.procCanvas.getContext('2d', { willReadFrequently: true });

    // Segmentasyon (kişi maskesi) tamponu
    this.segCanvas = document.createElement('canvas');
    this.segCanvas.width = 256;
    this.segCanvas.height = 192;
    this.segCtx = this.segCanvas.getContext('2d');
    this.personCanvas = document.createElement('canvas');
    this.personCanvas.width = 320;
    this.personCanvas.height = 240;
    this.personCtx = this.personCanvas.getContext('2d');
    this.hasPersonMask = false;

    this.mlp = null;
    this.handLandmarker = null;
    this.segmenter = null;
    this.stream = null;
    this.facingMode = 'user';
    this.running = false;
    this.showSkeleton = true;

    // VFX görselleri
    this.imgs = {};

    // Tanıma durumu
    this.smoothBuf = [];
    this.candSeal = null;
    this.candStreak = 0;
    this.lockedSeal = null;
    this.combo = [];
    this.comboTime = 0;
    this.lastLeft = null;
    this.lastRight = null;
    this.cropBox = { sx: 0, sy: 0, sw: 640, sh: 480 };
    this.fps = 0;
    this._prevT = performance.now();
    this._lastDetectMs = 0;
    this._lastSegMs = 0;
    this._lastVidT = -1;

    // Mikrofon üfleme
    this._micCtx = null;
    this._analyser = null;
    this._micData = null;
    this._ambientRms = 0.02;
    this._blowStreak = 0;
    this.breathBlowing = false;
    this.breathPower = 0;

    // Aktif AR Jutsu Efekt Durumları
    this.fx = {
      domain: null,        // 'void' | 'shrine' | null
      domainUntil: 0,
      domainStart: 0,
      bunshinUntil: 0,
      bunshinStart: 0,
      chidoriArmedUntil: 0,
      chidoriActive: false,
      rasenganUntil: 0,
      rasenganExplodeUntil: 0,
      katonArmedUntil: 0,
      katonFireUntil: 0,
      katonPower: 0,
      purpleUntil: 0,
      purpleStart: 0,
      blackFlashUntil: 0,
      blackFlashPos: [0.5, 0.5],
      shinraUntil: 0,
      shinraStart: 0,
      suitonUntil: 0,
      suitonStart: 0,
      kageManeUntil: 0,
      kawarimiUntil: 0,
      kawarimiStart: 0,
      kuchiyoseUntil: 0,
      kuchiyoseStart: 0,
      housenkaUntil: 0,
      housenkaStart: 0,
      shake: 0,
      slashes: [],
      particles: [],
      kanjiUntil: 0,
    };

    this._buildModals();
    this._bindEvents();
    this._resize();
    this._preloadVfx();
  }

  async _preloadVfx() {
    const names = {
      katon: './assets/vfx/katon_fire_sprite.jpg',
      chidori: './assets/vfx/chidori_orb_sprite.jpg',
      rasengan: './assets/vfx/rasengan_real_sprite.jpg',
      purple: './assets/vfx/hollow_purple_sprite.jpg',
      voidBg: './assets/vfx/infinite_void_bg.jpg',
      shrineBg: './assets/vfx/malevolent_shrine_bg.jpg',
    };
    const entries = await Promise.all(Object.entries(names).map(async ([k, u]) => [k, await loadImg(u)]));
    for (const [k, img] of entries) this.imgs[k] = img;
  }

  _buildModals() {
    const drawer = $('test-drawer');
    const guide = $('guide-list');
    for (const j of JUTSUS) {
      const b = document.createElement('button');
      b.className = 'test-pill';
      b.style.setProperty('--acc', j.color);
      b.textContent = j.name.replace(' no Jutsu', '').replace('Katon: ', '').replace('Suiton: ', '');
      b.onclick = () => { this._triggerJutsu(j.name, true); drawer.classList.add('hidden'); };
      drawer.appendChild(b);

      const item = document.createElement('div');
      item.className = 'guide-item';
      item.style.setProperty('--acc', j.color);
      const seqTr = j.seq.map((s) => (SEAL_TR[s] || s).split(' ')[0]).join(' → ');
      item.innerHTML = `<strong>${j.name} &nbsp; ${j.kanji}</strong><div class="g-seq">Mühür: ${seqTr}</div><div class="g-desc">${j.desc}</div>`;
      guide.appendChild(item);
    }
  }

  _bindEvents() {
    window.addEventListener('resize', () => this._resize());
    $('btn-start-cam').onclick = () => this.startCamera();
    $('btn-skel').onclick = () => {
      this.showSkeleton = !this.showSkeleton;
      $('btn-skel').classList.toggle('active', this.showSkeleton);
    };
    $('btn-flip').onclick = () => {
      this.facingMode = this.facingMode === 'user' ? 'environment' : 'user';
      this._openMediaStream();
    };
    $('btn-test').onclick = () => $('test-drawer').classList.toggle('hidden');
    $('btn-guide').onclick = () => $('guide-modal').classList.remove('hidden');
    $('btn-guide-close').onclick = () => $('guide-modal').classList.add('hidden');
    $('btn-clear').onclick = () => this._clearAllFx();

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    }
  }

  _resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = Math.floor(window.innerWidth * dpr);
    this.canvas.height = Math.floor(window.innerHeight * dpr);
  }

  _clearAllFx() {
    this.fx.domain = null;
    this.fx.domainUntil = 0;
    this.fx.bunshinUntil = 0;
    this.fx.chidoriArmedUntil = 0;
    this.fx.chidoriActive = false;
    this.fx.rasenganUntil = 0;
    this.fx.katonArmedUntil = 0;
    this.fx.katonFireUntil = 0;
    this.fx.purpleUntil = 0;
    this.fx.kageManeUntil = 0;
    this.fx.slashes = [];
    this.combo = [];
  }

  async _openMediaStream() {
    if (this.stream) {
      for (const t of this.stream.getTracks()) t.stop();
      this.stream = null;
    }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: this.facingMode }, width: { ideal: 640 }, height: { ideal: 480 } },
        audio: true,
      });
    } catch {
      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: this.facingMode } },
        audio: false,
      });
    }
    this.video.srcObject = this.stream;
    this.video.muted = true;
    await this.video.play();
    this._setupMic(this.stream);
  }

  _setupMic(stream) {
    if (this._micCtx) { this._micCtx.close().catch(() => {}); this._micCtx = null; }
    if (!stream.getAudioTracks().length) return;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      this._micCtx = new AC();
      const src = this._micCtx.createMediaStreamSource(stream);
      this._analyser = this._micCtx.createAnalyser();
      this._analyser.fftSize = 512;
      src.connect(this._analyser);
      this._micData = new Float32Array(this._analyser.fftSize);
    } catch {
      this._analyser = null;
    }
  }

  async startCamera() {
    this.audio.unlock();
    const st = $('start-status');
    $('btn-start-cam').disabled = true;
    try {
      st.textContent = 'Kamera & mikrofon izni isteniyor...';
      await this._openMediaStream();

      st.textContent = '20 sınıflı el mührü yapay zekâsı yükleniyor...';
      if (!this.mlp) this.mlp = await SealMLP.load('./model');

      st.textContent = 'MediaPipe el & vücut takip motoru hazırlanıyor...';
      const visionMod = await import('https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs');
      const fileset = await visionMod.FilesetResolver.forVisionTasks(
        'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm'
      );

      const handUrl = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
      try {
        this.handLandmarker = await visionMod.HandLandmarker.createFromOptions(fileset, {
          baseOptions: { modelAssetPath: handUrl, delegate: 'GPU' },
          runningMode: 'VIDEO', numHands: 2,
          minHandDetectionConfidence: 0.42, minHandPresenceConfidence: 0.42, minTrackingConfidence: 0.42,
        });
      } catch {
        this.handLandmarker = await visionMod.HandLandmarker.createFromOptions(fileset, {
          baseOptions: { modelAssetPath: handUrl, delegate: 'CPU' },
          runningMode: 'VIDEO', numHands: 2,
          minHandDetectionConfidence: 0.42, minHandPresenceConfidence: 0.42, minTrackingConfidence: 0.42,
        });
      }

      // Arka plan değişimi (Infinite Void / Malevolent Shrine / Kage Bunshin) için Selfie Segmenter
      try {
        const segUrl = 'https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite';
        this.segmenter = await visionMod.ImageSegmenter.createFromOptions(fileset, {
          baseOptions: { modelAssetPath: segUrl, delegate: 'GPU' },
          runningMode: 'VIDEO',
          outputCategoryMask: false,
          outputConfidenceMasks: true,
        });
      } catch {
        try {
          const segUrl = 'https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite';
          this.segmenter = await visionMod.ImageSegmenter.createFromOptions(fileset, {
            baseOptions: { modelAssetPath: segUrl, delegate: 'CPU' },
            runningMode: 'VIDEO',
            outputCategoryMask: false,
            outputConfidenceMasks: true,
          });
        } catch {
          this.segmenter = null;
        }
      }

      $('start-overlay').classList.add('hidden');
      $('hud-top').classList.remove('hidden');
      $('hud-bot').classList.remove('hidden');
      this.running = true;
      this._prevT = performance.now();
      requestAnimationFrame((t) => this._frame(t));
    } catch (err) {
      console.error(err);
      $('btn-start-cam').disabled = false;
      st.textContent = err?.name === 'NotAllowedError'
        ? 'Kamera izni reddedildi! Lütfen tarayıcı/uygulama ayarından kamera izni ver.'
        : `Başlatma hatası: ${err?.message || err}`;
    }
  }

  _updateBreath() {
    if (!this._analyser || !this._micData) { this.breathBlowing = false; this.breathPower = 0; return; }
    this._analyser.getFloatTimeDomainData(this._micData);
    let sq = 0;
    for (let i = 0; i < this._micData.length; i++) sq += this._micData[i] * this._micData[i];
    const rms = Math.sqrt(sq / this._micData.length);
    const th = Math.max(this._ambientRms * 3.2, 0.095);
    if (rms > th) this._blowStreak = Math.min(6, this._blowStreak + 1);
    else { this._blowStreak = Math.max(0, this._blowStreak - 1); this._ambientRms = 0.96 * this._ambientRms + 0.04 * rms; }
    this.breathBlowing = this._blowStreak >= 2;
    this.breathPower = Math.min(1, rms / 0.25);
  }

  _prepareMirrored4x3() {
    const vw = this.video.videoWidth, vh = this.video.videoHeight;
    const targetAspect = PROC_W / PROC_H; // 4:3
    const srcAspect = vw / vh;
    let sx = 0, sy = 0, sw = vw, sh = vh;
    if (srcAspect > targetAspect) { sw = vh * targetAspect; sx = (vw - sw) * 0.5; }
    else { sh = vw / targetAspect; sy = (vh - sh) * 0.5; }
    this.cropBox = { sx, sy, sw, sh, vw, vh };

    const pctx = this.procCtx;
    pctx.save();
    if (this.facingMode === 'user') { pctx.scale(-1, 1); pctx.drawImage(this.video, sx, sy, sw, sh, -PROC_W, 0, PROC_W, PROC_H); }
    else { pctx.drawImage(this.video, sx, sy, sw, sh, 0, 0, PROC_W, PROC_H); }
    pctx.restore();
  }

  // 4:3 procCanvas normalize (x,y) -> tam ekran AR canvas (px, py) piksel-kusursuz eşleme!
  _lmToScreen(nx, ny) {
    const cw = this.canvas.width, ch = this.canvas.height;
    const { sx, sy, sw, sh, vw, vh } = this.cropBox;
    // Tam ekran video cover dönüşümü
    const scale = Math.max(cw / vw, ch / vh);
    const drawW = vw * scale, drawH = vh * scale;
    const offX = (cw - drawW) * 0.5, offY = (ch - drawH) * 0.5;
    // procCanvas içinde aynalanmış x -> tam video içinde aynalanmış x
    const vx = (sx + nx * sw) / vw;
    const vy = (sy + ny * sh) / vh;
    return [offX + vx * drawW, offY + vy * drawH];
  }

  _triggerJutsu(name, fromTestBtn = false) {
    const now = performance.now() / 1000;
    const spec = JUTSUS.find((j) => j.name === name);
    if (!spec) return;

    // Kanji kartını göster
    $('kanji-big').textContent = spec.kanji;
    $('kanji-sub').textContent = spec.name.toUpperCase();
    $('kanji-card').style.borderLeftColor = spec.color;
    $('kanji-sub').style.color = spec.color;
    $('kanji-card').classList.remove('hidden');
    this.fx.kanjiUntil = now + 2.6;

    switch (name) {
      case 'Kage Bunshin no Jutsu':
        this.audio.play('poof');
        this.fx.bunshinStart = now;
        this.fx.bunshinUntil = now + 6.5;
        this._spawnSmoke(this.canvas.width * 0.24, this.canvas.height * 0.55, 22);
        this._spawnSmoke(this.canvas.width * 0.76, this.canvas.height * 0.55, 22);
        break;
      case 'Chidori':
        this.audio.play('chidori');
        if (fromTestBtn) {
          this.fx.chidoriActive = true;
          this.fx.chidoriArmedUntil = now + 7.5;
        } else {
          this.fx.chidoriArmedUntil = now + 9.0;
          this.fx.chidoriActive = false;
        }
        break;
      case 'Rasengan':
        this.audio.play('rasengan');
        this.fx.rasenganUntil = now + 7.5;
        break;
      case 'Katon: Goukakyuu no Jutsu':
        if (fromTestBtn) {
          this.audio.play('fire');
          this.fx.katonFireUntil = now + 3.2;
          this.fx.katonPower = 0.9;
        } else {
          this.audio.play('seal');
          this.fx.katonArmedUntil = now + 7.5;
        }
        break;
      case 'Katon: Housenka':
        this.audio.play('fire');
        this.fx.housenkaStart = now;
        this.fx.housenkaUntil = now + 2.2;
        break;
      case 'Infinite Void':
        this.audio.play('void');
        this.fx.domain = 'void';
        this.fx.domainStart = now;
        this.fx.domainUntil = now + 9.0;
        this.fx.shake = 18;
        break;
      case 'Malevolent Shrine':
        this.audio.play('shrine');
        this.fx.domain = 'shrine';
        this.fx.domainStart = now;
        this.fx.domainUntil = now + 9.0;
        this.fx.shake = 22;
        break;
      case 'Hollow Purple':
        this.audio.play('purple');
        this.fx.purpleStart = now;
        this.fx.purpleUntil = now + 4.2;
        this.fx.shake = 20;
        break;
      case 'Black Flash': {
        this.audio.play('blackflash');
        this.fx.blackFlashUntil = now + 1.4;
        this.fx.shake = 26;
        const lm = this.lastLeft || this.lastRight;
        this.fx.blackFlashPos = lm ? [lm[9][0], lm[9][1]] : [0.5, 0.5];
        break;
      }
      case 'Shinra Tensei':
        this.audio.play('shinra');
        this.fx.shinraStart = now;
        this.fx.shinraUntil = now + 1.8;
        this.fx.shake = 24;
        break;
      case 'Suiton: Suiryuudan no Jutsu':
        this.audio.play('rasengan');
        this.fx.suitonStart = now;
        this.fx.suitonUntil = now + 2.8;
        break;
      case 'Kage Mane no Jutsu':
        this.audio.play('seal');
        this.fx.kageManeUntil = now + 4.5;
        break;
      case 'Kawarimi no Jutsu':
        this.audio.play('poof');
        this.fx.kawarimiStart = now;
        this.fx.kawarimiUntil = now + 2.0;
        this._spawnSmoke(this.canvas.width * 0.5, this.canvas.height * 0.55, 30);
        break;
      case 'Kuchiyose no Jutsu':
        this.audio.play('break');
        this.fx.kuchiyoseStart = now;
        this.fx.kuchiyoseUntil = now + 3.2;
        this.fx.shake = 20;
        break;
    }
  }

  _spawnSmoke(x, y, n) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      const spd = 40 + Math.random() * 190;
      this.fx.particles.push({ x, y, vx: Math.cos(a) * spd, vy: Math.sin(a) * spd - 35, r: 18 + Math.random() * 34, life: 0.5 + Math.random() * 0.5, max: 1.0, col: '235,240,250' });
    }
  }

  _updateSegmentation(nowMs) {
    const needSeg = this.fx.domain !== null || (nowMs / 1000 < this.fx.bunshinUntil);
    if (!needSeg || !this.segmenter || nowMs - this._lastSegMs < 75) return;
    this._lastSegMs = nowMs;
    try {
      const res = this.segmenter.segmentForVideo(this.procCanvas, nowMs);
      const mask = res.confidenceMasks?.[0];
      if (!mask) return;
      const mw = mask.width, mh = mask.height;
      const f32 = mask.getAsFloat32Array();
      if (this.segCanvas.width !== mw || this.segCanvas.height !== mh) {
        this.segCanvas.width = mw; this.segCanvas.height = mh;
      }
      const imgData = this.segCtx.createImageData(mw, mh);
      const d = imgData.data;
      for (let i = 0; i < f32.length; i++) {
        const a = Math.max(0, Math.min(255, Math.round((f32[i] - 0.25) / 0.45 * 255)));
        const k = i * 4;
        d[k] = 255; d[k + 1] = 255; d[k + 2] = 255; d[k + 3] = a;
      }
      this.segCtx.putImageData(imgData, 0, 0);

      // Kişi katmanını temizce kes (personCanvas)
      this.personCtx.clearRect(0, 0, PROC_W, PROC_H);
      this.personCtx.drawImage(this.procCanvas, 0, 0, PROC_W, PROC_H);
      this.personCtx.globalCompositeOperation = 'destination-in';
      this.personCtx.drawImage(this.segCanvas, 0, 0, PROC_W, PROC_H);
      this.personCtx.globalCompositeOperation = 'source-over';
      this.hasPersonMask = true;
      mask.close?.();
    } catch {
      this.hasPersonMask = false;
    }
  }

  _updateRecognition(nowMs, now) {
    if (nowMs - this._lastDetectMs < 36 || this.video.currentTime === this._lastVidT) return;
    this._lastVidT = this.video.currentTime;
    this._lastDetectMs = nowMs;

    let res;
    try { res = this.handLandmarker.detectForVideo(this.procCanvas, nowMs); } catch { return; }

    const hands = res.landmarks || [];
    const handed = res.handedness || [];
    const detected = [];
    for (let i = 0; i < hands.length; i++) {
      detected.push({
        lbl: (handed[i]?.[0]?.categoryName || 'Right').toLowerCase(),
        arr: hands[i].map((p) => [p.x, p.y, p.z]),
      });
    }

    let leftLm = null, rightLm = null;
    if (detected.length === 1) {
      if (detected[0].lbl === 'left') leftLm = detected[0].arr;
      else rightLm = detected[0].arr;
    } else if (detected.length >= 2) {
      const a = detected[0], b = detected[1];
      if (a.lbl !== b.lbl) {
        if (a.lbl === 'left') { leftLm = a.arr; rightLm = b.arr; }
        else { leftLm = b.arr; rightLm = a.arr; }
      } else {
        if (a.arr[0][0] <= b.arr[0][0]) { leftLm = a.arr; rightLm = b.arr; }
        else { leftLm = b.arr; rightLm = a.arr; }
      }
    }
    this.lastLeft = leftLm;
    this.lastRight = rightLm;

    // Chidori el kapatma/açma kontrolü (aynalı ekranda fiziksel sağ el = leftLm)
    const chHand = leftLm || rightLm;
    if (now < this.fx.chidoriArmedUntil && chHand) {
      const openR = handOpenRatio(chHand);
      if (!this.fx.chidoriActive && openR < 0.72) {
        this.fx.chidoriActive = true;
        this.fx.chidoriArmedUntil = now + 8.0;
        this.audio.play('chidori');
      } else if (this.fx.chidoriActive && openR > 0.85) {
        this.fx.chidoriActive = false;
        this.fx.chidoriArmedUntil = 0;
      }
    } else if (now >= this.fx.chidoriArmedUntil) {
      this.fx.chidoriActive = false;
    }

    // Rasengan yumrukla patlatma
    if (now < this.fx.rasenganUntil && chHand && handOpenRatio(chHand) < 0.64) {
      this.fx.rasenganUntil = 0;
      this.fx.rasenganExplodeUntil = now + 0.75;
      this.fx.shake = 18;
      this.audio.play('break');
    }

    // Zaman aşımında kombo sıfırla
    if (this.combo.length > 0 && now - this.comboTime > 4.5) {
      this.combo = [];
      this.lockedSeal = null;
    }

    if (!leftLm && !rightLm) {
      this.smoothBuf = [];
      this.candSeal = null;
      this.candStreak = 0;
      this.lockedSeal = null;
      this._updateTopHud(null, 0, []);
      return;
    }

    const feat = extractFeatures(leftLm, rightLm);
    const pred = this.mlp.predictProba(feat);
    this.smoothBuf.push(pred.probs);
    if (this.smoothBuf.length > 3) this.smoothBuf.shift();

    const avg = new Float32Array(pred.probs.length);
    for (const p of this.smoothBuf) for (let i = 0; i < p.length; i++) avg[i] += p[i];
    const ranked = [];
    for (let i = 0; i < avg.length; i++) {
      avg[i] /= this.smoothBuf.length;
      ranked.push([this.mlp.classes[i], avg[i]]);
    }
    ranked.sort((a, b) => b[1] - a[1]);
    const [bestSeal, bestConf] = ranked[0];

    if (bestConf >= 0.62) {
      if (bestSeal === this.candSeal) this.candStreak++;
      else { this.candSeal = bestSeal; this.candStreak = 1; }

      if (this.candStreak >= 3) {
        if (bestSeal === 'idle') {
          this.lockedSeal = 'idle';
        } else if (bestSeal !== this.lockedSeal) {
          this.lockedSeal = bestSeal;
          this.audio.play('seal');
          this.combo.push(bestSeal);
          if (this.combo.length > 8) this.combo.shift();
          this.comboTime = now;
          this._checkComboMatch();
        }
      }
    } else {
      this.candStreak = 0;
    }

    this._updateTopHud(bestConf >= 0.62 ? bestSeal : null, bestConf, ranked.slice(0, 3));
  }

  _checkComboMatch() {
    for (const j of JUTSUS) {
      const n = j.seq.length;
      if (this.combo.length < n) continue;
      let ok = true;
      for (let i = 0; i < n; i++) {
        if (this.combo[this.combo.length - n + i] !== j.seq[i]) { ok = false; break; }
      }
      if (ok) {
        this.combo = [];
        this._triggerJutsu(j.name, false);
        return;
      }
    }
  }

  _updateTopHud(seal, conf, top3) {
    const nameEl = $('seal-name');
    if (seal && seal !== 'idle') {
      nameEl.textContent = (SEAL_TR[seal] || seal).toUpperCase();
      nameEl.classList.remove('idle');
    } else if (seal === 'idle') {
      nameEl.textContent = 'IDLE (Serbest)';
      nameEl.classList.add('idle');
    } else {
      nameEl.textContent = 'EL GÖSTER...';
      nameEl.classList.add('idle');
    }
    $('seal-meta').textContent = `Güven: %${Math.round(conf * 100)}  •  ${this.fps.toFixed(0)} FPS`;
    $('combo-row').innerHTML = this.combo.map((s) => `<span class="combo-pill">${(SEAL_TR[s] || s).split(' ')[0]}</span>`).join('');

    const rows = $('top3-box').children;
    for (let i = 0; i < 3; i++) {
      const r = rows[i];
      if (!top3[i]) { r.children[0].textContent = '—'; r.children[1].children[0].style.width = '0%'; continue; }
      const [cls, pr] = top3[i];
      r.children[0].textContent = (SEAL_TR[cls] || cls).split(' ')[0];
      const bar = r.children[1].children[0];
      bar.style.width = `${Math.round(pr * 100)}%`;
      bar.classList.toggle('high', pr >= 0.62 && cls !== 'idle');
    }
  }

  _drawCover(img, ox = 0, oy = 0, mirror = false) {
    const cw = this.canvas.width, ch = this.canvas.height;
    const iw = img.videoWidth || img.width, ih = img.videoHeight || img.height;
    if (!iw || !ih) return;
    const sc = Math.max(cw / iw, ch / ih);
    const dw = iw * sc, dh = ih * sc;
    const dx = (cw - dw) * 0.5 + ox, dy = (ch - dh) * 0.5 + oy;
    this.ctx.save();
    if (mirror) { this.ctx.translate(cw, 0); this.ctx.scale(-1, 1); this.ctx.drawImage(img, (cw - dw) * 0.5 - ox, dy, dw, dh); }
    else { this.ctx.drawImage(img, dx, dy, dw, dh); }
    this.ctx.restore();
  }

  _drawAdditiveSprite(img, x, y, size, rot = 0, alpha = 1.0) {
    if (!img) return;
    this.ctx.save();
    this.ctx.globalCompositeOperation = 'lighter';
    this.ctx.globalAlpha = alpha;
    this.ctx.translate(x, y);
    this.ctx.rotate(rot);
    this.ctx.drawImage(img, -size * 0.5, -size * 0.5, size, size);
    this.ctx.restore();
  }

  _drawLightning(x1, y1, x2, y2, col = '#55e5ff', core = '#ffffff', w = 4) {
    const segs = 8;
    const pts = [[x1, y1]];
    for (let i = 1; i < segs; i++) {
      const t = i / segs;
      pts.push([x1 + (x2 - x1) * t + (Math.random() - 0.5) * 44, y1 + (y2 - y1) * t + (Math.random() - 0.5) * 44]);
    }
    pts.push([x2, y2]);
    this.ctx.save();
    this.ctx.lineCap = 'round';
    this.ctx.beginPath();
    this.ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) this.ctx.lineTo(pts[i][0], pts[i][1]);
    this.ctx.strokeStyle = col; this.ctx.lineWidth = w + 5; this.ctx.stroke();
    this.ctx.strokeStyle = core; this.ctx.lineWidth = Math.max(1.5, w * 0.5); this.ctx.stroke();
    this.ctx.restore();
  }

  _frame(nowMs) {
    if (!this.running) return;
    requestAnimationFrame((t) => this._frame(t));

    const dt = Math.min((nowMs - this._prevT) / 1000, 0.05);
    this._prevT = nowMs;
    this.fps = this.fps * 0.88 + (1 / Math.max(dt, 0.001)) * 0.12;
    const now = nowMs / 1000;

    if (this.video.readyState < 2 || this.video.videoWidth === 0) return;

    this._updateBreath();
    this._prepareMirrored4x3();
    this._updateRecognition(nowMs, now);
    this._updateSegmentation(nowMs);

    // Katon üfleme tetikleyici
    if (now < this.fx.katonArmedUntil && this.breathBlowing) {
      this.fx.katonArmedUntil = 0;
      this.fx.katonFireUntil = now + 2.8;
      this.fx.katonPower = Math.max(0.65, this.breathPower);
      this.audio.play('fire');
    } else if (now < this.fx.katonFireUntil && this.breathBlowing) {
      this.fx.katonPower = Math.max(this.fx.katonPower, this.breathPower);
      this.fx.katonFireUntil = Math.max(this.fx.katonFireUntil, now + 0.55);
    }

    if (this.fx.domain && now >= this.fx.domainUntil) this.fx.domain = null;
    if (now >= this.fx.kanjiUntil) $('kanji-card').classList.add('hidden');

    // Ekran sarsıntısı
    let ox = 0, oy = 0;
    if (this.fx.shake > 0.5) {
      ox = (Math.random() - 0.5) * this.fx.shake * 2;
      oy = (Math.random() - 0.5) * this.fx.shake * 2;
      this.fx.shake *= Math.exp(-dt * 9);
    }

    const cw = this.canvas.width, ch = this.canvas.height;
    this.ctx.clearRect(0, 0, cw, ch);

    // 1) ARKA PLAN / DOMAIN EXPANSION (Infinite Void veya Malevolent Shrine!)
    const mirror = this.facingMode === 'user';
    if (this.fx.domain && this.hasPersonMask) {
      const bg = this.fx.domain === 'void' ? this.imgs.voidBg : this.imgs.shrineBg;
      if (bg) this._drawCover(bg, ox, oy, false);
      else { this.ctx.fillStyle = this.fx.domain === 'void' ? '#04091a' : '#22040a'; this.ctx.fillRect(0, 0, cw, ch); }
      // Canlı kesilmiş vücudunu alanın içine yerleştir!
      this._drawCover(this.personCanvas, ox, oy, false);
    } else {
      this._drawCover(this.video, ox, oy, mirror);
      if (this.fx.domain) {
        // Segmentasyon kapalıysa zarif yarı saydam alan bindirmesi
        const bg = this.fx.domain === 'void' ? this.imgs.voidBg : this.imgs.shrineBg;
        if (bg) {
          this.ctx.save(); this.ctx.globalAlpha = 0.52; this._drawCover(bg, ox, oy, false); this.ctx.restore();
        }
      }
    }

    // 2) KAGE BUNSHIN — Yanında SENİN 2 canlı klonun!
    if (now < this.fx.bunshinUntil) {
      const fade = Math.min(1, (this.fx.bunshinUntil - now) * 2.0);
      const src = this.hasPersonMask ? this.personCanvas : this.procCanvas;
      const spread = cw * 0.27;
      this.ctx.save();
      this.ctx.globalAlpha = 0.78 * fade;
      this._drawCover(src, ox - spread, oy + ch * 0.04, false);
      this._drawCover(src, ox + spread, oy + ch * 0.04, false);
      this.ctx.restore();
    }

    // 3) MALEVOLENT SHRINE CLEAVE KESİK FIRTINASI
    if (this.fx.domain === 'shrine') {
      if (Math.random() < 0.38) {
        const a = Math.random() * Math.PI * 2, len = 180 + Math.random() * 340;
        const cx = Math.random() * cw, cy = Math.random() * ch;
        this.fx.slashes.push({ x1: cx - Math.cos(a) * len, y1: cy - Math.sin(a) * len, x2: cx + Math.cos(a) * len, y2: cy + Math.sin(a) * len, life: 0.22 });
        if (Math.random() < 0.22) this.audio.play('slash');
      }
      this.fx.slashes = this.fx.slashes.filter((s) => {
        s.life -= dt;
        if (s.life <= 0) return false;
        this.ctx.save();
        this.ctx.strokeStyle = '#ff2244'; this.ctx.lineWidth = 10 * (s.life / 0.22);
        this.ctx.beginPath(); this.ctx.moveTo(s.x1, s.y1); this.ctx.lineTo(s.x2, s.y2); this.ctx.stroke();
        this.ctx.strokeStyle = '#ffffff'; this.ctx.lineWidth = 3 * (s.life / 0.22); this.ctx.stroke();
        this.ctx.restore();
        return true;
      });
    }

    // 4) EL İSKELETİ (İsteğe bağlı)
    if (this.showSkeleton) {
      for (const [lm, col] of [[this.lastLeft, '#4ee6ff'], [this.lastRight, '#ff9838']]) {
        if (!lm) continue;
        this.ctx.save();
        this.ctx.strokeStyle = col; this.ctx.lineWidth = 2.6;
        for (const [a, b] of HAND_CONNECTIONS) {
          const [x1, y1] = this._lmToScreen(lm[a][0], lm[a][1]);
          const [x2, y2] = this._lmToScreen(lm[b][0], lm[b][1]);
          this.ctx.beginPath(); this.ctx.moveTo(x1, y1); this.ctx.lineTo(x2, y2); this.ctx.stroke();
        }
        this.ctx.restore();
      }
    }

    // 5) CHIDORI (Avucunda çakan şimşek küresi!)
    const activeHand = this.lastLeft || this.lastRight;
    if (this.fx.chidoriActive) {
      const [hx, hy] = activeHand ? this._lmToScreen(activeHand[9][0], activeHand[9][1]) : [cw * 0.62, ch * 0.62];
      const sz = Math.min(cw, ch) * (0.44 + 0.05 * Math.sin(now * 26));
      this._drawAdditiveSprite(this.imgs.chidori, hx, hy, sz, now * 5.2, 0.96);
      for (let i = 0; i < 4; i++) {
        const ang = Math.random() * Math.PI * 2, rad = sz * (0.55 + Math.random() * 0.45);
        this._drawLightning(hx, hy, hx + Math.cos(ang) * rad, hy + Math.sin(ang) * rad, '#38d8ff', '#ffffff', 4);
      }
    }

    // 6) RASENGAN (Avucunda dönen çakra küresi!)
    if (now < this.fx.rasenganUntil) {
      const [hx, hy] = activeHand ? this._lmToScreen(activeHand[9][0], activeHand[9][1]) : [cw * 0.5, ch * 0.62];
      const sz = Math.min(cw, ch) * (0.36 + 0.04 * Math.sin(now * 18));
      this._drawAdditiveSprite(this.imgs.rasengan, hx, hy, sz, now * 9.0, 0.98);
    }
    if (now < this.fx.rasenganExplodeUntil) {
      const p = 1 - (this.fx.rasenganExplodeUntil - now) / 0.75;
      this.ctx.save();
      this.ctx.strokeStyle = `rgba(90,225,255,${1 - p})`;
      this.ctx.lineWidth = 18 * (1 - p);
      this.ctx.beginPath(); this.ctx.arc(cw * 0.5, ch * 0.55, p * Math.max(cw, ch) * 0.65, 0, Math.PI * 2); this.ctx.stroke();
      this.ctx.restore();
    }

    // 7) KATON: GOUKAKYUU (Ağzından çıkan dev ateş topu!)
    if (now < this.fx.katonFireUntil) {
      const rem = this.fx.katonFireUntil - now;
      const pwr = 0.65 + 0.55 * this.fx.katonPower;
      const mx = cw * 0.5, my = ch * 0.42;
      const baseSz = Math.min(cw, ch) * (0.55 + 0.35 * pwr);
      this._drawAdditiveSprite(this.imgs.katon, mx, my + 24, baseSz, now * 4.5, Math.min(1, rem * 1.4));
      this._drawAdditiveSprite(this.imgs.katon, mx + Math.sin(now * 16) * 28, my + 58, baseSz * 0.72, -now * 6.2, Math.min(0.9, rem));
    }

    // 8) HOLLOW PURPLE (İki elin arasında büyüyen mor boşluk!)
    if (now < this.fx.purpleUntil) {
      const t = (now - this.fx.purpleStart) / 4.2;
      let px = cw * 0.5, py = ch * 0.5;
      if (this.lastLeft && this.lastRight) {
        const [x1, y1] = this._lmToScreen(this.lastLeft[9][0], this.lastLeft[9][1]);
        const [x2, y2] = this._lmToScreen(this.lastRight[9][0], this.lastRight[9][1]);
        px = (x1 + x2) * 0.5; py = (y1 + y2) * 0.5;
      } else if (activeHand) {
        [px, py] = this._lmToScreen(activeHand[9][0], activeHand[9][1]);
      }
      const grow = Math.min(1, t * 2.5);
      const sz = Math.min(cw, ch) * (0.35 + 0.65 * grow);
      this._drawAdditiveSprite(this.imgs.purple, px, py, sz, now * 4.0, Math.min(1, (1 - t) * 4));
      if (Math.random() < 0.7) {
        const a = Math.random() * Math.PI * 2;
        this._drawLightning(px, py, px + Math.cos(a) * sz * 0.65, py + Math.sin(a) * sz * 0.65, '#c84aff', '#ffffff', 5);
      }
    }

    // 9) BLACK FLASH (2-kare negatif manga darbesi + siyah-kızıl şimşek ağı!)
    if (now < this.fx.blackFlashUntil) {
      const rem = this.fx.blackFlashUntil - now;
      const [bx, by] = this._lmToScreen(this.fx.blackFlashPos[0], this.fx.blackFlashPos[1]);
      if (rem > 1.18) {
        this.ctx.fillStyle = 'rgba(10,0,16,0.72)'; this.ctx.fillRect(0, 0, cw, ch);
      }
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2 + now * 2;
        const r = Math.min(cw, ch) * 0.55;
        this._drawLightning(bx, by, bx + Math.cos(a) * r, by + Math.sin(a) * r, '#ff1844', '#08000c', 7);
      }
    }

    // 10) SHINRA TENSEI / SUITON / KUCHIYOSE / HOUSENKA
    if (now < this.fx.shinraUntil) {
      const p = (now - this.fx.shinraStart) / 1.8;
      for (let k = 0; k < 3; k++) {
        const rp = Math.max(0, p - k * 0.16);
        if (rp <= 0) continue;
        this.ctx.save();
        this.ctx.strokeStyle = `rgba(175,240,255,${Math.max(0, 1 - rp)})`;
        this.ctx.lineWidth = Math.max(2, 18 * (1 - rp));
        this.ctx.beginPath(); this.ctx.arc(cw * 0.5, ch * 0.5, rp * Math.max(cw, ch) * 0.72, 0, Math.PI * 2); this.ctx.stroke();
        this.ctx.restore();
      }
    }
    if (now < this.fx.kuchiyoseUntil) {
      const p = (now - this.fx.kuchiyoseStart) / 3.2;
      const r = Math.min(cw, ch) * 0.38 * Math.min(1, p * 4);
      this.ctx.save();
      this.ctx.translate(cw * 0.5, ch * 0.72);
      this.ctx.scale(1, 0.36);
      this.ctx.rotate(now * 2.2);
      this.ctx.strokeStyle = `rgba(255,195,70,${Math.max(0, 1 - p)})`; this.ctx.lineWidth = 8;
      this.ctx.beginPath(); this.ctx.arc(0, 0, r, 0, Math.PI * 2); this.ctx.stroke();
      this.ctx.strokeStyle = `rgba(255,70,55,${Math.max(0, 1 - p)})`; this.ctx.lineWidth = 4;
      this.ctx.beginPath(); this.ctx.arc(0, 0, r * 0.78, 0, Math.PI * 2); this.ctx.stroke();
      this.ctx.restore();
    }
    if (now < this.fx.suitonUntil) {
      const p = (now - this.fx.suitonStart) / 2.8;
      this.ctx.save();
      this.ctx.strokeStyle = 'rgba(55,195,255,0.88)'; this.ctx.lineWidth = 34; this.ctx.lineCap = 'round';
      this.ctx.beginPath();
      for (let i = 0; i < 24; i++) {
        const x = (p * 1.4 - 0.2 + i * 0.025) * cw;
        const y = ch * 0.55 + Math.sin(now * 14 + i * 0.6) * 55;
        if (i === 0) this.ctx.moveTo(x, y); else this.ctx.lineTo(x, y);
      }
      this.ctx.stroke();
      this.ctx.strokeStyle = 'rgba(220,250,255,0.9)'; this.ctx.lineWidth = 10; this.ctx.stroke();
      this.ctx.restore();
    }
    if (now < this.fx.housenkaUntil) {
      const p = (now - this.fx.housenkaStart) / 2.2;
      for (let i = -1; i <= 1; i++) {
        this._drawAdditiveSprite(this.imgs.katon, cw * (0.5 + i * 0.22 * p), ch * (0.48 + i * 0.08), 180 + p * 120, now * 6 + i, Math.max(0, 1 - p));
      }
    }

    // Duman parçacıkları
    this.fx.particles = this.fx.particles.filter((pt) => {
      pt.life -= dt;
      if (pt.life <= 0) return false;
      pt.x += pt.vx * dt; pt.y += pt.vy * dt;
      this.ctx.fillStyle = `rgba(${pt.col},${(pt.life / pt.max) * 0.72})`;
      this.ctx.beginPath(); this.ctx.arc(pt.x, pt.y, pt.r * (1.2 - 0.4 * (pt.life / pt.max)), 0, Math.PI * 2); this.ctx.fill();
      return true;
    });

    // Alt etkileşimli durum etiketi
    const sb = $('status-banner'), sbTxt = $('status-banner-txt'), bm = $('breath-meter');
    if (now < this.fx.katonArmedUntil) {
      sb.classList.remove('hidden'); bm.classList.remove('hidden');
      sbTxt.textContent = '🔥 KATON HAZIR: Ağzından üfle!';
      $('breath-fill').style.width = `${Math.round(this.breathPower * 100)}%`;
    } else if (now < this.fx.chidoriArmedUntil && !this.fx.chidoriActive) {
      sb.classList.remove('hidden'); bm.classList.add('hidden');
      sbTxt.textContent = '⚡ CHIDORI HAZIR: Sağ elini kapat!';
    } else if (this.fx.chidoriActive) {
      sb.classList.remove('hidden'); bm.classList.add('hidden');
      sbTxt.textContent = '⚡ CHIDORI AKTİF (Bitirmek için elini aç)';
    } else if (now < this.fx.rasenganUntil) {
      sb.classList.remove('hidden'); bm.classList.add('hidden');
      sbTxt.textContent = '🌀 RASENGAN AKTİF (Patlatmak için yumruk yap)';
    } else {
      sb.classList.add('hidden');
    }
  }
}

new ShinobiLiveAR();
