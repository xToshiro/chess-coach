"""Partidas na rede local: endereço, sala e o servidor que o convidado acessa."""
from __future__ import annotations

import ipaddress
import os
import re
import secrets
import socket
import threading
import time
from dataclasses import dataclass
from typing import Any, List, Optional

import uvicorn

PORTS = range(8790, 8810)
# Sem letras e números que se confundem ao digitar.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
MAX_FAILS = 30


def addresses() -> List[str]:
    """Endereços desta máquina em redes privadas; o da rede em uso vem primeiro."""
    if os.environ.get("CHESS_COACH_LAN"):
        return [os.environ["CHESS_COACH_LAN"]]
    found: List[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # só escolhe a rota, nada é enviado
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        found += [info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    ips = [ipaddress.ip_address(a) for a in dict.fromkeys(found)]
    return [str(ip) for ip in ips if ip.is_private and not ip.is_loopback and not ip.is_link_local]


def clean_name(name: str, default: str) -> str:
    return " ".join(re.sub(r'[\x00-\x1f"\\\[\]{}]', " ", name).split())[:24] or default


@dataclass
class Room:
    """Convite aberto. Vale para a partida atual e para as revanches."""

    session: str
    url: str
    code: str
    owner: str
    guest: Optional[str] = None
    token: Optional[str] = None
    seen: float = 0.0
    draw: Optional[str] = None  # cor de quem propôs empate
    fails: int = 0

    @property
    def online(self) -> bool:
        return self.guest is not None and time.monotonic() - self.seen < 8


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(6))


class Listener:
    """Sobe o servidor do convidado só enquanto há uma sala aberta."""

    def __init__(self) -> None:
        self.address: Optional[str] = None
        self.port = 0
        self._server: Optional[uvicorn.Server] = None
        self._thread: Optional[threading.Thread] = None

    def start(self, app: Any, address: str) -> str:
        if not (self._thread and self._thread.is_alive() and self.address == address):
            self.stop()
            sock = self._bind(address)
            config = uvicorn.Config(app, log_level="warning", lifespan="off", timeout_graceful_shutdown=1)
            self._server = uvicorn.Server(config)
            self._thread = threading.Thread(target=self._server.run, kwargs={"sockets": [sock]}, daemon=True)
            self._thread.start()
            self.address, self.port = address, sock.getsockname()[1]
            for _ in range(100):
                if self._server.started:
                    break
                time.sleep(0.05)
            else:
                self.stop()
                raise OSError("o servidor da partida não respondeu")
        return f"http://{address}:{self.port}/"

    @staticmethod
    def _bind(address: str) -> socket.socket:
        for port in PORTS:
            sock = socket.socket()
            try:
                sock.bind((address, port))
                return sock
            except OSError:
                sock.close()
        raise OSError("nenhuma porta livre")

    def stop(self) -> None:
        if self._server and self._thread:
            self._server.should_exit = True
            self._thread.join(5)
        self._server = self._thread = self.address = None
