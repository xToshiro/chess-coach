"""A janelinha que mostra que o programa está rodando, no lugar do terminal (só no Windows)."""
import ctypes
import sys
from ctypes import wintypes
from typing import Callable, Dict

OPEN, QUIT = 100, 2  # 2 é também o que o Windows manda ao fechar no X
CREATED, CLICKED, TIMER = 0, 2, 4
CLICK_BUTTON = 0x400 + 102
# Ícone próprio, fechar no X, conferência periódica, minimizar e largura conforme o texto.
FLAGS = 0x2 | 0x8 | 0x800 | 0x8000 | 0x1000000

if sys.platform == "win32":
    Callback = ctypes.WINFUNCTYPE(
        ctypes.c_long, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_ssize_t)

    class Button(ctypes.Structure):
        _pack_ = 1
        _layout_ = "ms"
        _fields_ = [("id", ctypes.c_int), ("text", wintypes.LPCWSTR)]

    class Config(ctypes.Structure):  # TASKDIALOGCONFIG
        _pack_ = 1
        _layout_ = "ms"
        _fields_ = [
            ("size", wintypes.UINT), ("parent", wintypes.HWND), ("instance", wintypes.HINSTANCE), ("flags", ctypes.c_int),
            ("common_buttons", ctypes.c_int), ("title", wintypes.LPCWSTR), ("icon", wintypes.HANDLE),
            ("heading", wintypes.LPCWSTR), ("text", wintypes.LPCWSTR), ("button_count", wintypes.UINT),
            ("buttons", ctypes.POINTER(Button)), ("default_button", ctypes.c_int), ("radio_count", wintypes.UINT),
            ("radios", ctypes.c_void_p), ("default_radio", ctypes.c_int), ("verification", wintypes.LPCWSTR),
            ("expanded", wintypes.LPCWSTR), ("expanded_control", wintypes.LPCWSTR), ("collapsed_control", wintypes.LPCWSTR),
            ("footer_icon", wintypes.HANDLE), ("footer", wintypes.LPCWSTR), ("callback", Callback),
            ("data", ctypes.c_ssize_t), ("width", wintypes.UINT),
        ]


def message(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, "Chess Coach", 0x40)


def show(texts: Dict[str, str], on_open: Callable[[], None], alive: Callable[[], bool]) -> None:
    """Fica na tela até a pessoa encerrar ou o programa parar. `texts`: heading, text, open e quit."""
    user32 = ctypes.windll.user32
    user32.SendMessageW.argtypes = user32.PostMessageW.argtypes = (
        wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t)
    extract = ctypes.windll.shell32.ExtractIconW
    extract.argtypes, extract.restype = (wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT), wintypes.HICON
    icon = extract(None, sys.executable, 0)

    def handle(window, event, value, _extra, _data):
        if event == CREATED and icon:
            for size in (0, 1):  # ícone da barra de título e da barra de tarefas
                user32.SendMessageW(window, 0x80, size, icon)
        elif event == CLICKED and value == OPEN:
            on_open()
            return 1  # não fecha a janela
        elif event == TIMER and not alive():
            user32.PostMessageW(window, CLICK_BUTTON, QUIT, 0)
        return 0

    buttons = (Button * 2)(Button(OPEN, texts["open"]), Button(QUIT, texts["quit"]))
    callback = Callback(handle)
    config = Config(
        size=ctypes.sizeof(Config), flags=FLAGS if icon else FLAGS & ~0x2, title="Chess Coach", icon=icon,
        heading=texts["heading"], text=texts["text"], button_count=2, buttons=buttons, default_button=OPEN, callback=callback)
    try:
        failed = ctypes.windll.comctl32.TaskDialogIndirect(ctypes.byref(config), None, None, None)
    except AttributeError:  # sem a versão nova dos controles do Windows
        failed = 1
    if failed:
        message(texts["heading"] + "\n\n" + texts["text"])
