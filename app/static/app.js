import { Board, parseFen, pieceUrl } from "./board.js";
import { day, LANGS, lang, list, locale, low, num, setLang, tr, tx } from "./i18n.js";
import { $, asIs, clockTag, COLOR, evalBar, fig, figs, h, main, material, moveSound, other, prefs, put, sound, tickClocks, toast, turnOf, wait } from "./ui.js";

const dialog = document.getElementById("dialog");
const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const TAGS = { book: "≡", best: "★", excellent: "!", good: "✓", inaccuracy: "?!", mistake: "?", blunder: "??" };
const LABELS = { best: "Melhor lance", excellent: "Excelente", good: "Bom", book: "De livro", inaccuracy: "Imprecisão", mistake: "Erro", blunder: "Erro grave" };
const BAD = ["inaccuracy", "mistake", "blunder"];
const COACH_IMG = "/static/coach.svg";

async function api(path, body, method) {
  let res;
  try {
    res = await fetch("/api" + path, {
      method: method || (body ? "POST" : "GET"),
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch { throw new Error("Sem resposta do servidor. Ele ainda está rodando?"); }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) location.hash = "#/usuarios"; // há mais de um usuário e falta escolher
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Algo deu errado. Tente de novo.");
  return data;
}

const guard = fn => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message); } };

// --- Peças da interface ----------------------------------------------------------
function mini(fen, color = "white") {
  const map = parseFen(fen), cells = [];
  for (let r = 0; r < 8; r++) for (let f = 0; f < 8; f++) {
    const sq = color === "black" ? "hgfedcba"[f] + (r + 1) : "abcdefgh"[f] + (8 - r);
    cells.push(h`<i class="${(r + f) % 2 ? "d" : ""}">${map[sq] ? h`<img src="${pieceUrl(map[sq])}" alt="">` : ""}</i>`);
  }
  return h`<div class="mini" aria-hidden="true">${cells}</div>`;
}
// Cada adversário tem uma peça; a cor é sempre a que ele está jogando.
const BOT_PIECE = " PPNNBRRKQQBNR";
const botImg = (id, color = "white") => pieceUrl(color[0] + (BOT_PIECE[id] || "K"));
const tag = code => h`<span class="tag ${code}" title="${LABELS[code]}">${TAGS[code]}</span>`;
const when = iso => new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "short" }) + ", " + iso.slice(11, 16);

const labelled = s => list([s.versus ? "Versus" : "", ...(s.label || "").split(", ")].filter(Boolean));
// Resultado para quem joga de `color`.
const outcome = (winner, color, reason) => (winner === null ? tr("Empate") : winner === color ? tx`Vitória por ${reason}` : tx`Derrota por ${reason}`);

function status(s) {
  if (s.rush) return (s.solved === 1 ? tr("1 acerto") : tx`${s.solved} acertos`) + (s.status === "active" ? tr(", em andamento") : "");
  if (s.kind === "puzzles") return tx`${s.solved} de ${s.total} certos de primeira` + (s.status === "active" ? tr(", em andamento") : "");
  if (s.status === "active") return s.kind === "analysis" ? tx`${s.plies} lances` : tr("Em andamento");
  if (s.kind === "opening") return tr("Linha concluída");
  if (s.kind === "endgame") return tr(s.success ? "Objetivo cumprido" : "Não deu desta vez");
  return outcome(s.outcome.winner, s.color, s.outcome.reason);
}
// "hoje", "amanhã" ou "em 7 dias", para uma data como 2026-01-31.
const inDays = day => { const n = Math.round((new Date(day + "T12:00") - new Date(new Date().toLocaleDateString("sv") + "T12:00")) / 864e5); return n <= 0 ? tr("hoje") : n === 1 ? tr("amanhã") : tx`em ${n} dias`; };
const sessionRow = s => h`<div class="session">${mini(s.fen, s.view)}
  <div><a href="#/s/${s.id}">${s.title}</a><div class="muted small">${labelled(s) ? labelled(s) + ". " : ""}${status(s)}${s.accuracy != null ? tx`, precisão ${num(s.accuracy)}%` : ""}${s.checkpoints ? s.checkpoints > 1 ? tx`, ${s.checkpoints} checkpoints` : ", 1 checkpoint" : ""}</div></div>
  <span class="muted small when">${when(s.updated_at)}</span>
  <button class="quiet" data-delete="${s.id}" data-versus="${s.versus && s.status === "active" && s.plies > 1 ? 1 : ""}" aria-label="Excluir ${s.title}">Excluir</button></div>`;

function bindDelete(refresh) {
  main.querySelectorAll("[data-delete]").forEach(b => b.onclick = async () => {
    if (await ask("Excluir sessão?", "Ela sai do histórico e não dá para recuperar." + (b.dataset.versus ? " Como é uma partida versus em andamento, conta como derrota no rating." : ""), "Excluir")) guard(async () => {
      await api("/sessions/" + b.dataset.delete, null, "DELETE"); refresh();
    })();
  });
}

// Diálogo com formulário; devolve os valores ou null.
function form(title, body, ok) {
  put(dialog, h`<form method="dialog"><h2>${title}</h2>${body}<div class="row fill"><button type="button" data-cancel>Cancelar</button><button class="primary" value="ok">${ok}</button></div></form>`);
  dialog.returnValue = "";
  $("[data-cancel]", dialog).onclick = () => dialog.close();
  dialog.showModal();
  return new Promise(done => dialog.onclose = () =>
    done(dialog.returnValue === "ok" ? Object.fromEntries(new FormData(dialog.querySelector("form"))) : null));
}
const ask = (title, text, ok) => form(title, h`<p>${text}</p>`, ok);
const colorPicker = (value, random = true) => h`<fieldset class="choices compact"><legend>Você joga de</legend>
  ${[["white", "Brancas", ["wK"]], ...(random ? [["random", "Sorteio", ["wK", "bK"]]] : []), ["black", "Pretas", ["bK"]]].map(([v, n, p]) =>
    h`<label class="choice"><input type="radio" name="color" value="${v}" ${v === value ? "checked" : ""}>${p.map(c => h`<img src="${pieceUrl(c)}" alt="">`)}<span>${n}</span></label>`)}</fieldset>`;
const timeSelect = (times, value) => h`<label>Ritmo<select name="time">${times.map(t => h`<option value="${t.id}" ${t.id === value ? "selected" : ""}>${t.id === "none" ? t.name : `${tr(t.name)}: ${tr(t.about)}`}</option>`)}</select></label>`;
const variantBox = on => h`<label><input type="checkbox" name="chess960" ${on ? "checked" : ""}> Chess960: as peças da primeira fileira começam sorteadas</label>`;
const botSelect = (bots, value) => h`<label>Adversário<select name="bot">${bots.filter(b => !b.missing || b.id === value).map(b => h`<option value="${b.id}" ${b.id === value ? "selected" : ""}>${b.name}, ${low(b.tag)} (${b.rating})</option>`)}</select></label>`;

const start = guard(async body => { const s = await api("/sessions", body); location.hash = "#/s/" + s.id; });

// --- Usuários --------------------------------------------------------------------
let me = null;
// Trocar de usuário vale para o navegador todo; as outras abas voltam ao início.
const switched = new BroadcastChannel("chess-coach-user");
switched.onmessage = () => { location.hash = "#/"; location.reload(); };

async function showUser() {
  const d = await api("/users"), who = document.querySelector("#nav .who");
  me = d.users.find(u => u.id === d.current) || null;
  who.hidden = !me;
  if (me) Look.apply(me); // cada usuário tem a sua aparência e o seu idioma
  if (d.lang) setLang(d.lang);
  if (me) put(who, h`<img src="${pieceUrl("w" + me.piece)}" alt=""><span>${asIs(me.name)}</span>`);
  return d;
}

const PIECE_NAMES = { K: "Rei", Q: "Dama", R: "Torre", B: "Bispo", N: "Cavalo", P: "Peão" };
const userFields = u => h`<label>Nome<input type="text" name="name" maxlength="24" value="${u.name}" required></label>
  <fieldset class="choices pieces"><legend>Avatar</legend>${Object.entries(PIECE_NAMES).map(([p, n]) =>
    h`<label class="choice"><input type="radio" name="piece" value="${p}" aria-label="${n}" ${p === u.piece ? "checked" : ""}><img src="${pieceUrl("w" + p)}" alt=""></label>`)}</fieldset>`;
const userForm = (title, u, ok) => form(title, userFields(u), ok);

async function usersPage() {
  const d = await showUser(), refresh = guard(usersPage);
  const enter = async () => { switched.postMessage(1); await showUser(); location.hash = "#/"; };
  put(main, h`<div class="page"><header class="row between"><div><h1>${me ? "Usuários" : "Quem vai treinar?"}</h1><p class="muted">Cada um tem suas partidas, seu nível, seu rating e suas metas.</p></div><button class="primary" id="new">Novo usuário</button></header>
    <div class="list" style="gap:8px">${d.users.map(u => h`<article class="panel user"><img src="${pieceUrl("w" + u.piece)}" alt=""><div><h2>${asIs(u.name)}</h2>${u.id === d.current ? h`<p class="your-turn">Treinando agora</p>` : ""}</div>
      <div class="row">${u.id === d.current ? "" : h`<button class="primary" data-enter="${u.id}">Entrar</button>`}<button data-edit="${u.id}">Editar</button>${d.users.length > 1 ? h`<button class="quiet" data-remove="${u.id}">Excluir</button>` : ""}</div></article>`)}</div>
    <p class="muted small">Os usuários organizam o treino de quem divide este computador. Não há senha.</p></div>`);
  const user = id => d.users.find(u => u.id === id);
  $("#new").onclick = guard(async () => {
    const f = await userForm("Novo usuário", { name: "", piece: "N" }, "Criar");
    if (f) { await api("/users", f); await enter(); }
  });
  main.querySelectorAll("[data-enter]").forEach(b => b.onclick = guard(async () => { await api(`/users/${b.dataset.enter}/enter`, {}); await enter(); }));
  main.querySelectorAll("[data-edit]").forEach(b => b.onclick = guard(async () => {
    const f = await userForm("Editar usuário", user(b.dataset.edit), "Salvar");
    if (f) { await api("/users/" + b.dataset.edit, f); refresh(); }
  }));
  main.querySelectorAll("[data-remove]").forEach(b => b.onclick = guard(async () => {
    const u = user(b.dataset.remove);
    if (!await ask(tx`Excluir ${u.name}?`, "Todas as partidas, o rating e o progresso desse usuário são apagados. Não dá para recuperar.", "Excluir tudo")) return;
    await api("/users/" + u.id, null, "DELETE");
    if (u.id === d.current) switched.postMessage(1);
    refresh();
  }));
}

const langSelect = () => h`<label>Idioma<select name="lang">${Object.entries(LANGS).map(([id, n]) => h`<option value="${id}" lang="${id}" ${id === lang ? "selected" : ""}>${asIs(n)}</option>`)}</select></label>`;
const saveLang = next => api("/look", { ...Look.current(), lang: next });

async function lookPage() {
  await showUser();
  const now = Look.current(), sample = ["wK", "bQ", "", "bN", "", "wN", "bP", "", "wR", "", "wP", "bB", "", "bR", "", "wQ"];
  const radio = (name, id, label, view) => h`<label class="choice"><input type="radio" name="${name}" value="${id}" ${now[name] === id ? "checked" : ""}>${view}<strong>${label}</strong></label>`;
  const swatch = id => h`<span class="swatch" data-theme="${Look.resolve(id)}"><span>${fig("Nf3", "white")} ${fig("Qd5", "black")}</span><div>${tag("best")}${tag("mistake")}<span>${fig("Bb5", "white")}</span></div><b>Jogar</b></span>`;
  put(main, h`<form class="page"><header><h1>Aparência</h1><p class="muted">Vale na hora e fica guardada no seu usuário.</p></header>
    <div style="max-width:420px">${langSelect()}</div>
    <fieldset class="looks"><legend>Tema</legend>${Object.entries(Look.THEMES).map(([id, n]) => radio("theme", id, n, swatch(id)))}</fieldset>
    <fieldset class="looks"><legend>Tabuleiro</legend>${Object.entries(Look.BOARDS).map(([id, n]) => radio("board", id, n, h`<span class="mini" data-board="${id}">${sample.map((p, i) =>
      h`<i class="${(i + (i >> 2)) % 2 ? "d" : ""}">${p ? h`<img src="${pieceUrl(p)}" alt="">` : ""}</i>`)}</span>`))}</fieldset></form>`);
  $("form").onchange = guard(async e => {
    const look = Object.fromEntries(new FormData(e.currentTarget));
    Look.apply(look);
    await api("/look", look);
    setLang(look.lang);
  });
}

const REPO = "https://github.com/xToshiro/chess-coach";
const updateText = u => h`<strong>${tx`Versão ${asIs(u.latest)} disponível`}</strong><p class="muted small">${u.kind === "installed" ? "Baixe o novo instalador e abra. Suas partidas e escolhas continuam salvas." : u.kind === "exe" ? "Baixe o novo arquivo e coloque no lugar do atual. Suas partidas continuam salvas." : "Use git pull, ou baixe o projeto de novo e copie a pasta games para ele."}</p>`;
const updateLink = () => h`<a class="btn primary" href="${REPO}/releases/latest" target="_blank" rel="noopener">Ver a nova versão</a>`;

// Aviso no Início. Sem internet não aparece nada, e "Agora não" vale até a versão seguinte.
async function showUpdate() {
  const box = $("#update"), u = await api("/update").catch(() => null);
  let skip = "";
  try { skip = localStorage.getItem("cc.skip"); } catch { /* mostra sempre */ }
  if (!u?.newer || u.latest === skip) return;
  put(box, h`<div class="panel update" role="status"><div>${updateText(u)}</div><div class="row">${updateLink()}<button>Agora não</button></div></div>`);
  $("button", box).onclick = () => { try { localStorage.setItem("cc.skip", u.latest); } catch { /* volta na próxima vez */ } put(box, ""); };
}

