"""Instala o que faltar e abre o Chess Coach no navegador.

Na primeira vez cria um ambiente Python isolado em ~/.chess-coach, com uma página de espera no
navegador. O resto, como baixar o Stockfish, acontece na interface (app/installer.py). Uso: python iniciar.py [--sem-navegador]
"""
import json
import locale
import os
import platform
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Fora do projeto: o ambiente só serve para a máquina que o criou, e a pasta do projeto
# pode ser copiada ou sincronizada (OneDrive, Dropbox) com outras.
VENV = Path.home() / ".chess-coach" / "venv"
FROZEN = bool(getattr(sys, "frozen", False))
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = VENV / "instalado.txt"
# Avisos desta janela: (inglês, espanhol, francês, alemão). A interface tem os dela em app/static/lang.
TEXTS = {
    "Preparando o Chess Coach": (
        "Getting Chess Coach ready", "Preparando Chess Coach", "Préparation de Chess Coach", "Chess Coach wird vorbereitet",
    ),
    "Instalando o que o programa precisa. Acontece só na primeira vez e pode levar alguns minutos.": (
        "Installing what the program needs. This happens only the first time and may take a few minutes.",
        "Instalando lo que el programa necesita. Ocurre solo la primera vez y puede tardar unos minutos.",
        "Installation de ce dont le programme a besoin. Cela n'arrive que la première fois et peut prendre quelques minutes.",
        "Es wird installiert, was das Programm braucht. Das passiert nur beim ersten Mal und kann einige Minuten dauern.",
    ),
    "Preparando o ambiente (só na primeira vez)...": (
        "Preparing the environment (first time only)...",
        "Preparando el entorno (solo la primera vez)...",
        "Préparation de l'environnement (la première fois seulement)...",
        "Umgebung wird vorbereitet (nur beim ersten Mal)...",
    ),
    "Não foi possível criar o ambiente Python em {}.": (
        "Could not create the Python environment in {}.",
        "No se pudo crear el entorno de Python en {}.",
        "Impossible de créer l'environnement Python dans {}.",
        "Die Python-Umgebung in {} konnte nicht erstellt werden.",
    ),
    "No Debian e no Ubuntu, instale o que falta com: {}": (
        "On Debian and Ubuntu, install what is missing with: {}",
        "En Debian y Ubuntu, instala lo que falta con: {}",
        "Sous Debian et Ubuntu, installez ce qui manque avec : {}",
        "Unter Debian und Ubuntu installierst du das Fehlende mit: {}",
    ),
    "Nenhuma porta livre entre 8765 e 8784.": (
        "No free port between 8765 and 8784.", "Ningún puerto libre entre 8765 y 8784.",
        "Aucun port libre entre 8765 et 8784.", "Kein freier Port zwischen 8765 und 8784.",
    ),
    "É preciso Python 3.9 ou mais novo: {}": (
        "Python 3.9 or newer is required: {}", "Se necesita Python 3.9 o más nuevo: {}",
        "Python 3.9 ou plus récent est nécessaire : {}", "Python 3.9 oder neuer wird benötigt: {}",
    ),
    "O Chess Coach já está aberto em {}": (
        "Chess Coach is already open at {}", "Chess Coach ya está abierto en {}",
        "Chess Coach est déjà ouvert sur {}", "Chess Coach ist schon geöffnet unter {}",
    ),
    "A instalação parou: {}": (
        "The installation stopped: {}", "La instalación se detuvo: {}", "L'installation s'est arrêtée : {}", "Die Installation wurde abgebrochen: {}",
    ),
    "Confira a internet e rode de novo.": (
        "Check your internet connection and run again.", "Revisa tu internet y ejecuta de nuevo.",
        "Vérifiez votre connexion internet et relancez.", "Prüfe deine Internetverbindung und starte neu.",
    ),
    "Chess Coach aberto em {}": (
        "Chess Coach is open at {}", "Chess Coach abierto en {}", "Chess Coach est ouvert sur {}", "Chess Coach ist geöffnet unter {}",
    ),
    "Para encerrar, feche esta janela.": (
        "To quit, close this window.", "Para salir, cierra esta ventana.", "Pour quitter, fermez cette fenêtre.", "Zum Beenden dieses Fenster schließen.",
    ),
    "Aperte Enter para fechar.": (
        "Press Enter to close.", "Pulsa Enter para cerrar.", "Appuyez sur Entrée pour fermer.", "Zum Schließen Enter drücken.",
    ),
}


def system_language():
    """Idioma do sistema em duas letras; o que não tem tradução usa inglês."""
    if os.name == "nt":
        import ctypes

        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    else:
        name = next((os.environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(k)), "")
    return name[:2].lower()


def say(text, *values):
    lang = system_language()
    if lang != "pt":
        text = TEXTS[text][{"es": 1, "fr": 2, "de": 3}.get(lang, 0)]
    return text.format(*values)


