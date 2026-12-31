/* audio.js - every sound is generated with the Web Audio API, no sound files. */
"use strict";
const Sound = {
  ctx: null, muted: false, beat: 0,

  start() {
    if (this.ctx) { this.ctx.resume(); return; }
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    this.ctx = new C();
    this.master = this.ctx.createGain();
    this.master.gain.value = this.muted ? 0 : 0.8;
    this.master.connect(this.ctx.destination);
    const len = this.ctx.sampleRate * 3;
    this.noise = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    this.loop(420, 0.035);                                   // rain
    const wind = this.loop(170, 0.09);                       // wind
    const lfo = this.ctx.createOscillator(), depth = this.ctx.createGain();
    lfo.frequency.value = 0.09; depth.gain.value = 90;
    lfo.connect(depth).connect(wind.frequency); lfo.start();
    this.drone = this.ctx.createGain(); this.drone.gain.value = 0;   // chase music
    for (const f of [55, 58.3, 82.4]) {
      const o = this.ctx.createOscillator(), g = this.ctx.createGain();
      o.type = "sawtooth"; o.frequency.value = f; g.gain.value = 0.05;
      const lp = this.ctx.createBiquadFilter(); lp.frequency.value = 420;
      o.connect(lp).connect(g).connect(this.drone); o.start();
    }
    this.drone.connect(this.master);
  },
  loop(freq, vol) {
    const s = this.ctx.createBufferSource(), f = this.ctx.createBiquadFilter(), g = this.ctx.createGain();
    s.buffer = this.noise; s.loop = true; f.type = "lowpass"; f.frequency.value = freq; g.gain.value = vol;
    s.connect(f).connect(g).connect(this.master); s.start();
    return f;
  },
  mute(on) { this.muted = on; if (this.ctx) this.master.gain.value = on ? 0 : 0.8; },
  suspend() { if (this.ctx) this.ctx.suspend(); },

  tone(freq, dur, vol, type, slide, when, pan) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime + (when || 0);
    const o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.type = type || "sine"; o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(slide, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); this.out(g, pan); o.start(t); o.stop(t + dur + 0.05);
  },
  hiss(freq, dur, vol, type, when, pan, q) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime + (when || 0);
    const s = this.ctx.createBufferSource(), f = this.ctx.createBiquadFilter(), g = this.ctx.createGain();
    s.buffer = this.noise; f.type = type || "bandpass"; f.frequency.value = freq; f.Q.value = q || 1;
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(f).connect(g); this.out(g, pan); s.start(t, Math.random() * 2); s.stop(t + dur);
  },
  out(node, pan) {
    if (pan && this.ctx.createStereoPanner) {
      const p = this.ctx.createStereoPanner(); p.pan.value = Math.max(-1, Math.min(1, pan));
      node.connect(p).connect(this.master);
    } else node.connect(this.master);
  },
  note(i, when) {                                            // piano, keys 0..6 = C..B
    const f = [261.6, 293.7, 329.6, 349.2, 392, 440, 493.9][i];
    this.tone(f, 1.3, 0.22, "triangle", 0, when); this.tone(f * 2, 0.7, 0.06, "sine", 0, when);
  },
  step(run) { this.hiss(run ? 260 : 190, 0.09, run ? 0.3 : 0.11, "lowpass"); },
  heavyStep(dist, pan) {
    const v = Math.max(0, 1 - dist / 13); if (v <= 0) return;
    this.tone(62, 0.16, 0.4 * v * v, "sine", 38, 0, pan); this.hiss(140, 0.12, 0.35 * v * v, "lowpass", 0, pan);
  },
  heart(strength) { this.tone(56, 0.13, 0.5 * strength, "sine", 40); this.tone(50, 0.13, 0.36 * strength, "sine", 36, 0.17); },
  chase(on) { if (this.ctx) this.drone.gain.setTargetAtTime(on ? 0.75 : 0, this.ctx.currentTime, on ? 0.15 : 1.2); },

  play(name) {
    switch (name) {
      case "thunder": this.hiss(130, 2.6, 0.9, "lowpass"); this.hiss(70, 2.9, 0.8, "lowpass", 0.3); break;
      case "found": [0, 2, 4].forEach((n, i) => this.note(n, i * 0.09)); break;
      case "solved": [0, 2, 4, 6].forEach((n, i) => this.note(n, i * 0.11)); break;
      case "power": this.tone(50, 1.5, 0.3, "sawtooth", 120); this.hiss(3000, 0.3, 0.2); this.play("solved"); break;
      case "empty": this.hiss(700, 0.22, 0.12); break;
      case "locked": this.hiss(1900, 0.05, 0.3); this.hiss(1500, 0.06, 0.3, "bandpass", 0.09); break;
      case "wrong": this.tone(140, 0.4, 0.3, "sawtooth", 70); this.hiss(2500, 0.18, 0.3); break;
      case "force_cellar": this.hiss(500, 0.5, 1, "lowpass"); this.play("bell"); break;
      case "pound_door": [0, 0.22, 0.44].forEach((t) => this.tone(80, 0.18, 0.7, "sine", 45, t)); this.play("bell"); break;
      case "bell": [0, 0.4, 0.8].forEach((t) => this.tone(620, 0.8, 0.16, "square", 0, t)); break;
      case "pull_lever": this.hiss(90, 1.9, 1, "lowpass"); this.hiss(1400, 0.08, 0.4); break;
      case "drink_flask": [300, 380, 250].forEach((f, i) => this.tone(f, 0.12, 0.2, "sine", f * 1.6, i * 0.14)); break;
      case "unlock_cellar": this.hiss(1800, 0.05, 0.4); this.tone(110, 0.6, 0.14, "sawtooth", 160, 0.15); break;
      case "glass": for (let i = 0; i < 6; i++) this.hiss(3500 + i * 900, 0.25, 0.3, "bandpass", i * 0.02, 0, 9); break;
      case "spotted": this.tone(330, 0.9, 0.24, "sawtooth", 660); this.tone(349, 0.9, 0.24, "sawtooth", 698); break;
      case "caught": this.tone(220, 1.3, 0.5, "sawtooth", 40); this.hiss(400, 1.1, 0.7, "lowpass"); break;
      case "hint": this.tone(880, 0.9, 0.1, "sine", 1320); this.tone(1320, 0.9, 0.06, "sine", 1760, 0.12); break;
      case "level": this.tone(196, 0.9, 0.14, "triangle"); break;
      case "hide": this.hiss(420, 0.25, 0.25, "lowpass"); break;
      case "click": this.hiss(2600, 0.03, 0.2); break;
    }
  },
};