const copied = p => ((p.backup && p.last ? tx`Última cópia: ${when(p.last)}.` + " " : "") + tr("Suas partidas não têm prazo: ficam guardadas até você apagar. Cada cópia traz o histórico inteiro, e as 7 mais recentes ficam em Chess Coach, no seu OneDrive."));
async function aboutPage() {
  const [{ version }, p] = await Promise.all([api("/about"), api("/prefs")]);
  const link = (url, text) => h`<a href="${url}" target="_blank" rel="noopener">${text}</a>`;
  put(main, h`<div class="page about-page"><header><h1>Sobre o Chess Coach</h1><p class="muted">Versão ${version}</p></header>
    ${p.store ? "" : h`<section class="panel"><h2>Atualização</h2><div id="update"><button>Procurar nova versão</button></div>
      <label><input type="checkbox" name="updates" ${p.updates ? "checked" : ""}> Avisar quando houver versão nova</label>
      <p class="muted small">Ligado, o programa pergunta ao GitHub qual é a última versão ao abrir. Suas partidas e seu perfil não são enviados.</p></section>`}
    <section class="panel"><h2>Objetivo</h2><p>Reunir num só lugar o ciclo inteiro do treino: jogar, ver o que deu errado e por quê, e depois treinar exatamente aquilo.</p>
      <p>Começou como um projeto pessoal, para treinar xadrez nas férias. É gratuito e de código aberto, para que qualquer pessoa possa usar.</p></section>
    <section class="panel"><h2>Criador</h2><p>${asIs("Jairo Ivo")}, ${link("https://github.com/xToshiro", asIs("@xToshiro"))}</p></section>
    <section class="panel"><h2>Repositório</h2><p>${link(REPO, asIs("github.com/xToshiro/chess-coach"))}</p>
      <p>Achou um erro ou tem uma ideia? ${link(REPO + "/issues", "Conte no repositório")}</p></section>
    <section class="panel"><h2>Traduções</h2><p>As traduções ainda estão em andamento e podem ter erros. Se quiser ajudar a melhorar, contribua no repositório. ${link(REPO + (lang === "pt" ? "/blob/main/README.pt-BR.md#traduções" : "#translations"), "Veja como contribuir")}</p></section>
    <section class="panel"><h2>Licença</h2><p>${link(REPO + "/blob/main/LICENSE", asIs("GPL-3.0"))}</p>
      <p>Você pode usar, estudar, modificar e compartilhar. Quem distribui uma versão modificada precisa manter a mesma licença e oferecer o código.</p></section>
    <section class="panel"><h2>Seus dados</h2><p>${p.synced ? "Suas partidas e seu progresso ficam numa pasta sua, que o OneDrive já sincroniza." : "Suas partidas e seu progresso ficam numa pasta deste computador."}</p>
      <p><code class="path">${asIs(p.folder)}</code></p>
      ${p.blocked ? h`<p role="alert">${tx`O Windows não deixou gravar em ${asIs(p.blocked)}, então o programa está usando a pasta acima.`}</p>` : ""}
      <div class="row"><button id="folder">Abrir pasta</button></div>
      ${p.onedrive && !p.synced ? h`<label><input type="checkbox" name="backup" ${p.backup ? "checked" : ""}> Guardar uma cópia diária no OneDrive</label>
        <p class="muted small" id="copied">${copied(p)}</p>` : ""}
      <p class="small">${link(REPO + (lang === "pt" ? "/blob/main/PRIVACY.pt-BR.md" : "/blob/main/PRIVACY.md"), "Política de privacidade")}</p></section>
    <section class="panel"><h2>Endereço local</h2><p>${tx`O programa abre no navegador em ${asIs(location.host)}, só neste computador.`}</p>
      <form id="port" class="row"><label>Porta <input type="number" name="port" min="1024" max="65535" step="1" required value="${p.port}"></label><button>Salvar</button></form>
      <p class="muted small">Mude se outro programa usa a mesma porta. Vale na próxima vez que você abrir. Se ela estiver ocupada, o programa usa outra livre. Numa porta nova, a aparência, os sons e o idioma voltam ao padrão; suas partidas continuam.</p></section>
    <section class="panel"><h2>Feito com</h2><ul>
      <li>${link("https://stockfishchess.org/", asIs("Stockfish"))} (GPL-3.0)</li>
      <li>${link("https://github.com/niklasf/python-chess", asIs("python-chess"))} (GPL-3.0), com as peças de Colin M.L. Burnett</li>
      <li>${link("https://github.com/lichess-org/chess-openings", asIs("chess-openings"))}, do Lichess (CC0)</li></ul></section></div>`);
  const box = $("#update");
  main.querySelectorAll("[type=checkbox]").forEach(c => c.onchange = guard(async () => {
    try {
      const now = await api("/prefs", { [c.name]: c.checked });
      if (c.name === "backup") put($("#copied"), copied(now));
      toast("Preferência salva.");
    } catch (e) { c.checked = !c.checked; throw e; }
  }));
  $("#port").onsubmit = e => { e.preventDefault(); guard(async () => { await api("/port", { port: +e.target.port.value }); toast("Porta salva. Feche o programa e abra de novo."); })(); };
  $("#folder").onclick = guard(() => api("/folder", {}));
  if (box) $("button", box).onclick = guard(async e => {
    e.target.disabled = true;
    const u = await api("/update?now=true").finally(() => { e.target.disabled = false; });
    if (!u.latest) throw new Error("Não consegui falar com o GitHub. Confira sua internet.");
    put(box, u.newer ? h`${updateText(u)}<div class="row">${updateLink()}</div>` : h`<p role="status">Você já tem a versão mais nova.</p>`);
  });
}

// Livros Polyglot: opcionais e de terceiros, por isso a pessoa baixa e escolhe o arquivo aqui.
const BOOKS = "https://github.com/michaeldv/donna_opening_books";
async function booksPage() {
  let shown = "";
  const busy = b => ["waiting", "downloading"].includes(b.status);
  const show = d => {
    const missing = d.store.filter(b => !b.installed && !busy(b));
    put(main, h`<div class="page about-page"><header><h1>Livros de abertura</h1><p class="muted">São opcionais: o Chess Coach funciona sem eles.</p></header>
      <section class="panel"><h2>Para que servem</h2><p>Um livro guarda os lances mais jogados no começo das partidas. Com ele, os adversários variam mais as aberturas e a análise mostra o que mais se joga em cada posição.</p></section>
      <section class="panel"><div class="row between"><h2>Baixar</h2>${missing.length > 1 ? h`<button class="primary" id="all">${tx`Baixar todos (${num(missing.reduce((n, b) => n + b.size, 0).toFixed(1))} MB)`}</button>` : ""}</div>
        <ul class="store">${d.store.map(b => h`<li><div><strong>${asIs(b.name)}</strong><p class="muted small">${b.about}</p>${b.error ? h`<p class="small" role="alert">${b.error}</p>` : ""}</div>
          ${b.installed ? h`<span class="done-mark">Baixado</span>` : busy(b) ? h`<progress max="100" value="${b.percent}" data-p="${b.name}" aria-label="${tx`Baixando o ${b.name}`}"></progress>` : h`<button data-get="${b.name}">${tx`Baixar (${num(b.size)} MB)`}</button>`}</li>`)}</ul>
        <p class="muted small">Os arquivos são de terceiros e vêm direto da <a href="${BOOKS}" target="_blank" rel="noopener">página de origem</a>. A licença deles não foi confirmada, por isso não acompanham o programa.</p></section>
      <section class="panel"><h2>Seus livros</h2>${d.books.length ? h`<fieldset class="choices"><legend>Livro em uso</legend>${d.books.map(b => h`<label class="choice"><input type="radio" name="book" value="${b.name}" ${b.active ? "checked" : ""}><span>${asIs(b.name)}</span></label>`)}</fieldset>` : h`<p class="muted">Nenhum livro ainda.</p>`}
        <p>Tem outro livro no formato Polyglot? Escolha o arquivo .bin:</p><div class="row"><label class="btn">Escolher arquivo<input type="file" id="book" accept=".bin" hidden></label></div>
        <p class="muted small">Se preferir, copie o arquivo .bin para esta pasta e abra esta página de novo: <code class="path">${asIs(d.folder)}</code></p></section>
      <div><a class="btn primary" href="#/">${d.books.length || d.store.some(busy) ? "Ir para o treino" : "Continuar sem livro"}</a></div></div>`);
    const get = names => guard(async () => { await api("/books/download", { names }); booksPage(); });
    if ($("#all")) $("#all").onclick = get(missing.map(b => b.name));
    main.querySelectorAll("[data-get]").forEach(b => b.onclick = get([b.dataset.get]));
    $("#book").onchange = guard(async e => {
      const file = e.target.files[0];
      if (!file) return;
      e.target.value = "";
      let res;
      try { res = await fetch("/api/books?name=" + encodeURIComponent(file.name), { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file }); }
      catch { throw new Error("Sem resposta do servidor. Ele ainda está rodando?"); }
      const r = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof r.detail === "string" ? r.detail : "Algo deu errado. Tente de novo.");
      show(r);
      toast("Livro pronto para usar.");
    });
    main.querySelectorAll("[name=book]").forEach(b => b.onchange = guard(async () => { await api("/book", { name: b.value }); toast("Livro trocado."); }));
  };
  let d = await api("/books"), page;
  // Só redesenha quando algum livro muda de estado; no resto do tempo, move as barras.
  do {
    const now = JSON.stringify([d.books, d.store.map(b => [b.status, b.installed])]);
    if (now !== shown) { show(d); page = main.firstElementChild; shown = now; }
    for (const bar of main.querySelectorAll("[data-p]")) bar.value = d.store.find(b => b.name === bar.dataset.p).percent;
    if (!d.store.some(busy)) return;
    await wait(400);
    d = await api("/books").catch(() => d);
  } while (page.isConnected);
}

async function editGoals(g) {
  const field = (name, label, min, max) => h`<label>${label}<input type="number" name="${name}" min="${min}" max="${max}" value="${g[name]}" required></label>`;
  const f = await form("Suas metas", h`<div class="goals">${field("puzzles", "Problemas por dia", 0, 30)}${field("openings", "Aberturas por dia", 0, 10)}${field("games", "Partidas por dia", 0, 10)}${field("days", "Dias por semana", 1, 7)}</div>
    <p class="muted small">Use 0 para tirar uma atividade do treino de hoje.</p>`, "Salvar");
  if (!f) return;
  await api("/goals", Object.fromEntries(Object.entries(f).map(([k, v]) => [k, +v])));
  home();
}

// --- Páginas ---------------------------------------------------------------------
async function home() {
  const d = await api("/home");
  if (!d.profile) return welcome(d);
  const t = d.stats.today, st = d.stats, bot = d.bots.find(b => b.id === d.suggest.bot), op = d.openings.find(o => o.id === d.suggest.opening);
  const g = st.goals, met = k => t[k] >= g[k], all = met("puzzles") && met("openings") && met("games");
  const count = (k, text) => (g[k] > 1 ? tx`${t[k]} de ${g[k]} hoje.` + " " + text : text);
  const step = (done, img, title, text, act, label) => h`<li class="${done ? "done" : ""}"><img src="${pieceUrl(img)}" alt="">
    <div><h3>${title}</h3><p class="muted small">${text}</p></div>
    <div class="row">${done ? h`<span class="done-mark">Feito</span>` : h`<button class="primary" data-act="${act}">${label}</button>`}</div></li>`;
  put(main, h`<div class="page">
    <header>${d.user.name === "Jogador" ? "" : h`<p class="muted">Olá, ${asIs(d.user.name)}</p>`}<h1>${all ? "Treino de hoje concluído" : "Treino de hoje"}</h1>
      <p class="muted">${all ? "Bom trabalho. Se quiser continuar, reveja sua última partida." : "Passos curtos, ajustados ao seu nível, às suas metas e aos seus erros."}</p></header>
    <div id="update"></div>
    <div class="home-grid">
      <section>
        <ol class="plan panel">
          ${!g.puzzles ? "" : step(met("puzzles"), "wQ", "Aquecer com problemas", tx`${t.puzzles} de ${g.puzzles} hoje.` + (st.mistakes_due > 1 ? " " + tx`Você tem ${st.mistakes_due} erros seus para rever.` : st.mistakes_due ? " " + tr("Você tem 1 erro seu para rever.") : ""), "puzzles", "Resolver")}
          ${!g.openings ? "" : step(met("openings"), op.color[0] + "B", d.openings_due.length ? tx`Rever: ${op.name}` : tx`Praticar: ${op.name}`, count("openings", [d.openings_due.length > 1 ? tx`${d.openings_due.length} aberturas para rever hoje.` : d.openings_due.length ? tr("Hora de rever esta linha.") : "", tx`Você joga de ${COLOR[op.color]}.`, tr(op.idea)].filter(Boolean).join(" ")), "opening", "Praticar")}
          ${!g.games ? "" : step(met("games"), "wP", tx`Jogar contra ${bot.name}`, count("games", `${tr(bot.tag)}. ${tr(bot.about)} ${tr("A cor é sorteada.")}`), "game", "Jogar")}
        </ol>
        ${d.resume ? h`<h2>Continue de onde parou</h2><div class="list">${sessionRow(d.resume)}</div>` : ""}
      </section>
      <section class="panel"><div class="row between"><h2>Seu progresso</h2><a href="#/progresso">Ver detalhes</a></div><dl class="stats">
        <div><dt>Dias seguidos</dt><dd>${st.streak}</dd></div>
        <div><dt>Precisão recente</dt><dd>${st.accuracy != null ? num(st.accuracy) + "%" : "Sem dados"}</dd></div>
        <div><dt>Partidas</dt><dd>${st.games}</dd><span class="muted small">${st.wins} V, ${st.draws} E, ${st.losses} D</span></div>
        <div><dt>Problemas certos de primeira</dt><dd>${st.puzzles_solved}</dd><span class="muted small">de ${st.puzzles_tried} tentados</span></div>
      </dl>
      <div class="week"><div class="row between"><span class="small muted">Meta da semana</span><span class="small">${st.week} de ${g.days} dias</span></div>
        <progress max="${g.days}" value="${Math.min(st.week, g.days)}" aria-label="Dias treinados nesta semana"></progress>
        <div class="row fill"><button id="goals">Mudar metas</button><a class="btn" href="#/usuarios">Trocar usuário</a></div>
        <div class="row between small"><a href="#/aparencia">Mudar aparência</a><a href="#/livros">Livros de abertura</a><a href="#/sobre">Sobre o Chess Coach</a></div></div>
      <label class="small muted">Seu nível<select id="profile">${d.profiles.map(p => h`<option value="${p.id}" ${p.id === d.profile ? "selected" : ""}>${p.name}</option>`)}</select></label></section>
    </div>
    ${d.recent.length ? h`<section><div class="row between"><h2>Sessões recentes</h2><a href="#/historico">Ver todas</a></div><div class="list">${d.recent.map(sessionRow)}</div></section>` : ""}
  </div>`);
  const acts = {
    puzzles: () => start({ kind: "puzzles", count: g.puzzles - t.puzzles, level: d.suggest.puzzle_level }),
    opening: () => start({ kind: "opening", ref: op.id, guided: !op.drills }),
    game: () => start({ kind: "play", bot: bot.id, color: "random" }),
  };
  main.querySelectorAll("[data-act]").forEach(b => b.onclick = acts[b.dataset.act]);
  $("#goals").onclick = guard(() => editGoals(g));
  $("#profile").onchange = guard(async e => { await api("/profile", { profile: e.target.value }); home(); });
  bindDelete(guard(home));
  showUpdate();
}

// Configuração inicial. Trocar o idioma recarrega a página, então o que já foi preenchido fica na aba.
function welcome(d) {
  const key = "cc.setup." + d.user.id;
  let draft = {};
  try { draft = JSON.parse(sessionStorage.getItem(key)) || {}; } catch { /* começa vazio */ }
  const now = { name: d.user.name === "Jogador" ? "" : d.user.name, piece: d.user.piece, aim: d.aims[0].id, ...draft }, wantBooks = !draft.lang || !!draft.books;
  const pick = (name, title, list, icons) => h`<fieldset class="choices"><legend>${title}</legend>${list.map((o, i) => h`<label class="choice"><input type="radio" name="${name}" value="${o.id}" ${o.id === now[name] ? "checked" : ""} required>
    <img src="${pieceUrl(icons[i])}" alt=""><span><strong>${o.name}</strong><span class="muted small">${o.about}</span></span></label>`)}</fieldset>`;
  put(main, h`<form class="page setup"><header><h1>Vamos montar seu treino</h1><p class="muted">Escolha o que mais combina com você. Dá para mudar depois.</p></header>
    <div class="narrow">${langSelect()}${userFields(now)}</div>
    ${pick("profile", "Seu nível", d.profiles, ["wP", "wN", "wR", "wQ"])}
    ${pick("aim", "Seu objetivo", d.aims, ["wK", "wN", "wB", "wQ", "wP"])}
    ${d.books.length ? "" : h`<label><input type="checkbox" name="books" ${wantBooks ? "checked" : ""}> Baixar também os livros de abertura (13 MB), para os adversários variarem mais o começo das partidas</label>`}
    <div><button class="primary">Começar</button></div></form>`);
  const f = $("form"), values = () => Object.fromEntries(new FormData(f));
  f.oninput = () => { try { sessionStorage.setItem(key, JSON.stringify(values())); } catch { /* sem rascunho */ } };
  f.elements.lang.onchange = guard(async e => { const next = e.target.value; await saveLang(next); setLang(next); });
  f.onsubmit = guard(async e => {
    e.preventDefault();
    const { books, ...answers } = values();
    await api("/setup", answers);
    if (books) await api("/books/download", { names: (await api("/books")).store.map(b => b.name) });
    try { sessionStorage.removeItem(key); } catch { /* nada a limpar */ }
    await showUser();
    if (books) { location.hash = "#/livros"; return; }
    await home();
    scrollTo(0, 0);
  });
}

