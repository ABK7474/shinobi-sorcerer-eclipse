// Telefon Ön Kamerasında Gerçek Zamanlı MediaPipe HandLandmarker + 20 Sınıflı MLP + Mikrofon Üfleme Motoru
// Masaüstü PC (cv2.flip + 4:3 640x480) ile %100 BİREBİR geometri & el yuvası eşlemesi:
//  - Her video karesi 320x240 (tam 4:3) ve yatay aynalanmış offscreen canvas'a merkez-kırpılarak çizilir
//  - MediaPipe doğrudan bu aynalanmış 4:3 kareyi işler -> Sol/Sağ el etiketleri ve x/y oranları PC ile %100 AYNI!

import { extractFeatures } from './features.js';
import { SealMLP } from './mlp.js';

export const GAME_JUTSU_SEQS = [
  { name: 'Katon: Goukakyuu no Jutsu', seq: ['snake', 'ram', 'monkey', 'boar', 'horse', 'tiger'] },
  { name: 'Kuchiyose no Jutsu', seq: ['boar', 'dog', 'bird', 'monkey', 'ram'] },
  { name: 'Suiton: Suiryuudan no Jutsu', seq: ['ox', 'dragon', 'bird', 'tiger'] },
  { name: 'Chidori', seq: ['ox', 'hare', 'monkey'] },
  { name: 'Kawarimi no Jutsu', seq: ['ram', 'boar', 'tiger'] },
  { name: 'Katon: Housenka', seq: ['snake', 'tiger'] },
  { name: 'Kage Bunshin no Jutsu', seq: ['kage_bunshin'] },
  { name: 'Rasengan', seq: ['rasengan'] },
  { name: 'Shinra Tensei', seq: ['shinra_tensei'] },
  { name: 'Kage Mane no Jutsu', seq: ['rat'] },
  { name: 'Hollow Purple', seq: ['hollow_purple'] },
  { name: 'Black Flash', seq: ['black_flash'] },
  { name: 'Infinite Void', seq: ['infinite_void'] },
  { name: 'Malevolent Shrine', seq: ['malevolent_shrine'] },
];

const HAND_CONNECTIONS = [
  [0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],
  [9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17],
];

const PROC_W = 320;
const PROC_H = 240; // PC eğitim kamerasıyla birebir 4:3 oran!

export class MobileVisionEngine {
  constructor({ videoEl, canvasEl, onJutsu, onStatus }) {
    this.videoEl = videoEl;
    this.canvasEl = canvasEl;
    this.ctx2d = canvasEl.getContext('2d');
    this.onJutsu = onJutsu;
    this.onStatus = onStatus;

    // 4:3 yatay aynalanmış işleme tamponu (cv2.flip(640x480, 1) eşdeğeri!)
    this._procCanvas = document.createElement('canvas');
    this._procCanvas.width = PROC_W;
    this._procCanvas.height = PROC_H;
    this._procCtx = this._procCanvas.getContext('2d', { willReadFrequently: true });

    this.active = false;
    this.starting = false;
    this.mlp = null;
    this.landmarker = null;
    this.stream = null;

    this.smoothBuf = [];
    this.lastLabel = null;
    this.stableCount = 0;
    this.committedSeal = null;
    this.combo = [];
    this.comboLastTime = 0;
    this.comboStartTime = 0;
    this.currentSeal = null;
    this.confidence = 0;

    this.breathBlowing = false;
    this.breathPower = 0;
    this._micCtx = null;
    this._analyser = null;
    this._micData = null;
    this._ambientRms = 0.02;
    this._blowStreak = 0;
    this._rafId = null;
    this._lastVideoTime = -1;
    this._lastDetectMs = 0;
  }

  async start() {
    if (this.active) return true;
    if (this.starting) return false;
    this.starting = true;

    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Tarayıcı kamera API desteklemiyor (HTTPS gerekli)');
      }

