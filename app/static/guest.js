// Tela de quem foi convidado para uma partida na rede local.
import { LANGS, lang, list, setLang, tr, tx } from "./i18n.js";
import { Board, parseFen, pieceUrl } from "./board.js";
import { $, asIs, clockTag, COLOR, evalBar, fig, h, main, material, moveSound, other, prefs, put, sound, tickClocks, toast, wait } from "./ui.js";

const dialog = document.getElementById("dialog");
let token = prefs.get("guest", ""), game = null;

async function api(path, body) {
  const headers = { "X-Guest": token };
  if (body) headers["Content-Type"] = "application/json";
  let res;
  try { res = await fetch("/api" + path, { method: body ? "POST" : "GET", headers, body: body && JSON.stringify(body) }); }
  catch { throw Object.assign(new Error("Sem conexão com o computador do seu amigo. Tentando de novo..."), { code: 0 }); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : "Algo deu errado. Tente de novo."), { code: res.status });
  return data;
}

function joinPage(message = "") {
  game = null;
  put(main, h`<form class="page" style="max-width:460px"><header><h1>Entrar na partida</h1><p class="muted">Seu amigo convidou você para jogar xadrez.</p></header>
    ${message ? h`<p class="empty" role="alert">${message}</p>` : ""}
    <label>Seu nome<input type="text" name="name" maxlength="24" value="${prefs.get("name", "")}" required></label>
    <label>Código da partida<input type="text" name="code" maxlength="6" value="${location.hash.slice(1)}" autocapitalize="characters" autocomplete="off" required></label>
    <button class="primary big">Entrar</button>
    <label>Idioma<select id="lang">${Object.entries(LANGS).map(([id, n]) => h`<option value="${id}" lang="${id}" ${id === lang ? "selected" : ""}>${asIs(n)}</option>`)}</select></label></form>`);
  $("#lang").onchange = e => setLang(e.target.value);
  $("form").onsubmit = async e => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    prefs.set("name", f.name);
    try {
      token = (await api("/join", f)).token;
      prefs.set("guest", token);
      open(await api("/state"));
    } catch (err) { toast(err.message); }
  };
}

function open(s) {
  game = { s, ply: s.moves.length, side: s.color, evals: {} };
  put(main, h`<div class="play"><div class="board-col"><div class="strip" id="top"></div><div class="evalbar" id="eval" hidden></div><div class="board" id="board" role="application"></div><div class="strip" id="bottom"></div></div><aside class="side" id="side"></aside></div>`);
  game.board = new Board($("#board"), uci => send("/move", { uci, ply: game.s.moves.length }));
  draw();
}

function update(s) {
  if (s.id !== game.s.id) { toast("Revanche! As cores foram trocadas."); sound("good"); return open(s); }
  // Uma consulta feita antes do lance pode chegar depois dele.
  if (s.moves.length < game.s.moves.length) return;
  const plain = v => JSON.stringify({ ...v, clock_now: null });
  if (plain(s) === plain(game.s)) { game.s.clock_now = s.clock_now; return; }
  const n = game.s.moves.length, follow = game.ply === n, moved = s.moves.length !== n || s.status !== game.s.status;
  game.s = s;
  if (follow) game.ply = s.moves.length;
  if (s.moves.length > n) moveSound(s.moves.at(-1).san);
  if (moved) draw(); else drawSide();
}

async function send(path, body = {}) {
  game.busy = true;
  try { update(await api(path, body)); }
  catch (e) { toast(e.message); game.board.restore(); draw(); }
  game.busy = false;
}

const fenNow = () => (game.ply ? game.s.moves[game.ply - 1].fen : game.s.initial_fen);

