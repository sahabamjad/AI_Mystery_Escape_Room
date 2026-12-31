/* ui.js - everything that is text or buttons: status, notebook, choices,
   puzzles, title and end screens. It only shows what Python sends. */
"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const clockText = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

const UI = {
  shown: {}, puzzle: null, level: 2, saves: [],

  html(id, text) { if (this.shown[id] !== text) { this.shown[id] = text; $(id).innerHTML = text; return true; } return false; },

  /* ------------------------------------------------------------- status */
  update(v) {
    let c = "";
    for (let i = 0; i < v.strike_limit; i++) c += Art.candleIcon(i < v.strike_limit - v.strikes);
    this.html("candles", c);
    this.html("objectives", v.objectives.map((o) => `<li>${esc(o)}</li>`).join(""));
    this.html("bottles", v.bottles ? `<kbd>Q</kbd> throw bottle, ${v.bottles} left` : "no bottles");
    this.list("inventory", v.inventory, (i) => `<div>${Art.icon(i.icon)}<b>${esc(i.name)}</b><small>${esc(i.text)}</small></div>`, "Your pockets are empty.");
    this.list("clues", v.clues, (i) => `<p>${esc(i.text)}</p>`, "Nothing written yet.");
  },
  list(id, items, draw, empty) {
    const before = this.shown[id + "n"] || 0;
    const changed = this.html(id, items.length ? items.map(draw).join("") : `<div class="none">${empty}</div>`);
    if (changed && items.length > before && before + 1 >= items.length) [...$(id).children].forEach((e) => e.classList.add("new"));
    this.shown[id + "n"] = items.length;
  },
  time(left) { this.html("time", clockText(left)); $("clock").classList.toggle("late", left < 90); },
  say(text, kind) {
    const p = document.createElement("p"); p.className = kind || "info"; p.textContent = text;
    $("story").append(p);
    while ($("story").children.length > 4) $("story").firstChild.remove();
    setTimeout(() => p.classList.add("old"), 4500 + text.length * 45);
    setTimeout(() => p.remove(), 6000 + text.length * 45);
  },
  roomName(name) { $("roomname").textContent = name; $("roomname").classList.add("on"); clearTimeout(this.rt); this.rt = setTimeout(() => $("roomname").classList.remove("on"), 2200); },
  mind(on, o) {
    $("mind").hidden = !on;
    if (!on || !o || !o.behaviour) return;
    const say = { sleep: "Not awake yet", patrol: "PATROL", chase: "CHASE", inspect: "INSPECT", search: "SEARCH", investigate: "INVESTIGATE", drag_out: "OPEN HIDING PLACE" }[o.behaviour];
    this.html("mind", `<h3>The caretaker's mind</h3>
      <ol>${o.trail.map(([q, a]) => `<li>${esc(q)} <b class="${a ? "y" : "n"}">${a ? "yes" : "no"}</b></li>`).join("")}</ol>
      <div class="do">${say}</div><div>${esc(o.reason || "")}</div>
      <small>Certainty ${Math.round(o.suspicion * 100)}%. Path: A* opened ${o.astar} tiles in ${o.ms} ms, BFS needed ${o.bfs}.</small>`);
  },

  /* ------------------------------------------------------------ choices */
  openChoices(obj, choices, pick) {
    const box = $("choices");
    box.innerHTML = `<h3>${esc(obj.name)}</h3><p>${esc(obj.story)}</p>` + choices.map((c, i) =>
      `<button data-i="${i}" class="${c.type === "risky" || c.type === "trap" ? "risky" : ""}" ${c.open ? "" : "disabled"}><kbd>${i + 1}</kbd><span>${esc(c.label)}${c.open ? "" : `<small>${esc(c.reason)}</small>`}</span></button>`).join("");
    box.hidden = false;
    box.querySelectorAll("button").forEach((b) => (b.onclick = () => pick(choices[+b.dataset.i])));
  },
  closeChoices() { $("choices").hidden = true; },
  get choosing() { return !$("choices").hidden; },

  /* ------------------------------------------------------------ puzzles */
  syncPuzzle(p) {
    if (!p) { this.puzzle = null; $("puzzle").hidden = true; return; }
    const key = p.kind + p.title;
    if (this.puzzle && this.puzzle.key === key) {
      if (p.wrong > this.puzzle.wrong) {
        this.puzzle.wrong = p.wrong; $("puzzle").classList.remove("shake"); void $("puzzle").offsetWidth; $("puzzle").classList.add("shake");
        if (p.kind === "melody") { this.puzzle.played = []; this.dots(); }
      }
      return;
    }
    this.puzzle = { key, kind: p.kind, wrong: p.wrong, data: p };
    const box = $("puzzle"); box.hidden = false; box.className = "";
    box.innerHTML = `<h3>${esc(p.title)}</h3><p>${esc(p.intro)}</p><div class="play"></div><div class="msg"></div><div class="row"></div>`;
    this[p.kind](box.querySelector(".play"), p);
    const row = box.querySelector(".row");
    if (p.kind !== "melody") this.button(row, { number: "Pull the handle", code: "Try the code", fuse: "Throw the main switch" }[p.kind], () => this.submit(), "go");
    else this.button(row, "Listen again", () => this.listen());
    this.button(row, "Hint (H)", () => Game.key("KeyH")); this.button(row, "Step away (Esc)", () => Game.key("Escape"));
  },
  button(row, text, fn, cls) { const b = document.createElement("button"); b.textContent = text; b.className = cls || ""; b.onclick = fn; row.append(b); },
  message(text) { const m = $("puzzle").querySelector(".msg"); if (m) m.textContent = text; },
  submit() {
    const z = this.puzzle; if (!z) return;
    let value;
    if (z.kind === "fuse") value = [...z.on].sort((a, b) => a - b).join(",");
    else if (z.kind === "melody") value = z.played.join(",");
    else value = z.digits.join("");
    if (z.kind === "fuse" && !value) return this.message("Flip at least one switch first.");
    Sound.play("click"); Game.event({ type: "puzzle", value });
  },
  number(el, p) { el.innerHTML = `<div class="plates">${p.terms.map((t) => `<span>${t}</span>`).join("")}<span class="q">?</span></div>`; this.wheels(el, 3); },
  code(el) { el.innerHTML = `<div class="lamp"></div>`; this.wheels(el, 3); },
  wheels(el, n) {
    const z = this.puzzle; z.digits = Array(n).fill(0); z.at = 0;
    const box = document.createElement("div"); box.className = "wheels"; el.append(box);
    z.draw = () => box.querySelectorAll(".wheel").forEach((w, i) => { w.querySelector("div").textContent = z.digits[i]; w.classList.toggle("on", i === z.at); });
    z.turn = (i, d) => { z.at = i; z.digits[i] = (z.digits[i] + d + 10) % 10; Sound.play("click"); z.draw(); };
    for (let i = 0; i < n; i++) {
      const w = document.createElement("div"); w.className = "wheel";
      w.innerHTML = `<button aria-label="Wheel ${i + 1} up">▲</button><div>0</div><button aria-label="Wheel ${i + 1} down">▼</button>`;
      const [up, down] = w.querySelectorAll("button"); up.onclick = () => z.turn(i, 1); down.onclick = () => z.turn(i, -1);
      w.querySelector("div").onclick = () => { z.at = i; z.draw(); };
      w.onwheel = (e) => { e.preventDefault(); z.turn(i, e.deltaY < 0 ? 1 : -1); };
      box.append(w);
    }
    z.draw();
  },
  fuse(el, p) {
    const z = this.puzzle; z.on = new Set();
    el.innerHTML = `<svg class="gauge" viewBox="0 0 260 158"></svg><div class="fuses">${p.values.map((v, i) => `<button data-i="${i}" aria-pressed="false">${v}</button>`).join("")}</div>`;
    const max = p.values.reduce((a, b) => a + b, 0), angle = (v) => Math.PI * (1 - v / max);
    const draw = () => {
      const sum = [...z.on].reduce((a, i) => a + p.values[i], 0), at = (v, r) => `${130 + Math.cos(angle(v)) * r} ${112 - Math.sin(angle(v)) * r}`;
      let ticks = ""; for (let i = 0; i <= 12; i++) ticks += `<path d="M${at((max * i) / 12, 86)}L${at((max * i) / 12, 94)}" stroke="#7d6143" stroke-width="2"/>`;
      el.querySelector("svg").innerHTML = `<path d="M${at(0, 98)}A98 98 0 0 1 ${at(max, 98)}" fill="#f0e4c6" stroke="#6b5239" stroke-width="3"/>${ticks}
        <path d="M${at(p.target, 70)}L${at(p.target, 98)}" stroke="#2f8f63" stroke-width="7"/><path d="M130 112L${at(sum, 82)}" stroke="#a5283c" stroke-width="4" stroke-linecap="round"/><circle cx="130" cy="112" r="8" fill="#2c2119"/>
        <text x="130" y="150" text-anchor="middle" font-family="FellSC" font-size="26" fill="#ffbd66">${sum} of ${p.target}</text>`;
      el.querySelectorAll("button").forEach((b, i) => { b.classList.toggle("on", z.on.has(i)); b.setAttribute("aria-pressed", z.on.has(i)); });
    };
    z.flip = (i) => { if (i >= p.values.length) return; z.on.has(i) ? z.on.delete(i) : z.on.add(i); Sound.play("click"); draw(); };
    el.querySelectorAll("button").forEach((b) => (b.onclick = () => z.flip(+b.dataset.i)));
    draw();
  },
  melody(el, p) {
    const z = this.puzzle; z.played = [];
    el.innerHTML = `<div class="dots">${p.notes.map(() => "<i></i>").join("")}</div><div class="keys">${[..."CDEFGAB"].map((n, i) => `<button data-i="${i}">${n}<br>${i + 1}</button>`).join("")}</div>`;
    z.press = (i) => {
      if (z.busy || z.played.length >= p.notes.length) return;
      Sound.note(i); this.light(i); z.played.push(i); this.dots();
      if (z.played.length === p.notes.length) setTimeout(() => this.puzzle === z && this.submit(), 350);
    };
    el.querySelectorAll("button").forEach((b) => (b.onclick = () => z.press(+b.dataset.i)));
    setTimeout(() => this.puzzle === z && this.listen(), 500);
  },
  dots() { $("puzzle").querySelectorAll(".dots i").forEach((d, i) => d.classList.toggle("f", i < this.puzzle.played.length)); },
  light(i) { const b = $("puzzle").querySelectorAll(".keys button")[i]; if (b) { b.classList.add("lit"); setTimeout(() => b.classList.remove("lit"), 280); } },
  listen() {
    const z = this.puzzle; if (!z || z.kind !== "melody" || z.busy) return;
    z.busy = true; z.played = []; this.dots();
    z.data.notes.forEach((n, i) => setTimeout(() => { if (this.puzzle === z) { Sound.note(n); this.light(n); } }, i * 480));
    setTimeout(() => (z.busy = false), z.data.notes.length * 480);
  },
  puzzleKey(code, key) {
    const z = this.puzzle;
    if (code === "Enter" && z.kind !== "melody") this.submit();
    else if (z.kind === "melody") { if (key >= "1" && key <= "7") z.press(+key - 1); }
    else if (z.kind === "fuse") { if (key >= "1" && key <= "9") z.flip(+key - 1); }
    else if (key >= "0" && key <= "9") { z.digits[z.at] = +key; z.at = Math.min(z.digits.length - 1, z.at + 1); Sound.play("click"); z.draw(); }
    else if (code === "ArrowLeft") { z.at = Math.max(0, z.at - 1); z.draw(); }
    else if (code === "ArrowRight") { z.at = Math.min(z.digits.length - 1, z.at + 1); z.draw(); }
    else if (code === "ArrowUp") z.turn(z.at, 1);
    else if (code === "ArrowDown") z.turn(z.at, -1);
    else return false;
    return true;
  },

  /* ------------------------------------------------------------ screens */
  hideScreen() { $("screen").classList.remove("on"); $("screen").innerHTML = ""; this.screen = ""; },
  show(name, html) { this.screen = name; $("screen").innerHTML = `<div class="card">${html}</div>`; $("screen").classList.add("on"); },
  on(id, fn) { const e = $(id); if (e) e.onclick = fn; },
  help: `<div class="help"><kbd>W A S D</kbd><span>walk (or arrow keys)</span><kbd>E</kbd><span>use, search, hide</span>
    <kbd>Shift</kbd><span>run, but he hears it</span><kbd>Q</kbd><span>throw a bottle to distract him</span>
    <kbd>C</kbd><span>creep in silence</span><kbd>H</kbd><span>hint (costs time)</span>
    <kbd>F</kbd><span>candle on or off</span><kbd>V</kbd><span>see how the AI thinks</span></div>`,
  newGame() {
    const raw = $("seed").value.trim();
    if (raw && !/^\d{1,6}$/.test(raw)) { $("seedmsg").textContent = "The mansion number is a whole number from 0 to 999999."; return; }
    Sound.start(); Game.begin({ type: "new", level: this.level, seed: raw === "" ? null : +raw });
  },
  levels() {
    return `<div class="opts">${["Easy", "Normal", "Hard"].map((n, i) => `<button class="lv ${i + 1 === this.level ? "on" : ""}" data-l="${i + 1}">${n}</button>`).join("")}
      <input id="seed" inputmode="numeric" maxlength="6" placeholder="Mansion no. (any)" aria-label="Mansion number, optional"></div><div id="seedmsg" style="color:#ffb3a3"></div>`;
  },
  bindLevels() { document.querySelectorAll(".lv").forEach((b) => (b.onclick = () => { this.level = +b.dataset.l; document.querySelectorAll(".lv").forEach((x) => x.classList.toggle("on", x === b)); })); },
  saveList() { return this.saves.length ? `<div class="opts">${this.saves.slice(0, 3).map((s) => `<button class="ld" data-n="${esc(s[0])}">Continue: ${esc(s[0])}</button>`).join("")}</div>` : ""; },
  bindSaves() { document.querySelectorAll(".ld").forEach((b) => (b.onclick = () => { Sound.start(); Game.begin({ type: "load", name: b.dataset.n }); })); },
  title() {
    this.show("title", `<h1>AI Mystery<br>Escape Room</h1><p class="lead">You are locked in Ravenmoor. The caretaker is awake, and he hunts by sight and sound.</p>
      ${this.levels()}<div class="opts"><button id="go" class="go">Begin the night</button></div>${this.saveList()}${this.help}
      <p class="rules">Search the furniture, solve what is locked, and get out before dawn. There are four ways to escape. Every night the clues are somewhere else.</p>`);
    this.bindLevels(); this.bindSaves(); this.on("go", () => this.newGame());
  },
  pause(note) {
    this.show("pause", `<h1>Paused</h1><p class="lead">${esc(note || "The house waits.")}</p>
      <div class="opts"><button id="go" class="go">Back to the game</button></div>
      <div class="opts"><button id="save">Save game</button><button id="mute">Sound: ${Sound.muted ? "off" : "on"}</button><button id="full">Full screen</button><button id="quit">New night</button></div>${this.help}`);
    this.on("go", () => Game.resume());
    this.on("save", () => { Game.event({ type: "save" }); $("save").textContent = "Saved"; });
    this.on("mute", () => { Sound.mute(!Sound.muted); $("mute").textContent = "Sound: " + (Sound.muted ? "off" : "on"); });
    this.on("full", () => { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen && document.documentElement.requestFullscreen(); });
    this.on("quit", () => this.title());
  },
  ending(e) {
    const n = (v, one, many) => `<div><b>${v}</b>${v === 1 ? one : many}</div>`;
    this.show("ending", `<h1 class="${e.win ? "" : "lose"}">${esc(e.title)}</h1><p class="lead">${esc(e.text)}</p>
      <div class="facts"><div><b>${e.score}</b>score</div><div><b>${clockText(e.time)}</b>in the house</div>${n(e.seen, "time spotted", "times spotted")}${n(e.caught, "time caught", "times caught")}${n(e.hints, "hint", "hints")}<div><b>${e.rooms}/${e.all_rooms}</b>rooms</div></div>
      ${this.levels()}<div class="opts"><button id="go" class="go">Play another night</button></div>
      <p class="rules">The Night Report tab above the game shows every move you made.</p>`);
    this.bindLevels(); this.on("go", () => this.newGame());
  },
};
