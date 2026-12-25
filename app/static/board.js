// Tabuleiro: arrastar, clicar, animar, setas, desenhos do usuário e promoção.
import { tr } from "./i18n.js";

const FILES = "abcdefgh";

export function parseFen(fen) {
  const map = {};
  fen.split(" ")[0].split("/").forEach((row, r) => {
    let f = 0;
    for (const ch of row) {
      if (ch >= "1" && ch <= "8") f += +ch;
      else map[FILES[f++] + (8 - r)] = (ch === ch.toUpperCase() ? "w" : "b") + ch.toUpperCase();
    }
  });
  return map;
}

export const pieceUrl = code => `/pieces/${code}.svg`;

export class Board {
  constructor(el, onMove) {
    this.el = el;
    this.onMove = onMove;
    this.pieces = {}; // casa -> {code, img}
    this.pos = { legal: {}, orientation: "white" };
    this.selected = null;
    this.drawn = new Set(); // desenhos do usuário
    this.marks = document.createElement("div");
    this.svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    this.svg.setAttribute("viewBox", "0 0 8 8");
    el.append(this.marks, this.svg);
    el.addEventListener("pointerdown", e => this.down(e));
    el.addEventListener("pointermove", e => this.moveDrag(e));
    el.addEventListener("pointerup", e => this.up(e));
    el.addEventListener("pointercancel", () => this.cancel());
    el.addEventListener("contextmenu", e => e.preventDefault());
  }

  xy(sq) {
    const f = FILES.indexOf(sq[0]), r = +sq[1] - 1;
    return this.pos.orientation === "white" ? [f, 7 - r] : [7 - f, r];
  }

  squareAt(e) {
    const b = this.el.getBoundingClientRect();
    const x = Math.floor((e.clientX - b.left) / b.width * 8), y = Math.floor((e.clientY - b.top) / b.height * 8);
    if (x < 0 || y < 0 || x > 7 || y > 7) return null;
    return this.pos.orientation === "white" ? FILES[x] + (8 - y) : FILES[7 - x] + (y + 1);
  }

  place(img, sq) {
    const [x, y] = this.xy(sq);
    img.style.transform = `translate(${x * 100}%, ${y * 100}%)`;
  }

  // pos: {fen, legal, orientation, last, check, arrows, hint, tag}
  set(pos) {
    const flipped = pos.orientation !== this.pos.orientation;
    if (pos.fen !== this.pos.fen) { this.drawn.clear(); this.pen = null; }
    this.pos = { legal: {}, arrows: [], ...pos };
    this.selected = null;
    this.closePromo();
    this.drag = null;
    const want = parseFen(pos.fen), next = {}, spare = [];
    for (const [sq, p] of Object.entries(this.pieces)) {
      if (want[sq] === p.code) next[sq] = p;
      else spare.push([sq, p]);
    }
    for (const [sq, code] of Object.entries(want)) {
      if (next[sq]) continue;
      // Reaproveita a peça igual mais próxima, para animar o deslocamento.
      let best = -1, dist = 99;
      spare.forEach(([from, p], i) => {
        const d = Math.hypot(from.charCodeAt(0) - sq.charCodeAt(0), from[1] - sq[1]);
        if (p.code === code && d < dist) { best = i; dist = d; }
      });
      if (best >= 0) next[sq] = spare.splice(best, 1)[0][1];
      else {
        const img = document.createElement("img");
        img.className = "pc"; img.src = pieceUrl(code); img.alt = ""; img.draggable = false;
        this.el.insertBefore(img, this.svg);
        next[sq] = { code, img };
      }
    }
    spare.forEach(([, p]) => p.img.remove());
    this.pieces = next;
    for (const [sq, p] of Object.entries(next)) {
      p.img.classList.remove("drag");
      if (flipped) { p.img.style.transition = "none"; requestAnimationFrame(() => (p.img.style.transition = "")); }
      p.img.style.opacity = "";
      this.place(p.img, sq);
    }
    this.el.classList.toggle("nomove", !Object.keys(this.pos.legal).length);
    this.el.setAttribute("aria-label", tr("Tabuleiro.") + " " + (pos.label || ""));
    this.drawMarks();
    this.drawArrows();
  }

  mark(sq, cls) {
    const d = document.createElement("div"), [x, y] = this.xy(sq);
    d.className = "sq " + cls;
    d.style.left = x * 12.5 + "%"; d.style.top = y * 12.5 + "%";
    this.marks.append(d);
    return d;
  }