def venv_python():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def packages_ready():
    # Testa de verdade: o ambiente quebra se o Python que o criou for removido ou atualizado.
    if not STAMP.exists() or STAMP.read_text(encoding="utf-8") != REQUIREMENTS.read_text(encoding="utf-8"):
        return False
    try:
        return subprocess.run(
            [str(venv_python()), "-c", "import chess, fastapi, pydantic, uvicorn"], cwd=str(ROOT),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120,
        ).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def install_packages():
    try:
        subprocess.run([sys.executable, "-m", "venv", "--clear", str(VENV)], check=True)
    except subprocess.CalledProcessError:
        hint = ("\n" + say("No Debian e no Ubuntu, instale o que falta com: {}", "sudo apt install python3-venv")
                if platform.system() == "Linux" else "")
        sys.exit(say("Não foi possível criar o ambiente Python em {}.", VENV) + hint)
    try:
        subprocess.run(
            [str(venv_python()), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
             "-r", str(REQUIREMENTS)],
            check=True,
        )
    except (subprocess.CalledProcessError, OSError) as exc:
        sys.exit(say("A instalação parou: {}", exc) + "\n" + say("Confira a internet e rode de novo."))
    STAMP.write_text(REQUIREMENTS.read_text(encoding="utf-8"), encoding="utf-8")


PAGE = """<!DOCTYPE html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Chess Coach</title><style>
body {{ margin: 0; min-height: 100vh; display: grid; place-content: center; padding: 24px; box-sizing: border-box;
  background: #262838; color: #f1f1f6; font: 16px/1.5 "Segoe UI", system-ui, sans-serif; }}
main {{ max-width: 460px; }} h1 {{ font-size: 26px; margin: 0 0 8px; }} p {{ margin: 0 0 16px; white-space: pre-line; }}
progress {{ width: 100%; accent-color: #9b87ff; }}
</style><main><h1>{title}</h1><p id="text" role="status">{text}</p><progress></progress></main><script>
const timer = setInterval(async () => {{
  let state;
  try {{ state = await (await fetch("/api/users", {{ cache: "no-store" }})).json(); }} catch {{ return; }}
  if (!state.preparing) location.reload();
  else if (state.error) {{
    clearInterval(timer);
    document.getElementById("text").textContent = state.error;
    document.querySelector("progress").remove();
  }}
}}, 1000);
</script></html>"""


class Waiting:
    """Página que ocupa o endereço do programa enquanto as dependências são instaladas."""

    def __init__(self, port):
        self.error = ""
        page = PAGE.format(
            lang=system_language(), title=say("Preparando o Chess Coach"),
            text=say("Instalando o que o programa precisa. Acontece só na primeira vez e pode levar alguns minutos."),
        ).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(handler):
                # "users" é o que running() procura: abrir o programa de novo traz para esta página.
                status = handler.path == "/api/users"
                body = json.dumps({"users": [], "preparing": True, "error": self.error}).encode() if status else page
                handler.send_response(200)
                handler.send_header("Content-Type", "application/json" if status else "text/html; charset=utf-8")
                handler.send_header("Content-Length", str(len(body)))
                handler.end_headers()
                handler.wfile.write(body)

            def log_message(handler, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def fail(self, error):
        self.error = error
        time.sleep(3)  # tempo de a página buscar o aviso

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/users", timeout=3) as res:
            return b'"users"' in res.read()
    except OSError:
        return False


def pick_port():
    free = None
    for port in range(8765, 8785):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                free = free or port
            except OSError:
                if running(port):
                    return -port  # o programa já está aberto
    if free:
        return free
    sys.exit(say("Nenhuma porta livre entre 8765 e 8784."))


def main():
    if sys.version_info < (3, 9):
        sys.exit(say("É preciso Python 3.9 ou mais novo: {}", "https://www.python.org/downloads/"))
    show = "--sem-navegador" not in sys.argv
    port = pick_port()
    url = f"http://127.0.0.1:{abs(port)}"
    if port < 0:
        print(say("O Chess Coach já está aberto em {}", url))
        if show:
            webbrowser.open(url)
        return
    if not FROZEN and not packages_ready():  # o executável já traz as dependências
        waiting = Waiting(port)
        print(say("Preparando o ambiente (só na primeira vez)..."), flush=True)
        if show:
            webbrowser.open(url)
            show = False  # a mesma página vira o programa
        try:
            install_packages()
        except SystemExit as exc:
            waiting.fail(str(exc.code))
            raise
        finally:
            waiting.close()

    def open_when_ready():
        for _ in range(60):
            if running(port):
                print("\n" + say("Chess Coach aberto em {}", url) + "\n" + say("Para encerrar, feche esta janela."), flush=True)
                if show:
                    webbrowser.open(url)
                return
            time.sleep(0.5)

    threading.Thread(target=open_when_ready, daemon=True).start()
    if FROZEN:
        import uvicorn
        from app.server import app

        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
        return
    try:
        code = subprocess.call(
            [str(venv_python()), "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1",
             "--port", str(port), "--log-level", "warning"],
            cwd=str(ROOT),
        )
    except KeyboardInterrupt:
        code = 0
    sys.exit(code)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as exc:
        # Sem isto, a janela do executável fecharia antes de dar para ler o aviso.
        if FROZEN and exc.code:
            print(exc.code)
            input(say("Aperte Enter para fechar."))
        sys.exit(exc.code if not FROZEN else bool(exc.code))
