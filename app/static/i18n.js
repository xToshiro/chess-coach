// Idiomas. O programa inteiro é escrito e gravado em português; a tradução acontece aqui, ao mostrar.
// Assim, trocar de idioma vale também para partidas antigas, e o convidado vê a partida no idioma dele.
//
// Cada arquivo de lang/ liga o texto em português ao traduzido. As chaves têm dois tipos de lacuna:
//   {0}, {1}...  trechos escritos no JavaScript com h`...` e tx`...`, na ordem em que aparecem;
//   {san}, {x}   textos que chegam prontos do servidor, reconhecidos pelo formato (ver KINDS).
// Uma lacuna pode pedir uma forma: "{x:acc}" usa a chave "a dama|acc", se existir.
export const LANGS = { pt: "Português", en: "English", es: "Español", fr: "Français", de: "Deutsch" };

const stored = () => { try { return JSON.parse(localStorage.getItem("cc.lang")); } catch { return null; } };
const asked = navigator.languages || [navigator.language || ""];
export const lang = stored() in LANGS ? stored() : asked.map(l => l.slice(0, 2)).find(l => l in LANGS) || "en";
export const locale = asked.find(l => l.startsWith(lang)) || { pt: "pt-BR", en: "en-US" }[lang] || lang;
document.documentElement.lang = lang === "pt" ? "pt-BR" : lang;

// Troca o idioma e recarrega. Sem armazenamento no navegador não há como trocar, e recarregar seria em vão.
export function setLang(next) {
  try { localStorage.setItem("cc.lang", JSON.stringify(next)); } catch { return; }
  if (next !== lang && stored() === next) location.reload();
}

const load = path => fetch(path).then(r => (r.ok ? r.json() : {})).catch(() => ({}));
const [texts, openings] = lang === "pt" ? [{}, {}] : await Promise.all([load(`/static/lang/${lang}.json`), load(`/api/openings/${lang}`)]);

const SAN = "[♔-♞]?[a-hKQRBNO1-8x=+#♔-♞-]+";
const KINDS = {
  san: SAN,               // um lance
  sq: "[a-h][1-8]",       // uma casa
  n: "[−-]?\\d+(?:[.,]\\d+)?",
  name: ".+",             // nome próprio, que fica como está
  x: ".+",                // texto que também é traduzido, se tiver tradução
  d: ".+",                // texto que precisa ter tradução; senão, a chave não serve
};
const GAP = /\{(\w+?)(\d?)(?::(\w+))?\}/g;
const patterns = Object.keys(texts).filter(k => /\{[a-z]/.test(k)).map(key => {
  const gaps = [];
  const source = key.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(GAP, (_, kind, no) => { gaps.push([kind + no, kind]); return `(${KINDS[kind]})`; });
  return { re: new RegExp(`^${source}$`, "u"), gaps, to: texts[key], size: key.replace(GAP, "").length };
}).sort((a, b) => b.size - a.size); // a chave mais específica primeiro

const fill = (to, values) => to.replace(GAP, (_, kind, no, form) => {
  const v = values[kind + no];
  return (form && texts[`${v}|${form}`]) || tr(v);
});

function whole(s) {
  if (s in texts) return texts[s];
  if (s in openings) return openings[s];
  if (s.endsWith(".") && s.slice(0, -1) in texts) return texts[s.slice(0, -1)] + ".";
  // Frase por frase, que também pode começar por um lance de peão; se nenhuma tem tradução, tenta o texto inteiro.
  const parts = s.split(/(?<=[.!?]) (?=[A-ZÀ-Ú♔-♞])|(?<=\D[.!?]) (?=[a-h][x1-8])/u);
  if (parts.length > 1) {
    const done = parts.map(whole);
    if (done.some(Boolean)) return parts.map((p, i) => done[i] ?? p).join(" ");
  }
  next: for (const p of patterns) {
    const m = p.re.exec(s);
    if (!m) continue;
    const values = {};
    for (const [i, [name, kind]] of p.gaps.entries()) {
      const v = m[i + 1];
      if (kind === "d" && whole(v) === undefined) continue next;
      values[name] = kind === "n" ? num(v) : v;
    }
    return p.to.replace(GAP, (_, kind, no, form) => {
      const v = values[kind + no];
      return ["name", "san", "sq", "n"].includes(kind) ? v : (form && texts[`${v}|${form}`]) || tr(v);
    });
  }
}

const memo = new Map();
// Traduz um texto pronto. O que não tem tradução, como nomes de pessoas, volta igual.
export function tr(v) {
  if (lang === "pt" || typeof v !== "string" || !/\p{L}{2}/u.test(v)) return v;
  if (memo.size > 5000) memo.clear();
  if (!memo.has(v)) {
    const s = v.trim(), out = whole(s);
    if (out === undefined) globalThis.untranslated?.add(s);
    memo.set(v, out === undefined ? v : v.replace(s, () => out));
  }
  return memo.get(v);
}

// Traduz um trecho com lacunas {0}, {1}...; sem tradução, devolve o original.
export function phrase(raw) {
  const s = raw.trim();
  if (lang === "pt" || !/\p{L}{2}|\p{L}\b/u.test(s)) return raw;
  const out = texts[s.replace(/\s+/g, " ")];
  if (out === undefined) globalThis.untranslated?.add(s);
  return out === undefined ? raw : raw.replace(s, () => out);
}

// Texto simples com valores: tx`${n} de ${total} hoje`. Os valores também são traduzidos.
export const tx = (s, ...v) => fill(phrase(s.reduce((a, t, i) => `${a}{${i - 1}}${t}`)), v);
// Para o meio de uma frase. Em alemão, substantivos mantêm a maiúscula.
export const low = v => (lang === "de" ? tr(v) : tr(v).toLowerCase());
export const list = items => items.map(tr).join(", ");
export const num = v => (lang === "en" ? String(v).replace(",", ".") : String(v).replace(".", ","));
// "2026-01-31" no formato de data do idioma.
export const day = (iso, options) => new Date(iso.slice(0, 10) + "T12:00").toLocaleDateString(locale, options);

// Textos fixos do HTML.
if (lang !== "pt") {
  document.title = tr(document.title);
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) if (!walk.currentNode.parentElement.closest("script")) walk.currentNode.data = tr(walk.currentNode.data);
  for (const el of document.querySelectorAll("[aria-label]")) el.setAttribute("aria-label", tr(el.getAttribute("aria-label")));
}