  drawMarks() {
    const p = this.pos;
    this.marks.replaceChildren();
    if (p.last) { this.mark(p.last.slice(0, 2), "hl"); this.mark(p.last.slice(2, 4), "hl"); }
    if (p.check) this.mark(p.check, "chk");
    if (p.hint) this.mark(p.hint, "hintsq");
    if (this.selected) {
      this.mark(this.selected, "sel");
      const seen = new Set();
      for (const m of p.legal[this.selected] || []) {
        if (!seen.has(m.to)) this.mark(m.to, this.pieces[m.to] ? "ring" : "dot");
        seen.add(m.to);
      }
    }
    for (let i = 0; i < 8; i++) {
      const white = p.orientation === "white";
      for (const [text, x, y, css] of [
        [white ? 8 - i : i + 1, 0, i, "top:0;left:0"],
        [white ? FILES[i] : FILES[7 - i], i, 7, "bottom:0;right:0"],
      ]) {
        const box = document.createElement("div"), c = document.createElement("span");
        box.className = "sq"; box.style.left = x * 12.5 + "%"; box.style.top = y * 12.5 + "%";
        c.className = "coord"; c.textContent = text;
        c.style.cssText = css + ";color:" + ((x + y) % 2 ? "#fff" : "var(--coord)");
        box.append(c); this.marks.append(box);
      }
    }
    this.tagEl?.remove();
    this.tagEl = null;
    if (p.tag) {
      const t = document.createElement("span"), [x, y] = this.xy(p.tag.sq);
      t.className = "tag " + p.tag.code; t.textContent = p.tag.icon;
      t.style.left = Math.min(x * 12.5, 85) + "%"; t.style.top = Math.max(y * 12.5, 2) + "%";
      this.el.append(t); this.tagEl = t;
    }
  }

  drawArrows() {
    this.svg.replaceChildren();
    for (const { uci, kind = "best" } of this.pos.arrows || []) this.arrow(uci, kind);
    // Os desenhos do usuário ficam por cima. "e2e4" é uma seta; "e4e4", um círculo na casa.
    for (const uci of this.drawn) this.arrow(uci, "user");
    if (this.pen?.to && !this.drawn.has(this.pen.from + this.pen.to)) this.arrow(this.pen.from + this.pen.to, "user", .5);
  }

  arrow(uci, kind, opacity = .88) {
    const from = uci.slice(0, 2), to = uci.slice(2, 4);
    const [x1, y1] = this.xy(from).map(v => v + .5), [x2, y2] = this.xy(to).map(v => v + .5);
    const g = document.createElementNS(this.svg.namespaceURI, "path");
    if (from === to) {
      g.setAttribute("d", `M${x1 - .44} ${y1}a.44 .44 0 1 0 .88 0a.44 .44 0 1 0-.88 0Zm.08 0a.36 .36 0 1 1 .72 0a.36 .36 0 1 1-.72 0Z`);
    } else {
      const dx = x2 - x1, dy = y2 - y1;
      if (kind === "user" && Math.abs(dx * dy) === 2) {
        // Lance de cavalo: um L, primeiro as duas casas e depois a do lado.
        const tall = Math.abs(dy) === 2, side = Math.sign(tall ? dx * dy : -dx * dy);
        g.setAttribute("d", "M.3-.09H1.91V-.6H1.76L2-.97 2.24-.6H2.09V.09H.3Z");
        const angle = Math.atan2(tall ? dy : 0, tall ? 0 : dx) * 180 / Math.PI;
        g.setAttribute("transform", `translate(${x1} ${y1}) rotate(${angle}) scale(1 ${side})`);
      } else {
        const len = Math.hypot(dx, dy);
        g.setAttribute("d", `M.3-.09H${len - .4}V-.24L${len - .03} 0 ${len - .4}.24V.09H.3Z`);
        g.setAttribute("transform", `translate(${x1} ${y1}) rotate(${Math.atan2(dy, dx) * 180 / Math.PI})`);
      }
    }
    // O contorno branco separa a seta das casas em qualquer cor de tabuleiro.
    g.setAttribute("style", `fill:var(--arrow-${kind});stroke:#fff;stroke-width:.035;opacity:${opacity}`);
    this.svg.append(g);
  }

  // Botão direito: arrastar desenha ou apaga uma seta; clicar marca ou desmarca a casa.
  penDown(e) {
    const from = this.squareAt(e);
    if (!from || this.drag) return;
    this.pen = { from, to: from };
    this.el.setPointerCapture(e.pointerId);
    this.drawArrows();
  }

