/* game.js - the game loop: input, movement, camera and drawing, 60 times per
   second. Rules, puzzles and the caretaker's decisions come from Python. */
"use strict";
const WALK = 3.0, RUN = 4.8, CREEP = 1.6, RADIUS = 0.27;
const NOISE = { walk: 3.5, run: 10, bottle: 17 };

const Game = {
  id: null, view: null, map: null, running: false, wanted: false, t: 0, keys: new Set(),
  me: null, him: null, fx: [], bottlesFlying: [], shake: 0, flash: 0, vision: false, lastTick: 0, noises: [],

  /* ---------------------------------------------------- data from Python */
  receive(view, map, saves) {
    UI.saves = saves;
    if (view.game !== this.id) this.load(view, map);
    const old = this.view; this.view = view;
    if (view.warp !== this.warp) {                       // caught: Python moved both bodies
      this.warp = view.warp; this.place(this.me, view.player); this.place(this.him, view.caretaker);
      this.me.hidden = ""; this.him.path = []; this.channel = null; this.flash = 1; this.shake = 1; this.noises = [];
    }
    const doorKey = JSON.stringify(view.doors);
    if (doorKey !== this.doorKey) { this.doorKey = doorKey; this.buildGrids(); }
    if (!old || old.game !== view.game || view.orders !== old.orders) this.follow(view.orders);
    if (view.flags.includes("flag:power") && !this.power) { this.power = true; this.powerAt = view.elapsed > 0 && this.running ? this.t : -9; }
    if (view.hint.id !== this.hintId) { this.hintId = view.hint.id; this.trail = { path: view.hint.path, born: this.t }; }
    UI.update(view); UI.syncPuzzle(view.puzzle);
    if (view.puzzle) { this.keys.clear(); UI.closeChoices(); }
    if (this.running || view.ending) for (const m of view.log) if (m.id > this.lastLog) {
      this.lastLog = m.id; if (m.fx) Sound.play(m.fx);
      if (m.fx === "room") { UI.say(m.text, "info"); continue; }
      if (m.fx === "end") continue;
      if (UI.puzzle && m.kind !== "success") UI.message(m.text); else UI.say(m.text, m.kind);
    }
    if (view.ending && !this.ended) { this.ended = true; this.running = false; Sound.chase(false); setTimeout(() => UI.ending(view.ending), 900); }
  },
  load(view, map) {
    if (!this.map) { this.map = map; this.ground = Art.ground(map); this.windows = Art.windows(map); const g = this.ground.getContext("2d"); this.windows.forEach((w) => Art.window(g, w.x, w.y)); }
    Object.assign(this, { id: view.game, t: view.elapsed, warp: view.warp, hintId: view.hint.id, trail: null, doorKey: "", power: false, ended: false, channel: null, fx: [], bottlesFlying: [], noises: [], shake: 0, flash: 0, room: "" });
    this.lastLog = view.elapsed > 0 && view.log.length ? view.log[view.log.length - 1].id : 0;
    this.me = { ...view.player, facing: Math.PI / 2, walk: 0, stamina: 1, hidden: "", light: true, stepAt: 0 };
    this.him = { ...view.caretaker, facing: 0, walk: 0, path: [], speed: 0, stepAt: 0, seen: 0 };
    $("story").innerHTML = ""; this.taken = new Set();
    this.cam = { x: view.player.x, y: view.player.y };
    const info = { hour: view.clock_hour, flames: view.flames };
    this.objects = map.objects.map((o) => ({ ...o, img: Art.sprite(o, info) }));
    if (!view.ending && this.wanted) this.resume();
    else if (!view.ending) UI.title();
    this.wanted = false;
  },
  place(body, p) { body.x = p.x; body.y = p.y; },
  buildGrids() {
    const { tiles, height, width } = this.map, open = [];
    for (let y = 0; y < height; y++) open.push([...tiles[y]].map((c) => c !== "0"));
    for (const d of this.view.doors) if (!d.open) for (let y = d.y; y < d.y + d.h; y++) for (let x = d.x; x < d.x + d.w; x++) open[y][x] = false;
    Light.see = open; this.free = open.map((r) => r.slice());
    for (const o of this.map.objects) if (o.solid) for (let y = o.y; y < o.y + o.h; y++) for (let x = o.x; x < o.x + o.w; x++) this.free[y][x] = false;
    const L = (x, y, r, color, power) => ({ x, y, r, color, power, poly: Light.polygon(x, y, r, 160) });
    this.lamps = [L(16, 12.4, 4.6, "255,140,60", 0.8), L(34, 3.1, 3.8, "255,190,100", 0.75), L(7.4, 6.9, 3, "255,190,100", 0.65), L(2.5, 29.2, 2.2, "150,185,235", 0.5), L(34.6, 18.3, 1.9, "110,255,140", 0.5)];
    this.lampsOn = this.map.rooms.filter((r) => !r.dark).map((r) => L(r.x + r.w / 2, r.y + r.h / 2 - 0.5, Math.max(r.w, r.h) * 0.72, "255,214,150", 0.72));
    for (const w of this.windows) this.lamps.push(L(w.x + 0.5, w.y + 1.6, 2.6, "140,175,240", 0.42));
  },
  follow(o) {                                              // new order for the caretaker's body
    if (!o || !o.behaviour) return;
    if (o.behaviour === "chase" && this.him.mode !== "chase" && this.running) { Sound.play("spotted"); this.shake = Math.max(this.shake, 0.4); }
    this.him.mode = o.behaviour; this.him.speed = o.speed;
    Sound.chase(o.behaviour === "chase" || o.behaviour === "drag_out");
    let path = o.path.map(([x, y]) => [x + 0.5, y + 0.5]), best = 0, d = 1e9;
    path.slice(0, 5).forEach(([x, y], i) => { const k = Math.hypot(x - this.him.x, y - this.him.y); if (k < d) { d = k; best = i; } });
    this.him.path = path.slice(Math.min(best + 1, path.length - 1));
  },
  event(e) { Link.send(Object.assign(e, { t: this.t, px: this.me.x, py: this.me.y, warp: this.warp })); },
  begin(e) { this.wanted = true; UI.show("wait", `<p class="lead">The doors are being locked...</p>`); this.running = false; Link.send(e); $("view").focus(); },
  resume() { UI.hideScreen(); this.running = true; this.last = performance.now(); Sound.start(); $("view").focus(); },
  stop(note) { if (!this.running) return; this.running = false; this.keys.clear(); Sound.suspend(); UI.pause(note); },

  /* --------------------------------------------------------------- input */
  key(code, key) {
    if (code === "Escape" || code === "KeyP") {
      if (UI.puzzle) { this.event({ type: "leave" }); UI.syncPuzzle(null); }
      else if (UI.choosing) UI.closeChoices();
      else if (this.channel) this.channel = null;
      else if (UI.screen === "pause") this.resume();
      else this.stop();
      return true;
    }
    if (!this.running) return false;
    if (code === "KeyH") { this.event({ type: "hint" }); return true; }
    if (code === "KeyV") { this.vision = !this.vision; return true; }
    if (UI.puzzle) return UI.puzzleKey(code, key || "");
    if (UI.choosing && key >= "1" && key <= "9") { const b = $("choices").querySelectorAll("button")[+key - 1]; if (b) b.click(); return true; }
    if (code === "KeyE" || code === "Enter" || code === "Space") { this.use(); return true; }
    if (code === "KeyF") { this.me.light = !this.me.light; Sound.play("click"); return true; }
    if (code === "KeyQ") { this.throwBottle(); return true; }
    if (code === "KeyN") { $("book").classList.toggle("open"); return true; }
    return false;
  },
  nearest() {
    const m = this.me, room = this.roomAt(m.x, m.y); if (!room) return null;
    let best = null, d = 9;
    for (const o of this.objects) {
      if (o.room !== room.id || !(o.hide || o.story || this.view.choices[o.id])) continue;
      const dx = Math.max(o.x - m.x, 0, m.x - o.x - o.w), dy = Math.max(o.y - m.y, 0, m.y - o.y - o.h);
      const useful = o.hide || (this.view.choices[o.id] || []).some((c) => c.open);
      if (Math.hypot(dx, dy) > 1.05) continue;
      // prefer what the player is looking at
      const a = Math.atan2(Math.max(o.y, Math.min(o.y + o.h, m.y)) - m.y, Math.max(o.x, Math.min(o.x + o.w, m.x)) - m.x);
      const turn = Math.abs(((a - m.facing + Math.PI * 3) % (Math.PI * 2)) - Math.PI);
      const k = Math.hypot(dx, dy) + turn * 0.35 + (useful ? 0 : 0.4);
      if (k < d) { d = k; best = o; }
    }
    return best;
  },
  use() {
    const m = this.me;
    if (this.channel) return;
    if (m.hidden) { m.x = m.back.x; m.y = m.back.y; m.hidden = ""; Sound.play("hide"); this.tick(); return; }
    const o = this.nearest(); if (!o) return;
    if (UI.choosing) return UI.closeChoices();
    const list = this.view.choices[o.id] || [];
    if (o.hide) {
      m.back = { x: m.x, y: m.y }; m.hidden = o.id; m.x = o.x + o.w / 2; m.y = o.y + o.h / 2; Sound.play("hide"); this.tick(); return;
    }
    if (!list.length) return UI.say(o.story, "info");
    const pick = (c) => {
      UI.closeChoices(); $("view").focus();
      if (!c.open) return;
      if (c.type === "ending" && c.noise) this.noises.push([m.x, m.y, c.noise]);
      this.channel = { c, t: 0, name: o.name };
    };
    const big = list.length > 1 || ["risky", "trap", "ending", "answer"].includes(list[0].type);
    if (!big && list[0].open) return pick(list[0]);
    if (!big) { Sound.play("locked"); return UI.say(list[0].reason, "warning"); }
    UI.openChoices(o, list, pick);
  },
  throwBottle() {
    if (!this.view.bottles || this.me.hidden || this.bottlesFlying.length) return;
    const m = this.me, a = this.aim !== undefined && performance.now() - this.aimAt < 4000 ? this.aim : m.facing;
    let d = 0; while (d < 8 && Light.see[Math.floor(m.y + Math.sin(a) * (d + 0.3))]?.[Math.floor(m.x + Math.cos(a) * (d + 0.3))]) d += 0.1;
    this.bottlesFlying.push({ x: m.x, y: m.y, tx: m.x + Math.cos(a) * d, ty: m.y + Math.sin(a) * d, t: 0, time: 0.25 + d * 0.06 });
    this.view.bottles--; this.event({ type: "throw" });
  },
  roomAt(x, y) { return this.map.rooms.find((r) => x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h); },

  /* -------------------------------------------------------------- update */
  walkable(x, y) {
    for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) if (!this.free[Math.floor(y + b * RADIUS)]?.[Math.floor(x + a * RADIUS)]) return false;
    return true;
  },
  update(dt) {
    const m = this.me, k = this.keys, v = this.view;
    this.t += dt;
    let dx = (k.has("KeyD") || k.has("ArrowRight") ? 1 : 0) - (k.has("KeyA") || k.has("ArrowLeft") ? 1 : 0);
    let dy = (k.has("KeyS") || k.has("ArrowDown") ? 1 : 0) - (k.has("KeyW") || k.has("ArrowUp") ? 1 : 0);
    if (UI.puzzle) dx = dy = 0;
    m.moving = !m.hidden && !!(dx || dy);
    const shift = k.has("ShiftLeft") || k.has("ShiftRight"), long = v.flags.includes("flag:potion") ? 7.5 : 3.8;
    if (m.stamina <= 0) m.tired = true; if (m.stamina > 0.3) m.tired = false;
    const run = m.moving && shift && !m.tired, creep = m.moving && !run && k.has("KeyC");
    m.stamina = Math.max(0, Math.min(1, m.stamina + (run ? -dt / long : dt / 5)));
    if (m.moving) {
      if (this.channel) this.channel = null;
      if (UI.choosing) UI.closeChoices();
      const s = (run ? RUN : creep ? CREEP : WALK) * dt / Math.hypot(dx, dy);
      if (this.walkable(m.x + dx * s, m.y)) m.x += dx * s;
      if (this.walkable(m.x, m.y + dy * s)) m.y += dy * s;
      m.facing = Math.atan2(dy, dx); m.walk += dt * (run ? 15 : creep ? 6 : 10);
      m.stepAt -= dt;
      if (m.stepAt <= 0) { m.stepAt = run ? 0.27 : 0.46; if (!creep) { Sound.step(run); this.noise(m.x, m.y, run ? NOISE.run : NOISE.walk, run); } }
    }
    const room = this.roomAt(m.x, m.y);
    if (room && room.id !== this.room) { this.room = room.id; UI.roomName(room.name); }
    for (const [i, x, y] of v.bottle_spots) if (!this.taken?.has(i + "/" + this.id) && v.bottles < 3 && Math.hypot(x + 0.5 - m.x, y + 0.5 - m.y) < 0.6) {
      (this.taken = this.taken || new Set()).add(i + "/" + this.id); this.event({ type: "pickup", index: i }); Sound.play("click"); UI.say("You pick up an empty bottle. Q throws it.", "info");
    }
    if (this.channel) {
      this.channel.t += dt;
      if (this.channel.t >= this.channel.c.hold) { const c = this.channel.c; this.channel = null; this.event({ type: "act", action: c.id }); }
    }
    for (const b of this.bottlesFlying) { b.t += dt; if (b.t >= b.time) { b.done = true; Sound.play("glass"); this.noise(b.tx, b.ty, NOISE.bottle, true); for (let i = 0; i < 14; i++) this.fx.push({ kind: "shard", x: b.tx, y: b.ty, vx: (Math.random() - 0.5) * 5, vy: (Math.random() - 0.5) * 4, life: 0.7, max: 0.7 }); } }
    this.bottlesFlying = this.bottlesFlying.filter((b) => !b.done);
    this.moveHim(dt);
    if (v.limit - this.t - v.penalty <= 0 && performance.now() - this.lastTick > 300) this.tick();
  },
  noise(x, y, r, show) { this.noises.push([+x.toFixed(2), +y.toFixed(2), r]); if (show) this.fx.push({ kind: "ring", x, y, r: Math.min(r * 0.45, 5), life: 0.7, max: 0.7 }); },
  moveHim(dt) {
    const h = this.him, m = this.me; let step = h.speed * dt, moving = false;
    const dist = Math.hypot(m.x - h.x, m.y - h.y), chase = h.mode === "chase" && !m.hidden;
    if (chase && dist < 2.4 && Light.clear(h.x, h.y, m.x, m.y) && this.straight(h, m)) h.path = [[m.x, m.y]];
    while (step > 0 && h.path.length) {
      const [x, y] = h.path[0], d = Math.hypot(x - h.x, y - h.y);
      if (d > 0.02) { const a = Math.atan2(y - h.y, x - h.x); let turn = ((a - h.facing + Math.PI * 3) % (Math.PI * 2)) - Math.PI; h.facing += turn * Math.min(1, dt * 9); }
      if (d <= step) { h.x = x; h.y = y; step -= d; h.path.shift(); } else { h.x += ((x - h.x) / d) * step; h.y += ((y - h.y) / d) * step; step = 0; }
      moving = true;
    }
    if (!moving && h.mode !== "sleep") h.facing += Math.sin(this.t * 1.7) * dt * 1.5;
    h.moving = moving; if (moving) h.walk += dt * h.speed * 3;
    h.stepAt -= dt;
    if (moving && h.stepAt <= 0) { h.stepAt = 1.05 / Math.max(1, h.speed); Sound.heavyStep(dist, (h.x - m.x) / 8); if (dist < 12) this.fx.push({ kind: "steps", x: h.x, y: h.y, life: 0.9, max: 0.9 }); }
    this.beat = (this.beat || 0) - dt;
    if (dist < 8 && h.mode !== "sleep" && this.beat <= 0) { const s = 1 - dist / 8; this.beat = 1.15 - s * 0.7; Sound.heart(0.35 + s * 0.65); }
    if (chase && dist < 1.05 && performance.now() - this.lastTick > 120) this.tick();
  },
  straight(a, b) { const n = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) * 5); for (let i = 0; i <= n; i++) if (!this.free[Math.floor(a.y + ((b.y - a.y) * i) / n)]?.[Math.floor(a.x + ((b.x - a.x) * i) / n)]) return false; return true; },

  /* Report to Python what is happening. The caretaker thinks once per report. */
  tick() {
    const m = this.me, h = this.him, r = (n) => +n.toFixed(2);
    this.lastTick = performance.now();
    this.event({ type: "tick", cx: r(h.x), cy: r(h.y), cf: r(h.facing), light: m.light, hidden: m.hidden, noises: this.noises.splice(0).slice(-8) });
  },

  /* ---------------------------------------------------------------- draw */
  frame(now) {
    const dt = Math.min(0.05, (now - (this.last || now)) / 1000); this.last = now;
    if (this.view) {
      if (this.running && document.body.clientWidth > 0) {
        this.update(dt);
        const chase = this.him.mode === "chase" || this.him.mode === "drag_out";
        const since = now - this.lastTick;
        if (this.running && ((!Link.waiting && since > (chase ? 230 : 380)) || since > 2500)) this.tick();
      }
      this.draw(dt, now / 1000);
    }
    requestAnimationFrame((n) => this.frame(n));
  },
  draw(dt, now) {
    const c = $("view"), dpr = Math.min(2, window.devicePixelRatio || 1), W = c.clientWidth, H = c.clientHeight;
    if (!W || !H) return;
    if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
    const g = c.getContext("2d"), m = this.me, h = this.him, v = this.view;
    const size = Math.max(42, Math.min(66, W / 16)), k = (size / T) * dpr;                 // zoom
    const look = m.hidden || !this.running ? 0 : 1.1, ease = 1 - Math.pow(0.02, dt);
    this.cam.x += (m.x + Math.cos(m.facing) * look - this.cam.x) * ease; this.cam.y += (m.y + Math.sin(m.facing) * look * 0.7 - 0.3 - this.cam.y) * ease;
    this.shake = Math.max(0, this.shake - dt * 1.6); this.flash = Math.max(0, this.flash - dt * 0.9);
    const ox = c.width / 2 - this.cam.x * T * k + Math.sin(now * 61) * this.shake * 9 * dpr, oy = c.height / 2 - this.cam.y * T * k + Math.cos(now * 53) * this.shake * 9 * dpr;
    const world = () => g.setTransform(k, 0, 0, k, ox, oy);
    g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = "#04060c"; g.fillRect(0, 0, c.width, c.height);
    world(); g.drawImage(this.ground, 0, 0);
    this.drawDoors(g);
    this.storm(dt, now);

    if (this.vision) this.drawPlan(g, now);
    if (this.trail) this.drawTrail(g, now);
    for (const [i, x, y] of v.bottle_spots) if (!this.taken?.has(i + "/" + this.id)) this.drawBottle(g, x * T + 32, y * T + 36, 0.3);

    // furniture and people, sorted from back to front
    const near = this.running && !m.hidden && !UI.puzzle && !UI.choosing && !this.channel ? this.nearest() : null;
    const things = this.objects.map((o) => ({ y: o.solid ? o.y + o.h : o.y, o }));
    if (!m.hidden) things.push({ y: m.y + 0.12, me: true });
    const sees = Light.clear(m.x, m.y, h.x, h.y) && Math.hypot(m.x - h.x, m.y - h.y) < 15;
    h.seen += ((sees ? 1 : 0) - h.seen) * Math.min(1, dt * 7);
    const alpha = Math.max(h.seen, this.vision ? 0.75 : 0);
    if (alpha > 0.02 && (h.mode !== "sleep" || this.vision)) things.push({ y: h.y + 0.12, him: alpha });
    things.sort((a, b) => a.y - b.y);
    for (const s of things) {
      if (s.o) {
        if (s.o === near) { g.save(); g.shadowColor = "#ffcf7a"; g.shadowBlur = 26; g.drawImage(s.o.img, s.o.x * T - 12, s.o.y * T - Art.UP); g.restore(); }
        else if (s.o.id === "lever" && v.flags.includes("flag:passage")) { g.save(); g.translate(s.o.x * T, s.o.y * T); Art.leverdown(g); g.restore(); }
        else g.drawImage(s.o.img, s.o.x * T - 12, s.o.y * T - Art.UP);
      } else if (s.me) Art.person(g, m.x * T, m.y * T + 14, v.has_lantern ? { ...Art.PLAYER, light: m.light ? "lantern" : "" } : { ...Art.PLAYER, light: m.light ? "candle" : "" }, m.facing, m.walk, m.moving && this.running);
      else { g.globalAlpha = s.him; Art.person(g, h.x * T, h.y * T + 14, Art.HARROW, h.facing, h.walk, h.moving && this.running); g.globalAlpha = 1; }
    }
    for (const b of this.bottlesFlying) { const p = b.t / b.time; this.drawBottle(g, (b.x + (b.tx - b.x) * p) * T, (b.y + (b.ty - b.y) * p) * T - Math.sin(p * Math.PI) * 60, now * 14); }

    this.drawDarkness(g, c, k, ox, oy, now, v);
    world(); this.drawEffects(g, dt, sees, now);
    g.setTransform(1, 0, 0, 1, 0, 0);
    if (this.flash) { g.fillStyle = `rgba(4,2,6,${Math.min(1, this.flash * 1.5)})`; g.fillRect(0, 0, c.width, c.height); }
    this.drawHud(near, now, W, H, size);
  },
  drawDoors(g) {
    for (const d of this.view.doors) {
      if (d.open) continue;
      const X = d.x * T, Y = d.y * T, W = d.w * T;
      if (d.secret) { g.fillStyle = "#11141f"; g.fillRect(X, Y, W, T); g.fillStyle = "#1d2233"; g.fillRect(X, Y, W, 5); g.drawImage(this.ground, 3 * T, 11 * T, W, T, X, Y + T, W, T); g.strokeStyle = "#0007"; g.lineWidth = 2; g.strokeRect(X + 3, Y + T + 6, W - 6, T - 6); }
      else { Art.round(g, X, Y - 6, W, 2 * T + 6, 3, "#1f140c"); for (let i = 0; i < 4; i++) Art.round(g, X + 4 + i * 30, Y - 2, 28, 2 * T - 2, 2, i % 2 ? "#5b3720" : "#664027"); for (const y of [12, 84]) { g.fillStyle = "#2b2e33"; g.fillRect(X + 2, Y + y, W - 4, 10); } Art.round(g, X + W / 2 - 11, Y + 36, 22, 28, 4, "#3a3f46"); Art.oval(g, X + W / 2, Y + 47, 3, 5, "#0c0a08"); }
    }
  },
  drawBottle(g, x, y, a) { g.save(); g.translate(x, y); g.rotate(a); Art.round(g, -5, -7, 10, 20, 4, "#5f9c78"); Art.round(g, -2.5, -15, 5, 9, 1, "#7db995"); g.fillStyle = "#dff5e6"; g.fillRect(-3, -3, 2, 10); g.restore(); },
  storm(dt, now) {
    this.nextBolt = this.nextBolt ?? now + 9;
    if (now > this.nextBolt) { this.bolt = 1; this.nextBolt = now + 14 + Math.random() * 22; if (this.running) setTimeout(() => Sound.play("thunder"), 500); }
    this.bolt = Math.max(0, (this.bolt || 0) - dt * 2.4);
  },
  drawDarkness(g, c, k, ox, oy, now, v) {
    const q = 3, w = Math.ceil(c.width / q), H = Math.ceil(c.height / q), m = this.me, h = this.him;
    if (!this.dark) this.dark = document.createElement("canvas");
    if (this.dark.width !== w || this.dark.height !== H) { this.dark.width = w; this.dark.height = H; }
    const d = this.dark.getContext("2d"), power = this.power ? Math.min(1, (this.t - this.powerAt) / 2) : 0;
    const flick = Math.sin(now * 40) > 0 && power > 0 && power < 1 ? 0.3 : power;
    const bolt = this.bolt > 0.55 || (this.bolt > 0.15 && this.bolt < 0.35) ? 0.42 : 0;
    d.setTransform(1, 0, 0, 1, 0, 0); d.globalCompositeOperation = "source-over"; d.clearRect(0, 0, w, H);
    d.fillStyle = `rgba(5,7,17,${0.945 - 0.07 * flick - bolt})`; d.fillRect(0, 0, w, H);
    d.setTransform(k / q, 0, 0, k / q, ox / q, oy / q);
    const lights = this.lamps.slice(); if (flick > 0.1) lights.push(...this.lampsOn.map((l) => ({ ...l, power: l.power * flick })));
    const breathe = 1 + Math.sin(now * 7) * 0.012 + Math.sin(now * 13.7) * 0.012;
    const r = m.hidden ? 1.7 : !m.light ? 1.9 : (v.has_lantern ? 8.2 : 5.4) * breathe;
    lights.push({ x: m.x, y: m.y - 0.1, r, color: "255,196,120", power: 1, me: true, poly: Light.polygon(m.x, m.y - 0.1, r, 240) });
    if (h.mode !== "sleep" && (h.seen > 0.02 || this.vision)) lights.push({ x: h.x, y: h.y, r: 3.8, color: "255,150,70", power: 0.95 * Math.max(h.seen, this.vision ? 0.7 : 0), poly: Light.polygon(h.x, h.y, 3.8, 120) });
    const viewW = c.width / k / T, viewH = c.height / k / T;
    const shape = (x, l) => { x.beginPath(); for (let i = 0; i < l.poly.length; i += 2) x.lineTo(l.poly[i] * T, l.poly[i + 1] * T); x.closePath(); };
    const seen = lights.filter((l) => Math.abs(l.x - this.cam.x) < viewW / 2 + l.r && Math.abs(l.y - this.cam.y) < viewH / 2 + l.r);
    d.globalCompositeOperation = "destination-out";
    for (const l of seen) {
      const s = d.createRadialGradient(l.x * T, l.y * T, 0, l.x * T, l.y * T, l.r * T);
      s.addColorStop(0, `rgba(0,0,0,${l.power})`); s.addColorStop(0.45, `rgba(0,0,0,${l.power * 0.82})`); s.addColorStop(1, "rgba(0,0,0,0)");
      d.fillStyle = s; shape(d, l); d.fill();
    }
    g.setTransform(k, 0, 0, k, ox, oy); g.globalCompositeOperation = "lighter";            // coloured glow
    for (const l of seen) {
      const s = g.createRadialGradient(l.x * T, l.y * T, 0, l.x * T, l.y * T, l.r * T);
      s.addColorStop(0, `rgba(${l.color},${0.2 * l.power})`); s.addColorStop(1, `rgba(${l.color},0)`); g.fillStyle = s; shape(g, l); g.fill();
    }
    g.globalCompositeOperation = "source-over"; g.setTransform(1, 0, 0, 1, 0, 0); g.imageSmoothingEnabled = true; g.drawImage(this.dark, 0, 0, w * q, H * q);
  },
  drawEffects(g, dt, sees, now) {
    const m = this.me, h = this.him;
    if (this.fx.length < 60 && Math.random() < dt * 9 && m.light) { const a = Math.random() * 7, r = Math.random() * 4; this.fx.push({ kind: "dust", x: m.x + Math.cos(a) * r, y: m.y + Math.sin(a) * r, vx: 0.1, vy: -0.12, life: 3, max: 3 }); }
    for (const f of this.fx) {
      f.life -= dt; const p = Math.max(0, f.life / f.max); if (f.vx) { f.x += f.vx * dt; f.y += f.vy * dt; }
      if (f.kind === "dust") { g.globalAlpha = Math.sin(p * Math.PI) * 0.35; Art.oval(g, f.x * T, f.y * T, 1.7, 1.7, "#ffe2b0"); }
      else if (f.kind === "shard") { g.globalAlpha = p; g.fillStyle = "#a9e3c1"; g.fillRect(f.x * T, f.y * T, 5, 3); }
      else if (f.kind === "ring" || (f.kind === "steps" && !sees)) {
        const mine = f.kind === "ring"; g.globalAlpha = p * (mine ? 0.3 : 0.55 * Math.max(0.1, 1 - Math.hypot(f.x - m.x, f.y - m.y) / 12)); g.strokeStyle = mine ? "#cfe0ff" : "#ff9a86"; g.lineWidth = 3;
        g.beginPath(); g.ellipse(f.x * T, f.y * T + 10, (1 - p) * (mine ? f.r : 0.8) * T, (1 - p) * (mine ? f.r : 0.8) * T * 0.7, 0, 0, 7); g.stroke();
      }
      g.globalAlpha = 1;
    }
    this.fx = this.fx.filter((f) => f.life > 0);
    const o = this.view.orders, s = (o && o.suspicion) || 0;
    if (h.mode !== "sleep" && (h.seen > 0.3 || this.vision) && (s > 0.05 || h.mode === "investigate")) {   // sign over his head
      const x = h.x * T, y = h.y * T - 104, hot = h.mode === "chase" || h.mode === "drag_out";
      Art.oval(g, x, y, 17, 17, "#0a0d18"); g.beginPath(); g.arc(x, y, 14, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * s); g.strokeStyle = hot ? "#ff5a4c" : "#ffbd66"; g.lineWidth = 5; g.stroke();
      g.fillStyle = hot ? "#ff5a4c" : "#ffbd66"; g.font = "700 22px Alegreya, sans-serif"; g.textAlign = "center"; g.fillText(hot ? "!" : "?", x, y + 8);
    }
    if (m.hidden) { const ob = this.objects.find((x) => x.id === m.hidden); g.fillStyle = "#e9dcbd"; g.font = "700 20px Alegreya, sans-serif"; g.textAlign = "center"; for (const e of [-7, 7]) Art.oval(g, (ob.x + ob.w / 2) * T + e, (ob.y + ob.h / 2) * T - 34, 3.4, Math.sin(now * 1.3) > 0.97 ? 0.6 : 3.4, "#f4ead0"); }
  },
  drawTrail(g, now) {
    const age = this.t - this.trail.born; if (age > 14) return;
    const p = this.trail.path;
    for (let i = 0; i < p.length; i++) {
      const pulse = 0.5 + 0.5 * Math.sin(now * 5 - i * 0.7), a = Math.min(1, (age * 14 - i) / 3, (14 - age) / 3); if (a <= 0) continue;
      g.globalAlpha = a * (0.45 + 0.5 * pulse); g.shadowColor = "#8fd8ff"; g.shadowBlur = 18; Art.oval(g, p[i][0] * T + 32, p[i][1] * T + 32, 7 + pulse * 3, 5 + pulse * 2, "#c5ecff"); g.shadowBlur = 0; g.globalAlpha = 1;
    }
  },
  drawPlan(g, now) {                                       // what Python calculated for the caretaker
    const o = this.view.orders, h = this.him; if (!o || !o.behaviour) return;
    (o.explored || []).forEach(([x, y], i) => { g.fillStyle = `rgba(90,170,255,${0.34 - 0.2 * (i / o.explored.length)})`; g.fillRect(x * T + 3, y * T + 3, T - 6, T - 6); });
    const r = this.view.vision * (this.me.light ? 1 : 0.6) * T, a = (110 / 360) * Math.PI;
    if (h.mode !== "sleep") { g.beginPath(); g.moveTo(h.x * T, h.y * T); g.arc(h.x * T, h.y * T, r, h.facing - a, h.facing + a); g.closePath(); g.fillStyle = "rgba(255,120,90,.16)"; g.fill(); g.strokeStyle = "rgba(255,140,110,.6)"; g.lineWidth = 2; g.stroke(); }
    if (h.path.length) { const pts = [h.x * T, h.y * T]; h.path.forEach(([x, y]) => pts.push(x * T, y * T)); g.setLineDash([12, 9]); g.lineDashOffset = -now * 40; Art.line(g, pts, "#ffcf6b", 5); g.setLineDash([]); const e = h.path[h.path.length - 1]; g.strokeStyle = "#ffcf6b"; g.lineWidth = 4; g.beginPath(); g.arc(e[0] * T, e[1] * T, 13 + Math.sin(now * 6) * 3, 0, 7); g.stroke(); }
  },
  drawHud(near, now, W, H, size) {
    const m = this.me, v = this.view, h = this.him;
    UI.time(Math.max(0, v.limit - this.t - v.penalty)); UI.mind(this.vision, v.orders);
    $("stamina").firstElementChild.style.width = m.stamina * 100 + "%"; $("stamina").firstElementChild.style.background = m.tired ? "#a5283c" : "#9db4e0";
    const chase = h.mode === "chase" || h.mode === "drag_out", d = Math.hypot(m.x - h.x, m.y - h.y);
    $("danger").style.opacity = this.running && h.mode !== "sleep" ? Math.max(chase ? 0.55 + 0.25 * Math.sin(now * 7) : 0, d < 6 ? (1 - d / 6) * 0.55 : 0) : 0;
    let text = "";
    if (m.hidden) text = `<kbd>E</kbd> climb out`;
    else if (near) {
      const list = v.choices[near.id] || [], one = list.length === 1 && !["risky", "trap", "ending", "answer"].includes(list[0].type) ? list[0].label : near.name;
      text = `<kbd>E</kbd> ${near.hide ? "Hide: " + esc(near.name) : esc(list.length ? one : near.name)}`;
    }
    UI.html("prompt", this.running && !this.channel && !UI.choosing && !UI.puzzle ? text : "");
    $("channel").hidden = !this.channel;
    if (this.channel) { $("channel").firstElementChild.textContent = this.channel.c.label; $("channel").querySelector("b").style.width = Math.min(100, (this.channel.t / this.channel.c.hold) * 100) + "%"; }
    this.drawMap();
  },
  drawMap() {
    const c = $("map"), g = c.getContext("2d"), s = c.width / this.map.width, v = this.view;
    const known = new Set(v.visited); known.add(this.room);
    g.clearRect(0, 0, c.width, c.height);
    for (const r of this.map.rooms) {
      const on = known.has(r.id); g.fillStyle = on ? "#f3e8cb" : "#cbb88d"; g.strokeStyle = on ? "#33251a" : "#a68d61"; g.lineWidth = 1.4; g.beginPath(); g.rect(r.x * s, r.y * s, r.w * s, r.h * s); g.fill(); g.stroke();
      g.fillStyle = on ? "#33251a" : "#96804f"; g.font = "12px Alegreya, sans-serif"; g.textAlign = "center"; g.fillText(on ? (r.id === "music" ? "Music" : r.name.split(" ").pop()) : "?", (r.x + r.w / 2) * s, (r.y + r.h / 2) * s + 4);
    }
    for (const d of v.doors) if (d.open) { g.fillStyle = "#f3e8cb"; g.fillRect(d.x * s - 0.5, d.y * s - 0.5, d.w * s + 1, d.h * s + 1); }
    if (this.vision) Art.oval(g, this.him.x * s, this.him.y * s, 4, 4, "#1b1b22");
    Art.oval(g, this.me.x * s, this.me.y * s, 4, 4, "#a5283c");
  },

  start() {
    window.addEventListener("keydown", (e) => {
      if (e.target.tagName === "INPUT") { if (e.key === "Enter") $("go").click(); return; }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (UI.screen && UI.screen !== "pause") return;
      if (e.target.tagName === "BUTTON" && (e.code === "Enter" || e.code === "Space")) return;
      if (/^(Arrow|Space)/.test(e.code)) e.preventDefault();
      if (!e.repeat && this.key(e.code, e.key)) { e.preventDefault(); return; }
      if (this.running && !UI.puzzle) this.keys.add(e.code);
    });
    window.addEventListener("keyup", (e) => this.keys.delete(e.code));
    window.addEventListener("blur", () => this.stop("Click back when you are ready."));
    document.addEventListener("visibilitychange", () => document.hidden && this.stop());
    $("view").addEventListener("mousemove", (e) => { const r = e.target.getBoundingClientRect(), size = Math.max(42, Math.min(66, r.width / 16)); if (this.me) { this.aim = Math.atan2((e.clientY - r.top - r.height / 2) / size + this.cam.y - this.me.y, (e.clientX - r.left - r.width / 2) / size + this.cam.x - this.me.x); this.aimAt = performance.now(); } });
    document.querySelectorAll("#buttons button").forEach((b) => (b.onclick = () => { this.key(b.dataset.key); b.blur(); $("view").focus(); }));
    let height = 760;                                       // fit the browser window when we may ask
    try { height = Math.max(560, Math.min(900, window.parent.innerHeight - 135)); } catch (e) { /* other origin */ }
    Link.start((v, map, saves) => this.receive(v, map, saves), height);
    requestAnimationFrame((n) => this.frame(n));
  },
};
Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 800))]).then(() => Game.start());