function draw() {
  const { s, ply } = game, m = ply ? s.moves[ply - 1] : null, fen = fenNow(), end = ply === s.moves.length;
  const turn = fen.includes(" w ") ? "white" : "black";
  const check = end ? s.position.check : m && /[+#]/.test(m.san) ? Object.entries(parseFen(fen)).find(([, c]) => c === turn[0] + "K")[0] : null;
  game.board.set({ fen, legal: end ? { ...s.position.legal } : {}, orientation: game.side, last: m?.uci, check, label: tx`Vez das ${COLOR[turn]}.` + (m ? tx` Último lance: ${m.san}.` : "") });
  const strip = color => {
    const { taken, diff } = material(fen, color), mine = color === s.color, active = s.status === "active" && end && turn === color;
    return h`<img class="avatar" src="${pieceUrl(color[0] + "K")}" alt=""><strong>${mine ? "Você" : s.names.host}</strong><span class="muted small">${COLOR[color]}</span><span class="captured">${taken}</span>${diff > 0 ? h`<span class="muted small">+${diff}</span>` : ""}
      ${!active ? "" : mine ? h`<span class="your-turn">Sua vez</span>` : h`<span class="thinking">jogando...</span>`}${clockTag(s.clock_now, color)}`;
  };
  put($("#top"), strip(other(game.side)));
  put($("#bottom"), strip(game.side));
  tickClocks(s.clock_now);
  drawBar(fen);
  drawSide();
}

function drawBar(fen) {
  const el = $("#eval"), g = game;
  el.hidden = !g.s.eval_bar;
  if (el.hidden) return;
  if (g.evals[fen] || !el.firstChild) evalBar(el, g.evals[fen], g.side);
  else el.classList.toggle("flip", g.side === "black");
  if (g.evals[fen] || g.evalReq === fen) return;
  g.evalReq = fen;
  api("/eval/" + g.ply).then(r => { g.evals[fen] = r; if (game === g && fenNow() === fen) drawBar(fen); }).catch(() => {});
}

function drawSide() {
  const { s, ply } = game, side = $("#side"), o = s.outcome, foe = s.names.host, active = s.status === "active";
  const result = o && (o.winner === null ? tx`Empate por ${o.reason}` : o.winner === s.color ? tx`Você venceu por ${o.reason}` : tx`${foe} venceu por ${o.reason}`);
  const cells = [];
  s.moves.forEach((m, i) => {
    if (i % 2 === 0) cells.push(h`<span>${i / 2 + 1}.</span>`);
    cells.push(h`<button data-ply="${i + 1}" ${i + 1 === ply ? h`aria-current="true"` : ""}>${fig(m.san, m.color)}</button>`);
  });
  put(side, h`<header><h2>${result || tx`Partida com ${foe}`}</h2>${s.label || s.opening ? h`<p class="muted small">${[s.label && list(s.label.split(", ")), s.opening && `${s.opening.eco} ${tr(s.opening.name)}`].filter(Boolean).join(". ")}</p>` : ""}</header>
    <div class="scroll">
      ${active && s.draw === other(s.color) ? h`<div class="block"><p><strong>${foe} propõe empate.</strong> Se não quiser, continue jogando.</p><div class="row"><button class="primary" data-a="draw">Aceitar empate</button></div></div>` : ""}
      ${active && s.draw === s.color ? h`<div class="block"><p>Você propôs empate. Esperando ${foe} responder.</p></div>` : ""}
      ${!active ? h`<div class="block"><p>Fique nesta página. Se ${foe} pedir revanche, ela começa aqui.</p></div>` : ""}
      ${cells.length ? h`<div class="moves">${cells}</div>` : h`<p class="block muted small">Os lances aparecem aqui.</p>`}</div>
    <footer><div class="row fill nav-moves"><button data-go="0" aria-label="Início">⏮</button><button data-go="${ply - 1}" aria-label="Lance anterior">◀</button><button data-go="${ply + 1}" aria-label="Próximo lance">▶</button><button data-go="999" aria-label="Fim">⏭</button><button data-a="flip" aria-label="Girar tabuleiro">⇅</button></div>
      ${active ? h`<div class="row fill"><button data-a="draw" ${s.draw ? "disabled" : ""}>Propor empate</button><button data-a="resign">Desistir</button></div>` : ""}</footer>`);
  const go = n => { game.ply = Math.max(0, Math.min(s.moves.length, n)); draw(); };
  side.querySelectorAll("[data-ply]").forEach(b => b.onclick = () => go(+b.dataset.ply));
  side.querySelectorAll("[data-go]").forEach(b => b.onclick = () => go(+b.dataset.go));
  const acts = { flip: () => { game.side = other(game.side); draw(); }, draw: () => send("/draw"), resign: askResign };
  side.querySelectorAll("[data-a]").forEach(b => b.onclick = acts[b.dataset.a]);
  $(".moves [aria-current]", side)?.scrollIntoView({ block: "nearest" });
}

function askResign() {
  put(dialog, h`<form method="dialog"><h2>Desistir da partida?</h2><p>Ela conta como derrota.</p><div class="row fill"><button value="">Cancelar</button><button class="primary" value="ok">Desistir</button></div></form>`);
  dialog.returnValue = "";
  dialog.onclose = () => dialog.returnValue === "ok" && send("/resign");
  dialog.showModal();
}

async function follow() {
  let lost = false;
  for (;;) {
    if (token && !(game && game.busy)) {
      try {
        const s = await api("/state");
        if (!game) open(s); else if (!game.busy) update(s);
        if (lost) toast("Conexão de volta.");
        lost = false;
      } catch (e) {
        if (e.code === 401 || e.code === 410) { token = ""; prefs.set("guest", ""); dialog.close(); joinPage(game || e.code === 410 ? e.message : ""); }
        else if (!lost) { toast(e.message); lost = true; }
      }
    }
    await wait(1000);
  }
}

addEventListener("hashchange", () => location.reload()); // outro convite aberto na mesma aba
if (!token) joinPage();
setInterval(() => game && tickClocks(game.s.clock_now), 100);
follow();