  penUp(e) {
    const { from } = this.pen, to = this.squareAt(e);
    this.pen = null;
    if (to && !this.drawn.delete(from + to)) this.drawn.add(from + to);
    this.drawArrows();
  }

  clearDrawn() {
    if (!this.drawn.size) return;
    this.drawn.clear();
    this.drawArrows();
  }

  down(e) {
    if (e.target.closest(".promo")) return;
    if (e.button === 2) return this.penDown(e);
    if (e.button) return;
    this.clearDrawn();
    this.closePromo();
    const sq = this.squareAt(e);
    if (!sq) return;
    if (this.selected && this.selected !== sq && this.tryMove(this.selected, sq)) return;
    if (!this.pos.legal[sq]) { this.selected = null; return this.drawMarks(); }
    this.wasSelected = this.selected === sq;
    this.selected = sq;
    this.drawMarks();
    this.drag = { sq, img: this.pieces[sq].img, x: e.clientX, y: e.clientY, on: false };
    this.el.setPointerCapture(e.pointerId);
  }

  moveDrag(e) {
    if (this.pen) {
      const to = this.squareAt(e);
      if (to !== this.pen.to) { this.pen.to = to; this.drawArrows(); }
      return;
    }
    const d = this.drag;
    if (!d) return;
    if (!d.on && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4) return;
    d.on = true;
    const b = this.el.getBoundingClientRect(), s = b.width / 8;
    d.img.classList.add("drag");
    d.img.style.transform = `translate(${e.clientX - b.left - s / 2}px, ${e.clientY - b.top - s / 2}px)`;
    const over = this.squareAt(e);
    if (over !== d.over) {
      d.over = over;
      this.overEl?.remove();
      if (over) this.overEl = this.mark(over, "over");
    }
  }

  up(e) {
    if (this.pen) return this.penUp(e);
    const d = this.drag;
    if (!d) return;
    this.drag = null;
    this.overEl?.remove();
    d.img.classList.remove("drag");
    if (d.on) {
      const to = this.squareAt(e);
      if (to && to !== d.sq && this.tryMove(d.sq, to)) return;
      this.place(d.img, d.sq);
    } else if (this.wasSelected) {
      this.selected = null;
      this.drawMarks();
    }
  }

  cancel() {
    this.pen = null;
    if (this.drag) this.place(this.drag.img, this.drag.sq);
    this.drag?.img.classList.remove("drag");
    this.drag = null;
  }

  tryMove(from, to) {
    const options = (this.pos.legal[from] || []).filter(m => m.to === to);
    if (!options.length) return false;
    if (options.length > 1) this.openPromo(from, to, options);
    else this.commit(from, to, options[0].uci);
    return true;
  }

  commit(from, to, uci) {
    this.pos.legal = {}; // evita lance duplo enquanto o servidor responde
    this.selected = null;
    this.place(this.pieces[from].img, to);
    if (this.pieces[to]) this.pieces[to].img.style.opacity = 0;
    this.drawMarks();
    this.onMove(uci);
  }

  // Desfaz o movimento visual de um lance recusado.
  restore(pos) {
    Object.values(this.pieces).forEach(p => (p.img.style.opacity = ""));
    this.set(pos || this.pos);
  }

  openPromo(from, to, options) {
    this.place(this.pieces[from].img, to);
    const box = document.createElement("div"), [x, y] = this.xy(to), color = this.pieces[from].code[0];
    box.className = "promo";
    box.style.left = x * 12.5 + "%";
    box.style[y === 0 ? "top" : "bottom"] = 0;
    const names = { q: "dama", n: "cavalo", r: "torre", b: "bispo" };
    for (const k of "qnrb") {
      const m = options.find(o => o.promotion === k);
      const b = document.createElement("button"), i = document.createElement("img");
      i.src = pieceUrl(color + k.toUpperCase()); i.alt = names[k];
      b.append(i);
      b.onclick = () => { this.closePromo(true); this.commit(from, to, m.uci); };
      box.append(b);
    }
    this.el.append(box);
    this.promo = { box, from };
  }

  closePromo(keep) {
    if (!this.promo) return;
    this.promo.box.remove();
    if (!keep && this.pieces[this.promo.from]) this.place(this.pieces[this.promo.from].img, this.promo.from);
    this.promo = null;
  }
}