const botChoice = (b, suggested) => h`<label class="choice"><input type="radio" name="bot" value="${b.id}" ${b.id === suggested ? "checked" : ""}>
  <img src="${botImg(b.id)}" alt=""><span><strong>${b.name}</strong><span class="small">${b.tag}${b.id === suggested ? ", sugerido" : ""}</span><br><span class="muted small">${b.max ? "" : tx`Rating ${b.rating}. `}${b.about}</span></span></label>`;

// Motores de outros autores, baixados só quando alguém pede.
async function showRivals(bots, suggested) {
  const box = $("#rivals"), mine = bots.filter(b => b.engine);
  if (!mine.length) return;
  let d = await api("/rivals"), shown = "";
  const busy = r => ["checking", "downloading"].includes(r.status);
  while (box.isConnected) {
    const now = JSON.stringify(Object.values(d).map(r => [r.status, r.installed]));
    if (now !== shown) {
      const picked = $("[name=bot]:checked")?.value;
      put(box, h`<fieldset class="choices"><legend>Outros motores</legend>${mine.map(b => {
        const r = d[b.engine];
        return r.installed ? botChoice(b, suggested) : h`<div class="choice rival"><img src="${botImg(b.id)}" alt=""><span><strong>${b.name}</strong><span class="small">${b.tag}</span><br><span class="muted small">${b.about}</span>
          <span class="row">${busy(r) ? h`<progress max="100" value="${r.percent}" data-p="${b.engine}" aria-label="${tx`Baixando o ${b.name}`}"></progress>` : h`<button type="button" data-get="${b.engine}">${tx`Baixar (${r.size} MB)`}</button><a class="small" href="${r.home}" target="_blank" rel="noopener">${tx`Código e licença ${r.license}`}</a>`}</span>${r.error ? h`<span class="small" role="alert">${r.error}</span>` : ""}</span></div>`;
      })}</fieldset>`);
      const again = picked && $(`[name=bot][value="${picked}"]`);
      if (again) again.checked = true;
      box.querySelectorAll("[data-get]").forEach(b => b.onclick = guard(async () => { b.disabled = true; await api("/rivals/" + b.dataset.get, {}); showRivals(bots, suggested); }));
      shown = now;
    }
    box.querySelectorAll("[data-p]").forEach(p => { p.value = d[p.dataset.p].percent; });
    if (!Object.values(d).some(busy)) return;
    await wait(700);
    d = await api("/rivals").catch(() => d);
  }
}

async function playPage() {
  const d = await api("/home"), last = prefs.get("game", {});
  put(main, h`<form class="page"><header><h1>Nova partida</h1><p class="muted">A partida é salva a cada lance. Você pode sair e continuar depois.</p></header>
    <section class="panel row between"><div><h2>Jogar com um amigo</h2><p class="muted small">Pelo navegador do celular ou computador dele, na mesma rede Wi-Fi.</p></div><button type="button" id="friend">Convidar amigo</button></section>
    <fieldset class="choices compact modes"><legend>Modo</legend>
      <label class="choice"><input type="radio" name="mode" value="coach" ${last.mode === "versus" ? "" : "checked"}><span><strong>Treinador</strong><span class="muted small">Com dicas, explicações e voltar lance. Não vale rating.</span></span></label>
      <label class="choice"><input type="radio" name="mode" value="versus" ${last.mode === "versus" ? "checked" : ""}><span><strong>Versus</strong><span class="muted small">Sem ajuda até o fim. Vale rating.</span></span></label></fieldset>
    ${[...new Set(d.bots.filter(b => !b.engine).map(b => b.group))].map((g, i) => h`<fieldset class="choices"><legend>${i ? g : tx`Adversários ${low(g)}`}</legend>${d.bots.filter(b => b.group === g).map(b => botChoice(b, d.suggest.bot))}</fieldset>`)}
    <div id="rivals"></div>
    <fieldset class="choices times"><legend>Ritmo</legend>${d.times.map(t => h`<label class="choice"><input type="radio" name="time" value="${t.id}" ${t.id === (last.time || "none") ? "checked" : ""}><span><strong>${t.name}</strong><span class="muted small">${t.about}</span></span></label>`)}</fieldset>
    ${variantBox(last.chess960)}
    ${colorPicker("random")}
    <label class="only-coach"><input type="checkbox" name="coach" checked> Treinador comenta cada lance durante a partida</label>
    <label class="only-coach"><input type="checkbox" name="bar" ${prefs.get("eval", false) ? "checked" : ""}> Mostrar em tempo real a barra de quem está melhor</label>
    <div style="max-width:420px"><button class="primary big">Jogar</button></div></form>`);
  guard(showRivals)(d.bots, d.suggest.bot);
  $("#friend").onclick = guard(() => inviteFriend(d.times));
  $("form").onsubmit = e => {
    e.preventDefault();
    const f = new FormData(e.target);
    const game = { mode: f.get("mode"), time: f.get("time"), chess960: f.has("chess960") };
    prefs.set("game", game);
    if (game.mode === "coach") prefs.set("eval", f.has("bar"));
    start({ kind: "play", bot: +f.get("bot"), color: f.get("color"), coach: f.has("coach"), versus: game.mode === "versus", time: game.time, chess960: game.chess960 });
  };
}

async function inviteFriend(times) {
  const { addresses } = await api("/friend/addresses");
  if (!addresses.length) return toast("Não encontrei uma rede local. Conecte o computador ao Wi-Fi e tente de novo.");
  const f = await form("Jogar com um amigo", h`<label>Seu nome<input type="text" name="name" maxlength="24" value="${me && me.name !== "Jogador" ? me.name : ""}" placeholder="Como seu amigo vai ver você"></label>
    ${colorPicker("random")}${timeSelect(times, "none")}${variantBox(false)}<label><input type="checkbox" name="bar"> Mostrar a barra de avaliação para os dois</label>
    ${addresses.length > 1 ? h`<label>Endereço na rede<select name="address">${addresses.map((a, i) => h`<option value="${a}">${a}${i ? "" : " (recomendado)"}</option>`)}</select></label>` : ""}
    <p class="muted small">Enquanto o convite estiver aberto, quem estiver na sua rede e tiver o código pode entrar na partida. O resto do programa continua fechado.</p>`, "Criar convite");
  if (!f) return;
  const s = await api("/friend", { name: f.name, color: f.color, eval_bar: !!f.bar, time: f.time, chess960: !!f.chess960, address: f.address });
  location.hash = "#/s/" + s.id;
}

async function puzzlesPage() {
  const d = await api("/home"), due = d.stats.mistakes_due;
  const levels = [[0, "Todos", "Mistura os quatro níveis"], [1, "Iniciante", "Mate em 1"], [2, "Casual", "Ganhe material em um lance"], [3, "Intermediário", "Dois lances, ou uma defesa"], [4, "Avançado", "Três lances ou mais"]];
  const all = Object.fromEntries([1, 2, 3, 4].map(n => [n, 1]));
  const types = [{ id: "", name: "Variado", about: "Mistura tudo, com até um terço dos seus próprios erros.", levels: all }, ...d.puzzle_types];
  put(main, h`<div class="page"><header><h1>Problemas</h1><p class="muted">Os que você erra voltam no dia seguinte. Os que acerta voltam cada vez mais espaçados.</p></header>
    <section class="panel"><h2>Contra o relógio</h2><p class="muted">Bom para treinar blitz. Resolva o máximo que puder antes de o tempo acabar. Começa fácil e vai subindo. Três erros encerram.</p>
      <div class="row">${[180, 300].map(t => h`<button type="button" class="primary" data-rush="${t}">${t / 60} minutos${d.stats.rush[t] ? tx` (recorde: ${d.stats.rush[t]})` : ""}</button>`)}</div></section>
    <section class="panel"><h2>Meus erros</h2><p class="muted">${due > 1 ? tx`${due} posições das suas partidas prontas para rever.` : due ? "1 posição das suas partidas pronta para rever." : "Revise uma partida e os erros dela aparecem aqui como problemas."}</p>
      <div><button class="primary" id="mine" ${due ? "" : "disabled"}>Rever meus erros</button></div></section>
    <form><fieldset class="choices"><legend>Tipo</legend>${types.map(t => h`<label class="choice"><input type="radio" name="theme" value="${t.id}" ${t.id ? "" : "checked"}><span><strong>${t.name}</strong><span class="muted small">${t.about}</span></span></label>`)}</fieldset>
      <br><fieldset class="choices"><legend>Nível</legend>${levels.map(([v, n, t]) => h`<label class="choice"><input type="radio" name="level" value="${v}" ${v === d.suggest.puzzle_level ? "checked" : ""}><span><strong>${n}</strong><span class="muted small">${t}</span></span></label>`)}</fieldset>
      <br><fieldset class="choices compact"><legend>Quantidade</legend>${[5, 10, 20].map(n => h`<label class="choice"><input type="radio" name="count" value="${n}" ${n === 10 ? "checked" : ""}><span>${n}</span></label>`)}</fieldset>
      <br><div style="max-width:420px"><button class="primary big">Começar</button></div></form></div>`);
  main.querySelectorAll("[data-rush]").forEach(b => b.onclick = () => start({ kind: "puzzles", rush: +b.dataset.rush }));
  $("#mine").onclick = () => start({ kind: "puzzles", source: "mine", count: 10 });
  const form = $("form"), radios = [...form.querySelectorAll("[name=level]")];
  let wanted = d.suggest.puzzle_level; // o nível do usuário, para quando voltar a existir no tipo escolhido
  form.onchange = e => {
    if (e.target.name === "level") wanted = +e.target.value;
    const type = types.find(t => t.id === form.elements.theme.value);
    for (const r of radios) {
      r.disabled = +r.value > 0 && !type.levels[r.value];
      r.closest(".choice").title = r.disabled ? tr("Não há problemas deste tipo neste nível") : "";
    }
    // Ao trocar de tipo, começa por todos os níveis dele; no variado, pelo nível do usuário.
    if (e.target.name === "theme") radios.find(r => +r.value === (type.id ? 0 : wanted)).checked = true;
  };
  form.onsubmit = e => { e.preventDefault(); const f = new FormData(form); start({ kind: "puzzles", theme: f.get("theme") || null, level: +f.get("level"), count: +f.get("count") }); };
}

const LEVEL_NAMES = ["", "Iniciante", "Casual", "Intermediário", "Avançado"];
const FAMILIES = { "e4-e5": "1.e4 e5", siciliana: "Siciliana", "e4-outras": "Outras defesas contra 1.e4", d4: "1.d4", flanco: "Aberturas de flanco" };
const plain = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
async function openingsPage() {
  const d = await api("/home"), due = d.openings_due;
  const card = o => h`<article class="card" data-card="${o.id}"><div data-line="${o.id}"></div>
    <div><h3>${o.name}</h3><p class="small muted">${LEVEL_NAMES[o.level]}${o.mastered ? ". Dominada" : o.drills ? tx`. Praticada ${o.drills}x` : ""}${o.due ? tx`. Rever ${inDays(o.due)}` : ""}</p><p class="small">${o.idea}</p>
    <div class="row"><button class="${o.drills ? "" : "primary"}" data-o="${o.id}" data-g="1">Aprender</button><button class="${o.drills ? "primary" : ""}" data-o="${o.id}">Praticar</button><a class="small" href="#/explorador/${o.moves.join("-")}">Explorar</a></div></div></article>`;
  const group = (color, title) => h`<section data-group><h2>${title}</h2>${Object.entries(FAMILIES).map(([f, name]) => {
    const list = d.openings.filter(o => o.color === color && o.family === f).sort((a, b) => a.level - b.level);
    return list.length ? h`<section data-group><h3 class="muted">${name}</h3><div class="cards">${list.map(card)}</div></section>` : "";
  })}</section>`;
  put(main, h`<div class="page"><header class="row between"><div><h1>Aberturas</h1><p class="muted">Aprender mostra cada lance. Praticar pede que você se lembre.</p></div><a class="btn" href="#/explorador">Explorar partidas de mestres</a></header>
    ${d.openings.some(o => o.due) ? h`<section class="panel row between"><div><h2>Revisão de hoje</h2><p class="muted small">${due.length ? (due.length > 1 ? tx`${due.length} linhas para rever, começando pelas que você mais erra:` : tr("1 linha para rever:")) + ` ${list(due.slice(0, 3).map(id => d.openings.find(o => o.id === id).name))}${due.length > 3 ? "..." : "."}` : tx`Tudo em dia. A próxima volta ${inDays(d.openings.map(o => o.due).filter(Boolean).sort()[0])}.`}</p></div>
      <button class="primary" id="due" ${due.length ? "" : "disabled"}>Rever agora</button></section>` : ""}
    <div class="filters"><input type="text" id="find" aria-label="Buscar abertura" placeholder="Buscar pelo nome">
      <select id="side" aria-label="Cor"><option value="">Brancas e pretas</option><option value="white">De brancas</option><option value="black">De pretas</option></select>
      <select id="level" aria-label="Nível"><option value="">Todos os níveis</option>${LEVEL_NAMES.slice(1).map((n, i) => h`<option value="${i + 1}">${n}</option>`)}</select></div>
    ${group("white", "De brancas")}${group("black", "De pretas")}<p class="empty" id="none" hidden>Nenhuma abertura encontrada.</p></div>`);
  for (const o of d.openings) put($(`[data-line="${o.id}"]`), mini(o.fen, o.color));
  if ($("#due")) $("#due").onclick = () => start({ kind: "opening", ref: due[0] });
  main.querySelectorAll("[data-o]").forEach(b => b.onclick = () => start({ kind: "opening", ref: b.dataset.o, guided: !!b.dataset.g }));
  const filter = () => {
    const text = plain($("#find").value.trim()), side = $("#side").value, level = +$("#level").value;
    let shown = 0;
    for (const o of d.openings) {
      const ok = plain(tr(o.name)).includes(text) && (!side || o.color === side) && (!level || o.level === level);
      $(`[data-card="${o.id}"]`).hidden = !ok; shown += ok;
    }
    main.querySelectorAll("[data-group]").forEach(g => { g.hidden = !g.querySelector("[data-card]:not([hidden])"); });
    $("#none").hidden = shown > 0;
  };
  $("#find").oninput = $("#side").onchange = $("#level").onchange = filter;
}

