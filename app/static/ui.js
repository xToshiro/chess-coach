// Base comum da tela principal e da tela do convidado.
import { parseFen, pieceUrl } from "./board.js";

export const main = document.getElementById("main");
export const other = c => (c === "white" ? "black" : "white");
const FIGURES = "♔♕♖♗♘♚♛♜♝♞", FIGURE_NAMES = ["rei", "dama", "torre", "bispo", "cavalo"];
// Símbolo da peça na cor de quem jogou; esc() o troca pela imagem da peça.
export const fig = (san, color) => san.replace(/[KQRBN]/g, c => FIGURES["KQRBN".indexOf(c) + (color === "white" ? 0 : 5)]);
export const figs = (sans, color) => sans.map((san, i) => fig(san, i % 2 ? other(color) : color)).join(" ");
export const COLOR = { white: "brancas", black: "pretas" };
export const turnOf = fen => (fen.includes(" w ") ? "white" : "black");
export const num = v => String(v).replace(".", ",");
export const wait = ms => new Promise(r => setTimeout(r, ms));
export const prefs = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem("cc." + k)) ?? d; } catch { return d; } },
  set: (k, v) => localStorage.setItem("cc." + k, JSON.stringify(v)),
};

// Template que escapa tudo, menos o que já é HTML nosso.
class Safe { constructor(s) { this.s = s; } toString() { return this.s; } }
export const esc = v => v instanceof Safe ? v.s : Array.isArray(v) ? v.map(esc).join("") : v == null || v === false ? "" :
  String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`).replace(/[♔-♞]/g, c => {
    const i = FIGURES.indexOf(c);
    return i < 0 ? c : `<img class="fig" src="/pieces/${i < 5 ? "w" : "b"}${"KQRBN"[i % 5]}.svg" alt="${FIGURE_NAMES[i % 5]} ">`;
  });
export const h = (s, ...v) => new Safe(s.reduce((a, t, i) => a + esc(v[i - 1]) + t));
export const $ = (sel, root = main) => root.querySelector(sel);
export const put = (el, html) => { el.innerHTML = esc(html); };

let toastTimer;
export function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("on");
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
export function evalBar(el, score, orientation) {
  const cp = score?.cp_equiv ?? 20, pct = 100 / (1 + Math.exp(-.00368208 * cp));
  el.classList.toggle("flip", orientation === "black");
  const text = !score ? "" : score.type === "mate" ? score.display.replace(/^-/, "") : Math.abs(cp / 100).toFixed(1);
  put(el, h`<div style="height:${Math.max(3, Math.min(97, pct))}%"></div><span class="${cp >= 0 ? "w" : "b"}">${text}</span>`);
}
