// Telefon Ön Kamerasında Gerçek Zamanlı MediaPipe HandLandmarker + 20 Sınıflı MLP + Mikrofon Üfleme Motoru
// Mobil Safari/Chrome ve Android WebView uyumlu:
//  1) getUserMedia() dokunma anında İLK İŞ olarak çağrılır (user-gesture süresi dolmaz!)
//  2) <video> asla display:none yapılmaz, doğrudan PiP içinde görünür (iOS/Android kare çözme garantisi!)
//  3) MediaPipe GPU başarısız olursa otomatik CPU (WASM) moduna geçer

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

export class MobileVisionEngine {
  constructor({ videoEl, canvasEl, onJutsu, onStatus }) {
    this.videoEl = videoEl;
    this.canvasEl = canvasEl;
    this.ctx2d = canvasEl.getContext('2d');
    this.onJutsu = onJutsu;
    this.onStatus = onStatus;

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
      // 0) Güvenli bağlam / API kontrolü
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Tarayıcı kamera API desteklemiyor (HTTPS gerekli)');
      }

      // 1) DOKUNMA ANINDA İLK İŞ OLARAK KAMERAYI AÇ (Mobil tarayıcı izni anında gelsin!)
      this.onStatus?.('Kamera izni isteniyor...');
      try {
        this.stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'user' }, width: { ideal: 480 }, height: { ideal: 360 } },
          audio: true,
        });
      } catch (_audioErr) {
        // Mikrofon reddedilirse sadece ön kamerayla devam et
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

      // 2) Kendi 20 sınıflı MLP el mührü modelimizi yükle (376 KB)
      if (!this.mlp) {
        this.mlp = await SealMLP.load('./model');
      }

      // 3) MediaPipe HandLandmarker'ı yükle (önce GPU, mobil GPU hata verirse otomatik CPU WASM!)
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
        ? 'Kamera izni reddedildi! Tarayıcı ayarından izin ver.'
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

  _loop() {
    if (!this.active) return;
    this._rafId = requestAnimationFrame(() => this._loop());
    this._updateBreath();

    const vid = this.videoEl;
    if (vid.readyState < 2 || vid.videoWidth === 0) return;
    const nowMs = performance.now();
    // Mobilde 25 FPS el tespiti = 3D FPS'i korur + telefon ısınmaz!
    if (vid.currentTime === this._lastVideoTime || nowMs - this._lastDetectMs < 38) return;
    this._lastVideoTime = vid.currentTime;
    this._lastDetectMs = nowMs;

    let res;
    try {
      res = this.landmarker.detectForVideo(vid, nowMs);
    } catch {
      return;
    }

    const cw = this.canvasEl.width, ch = this.canvasEl.height;
    this.ctx2d.clearRect(0, 0, cw, ch);

    let leftLm = null, rightLm = null;
    const hands = res.landmarks || [];
    const handed = res.handedness || [];
    for (let i = 0; i < hands.length; i++) {
      const mirrored = hands[i].map((p) => [1.0 - p.x, p.y, p.z]);
      const cat = handed[i]?.[0]?.categoryName || '';
      if (cat === 'Left' && !leftLm) leftLm = mirrored;
      else if (cat === 'Right' && !rightLm) rightLm = mirrored;
      else if (!leftLm) leftLm = mirrored;
      else if (!rightLm) rightLm = mirrored;

      this.ctx2d.strokeStyle = cat === 'Left' ? '#45e6ff' : '#ff5577';
      this.ctx2d.lineWidth = 2.0;
      for (const [a, b] of HAND_CONNECTIONS) {
        this.ctx2d.beginPath();
        this.ctx2d.moveTo(mirrored[a][0] * cw, mirrored[a][1] * ch);
        this.ctx2d.lineTo(mirrored[b][0] * cw, mirrored[b][1] * ch);
        this.ctx2d.stroke();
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
      return;
    }

    const feat = extractFeatures(leftLm, rightLm);
    const pred = this.mlp.predictProba(feat);
    this.smoothBuf.push(pred.probs);
    if (this.smoothBuf.length > 4) this.smoothBuf.shift();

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

    if (bestP >= 0.70 && label !== 'idle') {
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
      if (label === 'idle' && bestP >= 0.65) this.committedSeal = null;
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