const ENDGAME_GROUPS = { mates: "Mates básicos", peoes: "Rei e peões", torres: "Torres", pecas: "Dama e bispos" };
// --- Explorador de partidas de mestres --------------------------------------------
const many = n => n.toLocaleString(locale);
async function explorerPage(line) {
  let moves = line ? line.split("-") : [], ahead = [], side = "white", d, asked = 0;
  const { bots } = await api("/home");
  put(main, h`<div class="play"><div class="board-col"><div class="strip" id="top"></div><div class="board" id="board" role="application"></div><div class="strip"></div></div><aside class="side" id="side"></aside></div>`);
  const board = new Board($("#board"), uci => go([...moves, uci]));
  const show = () => board.set({ ...d.position, orientation: side, last: moves[moves.length - 1] });
  const share = (n, total) => Math.round(n / total * 100);
  const bar = m => h`<span class="wdb" role="img" aria-label="${tx`Brancas ${share(m.white, m.total)}%, empates ${share(m.draws, m.total)}%, pretas ${share(m.black, m.total)}%`}">${["white", "draws", "black"].map(k => h`<i class="${k}" style="flex:${m[k]}">${share(m[k], m.total) > 14 ? share(m[k], m.total) + "%" : ""}</i>`)}</span>`;
  const go = guard(async next => {
    const mine = ++asked, slow = setTimeout(() => $("#side")?.setAttribute("aria-busy", "true"), 200);
    let r;
    try { r = await api("/explorer?play=" + next.join(",")); }
    catch (e) { if (d) show(); throw e; }
    finally { clearTimeout(slow); }
    if (mine !== asked || !board.el.isConnected) return;
    if (d && next.length > moves.length) moveSound(r.san[r.san.length - 1]);
    d = r; moves = r.moves;
    if (ahead.slice(0, moves.length).join() !== moves.join()) ahead = moves;
    history.replaceState(null, "", "#/explorador" + (moves.length ? "/" + moves.join("-") : ""));
    draw();
  });
  const draw = () => {
    const m = d.masters, turn = d.position.turn;
    show();
    put($("#top"), h`<strong>${d.opening ? d.opening.name : moves.length ? "Fora das aberturas conhecidas" : "Posição inicial"}</strong>`);
    put($("#side"), h`<header><h1 class="h2">Explorador de mestres</h1><p class="muted small">${moves.length ? d.san.map((s, i) => (i % 2 ? "" : i / 2 + 1 + ". ") + fig(s, i % 2 ? "black" : "white")).join(" ") : "Faça um lance no tabuleiro ou escolha um da lista."}</p></header>
      <div class="scroll">
        ${d.error ? h`<div class="block"><p role="alert">${d.error}</p><div class="row"><button id="again">Tentar de novo</button></div></div>` : !m ? h`<div class="block"><p class="muted" role="status">Buscando partidas de mestres...</p></div>` : !m.total ? h`<div class="block"><p class="muted">Nenhuma partida de mestre chegou a esta posição.</p></div>` : h`
        <div class="block"><p>${m.total === 1 ? "1 partida de mestre nesta posição." : tx`${many(m.total)} partidas de mestres nesta posição.`}</p>${bar(m)}<p class="muted small">Vitórias das brancas, empates e vitórias das pretas.</p></div>
        <div class="block exp">${m.moves.map(x => h`<button data-m="${x.uci}"><b>${fig(x.san, turn)}</b><span class="num small muted">${many(x.total)}</span>${bar(x)}</button>`)}</div>
        ${m.games.length ? h`<div class="block"><h2 class="h3">Partidas de destaque</h2><ul class="games">${m.games.map(g => h`<li><a href="https://lichess.org/import/master/${g.id}/white" target="_blank" rel="noopener">${asIs(g.white.name)} (${g.white.rating}) x ${asIs(g.black.name)} (${g.black.rating})</a> <span class="muted small">${g.winner === "white" ? "1-0" : g.winner === "black" ? "0-1" : "½-½"}, ${g.year}</span></li>`)}</ul></div>` : ""}`}
        ${d.book.length ? h`<div class="block"><p class="small">No seu livro: ${list(d.book.slice(0, 4).map(b => `${fig(b.san, turn)} (${num(b.percent)}%)`))}.</p></div>` : ""}
        <div class="block"><p class="muted small">Partidas de mestres reunidas pelo Lichess. As principais aberturas já vêm com o programa, e as posições que você visita ficam guardadas para usar sem internet. As outras são buscadas no Lichess, que recebe só os lances do tabuleiro.</p></div>
      </div>
      <footer><div class="row fill"><button id="back" ${moves.length ? "" : "disabled"}>Voltar lance</button><button id="next" ${ahead.length > moves.length ? "" : "disabled"}>Avançar</button><button id="flip">Virar</button></div>
        <div class="row fill"><button id="study">Analisar</button><button class="primary" id="game">Jogar daqui</button></div></footer>`);
    $("#side").removeAttribute("aria-busy");
    main.querySelectorAll("[data-m]").forEach(b => {
      b.onclick = () => go([...moves, b.dataset.m]);
      b.onmouseenter = b.onfocus = () => { board.pos.arrows = [{ uci: b.dataset.m, kind: "info" }]; board.drawArrows(); };
      b.onmouseleave = b.onblur = () => { board.pos.arrows = []; board.drawArrows(); };
    });
    if ($("#again")) $("#again").onclick = () => go(moves);
    $("#back").onclick = () => go(moves.slice(0, -1));
    $("#next").onclick = () => go(ahead.slice(0, moves.length + 1));
    $("#flip").onclick = () => { side = other(side); show(); };
    $("#study").onclick = () => start({ kind: "analysis", moves });
    $("#game").onclick = guard(async () => {
      const f = await form("Jogar daqui", h`${botSelect(bots, 5)}${colorPicker(d.position.turn, false)}`, "Jogar");
      if (f) start({ kind: "play", bot: +f.bot, color: f.color, coach: true, moves });
    });
  };
  // A posição aparece logo; as partidas podem demorar, se vierem do Lichess.
  try { d = await api("/explorer?quick=true&play=" + moves.join(",")); draw(); } catch { /* o endereço tem um lance ilegal, e go avisa */ }
  await go(moves);
  if (!d) await go([]);
}

// --- Lições ----------------------------------------------------------------------
async function lessonsPage(id) {
  if (id) return lessonPage(id);
  const all = await api("/lessons"), done = all.filter(x => x.done).length;
  put(main, h`<div class="page"><header><h1>Lições</h1><p class="muted">Ideias curtas para entender o que fazer, com lances para você encontrar. ${done ? tx`${done} de ${all.length} concluídas.` : ""}</p></header>
    ${[...new Set(all.map(x => x.group))].map(g => h`<section><h2>${g}</h2><div class="cards">${all.filter(x => x.group === g).map(x => h`<article class="card">${mini(x.fen)}<div><h3>${x.name}</h3>
      <p class="small muted">${LEVEL_NAMES[x.level]}. ${tx`${x.steps} passos`}${x.done ? ". Concluída" : ""}</p><p class="small">${x.about}</p>
      <div class="row"><a class="btn ${x.done ? "" : "primary"}" href="#/licoes/${x.id}">${x.done ? "Rever" : "Começar"}</a></div></div></article>`)}</div></section>`)}</div>`);
}

async function lessonPage(id) {
  const d = await api("/lessons/" + id), n = d.steps.length;
  let i = 0, played = null, note = null;
  put(main, h`<div class="play"><div class="board-col"><div class="strip" id="top"></div><div class="board" id="board" role="application"></div><div class="strip"></div></div><aside class="side" id="side"></aside></div>`);
  const board = new Board($("#board"), uci => answer(uci));
  // O tabuleiro fica do lado de quem vai jogar neste passo ou no próximo que pedir um lance.
  const sideOf = k => (d.steps.slice(k).find(s => s.find) || [...d.steps.slice(0, k + 1)].reverse().find(s => s.find)).position.turn;
  const arrows = s => (s.arrows || []).map(uci => ({ uci, kind: "info" }));
  const show = (pos, extra = {}) => board.set({ ...pos, legal: {}, orientation: sideOf(i), ...extra });
  const ready = () => { const s = d.steps[i]; show(s.position, { arrows: arrows(s), legal: s.find ? s.position.legal : {} }); };
  const answer = async uci => {
    const s = d.steps[i], at = i;
    if (!s.find.includes(uci)) {
      note = { bad: true, text: "Não é a ideia desta lição. Tente de novo." };
      sound("bad"); ready(); return draw();
    }
    const a = s.after[uci];
    played = uci; note = { text: s.done };
    show(a.position, { last: uci }); moveSound(a.san); draw();
    if (!a.replied) return;
    await wait(900);
    if (i !== at || played !== uci || !board.el.isConnected) return;
    show(a.replied, { last: s.reply }); moveSound(a.reply_san);
  };
  const step = k => { i = k; played = null; note = null; ready(); draw(); };
  const finish = guard(async () => {
    await api("/lessons/" + id, {});
    sound("good");
    put($("#side"), h`<header><h1 class="h2">Lição concluída</h1><p class="muted small">${d.name}</p></header><div class="scroll"><div class="block"><p>Para fixar, procure essa ideia na sua próxima partida.</p></div></div>
      <footer><div class="row fill"><a class="btn" href="#/licoes">Todas as lições</a>${d.next ? h`<a class="btn primary" href="#/licoes/${d.next}">Próxima lição</a>` : ""}</div></footer>`);
  });
  const draw = () => {
    const s = d.steps[i], open = s.find && !played;
    put($("#side"), h`<header><h1 class="h2">${d.name}</h1><p class="muted small">${tx`Passo ${i + 1} de ${n}`}</p><progress max="${n}" value="${i + (open ? 0 : 1)}" aria-label="Andamento da lição"></progress></header>
      <div class="scroll"><div class="block lesson"><p>${s.text}</p>${open ? h`<p class="your-turn">${s.position.turn === "white" ? "Sua vez: jogue de brancas." : "Sua vez: jogue de pretas."}</p>` : ""}</div>
        ${note ? h`<div class="block" role="status"><p><strong>${note.bad ? "Ainda não." : "Isso!"}</strong> ${note.text}</p></div>` : ""}</div>
      <footer>${open ? h`<div class="row fill"><button id="hint">Dica</button><button id="reveal">Mostrar lance</button></div>` : ""}
        <div class="row fill"><button id="back" ${i ? "" : "disabled"}>Voltar</button><button class="primary" id="next" ${open ? "disabled" : ""}>${i === n - 1 ? "Concluir lição" : "Continuar"}</button></div></footer>`);
    $("#back").onclick = () => step(i - 1);
    $("#next").onclick = () => (i === n - 1 ? finish() : step(i + 1));
    if (!open) return;
    $("#hint").onclick = () => { note = { bad: false, hint: true, text: s.hint }; draw(); $(".block[role=status] strong").textContent = tr("Dica:"); };
    $("#reveal").onclick = () => { ready(); board.pos.arrows = [{ uci: s.find[0], kind: "best" }]; board.drawArrows(); };
  };
  step(0);
}

async function endgamesPage() {
  const d = await api("/home"), done = d.endgames.filter(e => e.done).length;
  const card = e => h`<article class="card">${mini(e.fen, e.color)}<div><h3>${e.name}</h3>
      <p class="small muted">${LEVEL_NAMES[e.level]}. ${e.goal === "win" ? tx`Vença jogando de ${COLOR[e.color]}` : tx`Empate jogando de ${COLOR[e.color]}`}${e.done ? ". Concluído" : ""}</p><p class="small">${e.idea}</p>
      <div class="row"><button class="${e.done ? "" : "primary"}" data-e="${e.id}">${e.done ? "Jogar de novo" : "Jogar"}</button></div></div></article>`;
  put(main, h`<div class="page"><header><h1>Finais</h1><p class="muted">Você joga contra o Stockfish em força máxima, sem margem para lances soltos. ${done ? tx`${done} de ${d.endgames.length} concluídos.` : ""}</p></header>
    ${Object.entries(ENDGAME_GROUPS).map(([g, name]) => h`<section><h2>${name}</h2><div class="cards">${d.endgames.filter(e => e.group === g).sort((a, b) => a.level - b.level).map(card)}</div></section>`)}</div>`);
  main.querySelectorAll("[data-e]").forEach(b => b.onclick = () => start({ kind: "endgame", ref: b.dataset.e }));
}

async function analysisPage() {
  const { accounts } = await api("/home"), SITES = { chesscom: "chess.com", lichess: "Lichess" }, last = prefs.get("site", "chesscom");
  put(main, h`<div class="page"><header><h1>Análise</h1><p class="muted">Explore posições com o motor ou traga uma partida que você jogou em outro lugar.</p></header>
    <section class="panel"><h2>Tabuleiro livre</h2><div><button class="primary" id="free">Abrir tabuleiro</button></div></section>
    <form class="panel" id="online"><section><h2>Suas partidas do chess.com ou do Lichess</h2><p class="muted">Traga suas últimas partidas para o treinador revisar. Os erros viram problemas e entram no seu progresso.</p>
      <div class="row"><select name="site" aria-label="Site">${Object.entries(SITES).map(([id, n]) => h`<option value="${id}" ${id === last ? "selected" : ""}>${n}</option>`)}</select>
        <input type="text" name="name" aria-label="Seu usuário no site" placeholder="Seu usuário no site" value="${accounts[last] || ""}" autocomplete="off" spellcheck="false" maxlength="30"><button class="primary">Buscar partidas</button></div>
      <p class="muted small">Só o nome de usuário é enviado, e só para o site escolhido. Não precisa de senha.</p><div id="found" aria-live="polite"></div></section></form>
    <form class="panel" id="pgn"><section><h2>Importar partida (PGN)</h2><textarea name="pgn" rows="6" aria-label="PGN" placeholder="1. e4 e5 2. Nf3 Nc6 ..."></textarea>
      <div class="row"><button class="primary">Importar</button><label class="btn">Escolher arquivo<input type="file" accept=".pgn,.txt" hidden></label></div></section></form>
    <form class="panel" id="fen"><section><h2>Começar de uma posição (FEN)</h2><input type="text" name="fen" aria-label="FEN" placeholder="${START}"><div><button>Abrir posição</button></div></section></form></div>`);
  $("#free").onclick = () => start({ kind: "analysis" });
  const online = $("#online"), box = $("#found");
  online.elements.site.onchange = e => { prefs.set("site", e.target.value); online.elements.name.value = accounts[e.target.value] || ""; put(box, ""); };
  online.onsubmit = async e => {
    e.preventDefault();
    const site = online.elements.site.value, name = online.elements.name.value.trim(), button = $("button", online);
    if (!name) return toast("Escreva seu nome de usuário.");
    button.disabled = true; put(box, h`<p class="muted">Buscando no ${SITES[site]}...</p>`);
    try {
      const games = await api("/online", { site, name });
      accounts[site] = name;
      const result = g => outcome(g.winner, g.color, g.reason);
      put(box, games.length ? h`<div class="list">${games.map((g, i) => h`<div class="session online"><div><strong>${g.white} x ${g.black}</strong><div class="muted small">${result(g)}. ${g.speed}, de ${COLOR[g.color]}</div></div>
        <span class="muted small when">${when(g.played_at)}</span><button type="button" class="${g.session ? "" : "primary"}" data-game="${i}">${g.session ? "Abrir" : "Importar"}</button></div>`)}</div>` : h`<p class="empty">Nenhuma partida encontrada para esse usuário.</p>`);
      box.querySelectorAll("[data-game]").forEach(b => b.onclick = guard(async () => {
        const { session, ...game } = games[+b.dataset.game];
        location.hash = "#/s/" + (session || (await api("/import", { site, ...game })).id);
      }));
    } catch (err) { put(box, h`<p class="empty">${err.message}</p>`); }
    button.disabled = false;
  };
  $("[type=file]").onchange = async e => { $("textarea").value = await e.target.files[0].text(); };
  $("#pgn").onsubmit = e => { e.preventDefault(); const pgn = $("textarea").value.trim(); if (pgn) start({ kind: "analysis", pgn }); else toast("Cole o PGN primeiro."); };
  $("#fen").onsubmit = e => { e.preventDefault(); const fen = $("[name=fen]").value.trim(); if (fen) start({ kind: "analysis", fen }); else toast("Cole o FEN primeiro."); };
}

