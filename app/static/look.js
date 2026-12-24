// Tema e cores do tabuleiro. Roda antes do CSS, para a página não piscar na cor errada.
window.Look = (() => {
  const THEMES = { auto: "Automático", indigo: "Índigo", grafite: "Grafite", claro: "Claro", papel: "Papel" };
  const BOARDS = { violeta: "Violeta", madeira: "Madeira", azul: "Azul", floresta: "Floresta", cinza: "Cinza", rosa: "Rosa" };
  const light = matchMedia("(prefers-color-scheme: light)"), root = document.documentElement;
  let look = {};
  try { look = JSON.parse(localStorage.getItem("cc.look")) || {}; } catch { /* usa o padrão */ }
  // Automático segue o claro ou escuro do sistema.
  const resolve = theme => (theme === "auto" ? (light.matches ? "claro" : "indigo") : theme);
  const current = () => ({ theme: look.theme in THEMES ? look.theme : "indigo", board: look.board in BOARDS ? look.board : "violeta" });
  function apply(next) {
    look = { theme: next.theme, board: next.board };
    const now = current();
    root.dataset.theme = resolve(now.theme);
    root.dataset.board = now.board;
    try { localStorage.setItem("cc.look", JSON.stringify(now)); } catch { /* sem armazenamento, vale só agora */ }
  }
  light.addEventListener("change", () => apply(look));
  apply(look);
  return { THEMES, BOARDS, apply, current, resolve };
})();
