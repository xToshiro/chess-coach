// Base comum da tela principal e da tela do convidado.
import { num, phrase, tr } from "./i18n.js";
import { parseFen, pieceUrl } from "./board.js";

export const main = document.getElementById("main");
export const other = c => (c === "white" ? "black" : "white");
const FIGURES = "♔♕♖♗♘♚♛♜♝♞", FIGURE_NAMES = ["rei", "dama", "torre", "bispo", "cavalo"];
// Símbolo da peça na cor de quem jogou; esc() o troca pela imagem da peça.
export const fig = (san, color) => san.replace(/[KQRBN]/g, c => FIGURES["KQRBN".indexOf(c) + (color === "white" ? 0 : 5)]);
export const figs = (sans, color) => sans.map((san, i) => fig(san, i % 2 ? other(color) : color)).join(" ");
export const COLOR = { white: "brancas", black: "pretas" };
export const turnOf = fen => (fen.includes(" w ") ? "white" : "black");
export const wait = ms => new Promise(r => setTimeout(r, ms));
export const prefs = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem("cc." + k)) ?? d; } catch { return d; } },
  set: (k, v) => localStorage.setItem("cc." + k, JSON.stringify(v)),
};

// Template que escapa tudo, menos o que já é HTML nosso.
class Safe { constructor(s) { this.s = s; } toString() { return this.s; } }
// Valores que são texto passam pela tradução; asIs() e atributos comuns, como value e href, não.
export const esc = (v, translate = true) => v instanceof Safe ? v.s : Array.isArray(v) ? v.map(x => esc(x, translate)).join("") : v == null || v === false ? "" :
  String(translate ? tr(v) : v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`).replace(/[♔-♞]/g, c => {
    const i = FIGURES.indexOf(c);
    return i < 0 ? c : `<img class="fig" src="/pieces/${i < 5 ? "w" : "b"}${"KQRBN"[i % 5]}.svg" alt="${tr(FIGURE_NAMES[i % 5] + (i < 5 ? " das brancas" : " das pretas"))} ">`;
  });
export const asIs = v => new Safe(esc(v, false));

// Cada template é lido uma vez: o texto entre as tags e os atributos que alguém lê são traduzidos
// inteiros, com as lacunas numeradas, para cada idioma poder mudar a ordem das palavras.
const templates = new WeakMap();
const READ = /((?:aria-label|title|placeholder|alt)=")([^"]*)"/g;
function compile(s) {
  const mark = i => `\u0001${i}\u0002`, parts = [];
  const push = (text, translate) => text.split(/\u0001(\d+)\u0002/).forEach((p, k) => parts.push(k % 2 ? { i: +p, translate } : p));
  const read = text => { // {0} do trecho -> lacuna do template
    const own = [], out = phrase(text.replace(/\u0001(\d+)\u0002/g, (_, i) => `{${own.push(+i) - 1}}`));
    return out.replace(/\{(\d+)\}/g, (_, k) => mark(own[k]));
  };
  for (const piece of s.reduce((a, t, i) => a + mark(i - 1) + t).split(/(<[^>]*>?)/)) {
    if (piece[0] !== "<") { push(read(piece), true); continue; }
    piece.split(READ).forEach((p, k) => (k % 3 === 2 ? (push(read(p), true), parts.push('"')) : push(p, false)));
  }
  return parts;
}
export function h(s, ...v) {
  if (!templates.has(s)) templates.set(s, compile(s));
  return new Safe(templates.get(s).map(p => (typeof p === "string" ? p : esc(v[p.i], p.translate))).join(""));
}
export const $ = (sel, root = main) => root.querySelector(sel);
export const put = (el, html) => { el.innerHTML = esc(html); };

let toastTimer;
export function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = tr(msg); t.classList.add("on");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 3500);
}

// --- Sons -----------------------------------------------------------------------
const soundBox = document.getElementById("sound");
soundBox.checked = prefs.get("sound", true);
soundBox.onchange = () => prefs.set("sound", soundBox.checked);
let audio;
export function sound(kind) {
  if (!soundBox.checked) return;
  audio ||= new AudioContext();
  const tones = { move: [[210, 0]], capture: [[150, 0], [110, .03]], check: [[420, 0], [560, .07]], good: [[520, 0], [780, .09]], bad: [[190, 0], [140, .1]] }[kind];
  for (const [f, at] of tones) {
    const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + at;
    o.type = "triangle"; o.frequency.value = f;
    g.gain.setValueAtTime(.22, t); g.gain.exponentialRampToValueAtTime(.001, t + .11);
    o.connect(g).connect(audio.destination); o.start(t); o.stop(t + .12);
  }
}
export const moveSound = san => sound(/[+#]/.test(san) ? "check" : san.includes("x") ? "capture" : "move");

// --- Partida ----------------------------------------------------------------------
// Peças capturadas por `color` e vantagem de material, lidas da posição.
export function material(fen, color) {
  const full = { P: 8, N: 2, B: 2, R: 2, Q: 1 }, val = { P: 1, N: 3, B: 3, R: 5, Q: 9 };
  const count = { w: {}, b: {} }, me = color[0], them = me === "w" ? "b" : "w";
  for (const c of Object.values(parseFen(fen))) count[c[0]][c[1]] = (count[c[0]][c[1]] || 0) + 1;
  const sum = c => Object.entries(val).reduce((a, [p, v]) => a + v * (count[c][p] || 0), 0), taken = [];
  for (const p of "PNBRQ") for (let i = count[them][p] || 0; i < full[p]; i++) taken.push(h`<img src="${pieceUrl(them + p)}" alt="">`);
  return { taken, diff: sum(me) - sum(them) };
}
// Relógio: o servidor manda o tempo restante e a tela só conta a diferença.
export const clockTag = (clock, color) => (clock ? h`<span class="clock" data-clock="${color}" role="timer"></span>` : "");
export function tickClocks(clock) {
  if (!clock) return false;
  clock.got ??= performance.now();
  for (const el of main.querySelectorAll("[data-clock]")) {
    const color = el.dataset.clock, on = clock.running === color;
    const s = Math.max(0, clock[color] - (on ? (performance.now() - clock.got) / 1000 : 0));
    const m = Math.floor(s / 60), hour = Math.floor(m / 60), pad = v => String(v).padStart(2, "0");
    el.textContent = hour ? `${hour}:${pad(m % 60)}:${pad(Math.floor(s % 60))}` : s < 20 ? `0:${s < 10 ? "0" : ""}${num((Math.floor(s * 10) / 10).toFixed(1))}` : `${m}:${pad(Math.floor(s % 60))}`;
    el.classList.toggle("on", on); el.classList.toggle("low", s < 20);
    if (on && s <= 0) return true;
  }
  return false;
}
export function evalBar(el, score, orientation) {
  const cp = score?.cp_equiv ?? 20, pct = 100 / (1 + Math.exp(-.00368208 * cp));
  el.classList.toggle("flip", orientation === "black");
  const text = !score ? "" : score.type === "mate" ? score.display.replace(/^-/, "") : Math.abs(cp / 100).toFixed(1);
  put(el, h`<div style="height:${Math.max(3, Math.min(97, pct))}%"></div><span class="${cp >= 0 ? "w" : "b"}">${text}</span>`);
}