const KINDS = { play: "Partidas", friend: "Com amigos", import: "Importadas", puzzles: "Problemas", opening: "Aberturas", endgame: "Finais", analysis: "Análises" };
async function historyPage(filter = "") {
  const all = await api("/sessions"), list = all.filter(s => !filter || s.kind === filter);
  put(main, h`<div class="page"><header><h1>Histórico</h1></header>
    <div class="row">${[["", "Tudo"], ...Object.entries(KINDS)].map(([k, n]) => h`<button data-f="${k}" aria-pressed="${k === filter}" class="${k === filter ? "primary" : ""}">${n}</button>`)}</div>
    ${list.length ? h`<div class="list">${list.map(sessionRow)}</div>` : h`<p class="empty">Nenhuma sessão aqui ainda. <a href="#/jogar">Jogue uma partida</a> para começar.</p>`}</div>`);
  main.querySelectorAll("[data-f]").forEach(b => b.onclick = guard(() => historyPage(b.dataset.f)));
  bindDelete(guard(() => historyPage(filter)));
}

async function progressPage() {
  const p = await api("/progress"), today = new Date().toLocaleDateString("sv");
  const bars = (rows, unit) => { const max = unit ? 100 : Math.max(...rows.map(r => r.count)); return h`<div class="bars">${rows.map(r => { const v = unit ? r.value : r.count;
    return h`<span>${r.name}</span><span class="track" title="${r.name}: ${num(v)}${unit}${unit ? tx` em ${r.count}` : ""}"><i class="fill-bar" style="width:${v / max * 100}%"></i></span><b>${num(v)}${unit}</b>`; })}</div>`; };
  const assess = (items, empty) => items.length ? h`<ul class="assess">${items.map((w, i) => h`<li><span>${w.text}</span>${w.go ? h`<a class="btn" href="#/${w.go}">Treinar</a>` : w.level || w.mine ? h`<button data-w="${i}">Treinar</button>` : ""}</li>`)}</ul>` : h`<p class="muted">${empty}</p>`;
  const record = (title, rows, first) => rows.length ? h`<section class="panel"><h2>${title}</h2><table><thead><tr><th>${first}</th><th class="num">V</th><th class="num">E</th><th class="num">D</th></tr></thead><tbody>
    ${rows.map(r => h`<tr><td>${r.name}${r.color ? h` <span class="muted small">${r.color === "white" ? "brancas" : "pretas"}</span>` : ""}</td><td class="num">${r.win}</td><td class="num">${r.draw}</td><td class="num">${r.loss}</td></tr>`)}</tbody></table></section>` : "";
  const RES = { win: "vitória", draw: "empate", loss: "derrota" };
  const days = p.journal.some(d => d.date === today) ? p.journal : [{ date: today, win: 0, draw: 0, loss: 0, solved: 0, tried: 0, studies: [], mistakes: 0, note: "" }, ...p.journal];
  const summary = d => {
    const n = d.win + d.draw + d.loss, parts = [];
    if (n) parts.push(n > 1 ? tx`${n} partidas (${d.win} V, ${d.draw} E, ${d.loss} D)` : tx`1 partida (${d.win} V, ${d.draw} E, ${d.loss} D)`, d.mistakes === 1 ? tr("1 erro sério") : tx`${d.mistakes} erros sérios`);
    if (d.tried) parts.push(tx`${d.solved} de ${d.tried} problemas certos de primeira`);
    if (d.studies.length) parts.push(tx`estudou ${list(d.studies)}`);
    return parts.length ? parts.join("; ") + "." : "Nenhum treino registrado.";
  };
  put(main, h`<div class="page"><header><h1>Progresso</h1><p class="muted">Calculado a partir das suas partidas e problemas. Variantes não entram no placar.</p></header>
    <div class="cols"><section class="panel"><h2>Pontos fortes</h2>${assess(p.strong, "Aparecem depois de algumas partidas e problemas.")}</section>
      <section class="panel" id="weak"><h2>A melhorar</h2>${assess(p.weak, "Ainda não há dados suficientes para apontar um padrão.")}</section></div>
    <section class="panel"><h2>Seu rating</h2>${p.ratings.length ? h`<div class="ratings">${p.ratings.map(r => { const n = r.history.length, d = n > 1 ? r.value - r.history[n - 2] : 0;
      return h`<div><span class="muted small">${r.name}</span><strong>${r.value}${r.provisional ? "?" : ""}</strong>${spark(r.history, r.name)}<span class="muted small">${r.games} ${r.id === "puzzles" ? (r.games > 1 ? "problemas" : "problema") : r.games > 1 ? "partidas" : "partida"}${d ? tx`, último ${(d > 0 ? "+" : "−") + Math.abs(d)}` : ""}</span></div>`; })}</div>
      <p class="muted small">O ponto de interrogação marca um rating provisório. Contam as partidas no modo Versus e os problemas novos. É uma estimativa deste programa: não equivale ao rating de sites ou da FIDE.</p>` : h`<p class="muted">Jogue no modo Versus ou resolva problemas para receber um rating em cada modalidade. <a href="#/jogar">Jogar</a></p>`}</section>
    <section class="panel"><h2>Precisão por partida</h2>${p.trend.length > 1 ? h`<div id="trend"></div><details><summary class="small muted">Ver como tabela</summary><table><thead><tr><th>Data</th><th>Adversário</th><th>Resultado</th><th class="num">Erros sérios</th><th class="num">Precisão</th></tr></thead><tbody>
      ${[...p.trend].reverse().map(g => h`<tr><td>${day(g.date)}</td><td><a href="#/s/${g.id}">${g.bot}</a></td><td>${RES[g.result]}</td><td class="num">${g.mistakes}</td><td class="num">${num(g.accuracy)}%</td></tr>`)}</tbody></table></details>` : h`<p class="muted">Termine duas partidas com o treinador ligado, ou revise-as, para ver a evolução.</p>`}</section>
    <div class="cols">${p.phases.length ? h`<section class="panel"><h2>Precisão por fase</h2>${bars(p.phases, "%")}</section>` : ""}
      ${p.themes.length ? h`<section class="panel"><h2>Acerto por tipo de problema</h2>${bars(p.themes, "%")}</section>` : ""}
      ${p.motifs.length ? h`<section class="panel"><h2>Tipos de erro mais comuns</h2>${bars(p.motifs, "")}</section>` : ""}
      ${record("Placar por adversário", p.bots, "Adversário")}${record("Suas aberturas", p.openings, "Abertura")}</div>
    <section class="panel"><h2>Diário de treino</h2>${days.map(d => h`<div class="day"><strong>${d.date === today ? "Hoje" : day(d.date, { weekday: "short", day: "numeric", month: "short" })}</strong><div><p>${summary(d)}</p><textarea rows="1" maxlength="2000" data-note="${d.date}" aria-label="Anotação de ${day(d.date)}" placeholder="O que você aprendeu?">${asIs(d.note)}</textarea></div></div>`)}</section></div>`);
  $("#weak").querySelectorAll("[data-w]").forEach(b => b.onclick = () => { const w = p.weak[b.dataset.w]; start(w.mine ? { kind: "puzzles", source: "mine", count: 10 } : { kind: "puzzles", level: w.level, count: 10 }); });
  main.querySelectorAll("[data-note]").forEach(a => a.onchange = guard(async () => { await api("/note", { date: a.dataset.note, text: a.value }); toast("Anotação salva."); }));
  if (p.trend.length > 1) trendChart($("#trend"), p.trend, RES);
}

function spark(values, name) {
  if (values.length < 2) return "";
  const lo = Math.min(...values), span = Math.max(40, Math.max(...values) - lo);
  return h`<svg viewBox="0 0 100 30" preserveAspectRatio="none" role="img" aria-label="${name}: de ${values[0]} a ${values.at(-1)}, entre ${lo} e ${Math.max(...values)}"><polyline points="${values.map((v, i) => `${i / (values.length - 1) * 100},${28 - (v - lo) / span * 26}`).join(" ")}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`;
}

