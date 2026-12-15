// Web Audio API Prosedürel Japon In-Sen Shamisen + Taiko BGM & Anime SFX (Mobil Safari/Chrome uyumlu)

export class WebGameAudio {
  constructor() {
    this.ctx = null;
    this.muted = false;
    this.bgmTimer = null;
    this.bgmMode = 'menu';
    this.step = 0;
  }

  unlock() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      this.ctx = new AC();
    }
    if (this.ctx.state === 'suspended') {
      this.ctx.resume().catch(() => {});
    }
  }

  toggleMute() {
    this.muted = !this.muted;
    return !this.muted;
  }

  setBgm(mode) {
    this.bgmMode = mode;
    if (this.bgmTimer) clearInterval(this.bgmTimer);
    const intervalMs = mode === 'final' ? 195 : mode === 'battle' ? 218 : 340;
    this.step = 0;
    this.bgmTimer = setInterval(() => {
      if (this.muted || !this.ctx || this.ctx.state !== 'running') return;
      this._bgmTick();
    }, intervalMs);
  }

  _bgmTick() {
    const s = this.step++ % 16;
    const scale = [293.66, 311.13, 392.0, 440.0, 523.25, 587.33]; // D In-Sen pentatonik
    if (this.bgmMode === 'menu') {
      if (s % 4 === 0) this._taiko(85, 0.14);
      const idx = [0, -1, 1, -1, 2, -1, 3, -1, 4, -1, 3, -1, 2, -1, 1, -1][s];
      if (idx >= 0) this._pluck(scale[idx], 0.11, 0.42);
    } else {
      // Battle & Final Boss Taiko + Shamisen
      if (s % 4 === 0 || s === 6 || s === 14) this._taiko(125, 0.22);
      if (s % 2 === 1) this._taiko(260, 0.08);
      const pat = this.bgmMode === 'final'
        ? [0, 1, 3, 2, 4, 3, 5, 4, 3, 2, 1, 0, 5, 4, 3, 1]
        : [0, -1, 2, 3, 2, 1, 0, -1, 0, 2, 3, 4, 5, 4, 3, 1];
      const idx = pat[s];
      if (idx >= 0) this._pluck(scale[idx], 0.12, 0.24);
    }
  }

  _pluck(freq, vol = 0.14, dur = 0.25) {
    const t = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(freq * 1.015, t);
    osc.frequency.exponentialRampToValueAtTime(freq, t + 0.03);
    const flt = this.ctx.createBiquadFilter();
    flt.type = 'lowpass';
    flt.frequency.setValueAtTime(2200, t);
    flt.frequency.exponentialRampToValueAtTime(420, t + dur);
    g.gain.setValueAtTime(0.001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0008, t + dur);
    osc.connect(flt).connect(g).connect(this.ctx.destination);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  _taiko(f0 = 130, vol = 0.28, dur = 0.24) {
    const t = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(f0, t);
    osc.frequency.exponentialRampToValueAtTime(38, t + dur);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc.connect(g).connect(this.ctx.destination);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  _noise(dur = 0.35, vol = 0.22, freq = 800, type = 'bandpass') {
    const t = this.ctx.currentTime;
    const len = Math.floor(this.ctx.sampleRate * dur);
    const buf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-i / (len * 0.45));
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    const flt = this.ctx.createBiquadFilter();
    flt.type = type;
    flt.frequency.value = freq;
    const g = this.ctx.createGain();
    g.gain.value = vol;
    src.connect(flt).connect(g).connect(this.ctx.destination);
    src.start(t);
  }

  play(name) {
    this.unlock();
    if (this.muted || !this.ctx || this.ctx.state !== 'running') return;
    switch (name) {
      case 'seal': this._taiko(240, 0.20, 0.09); this._pluck(680, 0.14, 0.09); break;
      case 'fire': this._noise(0.55, 0.32, 420, 'lowpass'); this._taiko(110, 0.26, 0.35); break;
      case 'chidori': this._noise(0.45, 0.24, 3400, 'highpass'); this._pluck(1650, 0.16, 0.28); break;
      case 'rasengan': this._noise(0.42, 0.26, 950, 'bandpass'); this._taiko(145, 0.30, 0.32); break;
      case 'purple': this._taiko(165, 0.38, 0.55); this._pluck(220, 0.22, 0.52); break;
      case 'blackflash': this._taiko(195, 0.45, 0.42); this._noise(0.24, 0.38, 1800, 'bandpass'); break;
      case 'shinra': this._taiko(210, 0.38, 0.48); this._noise(0.32, 0.24, 650, 'lowpass'); break;
      case 'void': this._pluck(528, 0.22, 0.72); this._pluck(792, 0.18, 0.68); this._taiko(95, 0.32, 0.65); break;
      case 'shrine': this._pluck(146.8, 0.28, 0.80); this._taiko(82, 0.38, 0.65); break;
      case 'slash': this._noise(0.14, 0.28, 2800, 'highpass'); break;
      case 'hit': this._taiko(160, 0.34, 0.20); break;
      case 'break': this._taiko(185, 0.44, 0.38); this._pluck(880, 0.24, 0.32); this._pluck(1320, 0.20, 0.30); break;
      case 'poof': this._noise(0.22, 0.28, 600, 'lowpass'); break;
      case 'victory': this._pluck(293.66, 0.2, 0.35); setTimeout(() => this._pluck(440, 0.22, 0.4), 140); setTimeout(() => this._pluck(587.33, 0.25, 0.55), 280); break;
      default: this._pluck(520, 0.12, 0.10); break;
    }
  }
}
