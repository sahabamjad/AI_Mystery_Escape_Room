/* art.js - all pictures are drawn with code. T is the size of one tile. */
"use strict";
const T = 64;
const Art = {
  rnd: 1,
  random() { this.rnd = (this.rnd * 16807) % 2147483647; return this.rnd / 2147483647; },
  canvas(w, h) { const c = document.createElement("canvas"); c.width = Math.ceil(w); c.height = Math.ceil(h); return c; },
  shade(hex, k) {                                       // k > 0 lighter, k < 0 darker
    const n = parseInt(hex.slice(1), 16), f = (v) => Math.max(0, Math.min(255, Math.round(k > 0 ? v + (255 - v) * k : v * (1 + k))));
    return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
  },
  round(g, x, y, w, h, r, fill) { g.beginPath(); g.roundRect(x, y, w, h, r); g.fillStyle = fill; g.fill(); },
  oval(g, x, y, rx, ry, fill) { g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, 7); g.fillStyle = fill; g.fill(); },
  line(g, pts, color, width) {
    g.beginPath(); g.moveTo(pts[0], pts[1]);
    for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]);
    g.strokeStyle = color; g.lineWidth = width; g.lineCap = "round"; g.lineJoin = "round"; g.stroke();
  },

  /* ---------------------------------------------------------- the house */
  ground(map) {
    const c = this.canvas(map.width * T, map.height * T), g = c.getContext("2d");
    this.rnd = 7;
    g.fillStyle = "#070910"; g.fillRect(0, 0, c.width, c.height);
    for (const r of map.rooms) this.floor(g, r);
    for (let y = 0; y < map.height; y++) for (let x = 0; x < map.width; x++) {
      if (map.tiles[y][x] === "2") this.threshold(g, x, y);
      if (map.tiles[y][x] === "0") this.wall(g, map, x, y);
    }
    this.shadows(g, map);
    return c;
  },
  floor(g, r) {
    const X = r.x * T, Y = r.y * T, W = r.w * T, H = r.h * T;
    g.save(); g.beginPath(); g.rect(X, Y, W, H); g.clip();
    const each = (fn) => { for (let y = 0; y < r.h; y++) for (let x = 0; x < r.w; x++) fn(X + x * T, Y + y * T, x, y); };
    if (r.floor === "marble") {
      each((px, py, x, y) => {
        g.fillStyle = (x + y) % 2 ? "#8f8a92" : "#3a3845"; g.fillRect(px, py, T, T);
        g.globalAlpha = 0.12; let a = px + this.random() * T, b = py;
        this.line(g, [a, b, a + this.random() * 30 - 15, py + T / 2, a + this.random() * 50 - 25, py + T], "#fff", 1.5); g.globalAlpha = 1;
      });
      const cx = X + W / 2, cy = Y + H * 0.48;                     // compass in the floor
      this.oval(g, cx, cy, 2.7 * T, 2.7 * T, "#5d4a33"); this.oval(g, cx, cy, 2.55 * T, 2.55 * T, "#2b2a37");
      for (let i = 0; i < 16; i++) {
        const a = (i * Math.PI) / 8, len = (i % 4 === 0 ? 2.45 : i % 2 === 0 ? 1.8 : 1.1) * T;
        g.beginPath(); g.moveTo(cx + Math.cos(a) * len, cy + Math.sin(a) * len);
        g.lineTo(cx + Math.cos(a + 0.2) * T * 0.5, cy + Math.sin(a + 0.2) * T * 0.5); g.lineTo(cx, cy);
        g.fillStyle = "#b08a4c"; g.fill();
        g.beginPath(); g.moveTo(cx + Math.cos(a) * len, cy + Math.sin(a) * len);
        g.lineTo(cx + Math.cos(a - 0.2) * T * 0.5, cy + Math.sin(a - 0.2) * T * 0.5); g.lineTo(cx, cy);
        g.fillStyle = "#6f5530"; g.fill();
      }
      this.rug(g, X + 6 * T, Y + H - 3.6 * T, 4 * T, 3.6 * T, "#6d1f2c", "#c89a4e");
    } else if (r.floor === "wood" || r.floor === "wood_dark") {
      const base = r.floor === "wood" ? "#6b4630" : "#4a2f27", h = T / 3;
      for (let y = 0; y * h < H; y++) for (let x = -((y * 1.7) % 3) * T; x < W; x += 3 * T) {
        g.fillStyle = this.shade(base, (this.random() - 0.5) * 0.24); g.fillRect(X + x, Y + y * h, 3 * T, h);
        g.fillStyle = "#0004"; g.fillRect(X + x, Y + y * h + h - 1.5, 3 * T, 1.5); g.fillRect(X + x, Y + y * h, 1.5, h);
        g.globalAlpha = 0.13;
        for (let i = 0; i < 3; i++) this.line(g, [X + x + this.random() * 120, Y + y * h + 4 + i * 6, X + x + 80 + this.random() * 110, Y + y * h + 4 + i * 6], "#000", 1);
        g.globalAlpha = 1;
      }
      if (r.floor === "wood") this.rug(g, X + 4.5 * T, Y + 2 * T, 6.5 * T, 4.6 * T, "#27453f", "#b7a060");
      else this.rug(g, X + 2.6 * T, Y + 1.5 * T, 6 * T, 4 * T, "#3a2a55", "#a98fd0");
    } else if (r.floor.startsWith("carpet")) {
      const red = r.floor === "carpet_red", a = red ? "#552029" : "#22335a", b = red ? "#6b2c33" : "#2d4270";
      g.fillStyle = "#4b3022"; g.fillRect(X, Y, W, H);
      g.fillStyle = a; g.fillRect(X + T * 0.4, Y + T * 0.4, W - T * 0.8, H - T * 0.8);
      each((px, py) => {
        g.save(); g.translate(px + T / 2, py + T / 2); g.rotate(Math.PI / 4); g.fillStyle = b; g.fillRect(-11, -11, 22, 22);
        g.fillStyle = a; g.fillRect(-5, -5, 10, 10); g.restore();
      });
      g.fillStyle = "#4b3022"; g.fillRect(X, Y, W, T * 0.4); g.fillRect(X, Y + H - T * 0.4, W, T * 0.4); g.fillRect(X, Y, T * 0.4, H); g.fillRect(X + W - T * 0.4, Y, T * 0.4, H);
      g.strokeStyle = "#c49b52"; g.lineWidth = 4; g.strokeRect(X + T * 0.55, Y + T * 0.55, W - T * 1.1, H - T * 1.1);
    } else if (r.floor === "tile") {
      each((px, py, x, y) => {
        for (let i = 0; i < 4; i++) {
          const qx = px + (i % 2) * T / 2, qy = py + (i >> 1) * T / 2;
          g.fillStyle = this.shade((i % 2) ^ (i >> 1) ? "#a9ac9f" : "#47615f", (this.random() - 0.6) * 0.18); g.fillRect(qx, qy, T / 2 - 1.5, T / 2 - 1.5);
        }
      });
      g.globalAlpha = 0.25; this.oval(g, X + 9.6 * T, Y + 5.6 * T, 60, 26, "#3b1512"); g.globalAlpha = 1;
    } else {
      const dirt = r.floor === "dirt";
      g.fillStyle = dirt ? "#2c241d" : "#3a4443"; g.fillRect(X, Y, W, H);
      for (let i = 0; i < r.w * r.h * (dirt ? 5 : 2.4); i++) {
        const px = X + this.random() * W, py = Y + this.random() * H, s = 6 + this.random() * (dirt ? 16 : 30);
        this.round(g, px, py, s * 1.4, s, s * 0.35, this.shade(dirt ? "#41342a" : "#56625f", (this.random() - 0.5) * 0.3));
      }
      if (!dirt) for (let i = 0; i < 90; i++) {                    // moss, leaves and puddles
        const px = X + this.random() * W, py = Y + this.random() * H;
        this.oval(g, px, py, 3 + this.random() * 9, 2 + this.random() * 5, i % 3 ? "#4b6b43" : "#7a5a33");
      }
      if (!dirt) { g.globalAlpha = 0.4; this.oval(g, X + 9 * T, Y + 4 * T, 90, 40, "#8fb4cf"); this.oval(g, X + 2.6 * T, Y + 4.6 * T, 60, 26, "#8fb4cf"); g.globalAlpha = 1; }
    }
    g.restore();
  },
  rug(g, x, y, w, h, base, edge) {
    this.round(g, x, y, w, h, 6, base); g.strokeStyle = edge; g.lineWidth = 5; g.strokeRect(x + 12, y + 12, w - 24, h - 24);
    g.lineWidth = 1.5; g.strokeRect(x + 22, y + 22, w - 44, h - 44);
    for (let px = x + 44; px < x + w - 30; px += 38) for (let py = y + 44; py < y + h - 30; py += 38) {
      g.save(); g.translate(px, py); g.rotate(Math.PI / 4); g.strokeStyle = edge; g.globalAlpha = 0.5; g.strokeRect(-7, -7, 14, 14); g.restore();
    }
  },
  threshold(g, x, y) {
    g.fillStyle = "#3a281c"; g.fillRect(x * T, y * T, T, T);
    for (let i = 0; i < 4; i++) { g.fillStyle = i % 2 ? "#49331f" : "#543b26"; g.fillRect(x * T, y * T + i * 16, T, 15); }
  },
  wall(g, map, x, y) {
    const at = (a, b) => (map.tiles[b] ? map.tiles[b][a] : undefined);
    const X = x * T, Y = y * T, below = at(x, y + 1);
    if (below === "1" || below === "2") {                          // a face that looks south
      const room = map.rooms.find((r) => x >= r.x && x < r.x + r.w && y + 1 >= r.y && y + 1 < r.y + r.h);
      const paper = { foyer: "#4d3f5a", library: "#3d4a3a", study: "#5a2f33", music: "#3d3459", gallery: "#2f4159", kitchen: "#7b7a68", conservatory: "#4a5a57", cellar: "#3b322b" }[room && room.id] || "#443a3f";
      const l = g.createLinearGradient(0, Y, 0, Y + T); l.addColorStop(0, this.shade(paper, -0.42)); l.addColorStop(0.35, paper); l.addColorStop(1, this.shade(paper, -0.12));
      g.fillStyle = l; g.fillRect(X, Y, T, T);
      if (room && (room.id === "cellar" || room.id === "conservatory")) {
        for (let r = 0; r < 4; r++) for (let i = -1; i < 3; i++) { g.strokeStyle = "#0005"; g.lineWidth = 2; g.strokeRect(X + i * 32 + (r % 2) * 16, Y + r * 16, 32, 16); }
      } else {
        g.globalAlpha = 0.18; g.fillStyle = "#fff"; for (let i = 0; i < 4; i++) g.fillRect(X + 6 + i * 16, Y + 5, 3, T - 28); g.globalAlpha = 1;
        g.fillStyle = "#3a2618"; g.fillRect(X, Y + T - 22, T, 22); g.fillStyle = "#59402a"; g.fillRect(X, Y + T - 23, T, 4);
        g.strokeStyle = "#23160d"; g.lineWidth = 2; g.strokeRect(X + 8, Y + T - 15, T - 16, 10);
      }
      g.fillStyle = "#1c1f2e"; g.fillRect(X, Y, T, 5);
      return;
    }
    g.fillStyle = "#11141f"; g.fillRect(X, Y, T, T);
    g.fillStyle = "#1d2233";
    if (at(x, y - 1) && at(x, y - 1) !== "0") g.fillRect(X, Y, T, 5);
    if (at(x - 1, y) && at(x - 1, y) !== "0") g.fillRect(X, Y, 5, T);
    if (at(x + 1, y) && at(x + 1, y) !== "0") g.fillRect(X + T - 5, Y, 5, T);
  },
  shadows(g, map) {
    for (const r of map.rooms) {
      const X = r.x * T, Y = r.y * T, W = r.w * T, H = r.h * T, band = (x0, y0, x1, y1, x, y, w, h) => {
        const l = g.createLinearGradient(x0, y0, x1, y1); l.addColorStop(0, "#0009"); l.addColorStop(1, "#0000"); g.fillStyle = l; g.fillRect(x, y, w, h);
      };
      band(0, Y, 0, Y + 46, X, Y, W, 46); band(X, 0, X + 30, 0, X, Y, 30, H); band(X + W, 0, X + W - 30, 0, X + W - 30, Y, 30, H); band(0, Y + H, 0, Y + H - 22, X, Y + H - 22, W, 22);
    }
  },
  windows(map) {                                                    // tall windows on free walls
    const list = [];
    for (const r of map.rooms) {
      if (!["library", "study", "music", "conservatory", "foyer", "gallery"].includes(r.id)) continue;
      const used = new Set();
      for (const o of map.objects) if (o.room === r.id && o.y <= r.y) for (let x = o.x - 1; x <= o.x + o.w; x++) used.add(x);
      for (let x = r.x + 1; x < r.x + r.w - 1; x++)
        if (!used.has(x) && map.tiles[r.y - 1][x] === "0" && r.y < 10) { list.push({ x, y: r.y - 1 }); x += 2; }
    }
    return list;
  },
  window(g, x, y) {
    const X = x * T, Y = y * T;
    this.round(g, X + 10, Y - 12, 44, 62, [22, 22, 2, 2], "#20160f"); this.round(g, X + 14, Y - 8, 36, 54, [18, 18, 1, 1], "#6f8fc4");
    this.round(g, X + 14, Y - 8, 36, 24, [18, 18, 0, 0], "#92b0e0");
    g.fillStyle = "#20160f"; g.fillRect(X + 30, Y - 8, 4, 54); g.fillRect(X + 14, Y + 14, 36, 4);
  },

  /* ------------------------------------------------------------ furniture
     A sprite may rise UP px above its floor area. */
  UP: 72,
  sprite(o, info) {
    const w = o.w * T, h = o.h * T, c = this.canvas(w + 24, h + this.UP + 10), g = c.getContext("2d");
    g.translate(12, this.UP);
    this.rnd = o.x * 91 + o.y * 17 + 3;
    if (o.solid) { g.globalAlpha = 0.45; this.oval(g, w / 2, h - 5, w / 2 + 6, Math.min(16, h / 2), "#000"); g.globalAlpha = 1; }
    (this[o.sprite] || this.crate).call(this, g, w, h, info, o);
    return c;
  },
  block(g, x, y, w, h, tall, top, front) {                          // a simple box
    this.round(g, x, y + h - tall, w, tall, 3, front); this.round(g, x, y - tall, w, h, 3, top);
    g.fillStyle = "#0003"; g.fillRect(x, y + h - tall, w, 4);
  },
  desk(g, w, h) {
    this.block(g, 4, 6, w - 8, h - 12, 34, "#6e4227", "#472817"); g.fillStyle = "#33502f"; g.fillRect(24, -16, w - 48, h - 34);
    for (const x of [16, w - 66]) { this.round(g, x, h - 34, 50, 22, 2, "#5b3520"); this.oval(g, x + 25, h - 23, 4, 4, "#d8ac55"); }
    this.round(g, 60, -6, 42, 30, 1, "#e6dabd"); this.round(g, 74, 2, 42, 30, 1, "#d8c79c"); this.line(g, [140, 26, 160, -8], "#e9e3d5", 3);
    this.candle(g, w - 34, 4);
  },
  candle(g, x, y) { this.round(g, x - 9, y - 2, 18, 5, 2, "#b08a45"); this.round(g, x - 4, y - 20, 8, 19, 2, "#efe5cc"); this.oval(g, x, y - 26, 3.4, 7, "#ffce6e"); this.oval(g, x, y - 24, 1.7, 4, "#fff6d8"); },
  safe(g, w, h) {
    this.round(g, 4, -2, w - 8, h - 10, 5, "#23282f"); this.round(g, 8, 2, w - 16, h - 18, 4, "#5b656f"); this.round(g, 13, 7, w - 26, h - 28, 3, "#46505a");
    for (let i = 0; i < 3; i++) this.round(g, 17 + i * 11, 14, 8, 13, 2, "#e8dfc6"); this.oval(g, w - 17, 34, 5, 5, "#c8a04e");
  },
  globe(g, w, h) {
    this.line(g, [w / 2, h - 8, w / 2, 22], "#5b3720", 6); this.line(g, [14, h - 8, w - 14, h - 8], "#5b3720", 6);
    this.oval(g, w / 2, 4, 23, 23, "#4f7f92"); g.save(); g.beginPath(); g.arc(w / 2, 4, 23, 0, 7); g.clip();
    this.oval(g, w / 2 - 9, -4, 10, 12, "#b59b5e"); this.oval(g, w / 2 + 11, 9, 8, 13, "#b59b5e"); g.restore();
    g.strokeStyle = "#d0a552"; g.lineWidth = 3; g.beginPath(); g.arc(w / 2, 4, 27, -2, 1.4); g.stroke();
  },
  armchair(g, w, h) {
    this.round(g, 3, -34, w - 6, 62, 16, "#4b2418"); this.round(g, 10, -24, w - 20, 44, 10, "#6f3a26"); this.round(g, 0, 4, 16, 46, 8, "#5b2d1e"); this.round(g, w - 16, 4, 16, 46, 8, "#5b2d1e");
    this.round(g, 12, 18, w - 24, 24, 7, "#824832"); g.fillStyle = "#3a1a11"; g.fillRect(12, 42, w - 24, 12);
    for (const [x, y] of [[22, -12], [42, -12], [32, 2]]) this.oval(g, x, y, 2, 2, "#33170f");
  },
  bookcase(g, w, h) {
    this.round(g, 2, -62, w - 4, h + 58, 4, "#3b2316"); this.round(g, 2, -62, w - 4, 10, 3, "#6b4329");
    for (let r = 0; r < 3; r++) {
      const y = -48 + r * 34; g.fillStyle = "#170d08"; g.fillRect(8, y, w - 16, 28);
      let x = 10; const colors = ["#7f2d32", "#2f5a56", "#a07c3c", "#38466f", "#5b3b56", "#8d8163", "#3f5637"];
      while (x < w - 18) {
        const bw = 5 + this.random() * 7, bh = 18 + this.random() * 9;
        if (this.random() > 0.07) { g.fillStyle = colors[(this.random() * 7) | 0]; g.fillRect(x, y + 28 - bh, bw - 1, bh); g.fillStyle = "#fff3"; g.fillRect(x, y + 32 - bh, bw - 1, 2); }
        x += bw;
      }
      g.fillStyle = "#5d3a24"; g.fillRect(4, y + 28, w - 8, 5);
    }
  },
  wardrobe(g, w, h) {
    this.round(g, 4, -66, w - 8, h + 60, 6, "#3f2517"); this.round(g, 0, -70, w, 12, 5, "#74492c");
    const d = w < 80 ? 1 : 2, dw = (w - 20) / d;
    for (let i = 0; i < d; i++) {
      this.round(g, 10 + i * dw + 1, -54, dw - 2, h + 42, 3, "#5b3822"); g.strokeStyle = "#2f1a0f"; g.lineWidth = 3;
      g.strokeRect(18 + i * dw, -46, dw - 18, 38); g.strokeRect(18 + i * dw, 0, dw - 18, 36);
    }
    this.oval(g, w / 2 - (d > 1 ? 7 : -16), 2, 3.5, 5, "#d8ac55"); if (d > 1) this.oval(g, w / 2 + 7, 2, 3.5, 5, "#d8ac55");
  },
  lever(g, w, h) { this.round(g, 18, 8, 28, 40, 4, "#3d434b"); this.round(g, 28, 14, 8, 28, 3, "#14171b"); this.line(g, [32, 30, 32, 0], "#9aa3ab", 6); this.oval(g, 32, -4, 9, 9, "#b3202f"); this.oval(g, 29, -7, 3, 3, "#ef7c84"); },
  leverdown(g) { this.round(g, 18, 8, 28, 40, 4, "#3d434b"); this.line(g, [32, 28, 32, 52], "#9aa3ab", 6); this.oval(g, 32, 56, 9, 9, "#b3202f"); },
  curtain(g, w, h) {
    this.round(g, 0, -70, w, 7, 3, "#c79d4c");
    for (let i = 0; i < w / 16; i++) { const l = g.createLinearGradient(i * 16, 0, i * 16 + 16, 0); l.addColorStop(0, "#4b1220"); l.addColorStop(0.5, "#8b2538"); l.addColorStop(1, "#43101c"); this.round(g, i * 16, -64, 17, h + 56 + (i % 2) * 5, [0, 0, 8, 8], l); }
    g.fillStyle = "#c79d4c"; g.fillRect(0, 0, w, 5);
  },
  cabinet(g, w, h) {
    this.round(g, 4, -46, w - 8, h + 40, 4, "#39434c"); this.round(g, 9, -40, w - 18, h + 26, 3, "#66737d"); this.round(g, 14, -34, w - 28, 12, 2, "#cdb26c");
    this.oval(g, w / 2, 4, 14, 14, "#272d33"); this.oval(g, w / 2, 4, 9, 9, "#c9d0d4"); this.line(g, [w / 2, 4, w / 2 + 5, -3], "#a5283c", 3); this.round(g, w - 22, 24, 6, 18, 2, "#2b3137");
  },
  table(g, w, h) {
    for (const x of [12, w - 22]) { g.fillStyle = "#2f1b10"; g.fillRect(x, h - 34, 10, 30); }
    this.round(g, 2, -26, w - 4, h - 4, 7, "#7a4c2d"); this.round(g, 2, h - 36, w - 4, 9, 4, "#4a2c19"); g.globalAlpha = 0.25; for (let y = -14; y < h - 40; y += 15) this.line(g, [14, y, w - 14, y + 2], "#2a160b", 1.5); g.globalAlpha = 1;
    this.oval(g, w * 0.3, -6, 13, 9, "#ded5c4"); this.oval(g, w * 0.3, -9, 8, 5, "#6b3f22"); this.round(g, w * 0.56, -16, 34, 24, 2, "#d9caa2"); this.round(g, w * 0.56 + 4, -20, 34, 24, 2, "#8a3a3d"); this.line(g, [w * 0.44, 4, w * 0.52, -12], "#cfd6da", 3);
  },
  piano(g, w, h) {
    g.beginPath(); g.moveTo(8, -36); g.lineTo(w - 12, -36); g.quadraticCurveTo(w + 4, 10, w - 60, 36); g.quadraticCurveTo(w - 100, 48, w - 110, h - 44); g.lineTo(8, h - 44); g.closePath(); g.fillStyle = "#1a1518"; g.fill(); g.strokeStyle = "#4a3b40"; g.lineWidth = 3; g.stroke();
    g.beginPath(); g.moveTo(20, -30); g.lineTo(w - 24, -30); g.quadraticCurveTo(w - 16, 4, w - 72, 22); g.lineTo(30, 26); g.closePath(); g.fillStyle = "#5b3b1f"; g.fill();
    for (let i = 0; i < 11; i++) this.line(g, [30 + i * 11, -26, 44 + i * 9, 20], "#d9b566", 1);
    this.round(g, 6, h - 54, 128, 22, 3, "#2a2226"); for (let i = 0; i < 14; i++) { g.fillStyle = "#f3ecdc"; g.fillRect(11 + i * 8.6, h - 48, 7.6, 14); if (i % 7 !== 2 && i % 7 !== 6) { g.fillStyle = "#111"; g.fillRect(17 + i * 8.6, h - 48, 4.5, 8); } }
    for (const x of [14, 120, w - 34]) { g.fillStyle = "#120e10"; g.fillRect(x, h - 32, 9, 28); } this.round(g, 44, h - 74, 44, 22, 1, "#efe6cf");
  },
  candelabrum(g, w, h, info) {
    this.round(g, 14, 4, w - 28, h - 12, 4, "#4e3020"); this.round(g, 10, -10, w - 20, 22, 4, "#6e4630"); this.line(g, [w / 2, 2, w / 2, -18], "#cfd3dc", 5); this.line(g, [14, -20, w - 14, -20], "#cfd3dc", 4);
    const n = info.flames; for (let i = 0; i < n; i++) this.candle(g, n === 1 ? w / 2 : 16 + (i * (w - 32)) / (n - 1), -24 - (i % 2) * 9);
  },
  gramophone(g, w, h) { this.round(g, 8, 6, 48, 46, 4, "#5e3a22"); this.round(g, 6, -4, 52, 18, 4, "#7e5233"); this.oval(g, 30, 3, 18, 7, "#141414"); this.line(g, [42, 2, 46, -20], "#c79a45", 5); this.oval(g, 32, -36, 25, 21, "#c79a45"); this.oval(g, 30, -36, 17, 14, "#7a5a22"); this.oval(g, 29, -36, 7, 6, "#2a1c08"); },
  harp(g, w, h) { this.line(g, [14, h - 10, 10, -58], "#b98f45", 7); g.beginPath(); g.moveTo(10, -58); g.quadraticCurveTo(34, -34, 54, -50); g.strokeStyle = "#d3a956"; g.lineWidth = 7; g.stroke(); this.line(g, [54, -50, 20, h - 10], "#a67d38", 6); for (let i = 0; i < 6; i++) this.line(g, [16 + i * 6, -50 + (i % 3) * 4, 18 + i * 4, h - 18 - i * 10], "#e9e2cf", 1); this.round(g, 6, h - 14, 30, 8, 3, "#8b672f"); },
  mirror(g, w, h) { this.round(g, 12, -34, 40, 88, [20, 20, 4, 4], "#c79a45"); const l = g.createLinearGradient(16, -30, 48, 50); l.addColorStop(0, "#b7cce6"); l.addColorStop(0.5, "#5d7499"); l.addColorStop(1, "#9db6d8"); this.round(g, 17, -29, 30, 78, [15, 15, 2, 2], l); this.line(g, [22, 10, 38, -16], "#fff8", 3); },
  chairs(g, w, h) { for (let i = 0; i < w / T; i++) { const x = i * T; this.round(g, x + 14, -34, 36, 44, 5, "#6d2130"); g.strokeStyle = "#b98f45"; g.lineWidth = 3; g.strokeRect(x + 14, -34, 36, 44); this.round(g, x + 12, 8, 40, 20, 5, "#8b2d3f"); for (const l of [15, 44]) { g.fillStyle = "#b98f45"; g.fillRect(x + l, 26, 5, 26); } } },
  frame(g, x, y, w, h) { this.round(g, x, y, w, h, 3, "#c0933f"); this.round(g, x + 4, y + 4, w - 8, h - 8, 2, "#7d5b22"); this.round(g, x + 7, y + 7, w - 14, h - 14, 1, "#1d1c22"); },
  painting(g, w, h, info, o) {
    this.frame(g, 8, -8, 48, 56); const old = o.id === "portrait_b"; this.oval(g, 32, 40, 15, 13, old ? "#2a2c33" : "#5b2530"); this.oval(g, 32, 17, 8, 10, "#c9a184"); if (old) this.round(g, 21, 5, 22, 6, 2, "#14151a"); else this.oval(g, 32, 9, 9, 5, "#8a8378"); g.fillStyle = "#111"; g.fillRect(28, 16, 2, 2); g.fillRect(34, 16, 2, 2);
  },
  painting_strange(g, w, h) {
    g.save(); g.translate(w / 2, 18); g.rotate(-0.055); this.frame(g, -56, -32, 112, 64);
    for (const [x, s, c] of [[-32, 1, "#3d3044"], [-12, 1.1, "#2f3b4c"], [30, 1, "#443028"]]) { this.oval(g, x, 18, 10 * s, 11, c); this.oval(g, x, -4, 6, 8, "#15131a"); this.line(g, [x - 5, -8, x + 5, 0], "#0a090c", 3); }
    this.oval(g, 10, 20, 8, 9, "#c0c7d8"); this.oval(g, 10, 6, 5, 6, "#dcb79b"); this.oval(g, 10, 15, 2.4, 2.4, "#ffe6a0"); g.restore();
  },
  bust(g, w, h) { this.round(g, 12, 4, 40, 50, 3, "#4c4a55"); this.round(g, 8, -2, 48, 11, 3, "#6a6876"); this.oval(g, 32, -6, 20, 10, "#cfcad0"); this.oval(g, 32, -27, 11, 14, "#e2dee2"); this.oval(g, 32, -37, 12, 7, "#b8b3bc"); this.line(g, [32, -28, 31, -22], "#a39da8", 2); },
  armour(g, w, h) { this.round(g, 14, 38, 36, 14, 3, "#3a2a1c"); for (const x of [20, 34]) this.round(g, x, 8, 11, 36, 4, "#77828c"); this.round(g, 14, -28, 36, 42, 10, "#98a5b0"); this.line(g, [32, -24, 32, 10], "#5d6872", 2); this.oval(g, 12, -20, 8, 9, "#b3bfc9"); this.oval(g, 52, -20, 8, 9, "#b3bfc9"); this.round(g, 22, -52, 20, 24, 8, "#aab6c0"); g.fillStyle = "#0b0d10"; g.fillRect(25, -42, 14, 4); this.line(g, [32, -52, 40, -66], "#a5283c", 5); this.line(g, [58, 48, 58, -50], "#8a6a3a", 4); g.beginPath(); g.moveTo(58, -66); g.lineTo(64, -48); g.lineTo(52, -48); g.fillStyle = "#cfd8de"; g.fill(); },
  bench(g, w, h) { this.round(g, 4, -10, w - 8, 30, 6, "#5a3140"); this.round(g, 4, 16, w - 8, 9, 3, "#3b1f29"); for (const x of [14, w - 22]) { g.fillStyle = "#2b1a12"; g.fillRect(x, 24, 8, 26); } },
  clock(g, w, h, info) {
    this.round(g, 8, -62, 48, h + 56, 5, "#4a2a18"); this.round(g, 3, -70, 58, 16, 7, "#74482b"); this.round(g, 4, h - 18, 56, 12, 3, "#74482b"); this.oval(g, 32, -34, 20, 20, "#c79a45"); this.oval(g, 32, -34, 17, 17, "#f1e7cd");
    for (let i = 0; i < 12; i++) { const a = (i * Math.PI) / 6; this.line(g, [32 + Math.sin(a) * 13, -34 - Math.cos(a) * 13, 32 + Math.sin(a) * 15, -34 - Math.cos(a) * 15], "#33241a", i % 3 ? 1.3 : 2.6); }
    const a = (info.hour * Math.PI) / 6; this.line(g, [32, -34, 32 + Math.sin(a) * 9, -34 - Math.cos(a) * 9], "#1b120b", 3.4); this.line(g, [32, -34, 32, -47], "#1b120b", 2);
    this.round(g, 19, -8, 26, 44, 2, "#170d07"); this.line(g, [32, -6, 32, 18], "#c79a45", 2); this.oval(g, 32, 22, 7, 7, "#e0b45a");
  },
  coatrack(g, w, h) { this.line(g, [32, h - 8, 32, -60], "#5b3820", 6); this.line(g, [16, h - 6, 48, h - 6], "#5b3820", 6); this.line(g, [14, -54, 50, -54], "#5b3820", 5); this.round(g, 6, -52, 24, 62, [8, 8, 12, 12], "#2e3b4d"); this.round(g, 32, -52, 24, 70, [8, 8, 12, 12], "#4b3a2b"); this.round(g, 24, -44, 16, 38, [6, 6, 9, 9], "#a5283c"); },
  fireplace(g, w, h, info) { this.round(g, 0, -20, w, 76, 3, "#6d6a74"); this.round(g, -4, -28, w + 8, 12, 3, "#8f8b98"); this.round(g, 24, 2, w - 48, 54, [26, 26, 0, 0], "#120a08"); for (let i = 0; i < 3; i++) this.line(g, [38 + i * 8, 48 - i * 4, 84 - i * 8, 44 + i * 2], "#4a2513", 9); for (let i = 0; i < 9; i++) this.oval(g, 40 + this.random() * 46, 40 + this.random() * 10, 3, 2.4, i % 2 ? "#ff8a3a" : "#ffc36b"); },
  chest(g, w, h) { this.round(g, 4, 4, 56, 44, 4, "#5f3a20"); this.round(g, 2, -18, 60, 26, [13, 13, 3, 3], "#7b4c2a"); for (const x of [12, 46]) { g.fillStyle = "#b08a45"; g.fillRect(x, -18, 6, 66); } this.round(g, 26, 0, 12, 14, 2, "#d8ac55"); this.oval(g, 32, 7, 2, 3, "#1a0f06"); },
  column(g, w, h) { this.round(g, 2, 34, 60, 22, 5, "#77727f"); const l = g.createLinearGradient(8, 0, 56, 0); l.addColorStop(0, "#55515e"); l.addColorStop(0.4, "#b5b0bd"); l.addColorStop(1, "#4a4652"); this.round(g, 9, -66, 46, 106, 3, l); for (let i = 0; i < 4; i++) { g.fillStyle = "#0002"; g.fillRect(16 + i * 10, -58, 3, 94); } this.round(g, 2, -72, 60, 12, 4, "#9b96a4"); },
  maindoor(g, w, h) {                                               // seen from inside, south wall
    this.round(g, -8, -22, w + 16, 74, 4, "#23160d"); for (let i = 0; i < 2; i++) { this.round(g, 2 + i * 62, -14, 60, 60, 3, "#6b3f22"); g.strokeStyle = "#3a1f0f"; g.lineWidth = 3; g.strokeRect(10 + i * 62, -7, 44, 46); for (const y of [-10, 36]) { g.fillStyle = "#2b2e33"; g.fillRect(2 + i * 62, y, 60, 6); } }
    this.oval(g, w / 2 + 12, 16, 7, 7, "#d8ac55"); this.oval(g, w / 2 + 12, 16, 2, 4, "#1b0e05"); this.oval(g, w / 2 - 12, 16, 5, 5, "#d8ac55");
  },
  stove(g, w, h) { this.round(g, 4, -26, w - 8, h + 18, 5, "#23262b"); this.round(g, 2, -34, w - 4, 26, 4, "#3a3f46"); for (const x of [34, 92]) { this.oval(g, x, -21, 17, 8, "#15171a"); this.oval(g, x, -21, 10, 5, "#2d3238"); } this.round(g, 16, 2, 44, 34, 3, "#33383f"); this.round(g, 70, 2, 42, 34, 3, "#33383f"); g.fillStyle = "#8b949d"; g.fillRect(24, 8, 28, 4); g.fillRect(78, 8, 26, 4); this.round(g, 78, -56, 30, 30, 4, "#a8683d"); this.oval(g, 93, -56, 15, 6, "#d79562"); },
  fusebox(g, w, h) { this.round(g, 8, -6, 48, 56, 3, "#4d5560"); this.round(g, 12, -2, 40, 48, 2, "#2a3038"); for (let i = 0; i < 6; i++) this.round(g, 16 + (i % 3) * 12, 16 + ((i / 3) | 0) * 15, 8, 11, 2, "#e4dcca"); this.oval(g, 32, 7, 9, 6, "#f1e7cd"); this.line(g, [32, 10, 27, 4], "#a5283c", 2); this.line(g, [32, -6, 32, -30], "#2a3038", 5); },
  flask(g, w, h) { this.table(g, w, h); g.globalAlpha = 0.35; this.oval(g, w - 26, -28, 26, 26, "#7dff9a"); g.globalAlpha = 1; this.round(g, w - 32, -58, 12, 22, 3, "#cfe6dd"); this.oval(g, w - 26, -28, 16, 15, "#cfe6dd"); this.oval(g, w - 26, -25, 14, 11, "#54d975"); this.oval(g, w - 31, -29, 3, 3, "#c9ffd4"); },
  shelf(g, w, h) { this.round(g, 2, -56, w - 4, h + 52, 3, "#4b3322"); for (let r = 0; r < 3; r++) { const y = -46 + r * 32; g.fillStyle = "#1d120b"; g.fillRect(8, y, w - 16, 26); for (let x = 12; x < w - 22; x += 15) if (this.random() > 0.2) { const c = ["#8a9a78", "#b98d5a", "#7c5a4a", "#a7a28c"][(this.random() * 4) | 0]; this.round(g, x, y + 8, 11, 18, 3, c); g.fillStyle = "#e8dfc6"; g.fillRect(x + 1, y + 5, 9, 4); } g.fillStyle = "#6b4a31"; g.fillRect(4, y + 26, w - 8, 5); } },
  cellardoor() {},
  memorial(g, w, h) { this.round(g, 8, -34, 48, 78, [24, 24, 3, 3], "#8b9190"); this.round(g, 13, -28, 38, 66, [19, 19, 2, 2], "#a4aaa8"); for (let i = 0; i < 3; i++) { g.fillStyle = "#565c5b"; g.fillRect(21, -10 + i * 9, 22, 3); } this.round(g, 2, 42, 60, 12, 3, "#6b716f"); for (const [x, c] of [[14, "#e9e4f2"], [22, "#c84a5e"], [30, "#e9e4f2"], [38, "#d9b23c"]]) { this.line(g, [x, 50, x + 2, 40], "#4f7a45", 2); this.oval(g, x + 2, 38, 5, 5, c); } },
  fountain(g, w, h) { this.oval(g, w / 2, h / 2 + 10, w / 2 - 2, h / 2 - 8, "#5a6362"); this.oval(g, w / 2, h / 2 + 2, w / 2 - 4, h / 2 - 12, "#89928f"); this.oval(g, w / 2, h / 2 + 4, w / 2 - 14, h / 2 - 22, "#2d3837"); for (let i = 0; i < 8; i++) this.oval(g, 30 + this.random() * 66, h / 2 - 8 + this.random() * 32, 5, 3, "#7a5a33"); this.round(g, w / 2 - 11, -4, 22, 66, 5, "#79827f"); this.oval(g, w / 2, -14, 17, 22, "#9aa39f"); this.oval(g, w / 2 + 4, -20, 3, 3, "#20302e"); this.oval(g, w / 2, 0, 8, 6, "#1c2625"); this.line(g, [w / 2 - 14, -26, w / 2 - 26, -40], "#9aa39f", 7); },
  planter(g, w, h) { this.round(g, 4, 2, w - 8, 48, 5, "#7e4a35"); this.round(g, 0, -8, w, 15, 4, "#9a5e44"); this.oval(g, w / 2, -4, w / 2 - 10, 7, "#2c1d14"); for (let i = 0; i < 16; i++) { const x = 14 + this.random() * (w - 28); g.beginPath(); g.moveTo(x, -4); g.quadraticCurveTo(x + this.random() * 30 - 15, -34, x + this.random() * 56 - 28, -24 - this.random() * 34); g.strokeStyle = i % 3 ? "#4c6e45" : "#7d7040"; g.lineWidth = 4; g.lineCap = "round"; g.stroke(); } },
  vines(g, w, h) { this.round(g, 0, -70, w, 8, 3, "#4a3423"); for (let i = 0; i < 11; i++) { const x = 6 + i * ((w - 12) / 10); g.beginPath(); g.moveTo(x, -66); g.bezierCurveTo(x + 12, -30, x - 12, 0, x + 4, 40 + this.random() * 12); g.strokeStyle = "#43553a"; g.lineWidth = 6; g.stroke(); for (let y = -58; y < 42; y += 11) this.oval(g, x + this.random() * 16 - 8, y, 7, 4.5, ["#5f7a4c", "#6f6a3c", "#48613f"][(this.random() * 3) | 0]); } },
  crate(g, w, h) { this.block(g, 4, 8, w - 8, h - 14, 32, "#8a6138", "#5f4125"); for (let x = 24; x < w - 10; x += 22) { g.fillStyle = "#0003"; g.fillRect(x, -24, 3, h - 14); g.fillRect(x, h - 38, 3, 32); } this.line(g, [8, h - 10, w - 8, h - 36], "#4a311b", 6); g.fillStyle = "#3b2715"; g.font = "13px Alegreya"; g.fillText("RAVENMOOR", w / 2 - 34, 4); },
  barrel(g, w, h) { this.round(g, 8, -26, 48, 78, 16, "#6b4426"); this.oval(g, 32, -22, 22, 10, "#8f6239"); this.oval(g, 32, -22, 16, 6, "#5a3a20"); for (const y of [-8, 30]) { g.fillStyle = "#3a3f45"; g.fillRect(8, y, 48, 7); } for (const x of [22, 40]) { g.fillStyle = "#0003"; g.fillRect(x, -12, 2, 60); } },
  barrels(g, w, h) { this.barrel(g, w, h); g.save(); g.translate(62, 2); this.barrel(g, w, h); g.restore(); },
  coffin(g, w, h) { const p = (d, y, c) => { g.beginPath(); g.moveTo(8 + d, 14 + y); g.lineTo(34 + d, -8 + y + d); g.lineTo(w - 8 - d, 4 + y + d); g.lineTo(w - 8 - d, 32 + y - d); g.lineTo(34 + d, 46 + y - d); g.closePath(); g.fillStyle = c; g.fill(); }; p(0, 6, "#2b1a10"); p(0, 0, "#5d3b22"); p(7, 0, "#1a0f0a"); p(10, 1, "#6d2437"); },
  bricks(g, w, h) { for (let r = 0; r < 4; r++) for (let i = 0; i < 4; i++) { g.save(); g.translate(8 + i * 28 + (r % 2) * 10, 2 + r * 14); g.rotate((this.random() - 0.5) * 0.2); this.round(g, 0, 0, 25, 12, 2, this.shade("#7d4a3a", (this.random() - 0.5) * 0.4)); g.restore(); } this.line(g, [30, 0, 44, 22, 36, 38, 52, 58], "#060505", 3); this.line(g, [78, 6, 70, 30, 86, 52], "#060505", 3); },

  /* ------------------------------------------------------------- people */
  person(g, x, y, look, facing, walk, moving) {
    // (x, y) = feet on the ground in pixels, facing in radians
    const s = look.scale, side = Math.cos(facing), back = Math.sin(facing) < -0.45, bob = moving ? Math.abs(Math.sin(walk)) * 3 : 0, sw = moving ? Math.sin(walk) * 7 : 0;
    g.save(); g.translate(x, y); g.globalAlpha *= 0.5; this.oval(g, 0, 0, 17 * s, 7 * s, "#000"); g.globalAlpha /= 0.5; g.scale(s, s);
    for (const k of [-1, 1]) this.round(g, k * 6 - 4 + (k * sw * side) / 2, -13 - Math.max(0, k * sw) * 0.5, 8, 14, 3, look.legs);
    g.translate(0, -bob);
    const coat = g.createLinearGradient(-14, 0, 14, 0); coat.addColorStop(0, this.shade(look.coat, -0.35)); coat.addColorStop(0.5, look.coat); coat.addColorStop(1, this.shade(look.coat, -0.35));
    g.beginPath(); g.moveTo(-9, -44); g.lineTo(9, -44); g.quadraticCurveTo(14, -26, look.hem + sw * 0.25, look.long); g.lineTo(-look.hem + sw * 0.25, look.long); g.quadraticCurveTo(-14, -26, -9, -44); g.fillStyle = coat; g.fill();
    if (!back) this.line(g, [side * 4, -40, side * 5, look.long - 2], "#0005", 2);
    const hand = side >= 0 ? 1 : -1;
    for (const k of [-hand, hand]) this.line(g, [k * 9, -40, k * 13 + (k === hand ? side * 6 : 0), -26 + sw * 0.2 * k], this.shade(look.coat, k === hand ? 0.08 : -0.3), 7);
    if (look.scarf) { this.round(g, -9, -47, 18, 7, 3, look.scarf); this.line(g, [-side * 7, -42, -side * 13 - sw * 0.3, -29], look.scarf, 5); }
    this.oval(g, side * 2, -54, 9.5, 10.5, look.skin);
    if (look.hat) { this.round(g, -15 + side * 2, -61, 30, 5, 2, look.hat); this.round(g, -9 + side * 2, -79, 18, 20, 2, look.hat); this.round(g, -9 + side * 2, -65, 18, 4, 0, look.band); }
    else { g.beginPath(); g.ellipse(side * 1, -58, 11, 9, 0, Math.PI * 0.95, Math.PI * 2.05); g.fillStyle = look.hair; g.fill(); if (back) this.oval(g, 0, -54, 10.5, 11, look.hair); else this.oval(g, -side * 7, -54, 4, 8, look.hair); }
    if (!back) for (const k of [-1, 1]) { const ex = side * 5 + k * 3.6 * (1 - Math.abs(side) * 0.45); if (look.eyes) { g.shadowColor = look.eyes; g.shadowBlur = 9; } this.oval(g, ex, -53, look.eyes ? 2 : 1.6, 2, look.eyes || "#20160f"); g.shadowBlur = 0; }
    if (look.beard && !back) this.oval(g, side * 4, -44, 6, 7, look.beard);
    const hx = hand * 13 + side * 6, hy = -24;
    if (look.light === "lantern") { this.line(g, [hx, hy - 2, hx, hy + 6], "#3b3f45", 2); this.round(g, hx - 6, hy + 5, 12, 15, 3, "#3b3f45"); this.round(g, hx - 4, hy + 7, 8, 11, 2, "#ffd27a"); }
    else if (look.light === "candle") this.candle(g, hx, hy);
    g.restore();
  },
  PLAYER: { scale: 0.98, coat: "#41618c", long: -9, hem: 13, legs: "#23262f", skin: "#e2b796", hair: "#3a2318", scarf: "#c03a4c", light: "candle" },
  HARROW: { scale: 1.22, coat: "#2a2730", long: -2, hem: 15, legs: "#0c0c10", skin: "#aeb2ab", hat: "#15141a", band: "#6d1f2c", beard: "#c9cbc6", eyes: "#dff3ff", light: "lantern" },

  /* -------------------------------------------------------------- icons */
  icon(name) {
    const key = (c, bow) => `<g fill="none" stroke="${c}" stroke-width="3.2" stroke-linecap="round">${bow}<path d="M14 16H28M24 16v5M28 16v4"/></g>`;
    const body = {
      key_small: key("#b8862f", '<circle cx="9" cy="16" r="4.5"/>'), key_iron: key("#4a4f57", '<rect x="4" y="11" width="10" height="10" rx="2"/>'),
      key_main: key("#8d1f30", '<path d="M9 10l5 6-5 6-5-6z"/>'),
      lantern: '<path d="M11 9a5 5 0 0 1 10 0" fill="none" stroke="#3a2a1c" stroke-width="2"/><rect x="9" y="9" width="14" height="18" rx="3" fill="#3a2a1c"/><rect x="12" y="12" width="8" height="12" rx="2" fill="#f0a93a"/>',
      crowbar: '<path d="M7 27L22 8c2-3 5-3 5-1" fill="none" stroke="#4a4f57" stroke-width="3.6" stroke-linecap="round"/>',
      diary: '<rect x="7" y="5" width="18" height="23" rx="2" fill="#5a2430"/><path d="M11 5v23M15 12h7M15 16h7" stroke="#d9b56a" stroke-width="1.7"/>',
      locket: '<path d="M8 5c2 7 14 7 16 0" fill="none" stroke="#7b8088" stroke-width="2"/><path d="M16 27c-8-5-9-9-7-12 2-2 5-2 7 1 2-3 5-3 7-1 2 3 1 7-7 12z" fill="#9aa1ab" stroke="#5e646d" stroke-width="1.5"/>',
    }[name] || "";
    return `<svg viewBox="0 0 32 32" aria-hidden="true">${body}</svg>`;
  },
  candleIcon(lit) {
    return `<svg viewBox="0 0 15 34"><rect x="4" y="14" width="7" height="19" rx="2" fill="${lit ? "#efe3c4" : "#6b6456"}"/>${lit ? '<ellipse cx="7.5" cy="8" rx="3.4" ry="6.5" fill="#ffb84f"/><ellipse cx="7.5" cy="10" rx="1.6" ry="3.4" fill="#fff4d2"/>' : '<path d="M7.5 13c3-4-3-5 0-10" fill="none" stroke="#8b8b96" stroke-width="1.3"/>'}</svg>`;
  },
};