function trendChart(el, rows, RES) {
  const lo = Math.min(60, Math.floor(Math.min(...rows.map(r => r.accuracy)) / 20) * 20), y = v => (100 - v) / (100 - lo) * 100, x = i => i / (rows.length - 1) * 100;
  const ticks = []; for (let v = lo; v <= 100; v += 20) ticks.push(v);
  put(el, h`<div class="trend">${ticks.map(v => h`<span class="y" style="top:${y(v) * 1.9}px">${v}%</span>`)}<div class="plot"><svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="Precisão nas últimas ${rows.length} partidas; valores na tabela abaixo">
    ${ticks.map(v => h`<line x1="0" x2="100" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)" vector-effect="non-scaling-stroke"/>`)}
    <polyline points="${rows.map((r, i) => `${x(i)},${y(r.accuracy)}`).join(" ")}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
    <line class="cur" y1="0" y2="100" stroke="var(--muted)" vector-effect="non-scaling-stroke" visibility="hidden"/></svg><i class="pt"></i><div class="tip" hidden></div></div></div><p class="muted small">Da partida mais antiga à mais recente. Clique num ponto para abrir a partida.</p>`);
  const svg = $("svg", el), pt = $(".pt", el), tip = $(".tip", el), cur = $(".cur", el), end = rows.length - 1;
  const dot = i => { pt.style.left = x(i) + "%"; pt.style.top = y(rows[i].accuracy) + "%"; };
  const idx = e => { const b = svg.getBoundingClientRect(); return Math.max(0, Math.min(end, Math.round((e.clientX - b.left) / b.width * end))); };
  dot(end);
  svg.style.cursor = "pointer";
  svg.onpointermove = e => {
    const i = idx(e), r = rows[i]; dot(i);
    cur.setAttribute("x1", x(i)); cur.setAttribute("x2", x(i)); cur.setAttribute("visibility", "visible");
    put(tip, h`<b>${num(r.accuracy)}%</b>${r.bot}, ${RES[r.result]}, ${day(r.date)}`);
    tip.hidden = false; tip.style.left = x(i) < 60 ? `calc(${x(i)}% + 10px)` : "auto"; tip.style.right = x(i) < 60 ? "auto" : `calc(${100 - x(i)}% + 10px)`;
  };
  svg.onpointerleave = () => { tip.hidden = true; cur.setAttribute("visibility", "hidden"); dot(end); };
  svg.onclick = e => { location.hash = "#/s/" + rows[idx(e)].id; };
}

// --- Sessão no tabuleiro -----------------------------------------------------------
let live = null; // tela de sessão aberta

class Screen {
  constructor(s, bots) {
    this.s = s; this.bots = bots; this.alive = true; this.busy = false;
    this.ply = s.moves.length;
    this.orientation = s.kind === "puzzles" ? s.puzzle.color : s.color || "white";
    this.note = null; this.hint = null; this.arrows = []; this.info = null; this.evals = {}; this.room = null;
    put(main, h`<div class="play"><div class="board-col"><div class="strip" id="top"></div><div class="evalbar" id="eval" hidden></div><div class="board" id="board" role="application"></div><div class="strip" id="bottom"></div></div><aside class="side" id="side"></aside></div>`);
    this.board = new Board($("#board"), uci => this.userMove(uci));
    this.runClock();
    this.draw();
    if (s.kind === "puzzles") return;
    if (s.kind === "analysis") this.engineLines();
    else if (s.kind === "friend") this.watchFriend();
    else this.opponent().then(() => this.coachPending());
  }

  async runClock() {
    while (this.alive) {
      const c = this.s.clock_now;
      if (tickClocks(c) && !this.busy) {
        await this.run(() => this.reload());
        if (this.s.status !== "active") sound("bad"); else await wait(300);
      }
      await wait(100);
    }
  }

  // Executa uma ação por vez e ignora respostas se a tela já mudou.
  async run(fn) {
    if (this.busy) return;
    this.busy = true;
    try { await fn(); } catch (e) { if (this.alive) { toast(e.message); await this.reload(); } }
    this.busy = false;
    if (this.alive) this.draw();
  }
  async reload() {
    try { this.s = await api("/sessions/" + this.s.id); this.ply = Math.min(this.ply, this.s.moves.length); } catch { /* o aviso já foi mostrado */ }
  }
  act(path, body = {}) { return api(`/sessions/${this.s.id}${path}`, body); }
  get atEnd() { return this.ply === this.s.moves.length; }
  fenAt(ply) { return ply ? this.s.moves[ply - 1].fen : this.s.initial_fen; }

  // --- Lances ---
  async userMove(uci) {
    const s = this.s;
    this.hint = null; this.note = null; this.arrows = [];
    if (s.kind === "puzzles") return this.solve(uci);
    if (!this.atEnd || (s.kind === "analysis" ? false : s.status !== "active")) {
      return this.run(async () => { const v = await this.act("/branch", { ply: this.ply, kind: "analysis", move: uci }); toast("Variante aberta. A original continua salva."); location.hash = "#/s/" + v.id; });
    }
    await this.run(async () => {
      const n = await this.act("/move", { uci, ply: s.moves.length });
      this.s = n;
      if (n.wrong) {
        sound("bad");
        this.note = { code: "mistake", label: "Fora da linha", text: n.wrong.text };
        this.arrows = [{ uci: n.wrong.uci, kind: "info" }];
        return;
      }
      if (n.status !== "active" && n.moves.length === s.moves.length) return; // o tempo acabou antes do lance
      this.ply = n.moves.length;
      moveSound(n.moves.at(-1).san);
      this.draw();
      await this.opponent(true);
    });
    this.s.kind === "analysis" ? this.engineLines() : this.coachPending();
  }

  // --- Partida com um amigo ---
  async watchFriend() {
    while (this.alive) {
      try {
        const r = await api("/friend/" + this.s.id);
        if (!this.alive) return;
        const news = JSON.stringify(r) !== JSON.stringify(this.room), seat = !!r.guest !== !!this.room?.guest;
        if (!this.busy) {
          this.room = r;
          if (r.plies !== this.s.moves.length || r.status !== this.s.status) {
            const n = this.s.moves.length, follow = this.atEnd;
            this.s = await api("/sessions/" + this.s.id);
            if (follow) this.ply = this.s.moves.length;
            if (this.s.moves.length > n) moveSound(this.s.moves.at(-1).san);
            this.draw();
          } else if (seat) { if (r.guest) { sound("good"); this.s = await api("/sessions/" + this.s.id); } this.draw(); }
          else if (news) { this.drawStrips(this.fenAt(this.ply), turnOf(this.fenAt(this.ply))); this.drawSide(); }
        }
        if (!r.open && r.status !== "active") return;
      } catch { /* tenta de novo no próximo ciclo */ }
      await wait(1000);
    }
  }
  friendBlock() {
    const s = this.s, r = this.room, foe = s.names.guest;
    if (!r) return "";
    if (s.status !== "active") return r.open && r.guest ? h`<div class="block"><p class="small muted">${foe} continua na sala. Dá para pedir revanche.</p><div class="row"><button data-a="close">Fechar sala</button></div></div>` : "";
    if (!r.open) return h`<div class="block"><h3>Convite fechado</h3><p>Abra um novo convite para continuar a partida de onde parou.</p><div class="row"><button class="primary" data-a="invite">Abrir convite</button></div></div>`;
    if (!r.guest) return h`<div class="block"><h3>Convide seu amigo</h3><p>Envie este link. Ele abre no navegador do celular ou do computador, sem instalar nada.</p>
      <input type="text" id="link" readonly value="${r.url}" aria-label="Link do convite"><div class="row"><button class="primary" data-a="copy">Copiar link</button></div>
      <p class="muted small">Os dois precisam estar na mesma rede Wi-Fi. Se o Windows perguntar, permita o acesso em redes privadas.</p><p class="muted small">Esperando alguém entrar...</p></div>`;
    return h`${r.draw === other(s.color) ? h`<div class="block"><p><strong>${foe} propõe empate.</strong> Se não quiser, continue jogando.</p><div class="row"><button class="primary" data-a="draw">Aceitar empate</button></div></div>` : ""}
      ${r.draw === s.color ? h`<div class="block"><p>Você propôs empate. Esperando ${foe} responder.</p></div>` : ""}
      ${!r.online ? h`<div class="block"><p>${foe} saiu da página. A partida espera a volta.</p><p class="muted small">O mesmo aparelho volta sozinho ao abrir o link. Em outro aparelho, use um novo convite.</p><div class="row"><button data-a="invite">Novo convite</button></div></div>` : ""}`;
  }
  invite() {
    return this.run(async () => { this.s = await api("/friend", { session: this.s.id }); this.room = await api("/friend/" + this.s.id); });
  }
  async copyLink() {
    try { await navigator.clipboard.writeText(this.room.url); toast("Link copiado."); }
    catch { $("#link").select(); toast("Selecionei o link. Use Ctrl+C para copiar."); }
  }

  async opponent(inRun) {
    const s = this.s;
    if (["analysis", "friend"].includes(s.kind) || s.status !== "active" || s.position.turn === s.color) return;
    const go = async () => {
      this.thinking = true; this.draw();
      try {
        const [n] = await Promise.all([this.act("/reply"), wait(this.s.clock ? 0 : 350)]);
        if (!this.alive) return;
        const follow = this.atEnd;
        const moved = n.moves.length > this.s.moves.length;
        this.s = n;
        if (follow) this.ply = n.moves.length;
        if (moved) moveSound(n.moves.at(-1).san);
      } finally { this.thinking = false; }
    };
    return inRun ? go() : this.run(go);
  }

  // Avalia em segundo plano os lances ainda sem comentário.
  async coachPending() {
    if (this.coaching || !this.s.coach || !["play", "endgame"].includes(this.s.kind)) return;
    this.coaching = true;
    try {
      for (;;) {
        const i = this.s.moves.findLastIndex(m => !m.feedback);
        if (i < 0 || !this.alive || i < this.s.moves.length - 6) break;
        await this.evaluate(i + 1);
        if (this.alive) this.draw();
      }
    } catch { /* o lance foi desfeito; o próximo dispara de novo */ }
    this.coaching = false;
  }
  async evaluate(ply) {
    const r = await this.act("/coach", { ply }), m = this.s.moves[ply - 1];
    if (m) Object.assign(m, { feedback: r.feedback, eval: r.eval });
  }

  async engineLines() {
    const fen = this.fenAt(this.ply), me = (this.lineReq = {});
    this.info = null; this.draw();
    await wait(120);
    if (this.lineReq !== me || !this.alive) return;
    try {
      const r = await api("/analyze", { fen, chess960: !!this.s.chess960 });
      if (this.lineReq !== me || !this.alive) return;
      this.info = r; this.draw();
    } catch (e) { toast(e.message); }
  }

  go(ply) {
    ply = Math.max(0, Math.min(this.s.moves.length, ply));
    if (ply === this.ply) return;
    if (ply === this.ply + 1) moveSound(this.s.moves[ply - 1].san);
    this.ply = ply; this.hint = null; this.arrows = []; this.note = null; this.reading = null;
    this.draw();
    if (this.s.kind === "analysis") this.engineLines();
  }

  // --- Ajuda ---
  askHint() {
    return this.run(async () => {
      const level = this.hint ? 2 : 1, r = await this.act("/hint", { level });
      this.hint = { ...r, level };
      this.arrows = r.uci ? [{ uci: r.uci, kind: "info" }] : [];
    });
  }
  explain() {
    return this.run(async () => {
      const fen = this.fenAt(this.ply), color = this.s.color || turnOf(fen);
      this.reading = { ...await api("/explain", { fen, color, chess960: !!this.s.chess960, you: !!this.s.color }), of: this.s.color ? "" : tx` das ${COLOR[color]}` };
      this.hint = null; this.arrows = []; // a dica aberta esconderia a explicação
    });
  }
  undo() {
    return this.run(async () => {
      this.s = await this.act("/undo"); this.ply = this.s.moves.length;
      this.note = this.hint = this.reading = null; this.arrows = [];
    }).then(() => this.s.kind === "analysis" && this.engineLines());
  }
  async retry(ply) {
    // Volta ao momento do erro. Na última jogada desfaz; antes disso, abre uma variante.
    if (this.s.kind !== "analysis" && this.s.status === "active" && ply >= this.s.moves.length - 1) return this.undo();
    return this.branch(ply - 1);
  }
  async checkpoint() {
    const ply = this.ply, f = await form("Marcar checkpoint", h`<label>Nome<input type="text" name="name" maxlength="60" placeholder="Lance ${Math.floor(ply / 2) + 1}" autofocus></label><p class="muted small">Você poderá voltar a esta posição e jogar variantes a partir dela.</p>`, "Salvar");
    if (f) this.run(async () => { this.s = await this.act("/checkpoints", { ply, name: f.name }); toast("Checkpoint salvo."); });
  }
  async branch(ply) {
    const d = this.s, turn = this.fenAt(ply).includes(" w ") ? "white" : "black";
    const f = await form("Jogar uma variante daqui", h`<p class="muted">Abre uma nova partida a partir desta posição. A original não muda.</p>${botSelect(this.bots, d.bot && d.kind !== "endgame" ? d.bot : d.kind === "endgame" ? 8 : 3)}${colorPicker(d.color || turn, false)}`, "Jogar daqui");
    if (f) this.run(async () => { const v = await this.act("/branch", { ply, kind: "play", bot: +f.bot, color: f.color }); location.hash = "#/s/" + v.id; });
  }
  analyseFrom(ply) { return this.run(async () => { const v = await this.act("/branch", { ply, kind: "analysis" }); location.hash = "#/s/" + v.id; }); }
  async resign() {
    if (await ask("Desistir da partida?", this.s.versus ? "Ela conta como derrota no rating, mas você ainda pode revisar." : "Ela conta como derrota, mas você ainda pode revisar.", "Desistir")) this.run(async () => { this.s = await this.act("/resign"); });
  }

  review() {
    return this.run(async () => {
      const n = this.s.moves.length;
      for (let ply = 1; ply <= n && this.alive; ply++) {
        this.progress = [ply, n];
        if (ply % 2) this.drawSide();
        if (!this.s.moves[ply - 1].feedback) await this.evaluate(ply);
      }
      this.progress = null;
      if (!this.alive) return;
      this.s = await this.act("/review");
      if (this.s.new_mistakes) toast(this.s.new_mistakes > 1 ? tx`${this.s.new_mistakes} erros viraram problemas para treinar.` : "1 erro virou problema para treinar.");
    }).finally(() => (this.progress = null));
  }
  nextMistake() {
    const mine = m => !this.s.color || m.color === this.s.color, bad = m => m.feedback && BAD.includes(m.feedback.code) && mine(m);
    let i = this.s.moves.findIndex((m, k) => k >= this.ply && bad(m));
    if (i < 0) i = this.s.moves.findIndex(bad);
    if (i < 0) return toast("Nenhum erro nesta partida.");
    this.go(i + 1);
  }

  // --- Problemas ---
  async rushSolve(uci) {
    await this.run(async () => {
      const n = await this.act("/solve", { uci, ply: this.s.step }), next = n.results.length !== this.s.results.length;
      if (n.frames.length) sound(!n.correct ? "bad" : next ? "good" : "move");
      if (next) this.flash = n.correct ? "ok" : "no";
      this.s.clock_now = n.clock_now; this.s.results = n.results;
      this.drawSide();
      await this.playFrames(n.frames);
      if (next) await wait(n.correct ? 150 : 450);
      this.s = n; this.flash = null;
      this.orientation = n.puzzle.color;
      if (n.status !== "active") sound("check");
    });
  }
  async solve(uci) {
    if (this.s.rush) return this.rushSolve(uci);
    await this.run(async () => {
      const n = await this.act("/solve", { uci, ply: this.s.step });
      this.s = n;
      if (!n.correct) { sound("bad"); this.refutation = n; await this.showRefutation(); return; }
      this.refutation = null;
      sound(n.solved_current ? "good" : "move");
      this.note = n.solved_current ? { code: "best", label: n.failed ? "Agora sim" : "Resolvido", text: n.text } : { code: "good", label: "Certo, continue", text: "Procure o próximo lance." };
      await this.playFrames(n.frames);
    });
  }
  // Mostra a resposta do adversário, volta até o ponto do erro e libera nova tentativa.
  async showRefutation() {
    const { frames, text } = this.refutation, start = { fen: this.s.position.fen, uci: this.s.puzzle.last };
    const demo = (this.demo = { frames, at: 0, text });
    const pause = async ms => { for (let t = 0; t < ms && !demo.skip && this.alive; t += 50) await wait(50); };
    const show = (f, arrow) => this.board.set({ fen: f.fen, orientation: this.orientation, last: f.uci, arrows: arrow ? [{ uci: f.uci, kind: "wrong" }] : [] });
    this.hint = null; this.arrows = [];
    for (let i = 0; i < frames.length; i++) {
      if (demo.skip || !this.alive) break;
      demo.at = i;
      show(frames[i], i % 2 === 1);
      if (i) moveSound(frames[i].san);
      this.drawSide();
      await pause(i ? 1300 : 700);
    }
    if (!this.alive) return;
    await pause(900);
    demo.back = true;
    this.drawSide();
    for (let i = demo.at - 1; i >= 0 && !demo.skip && this.alive; i--) { show(frames[i]); await pause(350); }
    if (!this.alive) return;
    show(start);
    this.demo = null;
    this.note = { code: "mistake", label: "Tente de novo", text };
  }
  async playFrames(frames) {
    for (const [i, f] of frames.entries()) {
      if (i) await wait(420);
      if (!this.alive) return;
      this.board.set({ fen: f.fen, orientation: this.orientation, last: f.uci });
    }
  }
  reveal() {
    return this.run(async () => {
      this.refutation = null;
      this.hint = null; this.arrows = [];
      const n = await this.act("/reveal"); this.s = n;
      this.note = { code: "book", label: "Solução", text: n.text };
      await this.playFrames(n.frames);
      this.s.position.fen = n.frames.at(-1).fen; this.s.puzzle.last = n.frames.at(-1).uci;
    });
  }
  next() {
    return this.run(async () => {
      this.refutation = null;
      this.s = await this.act("/next"); this.note = this.hint = null; this.arrows = [];
      this.orientation = this.s.puzzle.color;
    });
  }

  // O PGN sai do servidor em português: traduz os comentários e os nomes do cabeçalho.
  async savePgn(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error("Algo deu errado. Tente de novo.");
    const text = (await res.text()).replace(/\{([^}]*)\}/g, (_, c) => `{${c.replace(/\s+/g, " ").replace(/^(\s*)((?:(?!\[%).)*)/, (_, a, b) => a + tr(b))}}`)
      .replace(/^\[(Event|White|Black) "(.*)"\]$/gm, (_, k, v) => `[${k} "${tr(v)}"]`);
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type: "application/x-chess-pgn" })), download: `${this.s.id}.pgn` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // --- Desenho ---
  draw() {
    if (!this.alive) return;
    const s = this.s, puzzle = s.kind === "puzzles";
    const m = !puzzle && this.ply ? s.moves[this.ply - 1] : null;
    const fen = puzzle ? s.position.fen : this.fenAt(this.ply);
    const turn = fen.includes(" w ") ? "white" : "black";
    let legal = {};
    if (puzzle) legal = s.solved_current || s.status !== "active" ? {} : s.position.legal;
    else if (this.busy || this.thinking) legal = {};
    else if (this.atEnd) legal = s.kind === "analysis" || (s.status === "active" && turn === s.color && (s.kind !== "friend" || this.room?.guest)) ? s.position.legal : {};
    else if (s.kind === "analysis" && this.info) legal = this.info.position.legal;
    if (this.busy && puzzle) legal = {};
    let arrows = [...this.arrows];
    const showCoach = m?.feedback && (s.coach || s.summary);
    if (showCoach && BAD.includes(m.feedback.code) && !this.hint && (s.kind === "analysis" || s.status !== "active" || !this.atEnd))
      arrows.push({ uci: m.feedback.best_uci, kind: "best" });
    if (s.kind === "opening" && s.next && this.atEnd && turn === s.color && !this.busy) arrows = [{ uci: s.next, kind: "best" }];
    if (s.kind === "analysis" && this.info?.analysis.best_move && !arrows.length) arrows.push({ uci: this.info.analysis.best_move, kind: "info" });
    const check = this.atEnd && !puzzle || puzzle ? s.position.check : m && /[+#]/.test(m.san) ? Object.entries(parseFen(fen)).find(([, c]) => c === (turn === "white" ? "wK" : "bK"))[0] : null;
    this.board.set({
      fen, legal, orientation: this.orientation, last: puzzle ? s.puzzle.last : m?.uci, check, arrows, hint: this.hint && !this.hint.uci ? this.hint.from : null,
      tag: showCoach ? { sq: m.uci.slice(2, 4), code: m.feedback.code, icon: TAGS[m.feedback.code] } : null,
      label: tx`Vez das ${COLOR[turn]}.` + (m ? tx` Último lance: ${m.san}.` : ""),
    });
    this.drawStrips(fen, turn);
    this.drawEval();
    this.drawSide();
  }

  drawStrips(fen, turn) {
    const s = this.s, bot = this.bots.find(b => b.id === s.bot);
    const strip = color => {
      const me = color[0], { taken, diff } = material(fen, color);
      const mine = s.kind === "puzzles" ? s.puzzle.color : s.color, versus = !!mine;
      const name = versus ? (color === mine ? "Você" : bot?.name || s.names?.guest || "Adversário") : s.headers?.[color === "white" ? "White" : "Black"] || (color === "white" ? "Brancas" : "Pretas");
      const img = bot && color !== mine ? botImg(s.bot, color) : pieceUrl(me + "K");
      const waiting = versus && turn === mine && color === mine && Object.keys(this.board.pos.legal).length;
      return h`<img class="avatar" src="${img}" alt=""><strong>${name}</strong>${versus ? h`<span class="muted small">${COLOR[color]}</span>` : ""}<span class="captured">${s.initial_fen === START || (s.chess960 && s.kind !== "analysis") ? taken : ""}</span>${diff > 0 && s.kind !== "puzzles" ? h`<span class="muted small">+${diff}</span>` : ""}
        ${this.thinking && turn === color ? h`<span class="thinking">pensando...</span>` : s.kind === "friend" && s.status === "active" && color !== mine && this.room?.guest && turn === color ? h`<span class="thinking">${this.room.online ? "jogando..." : "fora da página"}</span>` : waiting ? h`<span class="your-turn">Sua vez</span>` : ""}${s.rush ? (color === this.orientation ? clockTag(s.clock_now, "white") : "") : clockTag(s.clock_now, color)}`;
    };
    put($("#top"), strip(other(this.orientation)));
    put($("#bottom"), strip(this.orientation));
    tickClocks(s.clock_now);
  }

  // Barra: sempre na análise e na revisão; durante a partida, só se estiver ligada.
  get barOn() {
    const s = this.s;
    if (s.kind === "analysis" || s.summary) return true;
    if (s.kind === "friend") return s.status === "active" && s.eval_bar;
    return ["play", "endgame"].includes(s.kind) && !s.versus && prefs.get("eval", false);
  }
  drawEval() {
    const el = $("#eval"), m = this.ply ? this.s.moves?.[this.ply - 1] : null, on = this.barOn;
    el.hidden = !on;
    if (!on) return;
    const analysis = this.s.kind === "analysis", fen = this.fenAt(this.ply);
    const score = (analysis && this.info?.analysis.score) || m?.eval || this.evals[fen];
    if (score || !el.firstChild) evalBar(el, score, this.orientation);
    else el.classList.toggle("flip", this.orientation === "black");
    if (!score && !analysis) this.quickEval(fen, this.ply);
  }
  async quickEval(fen, ply) {
    if (this.evalReq === fen) return;
    this.evalReq = fen;
    try { this.evals[fen] = await api(`/sessions/${this.s.id}/eval/${ply}`); } catch { return; /* o lance foi desfeito */ }
    if (this.alive) this.drawEval();
  }

  speech(head, text, extra, img) {
    return h`<div class="block"><div class="speech">${img ? h`<img src="${img}" alt="">` : h`<img class="coach" src="${COACH_IMG}" alt="Treinador">`}<div>${head ? h`<div class="verdict">${head}</div>` : ""}<p>${text}</p>${extra}</div></div></div>`;
  }

  coachBlock() {
    const s = this.s, m = this.ply ? s.moves[this.ply - 1] : null;
    if (this.hint) return this.speech("Dica", this.hint.text, this.hint.level < 2 ? h`<div class="row" style="margin-top:8px"><button data-a="hint">Mostrar o lance</button></div>` : "");
    if (this.note) return this.speech(h`${tag(this.note.code)} ${this.note.label}`, this.note.text);
    if (this.reading) {
      const r = this.reading, list = (items, cls) => h`<ul class="pc-list">${items.map(t => h`<li class="${cls}">${t}</li>`)}</ul>`;
      const calm = r.plan && !r.pros.length && !r.cons.length && !r.threat ? "Nada se destaca ainda. Desenvolva as peças e proteja o rei." : "";
      return this.speech(r.verdict, calm, h`${r.pros.length ? h`<strong class="small">Vantagens${r.of}</strong>${list(r.pros, "pro")}` : ""}${r.cons.length ? h`<strong class="small">Problemas${r.of}</strong>${list(r.cons, "con")}` : ""}
        ${r.threat ? h`<p style="margin-top:8px">${r.threat}</p>` : ""}${r.plan ? h`<p style="margin-top:8px">${r.plan}</p><p class="muted small">Sequência: ${r.line.join(" ")}</p>` : ""}`);
    }
    if (s.kind === "opening") {
      if (s.status === "finished") return this.speech(s.errors > 1 ? tx`Linha concluída com ${s.errors} deslizes` : s.errors ? "Linha concluída com 1 deslize" : "Linha concluída sem erros", s.idea, h`
        ${s.missed?.length ? h`<p style="margin-top:8px">Você errou em: ${s.missed.join(", ")}.</p>` : ""}<p class="muted small" style="margin-top:6px">${s.guided ? "Pratique de memória para fixar." : tx`Volta para revisão ${inDays(s.due)}.`}</p>`);
      return this.speech(null, s.idea, s.guided ? "" : h`<p class="muted small">Jogue a linha de memória.</p>`);
    }
    if (!s.coach && !s.summary) return "";
    // Durante a partida, o comentário que interessa é o do seu último lance.
    let ply = this.ply;
    if (this.atEnd && s.status === "active" && s.color && m && m.color !== s.color) ply--;
    const mv = ply ? s.moves[ply - 1] : null;
    if (!mv) return s.kind === "endgame" ? this.speech(s.goal === "win" ? "Objetivo: vencer" : "Objetivo: empatar", s.idea) :
      s.kind === "analysis" ? "" : s.kind === "import" ? (s.summary ? "" : this.speech(null, "Clique em Revisar partida. Mostro onde ela virou, e seus erros viram problemas.")) : this.speech(null, "Boa partida. Comento cada lance seu e, se quiser, dou dicas ou deixo você voltar.");
    if (!mv.feedback) return this.coaching || this.busy ? this.speech(null, "Avaliando o lance...") : "";
    const f = mv.feedback, bad = BAD.includes(f.code), mine = !s.color || mv.color === s.color;
    // Textos falam com quem jogou; no lance do adversário mostramos só a classificação e a alternativa.
    const text = mine || !bad ? f.text : tx`O adversário errou. Melhor era ${fig(f.best_san, mv.color)}.`;
    return this.speech(h`${tag(f.code)} ${fig(mv.san, mv.color)}: ${low(f.label)}`, text, h`
      ${mine && (f.pros.length || f.cons.length) ? h`<ul class="pc-list" style="margin-top:6px">${f.pros.map(t => h`<li class="pro">${t}</li>`)}${f.cons.map(t => h`<li class="con">${t}</li>`)}</ul>` : ""}
      ${bad ? h`<p class="muted small" style="margin-top:6px">Linha melhor: ${figs(f.best_line, mv.color)}</p>` : ""}
      ${bad && mine && s.color ? h`<div class="row" style="margin-top:8px"><button data-retry="${ply}">Tentar de novo</button></div>` : ""}`);
  }

  movesBlock() {
    const s = this.s, first = s.initial_fen.includes(" b ") ? 1 : 0, no = +s.initial_fen.split(" ")[5] || 1, cells = [];
    const flags = new Set((s.checkpoints || []).map(c => c.ply)), show = s.coach || s.summary;
    if (!s.moves.length) return h`<p class="block muted small">Os lances aparecem aqui.</p>`;
    s.moves.forEach((m, i) => {
      const k = i + first;
      if (k % 2 === 0 || !i) cells.push(h`<span>${no + Math.floor(k / 2)}.</span>`);
      if (!i && first) cells.push(h`<span>...</span>`);
      const f = show && m.feedback;
      cells.push(h`<button data-ply="${i + 1}" ${i + 1 === this.ply ? h`aria-current="true"` : ""}>${fig(m.san, m.color)}${f && (BAD.includes(f.code) || (s.summary && f.code === "best")) ? tag(f.code) : ""}${flags.has(i + 1) ? h`<span class="flag" title="Checkpoint">⚑</span>` : ""}${s.summary && m.eval ? h`<small>${this.score(m.eval)}</small>` : ""}</button>`);
    });
    return h`<div class="moves">${cells}</div>`;
  }

  checkpointsBlock() {
    const s = this.s, pts = s.checkpoints || [], vars = s.variations || [];
    if (!pts.length && !vars.length && !s.parent) return "";
    return h`<div class="block"><h3>Checkpoints e variantes</h3>${s.parent ? h`<p class="small">Variante de <a href="#/s/${s.parent.id}">${s.parent.title}</a>, a partir do lance ${Math.floor(s.parent.ply / 2) + 1}.</p>` : ""}
      ${pts.map(c => h`<div class="row between"><button class="quiet" data-ply="${c.ply}">⚑ ${c.name}</button><span class="row"><button data-branch="${c.ply}">Jogar daqui</button><button class="quiet" data-unflag="${c.ply}" aria-label="Remover checkpoint ${c.name}">✕</button></span></div>`)}
      ${vars.map(v => h`<div class="small"><a href="#/s/${v.id}">${v.kind === "play" ? "Partida" : "Análise"} desde o lance ${Math.floor(v.from_ply / 2) + 1}</a> <span class="muted">${status(v)}</span></div>`)}</div>`;
  }

  reviewBlock() {
    const s = this.s, r = s.summary;
    if (this.progress) return h`<div class="block"><p>Revisando lance ${this.progress[0]} de ${this.progress[1]}</p><progress value="${this.progress[0]}" max="${this.progress[1]}"></progress></div>`;
    if (!r) return "";
    const versus = !!s.color, a = versus ? s.color : "white", b = other(a);
    const rows = Object.keys(LABELS).filter(c => r[a].counts[c] || r[b].counts[c]);
    return h`<div class="block">${r.advice ? h`<p>${r.advice}</p>` : ""}<div class="acc"><span class="muted small">Precisão</span><span class="n small">${versus ? "Você" : "Brancas"}</span><span class="n small">${versus ? "Adversário" : "Pretas"}</span>
      <span></span><span class="n hero">${num(r[a].accuracy ?? "–")}</span><span class="n hero">${num(r[b].accuracy ?? "–")}</span>
      ${rows.map(c => h`<span class="lbl">${tag(c)} ${LABELS[c]}</span><span class="n">${r[a].counts[c]}</span><span class="n">${r[b].counts[c]}</span>`)}</div></div>
      <div class="block"><h3>${versus ? "Sua chance de vitória" : "Chance de vitória das brancas"}</h3>${this.graph()}<p class="muted small">${versus ? "Nos lances, + é vantagem sua e − do adversário." : "Nos lances, + é vantagem das brancas e − das pretas."}</p></div>`;
  }

  // Avaliação do ponto de vista do usuário; na análise livre, das brancas.
  score(e) {
    if (this.s.color !== "black" || !e.value) return e.display.replace("-", "−");
    if (e.type === "mate") return (e.value > 0 ? "−" : "") + "M" + Math.abs(e.value);
    return (e.value > 0 ? "−" : "+") + Math.abs(e.value / 100).toFixed(2);
  }

  graph() {
    const flip = this.s.color === "black" ? -1 : 1;
    const p = this.s.moves.map(m => 100 / (1 + Math.exp(-.00368208 * flip * Math.max(-1000, Math.min(1000, m.eval.cp_equiv)))));
    const x = i => p.length > 1 ? (i / (p.length - 1)) * 100 : 50, pts = p.map((v, i) => `${x(i).toFixed(2)},${(100 - v).toFixed(2)}`).join(" ");
    const at = this.ply ? x(this.ply - 1) : 0;
    return h`<div class="graph"><svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="Chance de vitória lance a lance; os valores estão na lista de lances">
      <line x1="0" x2="100" y1="50" y2="50" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="6 4" vector-effect="non-scaling-stroke"/>
      <polygon points="0,100 ${pts} 100,100" fill="var(--accent)" opacity=".12"/><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      <line class="cur" x1="${at}" x2="${at}" y1="0" y2="100" stroke="var(--text)" stroke-width="1" vector-effect="non-scaling-stroke"/></svg><div class="tip" hidden></div></div>`;
  }

  bindGraph() {
    const g = $(".graph");
    if (!g) return;
    const svg = $("svg", g), tip = $(".tip", g), cur = $(".cur", g), n = this.s.moves.length, home = cur.getAttribute("x1");
    const idx = e => { const b = svg.getBoundingClientRect(); return Math.max(0, Math.min(n - 1, Math.round((e.clientX - b.left) / b.width * (n - 1)))); };
    svg.onpointermove = e => {
      const i = idx(e), m = this.s.moves[i], x = n > 1 ? i / (n - 1) * 100 : 50;
      cur.setAttribute("x1", x); cur.setAttribute("x2", x);
      tip.hidden = false; put(tip, h`${this.score(m.eval)} ${Math.floor(i / 2) + 1}${m.color === "white" ? "." : "..."} ${fig(m.san, m.color)}`);
      tip.style.left = x < 50 ? x + 2 + "%" : "auto"; tip.style.right = x < 50 ? "auto" : 102 - x + "%";
    };
    svg.onpointerleave = () => { tip.hidden = true; cur.setAttribute("x1", home); cur.setAttribute("x2", home); };
    svg.onclick = e => this.go(idx(e) + 1);
  }

  linesBlock() {
    if (this.s.kind !== "analysis") return "";
    if (!this.info) return h`<div class="block"><p class="muted small">Analisando...</p></div>`;
    const a = this.info.analysis;
    return h`<div class="block"><p class="muted small">${a.engine}${a.depth ? tx`, profundidade ${a.depth}` : ""}. + é vantagem das brancas, − das pretas.</p>${a.lines.map(l => h`<button class="line" data-uci="${l.pv_uci[0]}"><b>${this.score(l.score)}</b><span>${figs(l.pv_san, turnOf(this.fenAt(this.ply)))}</span></button>`)}
      ${this.info.book.length ? h`<p class="small"><span class="muted">No livro:</span> ${this.info.book.map(b => `${fig(b.san, turnOf(this.fenAt(this.ply)))} ${Math.round(b.percent)}%`).join(", ")}</p>` : ""}</div>`;
  }

  drawSide() {
    const s = this.s, side = $("#side");
    if (!side) return;
    const scroll = $(".scroll", side)?.scrollTop || 0;
    if (s.kind === "puzzles") this.drawPuzzleSide(side);
    else this.drawGameSide(side);
    const on = (sel, fn) => side.querySelectorAll(sel).forEach(b => b.onclick = () => fn(b));
    const acts = {
      hint: () => this.askHint(), explain: () => this.explain(), undo: () => this.undo(), resign: () => this.resign(),
      flip: () => { this.orientation = other(this.orientation); this.draw(); }, flag: () => this.checkpoint(), branch: () => this.branch(this.ply),
      analyse: () => this.analyseFrom(this.ply), review: () => this.review(), mistake: () => this.nextMistake(), replay: () => this.run(() => this.showRefutation()), skip: () => { if (this.demo) this.demo.skip = true; }, reveal: () => this.reveal(), next: () => this.next(),
      first: () => this.go(0), prev: () => this.go(this.ply - 1), fwd: () => this.go(this.ply + 1), last: () => this.go(s.moves.length),
      eval: () => { prefs.set("eval", !prefs.get("eval", false)); this.draw(); },
      invite: () => this.invite(), copy: () => this.copyLink(),
      draw: () => this.run(async () => { this.s = await api(`/friend/${s.id}/draw`, {}); this.room = await api("/friend/" + s.id); }),
      close: () => this.run(async () => { await api("/friend", null, "DELETE"); this.room = null; }),
      rematch: () => this.run(async () => { const n = await api(`/friend/${s.id}/rematch`, {}); location.hash = "#/s/" + n.id; }),
      train: () => start({ kind: "puzzles", source: "mine", count: 10, game: s.id }),
      again: () => start(s.kind === "play" ? { kind: "play", bot: s.bot, color: other(s.color), coach: s.coach, versus: !!s.versus, time: s.time || "none", chess960: !!s.chess960 } : { kind: s.kind, ref: s.ref }),
      nextLine: () => start({ kind: "opening", ref: s.due_next }),
      practice: () => start({ kind: "opening", ref: s.ref, guided: false }),
      rush: () => start({ kind: "puzzles", rush: s.rush.limit }), missed: () => start({ kind: "puzzles", source: "missed", game: s.id }),
      more: () => start({ kind: "puzzles", count: s.total, theme: s.theme, level: s.level ?? +(s.title.match(/\d/) || [2])[0] }),
    };
    on("[data-a]", b => acts[b.dataset.a]());
    on("[data-ply]", b => this.go(+b.dataset.ply));
    on("[data-retry]", b => this.retry(+b.dataset.retry));
    on("[data-branch]", b => this.branch(+b.dataset.branch));
    on("[data-unflag]", b => this.run(async () => { this.s = await api(`/sessions/${s.id}/checkpoints/${b.dataset.unflag}`, null, "DELETE"); }));
    on("[data-uci]", b => !this.busy && this.userMove(b.dataset.uci));
    const pgn = $("[data-pgn]", side);
    if (pgn && lang !== "pt") pgn.onclick = guard(async e => { e.preventDefault(); await this.savePgn(pgn.href); });
    this.bindGraph();
    const box = $(".scroll", side), cur = $(".moves [aria-current]", side);
    if (box) {
      box.scrollTop = scroll;
      if (cur && this.scrolled !== this.ply) {
        const c = cur.getBoundingClientRect(), b = box.getBoundingClientRect();
        if (c.bottom > b.bottom) box.scrollTop += c.bottom - b.bottom + 6;
        else if (c.top < b.top) box.scrollTop -= b.top - c.top + 6;
      }
      this.scrolled = this.ply;
    }
  }

  drawGameSide(side) {
    const s = this.s, active = s.status === "active", versus = ["play", "endgame"].includes(s.kind), n = s.moves.length;
    const friend = s.kind === "friend", sealed = friend || s.versus, delta = s.rating && s.kind === "play" && s.rating.after - s.rating.before;
    const rated = !active && s.rating ? h`<div class="block"><p><strong>Rating ${s.rating.name}: ${s.rating.after}</strong> <span class="${delta < 0 ? "down" : "up"}">${delta < 0 ? "−" : "+"}${Math.abs(delta)}</span></p>${s.rating.provisional ? h`<p class="muted small">Ainda provisório: oscila bastante nas primeiras partidas.</p>` : ""}</div>` : "";
    const bar = h`<button data-a="eval" aria-pressed="${prefs.get("eval", false)}">${prefs.get("eval", false) ? "Ocultar barra" : "Mostrar barra"}</button>`;
    const myTurn = active && this.atEnd && !this.busy && s.position.turn === s.color;
    const mine = s.moves.some(m => m.color === s.color);
    const mistakes = s.summary && s.color ? s.summary[s.color].counts.mistake + s.summary[s.color].counts.blunder : 0;
    const sub = [labelled(s), !active ? status(s) : s.opening ? `${s.opening.eco} ${tr(s.opening.name)}` : s.kind === "endgame" ? tr(s.goal === "win" ? "Vença a posição" : "Segure o empate") : ""].filter(Boolean).join(". ");
    let foot;
    if (!active) {
      foot = s.kind === "opening"
        ? h`<div class="row fill">${s.guided ? h`<button class="primary" data-a="practice">Praticar de memória</button>` : h`<button data-a="again">Repetir</button>`}${!s.guided && s.due_next ? h`<button class="primary" data-a="nextLine">Próxima revisão</button>` : ""}<button class="${s.guided || s.due_next ? "" : "primary"}" data-a="branch">Continuar jogando</button></div>`
        : h`${!s.summary && n ? h`<button class="primary big" data-a="review" ${this.busy ? "disabled" : ""}>Revisar partida</button>` : ""}
          <div class="row fill">${s.summary ? h`<button class="primary" data-a="mistake">Próximo erro</button>` : ""}${mistakes && ["play", "friend", "import"].includes(s.kind) ? h`<button data-a="train">Treinar erros</button>` : ""}${friend ? (this.room?.guest ? h`<button data-a="rematch">Revanche</button>` : "") : s.kind === "import" ? h`<a class="btn" href="${s.url}" target="_blank" rel="noopener">Ver no site</a>` : h`<button data-a="again">${s.kind === "play" ? "Revanche" : "Tentar de novo"}</button>`}</div>
          <div class="row fill"><button data-a="flag">⚑ Checkpoint</button><button data-a="branch">Jogar daqui</button><button data-a="explain">Explicar</button></div>`;
    } else if (sealed) {
      foot = h`${this.atEnd ? "" : h`<button class="primary" data-a="last">Voltar à posição atual</button>`}
        <div class="row fill">${friend ? h`<button data-a="draw" ${this.room?.guest && !this.room.draw ? "" : "disabled"}>Propor empate</button>` : ""}<button data-a="resign">Desistir</button></div>`;
    } else if (!this.atEnd && s.kind !== "analysis") {
      foot = h`<div class="row fill"><button data-a="flag">⚑ Checkpoint</button><button data-a="branch">Jogar daqui</button><button data-a="explain">Explicar</button></div><button class="primary" data-a="last">Voltar à posição atual</button>`;
    } else if (s.kind === "analysis") {
      foot = h`<div class="row fill"><button data-a="explain">Explicar</button><button data-a="flag">⚑ Checkpoint</button><button data-a="branch">Jogar daqui</button></div>
        ${n ? h`<div class="row fill">${s.summary ? h`<button class="primary" data-a="mistake">Próximo erro</button>` : h`<button class="primary" data-a="review" ${this.busy ? "disabled" : ""}>Revisar partida</button>`}<button data-a="undo" ${this.atEnd ? "" : "disabled"}>Voltar lance</button></div>` : ""}`;
    } else if (versus) {
      foot = h`<div class="row fill"><button data-a="hint" ${myTurn ? "" : "disabled"}>Dica</button><button data-a="explain" ${this.busy ? "disabled" : ""}>Explicar</button><button data-a="undo" ${mine && !this.busy ? "" : "disabled"}>Voltar lance</button></div>
        <div class="row fill"><button data-a="flag">⚑ Checkpoint</button>${bar}<button data-a="resign" ${this.busy ? "disabled" : ""}>Desistir</button></div>`;
    }
    put(side, h`<header><h2>${s.title}</h2>${sub ? h`<p class="muted small">${sub}</p>` : ""}</header>
      <div class="scroll">${friend ? this.friendBlock() : ""}${rated}${this.coachBlock()}${this.linesBlock()}${this.reviewBlock()}${this.movesBlock()}${this.checkpointsBlock()}</div>
      <footer><div class="row fill nav-moves"><button data-a="first" aria-label="Início">⏮</button><button data-a="prev" aria-label="Lance anterior">◀</button><button data-a="fwd" aria-label="Próximo lance">▶</button><button data-a="last" aria-label="Fim">⏭</button><button data-a="flip" aria-label="Girar tabuleiro">⇅</button></div>${foot}
      <div class="row between small"><span></span>${n ? h`<a href="/api/sessions/${s.id}/pgn" download data-pgn>Baixar PGN</a>` : ""}</div></footer>`);
  }

  drawRushSide(side) {
    const s = this.s, ok = s.results.filter(r => r.ok).length, lost = s.results.length - ok, record = ok > s.best;
    const lives = h`<div class="dots" role="img" aria-label="${lost} de 3 erros">${[0, 1, 2].map(i => h`<i class="${i < lost ? "no" : ""}">${i < lost ? "✕" : ""}</i>`)}</div>`;
    const done = s.status !== "active";
    put(side, h`<header><h2>${done ? (lost >= 3 ? "Três erros: fim" : s.clock_now.white > 0 ? "Você resolveu todos" : "Tempo esgotado") : tx`Você joga de ${COLOR[s.puzzle.color]}`}</h2><p class="muted small">${done ? s.title : s.puzzle.theme}</p></header>
      <div class="scroll"><div class="block"><p class="score ${this.flash || ""}"><strong>${ok}</strong> ${ok === 1 ? "acerto" : "acertos"}</p>${lives}
        <p class="muted small">${done && record ? (s.best ? tx`Novo recorde! O anterior era ${s.best}.` : "Seu primeiro recorde neste tempo.") : s.best ? tx`Seu recorde: ${s.best}` : "Três erros encerram a rodada."}</p></div></div>
      <footer>${done ? h`<button class="primary big" data-a="rush">Jogar de novo</button>${lost ? h`<button data-a="missed">Treinar os que errei</button>` : ""}<a class="btn" href="#/problemas">Voltar aos problemas</a>` : h`<p class="muted small">Sem dicas. Se errar, o próximo problema aparece na hora.</p>`}</footer>`);
  }

  drawPuzzleSide(side) {
    if (this.s.rush) return this.drawRushSide(side);
    const s = this.s, done = s.status === "finished", ok = s.results.filter(r => r.ok).length;
    const dots = h`<div class="dots">${Array.from({ length: s.total }, (_, i) => { const r = s.results[i]; const [cls, icon, label] = !r ? ["", "", "a resolver"] : r.ok ? ["ok", "✓", "certo de primeira"] : r.how === "shown" ? ["no", "✕", "solução vista"] : ["help", "✓", "resolvido com ajuda ou depois de errar"];
      return h`<i class="${cls} ${i === s.index && !done ? "now" : ""}" role="img" title="Problema ${i + 1}: ${label}" aria-label="Problema ${i + 1}: ${label}">${icon}</i>`; })}</div>`;
    const helped = s.results.some(r => !r.ok && r.how !== "shown");
    const legend = helped ? h`<p class="muted small">Amarelo: resolvido com dica ou depois de errar.</p>` : "";
    if (done) {
      put(side, h`<header><h2>Sessão concluída</h2></header><div class="scroll"><div class="block"><p style="font-size:24px;font-weight:700">${ok} de ${s.total} de primeira</p>${s.rating ? h`<p>Seu rating de problemas: <strong>${s.rating.after}${s.rating.provisional ? "?" : ""}</strong></p>` : ""}${dots}${legend}<p>${ok === s.total ? "Tudo certo de primeira. Tente um nível acima." : "Os outros voltam para revisão a partir de amanhã."}</p></div></div>
        <footer><button class="primary big" data-a="more" ${s.theme || s.title.startsWith("Problemas") && s.title !== "Problemas perdidos" ? "" : "hidden"}>Mais ${s.total}</button><a class="btn" href="#/">Voltar ao início</a></footer>`);
      return;
    }
    const turn = tx`Você joga de ${COLOR[s.puzzle.color]}`;
    const lead = s.puzzle.played ? tx`Na partida você jogou ${s.puzzle.played}. Encontre um lance melhor.` : s.theme === "long" ? tx`Calcule até o fim antes de jogar: são ${s.puzzle.moves} lances seus.` : s.puzzle.id[0] !== "m" && s.puzzle.theme === "Salve a posição" ? "Você está em apuros. Só um lance segura a posição." : "Encontre o melhor lance.";
    const place = (s.theme ? tr(s.title.split(",")[0]) + ". " : "") + tx`Problema ${s.index + 1} de ${s.total}`;
    const kinds = s.solved_current && s.puzzle.types.length ? h`<p class="muted small">Neste problema: ${s.puzzle.types.map(low).join(", ")}.</p>` : "";
    const sequence = (frames, at) => h`<p class="sequence">${frames.map((f, i) => h`<span class="${i === at ? "on" : ""}">${f.san}</span>`)}</p>`;
    if (this.demo) {
      const d = this.demo;
      put(side, h`<header><h2>${s.puzzle.theme}</h2><p class="muted small">${place}</p></header>
        <div class="scroll">${this.speech(h`${tag("mistake")} ${d.back ? "Voltando para você tentar de novo" : "Veja o que acontece"}`, d.text, sequence(d.frames, d.back ? -1 : d.at))}<div class="block">${dots}${legend}</div></div>
        <footer><button data-a="skip">Pular</button></footer>`);
      return;
    }
    const again = this.refutation && !s.solved_current ? h`${sequence(this.refutation.frames, -1)}<div class="row"><button data-a="replay">Ver de novo</button></div>` : "";
    const box = this.hint && !s.solved_current ? this.speech("Dica", this.hint.text) : this.note ? this.speech(h`${tag(this.note.code)} ${this.note.label}`, this.note.text, again) : this.speech(turn, lead, "", pieceUrl(s.puzzle.color === "white" ? "wK" : "bK"));
    put(side, h`<header><h2>${s.puzzle.theme}</h2><p class="muted small">${place}</p></header>
      <div class="scroll">${box}<div class="block">${dots}${legend}${kinds}</div></div>
      <footer>${s.solved_current ? h`<button class="primary big" data-a="next">${s.index + 1 < s.total ? "Próximo" : "Ver resultado"}</button>` :
        h`<div class="row fill"><button data-a="hint">${this.hint ? "Mostrar o lance" : "Dica"}</button><button data-a="reveal">Ver solução</button></div><p class="muted small">Usar dica ou ver a solução traz o problema de volta amanhã.</p>`}</footer>`);
  }
}

addEventListener("keydown", e => {
  if (!live || dialog.open || e.target.closest("input, textarea, select") || live.s.kind === "puzzles") return;
  const step = { ArrowLeft: () => live.go(live.ply - 1), ArrowRight: () => live.go(live.ply + 1), Home: () => live.go(0), End: () => live.go(live.s.moves.length) }[e.key];
  if (step) { e.preventDefault(); step(); }
});

async function sessionPage(id) {
  const [s, d] = await Promise.all([api("/sessions/" + id), api("/home")]);
  if (location.hash === "#/s/" + id) live = new Screen(s, d.bots);
}

// --- Rotas -------------------------------------------------------------------------
const routes = { "": home, jogar: playPage, problemas: puzzlesPage, aberturas: openingsPage, finais: endgamesPage, analise: analysisPage, historico: () => historyPage(), progresso: progressPage, usuarios: usersPage, aparencia: lookPage, sobre: aboutPage, livros: booksPage, licoes: lessonsPage, explorador: explorerPage };
async function route() {
  if (live) live.alive = false;
  live = null;
  if (dialog.open) dialog.close();
  const [, name = "", id] = location.hash.split("/");
  document.querySelectorAll("[data-nav]").forEach(a => a.dataset.nav === name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  try { await (name === "s" ? sessionPage(id) : (routes[name] || home)(id)); scrollTo(0, 0); }
  catch (e) { put(main, h`<div class="page"><p class="empty">${e.message} <a href="#/">Voltar ao início</a></p></div>`); }
}
// Na primeira vez o Stockfish é baixado com a interface já aberta; este aviso acompanha.
async function watchEngine() {
  const box = document.getElementById("engine");
  for (let shown = ""; ; await wait(700)) {
    let d;
    try { d = await api("/engine"); } catch { continue; }
    if (d.status === "ready") {
      box.hidden = true;
      if (shown) { toast("Stockfish pronto."); if (live) route(); } // a partida aberta esperava por ele
      return;
    }
    if (d.status !== shown && ["downloading", "error"].includes(d.status)) {
      put(box, d.status === "error"
        ? h`<p role="alert">${d.error}</p><div class="row"><button class="primary">Tentar de novo</button></div>`
        : h`<p role="status"><strong>Baixando o Stockfish</strong></p><progress max="100" value="0" aria-label="Baixando o Stockfish"></progress><p class="muted small">É o motor que joga e analisa. Acontece só na primeira vez. Enquanto isso, você já pode usar o resto.</p>`);
      box.hidden = false;
      shown = d.status;
      if (d.status === "error") {
        await new Promise(done => { $("button", box).onclick = done; });
        await api("/engine", {}).catch(() => {});
        shown = "again";
      }
    }
    const bar = $("progress", box);
    if (bar) bar.value = d.percent;
  }
}
addEventListener("hashchange", route);
watchEngine();
showUser().catch(() => {});
route();
