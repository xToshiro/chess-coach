"""Prepara a conferência dos arquivos de uma versão: hashes SHA-256 e links do VirusTotal.

Uso: python scripts/verify_files.py dist/ChessCoachSetup.exe dist/ChessCoach.exe
Grava SHA256SUMS.txt e NOTAS.md ao lado do primeiro arquivo. Só envia ao VirusTotal se houver uma
chave em VT_API_KEY; sem ela, ou se o envio falhar, a versão sai do mesmo jeito, só com as hashes.
"""
import hashlib
import json
import os
import sys
import urllib.request
import uuid
from pathlib import Path

UPLOAD = "https://www.virustotal.com/api/v3/files"  # até 32 MB por arquivo
REPORT = "https://www.virustotal.com/gui/file/"


def upload(name: str, data: bytes, key: str) -> None:
    mark = uuid.uuid4().hex
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{mark}--\r\n".encode()
    req = urllib.request.Request(UPLOAD, data=body, headers={
        "x-apikey": key, "accept": "application/json", "Content-Type": f"multipart/form-data; boundary={mark}"})
    with urllib.request.urlopen(req, timeout=180) as res:
        json.loads(res.read())["data"]["id"]  # sem o número da análise, o envio não valeu


def main(paths: list, key: str) -> None:
    sums, rows = [], []
    for path in map(Path, paths):
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        report = "—"
        if key:
            try:
                upload(path.name, data, key)
                report = f"[VirusTotal]({REPORT}{digest})"
            except Exception as exc:  # um serviço de fora não pode impedir a publicação
                print(f"VirusTotal: {path.name} não foi enviado ({type(exc).__name__}: {exc})")
        sums.append(f"{digest}  {path.name}\n")
        rows.append(f"| `{path.name}` | `{digest}` | {report} |\n")
    folder = Path(paths[0]).parent
    (folder / "SHA256SUMS.txt").write_bytes("".join(sums).encode())
    (folder / "NOTAS.md").write_bytes((
        "## Check your download / Confira seu download\n\n"
        "| File / Arquivo | SHA-256 | Report / Relatório |\n| --- | --- | --- |\n" + "".join(rows) + "\n"
        "PowerShell: `Get-FileHash .\\ChessCoachSetup.exe`\n"
    ).encode())
    print("".join(sums), end="")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:], os.environ.get("VT_API_KEY", "").strip())