      this.onStatus?.('Kamera izni isteniyor...');
      try {
        this.stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'user' }, width: { ideal: 640 }, height: { ideal: 480 } },
          audio: true,
        });
      } catch (_audioErr) {
        this.stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'user' } },
          audio: false,
        });
      }

      this.videoEl.srcObject = this.stream;
      this.videoEl.setAttribute('playsinline', '');
      this.videoEl.setAttribute('autoplay', '');
      this.videoEl.muted = true;
      await this.videoEl.play();
      this._setupMic(this.stream);
      this.onStatus?.('Kamera açık! Yapay zekâ yükleniyor...');

      if (!this.mlp) {
        this.mlp = await SealMLP.load('./model');
      }

      if (!this.landmarker) {
        const visionMod = await import('https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs');
        const fileset = await visionMod.FilesetResolver.forVisionTasks(
          'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm'
        );
        const modelUrl = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
        try {
          this.landmarker = await visionMod.HandLandmarker.createFromOptions(fileset, {
            baseOptions: { modelAssetPath: modelUrl, delegate: 'GPU' },
            runningMode: 'VIDEO',
            numHands: 2,
            minHandDetectionConfidence: 0.42,
            minHandPresenceConfidence: 0.42,
            minTrackingConfidence: 0.42,
          });
        } catch (gpuErr) {
          console.warn('[MobileVision] GPU delegate failed, falling back to CPU WASM:', gpuErr);
          this.landmarker = await visionMod.HandLandmarker.createFromOptions(fileset, {
            baseOptions: { modelAssetPath: modelUrl, delegate: 'CPU' },
            runningMode: 'VIDEO',
            numHands: 2,
            minHandDetectionConfidence: 0.42,
            minHandPresenceConfidence: 0.42,
            minTrackingConfidence: 0.42,
          });
        }
      }

      this.active = true;
      this.starting = false;
      this.onStatus?.('KAMERA + EL MÜHRÜ AKTİF');
      this._loop();
      return true;
    } catch (err) {
      this.starting = false;
      console.error('[MobileVision]', err);
      const msg = err?.name === 'NotAllowedError'
        ? 'Kamera izni reddedildi! Ayarlardan izin ver.'
        : err?.name === 'NotFoundError'
          ? 'Ön kamera bulunamadı.'
          : `Kamera hatası: ${err?.message || err}`;
      this.onStatus?.(msg);
      return false;
    }
  }

  _setupMic(stream) {
    const audioTracks = stream.getAudioTracks();
    if (!audioTracks.length) return;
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

  stop() {
    this.active = false;
    this.starting = false;
    if (this._rafId) cancelAnimationFrame(this._rafId);
    if (this.stream) {
      for (const t of this.stream.getTracks()) t.stop();
      this.stream = null;
    }
    this.videoEl.srcObject = null;
    if (this._micCtx) {
      this._micCtx.close().catch(() => {});
      this._micCtx = null;
    }
    this.ctx2d.clearRect(0, 0, this.canvasEl.width, this.canvasEl.height);
    this.onStatus?.('DOKUNMATİK MOD');
  }

  _updateBreath() {
    if (!this._analyser || !this._micData) {
      this.breathBlowing = false;
      this.breathPower = 0;
      return;
    }
    this._analyser.getFloatTimeDomainData(this._micData);
    let sumSq = 0;
    for (let i = 0; i < this._micData.length; i++) sumSq += this._micData[i] * this._micData[i];
    const rms = Math.sqrt(sumSq / this._micData.length);
    const thresh = Math.max(this._ambientRms * 3.4, 0.105);
    if (rms > thresh) {
      this._blowStreak = Math.min(6, this._blowStreak + 1);
    } else {
      this._blowStreak = Math.max(0, this._blowStreak - 1);
      this._ambientRms = 0.96 * this._ambientRms + 0.04 * rms;
    }
    this.breathBlowing = this._blowStreak >= 3;
    this.breathPower = Math.min(1, rms / 0.28);
  }

  _drawMirrored4x3(vid) {
    // Telefon 16:9 / 20:9 / dikey olsa bile PC 640x480 (4:3) gibi merkezden kırpıp yatay aynala!
    const vw = vid.videoWidth;
    const vh = vid.videoHeight;
    const targetAspect = PROC_W / PROC_H; // 4/3
    const srcAspect = vw / vh;
    let sx = 0, sy = 0, sw = vw, sh = vh;
    if (srcAspect > targetAspect) {
      sw = vh * targetAspect;
      sx = (vw - sw) * 0.5;
    } else {
      sh = vw / targetAspect;
      sy = (vh - sh) * 0.5;
    }
    const pctx = this._procCtx;
    pctx.save();
    pctx.scale(-1, 1);
    pctx.drawImage(vid, sx, sy, sw, sh, -PROC_W, 0, PROC_W, PROC_H);
    pctx.restore();
  }

  _loop() {
    if (!this.active) return;
    this._rafId = requestAnimationFrame(() => this._loop());
    this._updateBreath();

    const vid = this.videoEl;
    if (vid.readyState < 2 || vid.videoWidth === 0) return;
    const nowMs = performance.now();
    if (vid.currentTime === this._lastVideoTime || nowMs - this._lastDetectMs < 36) return;
    this._lastVideoTime = vid.currentTime;
    this._lastDetectMs = nowMs;

    // 1) Aynalanmış 4:3 kareyi hazırla ve MediaPipe'a VER (PC cv2.flip(640x480, 1) ile %100 aynı!)
    this._drawMirrored4x3(vid);

    let res;
    try {
      res = this.landmarker.detectForVideo(this._procCanvas, nowMs);
    } catch {
      return;
    }

    // 2) PiP canvas üzerine aynalanmış 4:3 kare + el iskeletini birebir çiz!
    const cw = this.canvasEl.width, ch = this.canvasEl.height;
    this.ctx2d.drawImage(this._procCanvas, 0, 0, cw, ch);

    // 3) shinobi/hand_tracker.py satır 116-144 ile %100 BİREBİR sol/sağ el ataması!
    const hands = res.landmarks || [];
    const handed = res.handedness || [];
    const detected = [];
    for (let i = 0; i < hands.length; i++) {
      const arr = hands[i].map((p) => [p.x, p.y, p.z]);
      const lbl = (handed[i]?.[0]?.categoryName || 'Right').toLowerCase();
      detected.push({ lbl, arr });
    }

    let leftLm = null;
    let rightLm = null;
    if (detected.length === 1) {
      if (detected[0].lbl === 'left') leftLm = detected[0].arr;
      else rightLm = detected[0].arr;
    } else if (detected.length >= 2) {
      const a = detected[0], b = detected[1];
      if (a.lbl !== b.lbl) {
        if (a.lbl === 'left') { leftLm = a.arr; rightLm = b.arr; }
        else { leftLm = b.arr; rightLm = a.arr; }
      } else {
        // İki el aynı etiketle gelirse bilek X koordinatına göre ayır (PC ile birebir!)
        if (a.arr[0][0] <= b.arr[0][0]) { leftLm = a.arr; rightLm = b.arr; }
        else { leftLm = b.arr; rightLm = a.arr; }
      }
    }

    // İskelet çizimi (L = camgöbeği, R = turuncu)
    for (const [lm, color] of [[leftLm, '#45e6ff'], [rightLm, '#ff9838']]) {
      if (!lm) continue;
      this.ctx2d.strokeStyle = color;
      this.ctx2d.lineWidth = 2.0;
      for (const [a, b] of HAND_CONNECTIONS) {
        this.ctx2d.beginPath();
        this.ctx2d.moveTo(lm[a][0] * cw, lm[a][1] * ch);
        this.ctx2d.lineTo(lm[b][0] * cw, lm[b][1] * ch);
        this.ctx2d.stroke();
      }
      this.ctx2d.fillStyle = '#ffffff';
      for (const tip of [4, 8, 12, 16, 20]) {
        this.ctx2d.beginPath();
        this.ctx2d.arc(lm[tip][0] * cw, lm[tip][1] * ch, 2.5, 0, Math.PI * 2);
        this.ctx2d.fill();
      }
    }

    const nowSec = nowMs / 1000.0;
    if (this.combo.length > 0 && nowSec - this.comboLastTime > 4.5) {
      this.combo = [];
      this.comboStartTime = 0;
    }

    if (!leftLm && !rightLm) {
      this.currentSeal = null;
      this.confidence = 0;
      this.committedSeal = null;
      this.stableCount = 0;
      this.smoothBuf = [];
      return;
    }

    const feat = extractFeatures(leftLm, rightLm);
    const pred = this.mlp.predictProba(feat);
    this.smoothBuf.push(pred.probs);
    if (this.smoothBuf.length > 3) this.smoothBuf.shift();

    const avg = new Float32Array(pred.probs.length);
    for (const p of this.smoothBuf) {
      for (let i = 0; i < p.length; i++) avg[i] += p[i];
    }
    let bestIdx = 0, bestP = -1;
    for (let i = 0; i < avg.length; i++) {
      avg[i] /= this.smoothBuf.length;
      if (avg[i] > bestP) { bestP = avg[i]; bestIdx = i; }
    }
    const label = this.mlp.classes[bestIdx];
    this.confidence = bestP;

    if (bestP >= 0.62 && label !== 'idle') {
      this.currentSeal = label;
      if (label === this.lastLabel) {
        this.stableCount++;
      } else {
        this.lastLabel = label;
        this.stableCount = 1;
      }
      if (this.stableCount >= 3 && label !== this.committedSeal) {
        this.committedSeal = label;
        if (this.combo.length === 0) this.comboStartTime = nowSec;
        this.combo.push(label);
        if (this.combo.length > 8) this.combo.shift();
        this.comboLastTime = nowSec;
        this._checkJutsuMatch(nowSec);
      }
    } else {
      this.currentSeal = null;
      this.lastLabel = null;
      this.stableCount = 0;
      if (label === 'idle' && bestP >= 0.58) this.committedSeal = null;
    }
  }

  _checkJutsuMatch(nowSec) {
    for (const j of GAME_JUTSU_SEQS) {
      const n = j.seq.length;
      if (this.combo.length < n) continue;
      let ok = true;
      for (let i = 0; i < n; i++) {
        if (this.combo[this.combo.length - n + i] !== j.seq[i]) { ok = false; break; }
      }
      if (ok) {
        const dur = Math.max(nowSec - (this.comboStartTime || nowSec), 0.25);
        const sps = n > 1 ? n / dur : 1.8;
        this.combo = [];
        this.comboStartTime = 0;
        this.onJutsu?.(j.name, sps);
        return;
      }
    }
  }
}
