"""Desempenho ao longo do tempo: gráficos, pontos fortes, pontos a melhorar e diário."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional

from app import coach, rating
from app.content import BOTS

THEME_NAMES = {
    "mate1": "Mate em 1",
    "mate2": "Mate em 2",
    "mate3": "Mate em 3",
    "mate4": "Mate em 4",
    "mate5": "Mate em 5",
    "defense": "Defesa",
    "material": "Ganhar material",
    "combo": "Combinações",
    "mine": "Meus erros",
}
THEME_LEVEL = {"mate1": 1, "material": 2, "mate2": 3, "combo": 3, "defense": 3, "mate3": 4, "mate4": 4, "mate5": 4}
PHASE_NAMES = {"abertura": "Abertura", "meio-jogo": "Meio-jogo", "final": "Final"}
MOTIFS = {
    "hangs": "Deixar peças à mercê do adversário",
    "missed_capture": "Não ver material que dava para ganhar",
    "missed_mate": "Deixar passar xeque-mates",
    "allows_mate": "Permitir xeque-mate",
    "draw": "Deixar empatar uma posição melhor",
    "positional": "Ceder a iniciativa ou a posição",
}
MIN_MOVES = 10  # amostra mínima para comparar fases
MIN_TRIES = 5  # amostra mínima para julgar um tema


def judged_moves(s: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Lances avaliados do usuário. Em variantes, só os posteriores ao ponto de partida."""
    skip = (s.get("parent") or {}).get("ply", 0)
    return [
        {**m["feedback"], "phase": coach.phase(i, m["fen"])}
        for i, m in enumerate(s["moves"])
        if i >= skip and m["color"] == s["color"] and m.get("feedback")
    ]


def _pt(value: float) -> str:
    return str(value).replace(".", ",")


def _mean(values: List[float]) -> Optional[float]:
    return round(sum(values) / len(values), 1) if values else None


def build(
    sessions: List[Dict[str, Any]],
    training: Dict[str, Any],
    pack: Dict[str, Dict[str, Any]],
    opening_name: Any,
) -> Dict[str, Any]:
    sessions = sorted(sessions, key=lambda s: s["created_at"])
    finished = [s for s in sessions if s["kind"] in ("play", "import") and s["status"] == "finished"]
    games = [s for s in finished if s["kind"] == "play" and not s.get("parent")]
    bots = {b["id"]: b["name"] for b in BOTS}

    trend, phases, motifs = [], defaultdict(list), defaultdict(int)
    for s in finished:
        moves = judged_moves(s)
        for m in moves:
            phases[m["phase"]].append(m["accuracy"])
            if m["code"] in ("mistake", "blunder"):
                motifs[m.get("motif") or "positional"] += 1
        total = sum(m["color"] == s["color"] for m in s["moves"])
        if not s.get("parent") and len(moves) >= 5 and len(moves) >= total * 0.8:
            trend.append(
                {
                    "id": s["id"],
                    "date": s["finished_at"][:10],
                    "accuracy": _mean([m["accuracy"] for m in moves]),
                    "mistakes": sum(m["code"] in ("mistake", "blunder") for m in moves),
                    "bot": bots[s["bot"]] if s["kind"] == "play" else s["names"]["guest"],
                    "result": _result(s),
                }
            )

    themes = defaultdict(lambda: [0, 0])
    for s in sessions:
        if s.get("rush"):
            continue  # com pressa o acerto mede outra coisa
        for r in s.get("results", []):
            theme = pack[r["id"]]["theme"] if r["id"] in pack else "mine"
            themes[theme][0] += r["ok"]
            themes[theme][1] += 1

    records = defaultdict(lambda: {"win": 0, "draw": 0, "loss": 0})
    openings = defaultdict(lambda: {"win": 0, "draw": 0, "loss": 0})
    for s in finished:
        if s.get("parent"):
            continue
        if s["kind"] == "play":
            records[s["bot"]][_result(s)] += 1
        name = opening_name(s)
        if name:
            openings[(name.split(":")[0], s["color"])][_result(s)] += 1

    phase_rows = [
        {"id": k, "name": n, "value": _mean(phases[k]), "count": len(phases[k])}
        for k, n in PHASE_NAMES.items()
        if phases[k]
    ]
    theme_rows = [
        {"id": k, "name": n, "value": round(100 * themes[k][0] / themes[k][1]), "count": themes[k][1]}
        for k, n in THEME_NAMES.items()
        if k in themes
    ]
    motif_rows = [
        {"id": k, "name": MOTIFS[k], "count": c} for k, c in sorted(motifs.items(), key=lambda x: -x[1])
    ]
    strong, weak = _assess(phase_rows, theme_rows, motif_rows, trend)
    return {
        "ratings": rating.table(training["ratings"]),
        "games": len(games),
        "trend": trend[-30:],
        "phases": phase_rows,
        "themes": theme_rows,
        "motifs": motif_rows,
        "bots": [{"name": bots[k], **v} for k, v in sorted(records.items())],
        "openings": [
            {"name": n, "color": c, **v}
            for (n, c), v in sorted(openings.items(), key=lambda x: -sum(x[1].values()))[:8]
        ],
        "strong": strong,
        "weak": weak,
        "journal": _journal(sessions, training),
    }


def _result(s: Dict[str, Any]) -> str:
    winner = s["outcome"]["winner"]
    return "draw" if winner is None else "win" if winner == s["color"] else "loss"


def _assess(phases: List, themes: List, motifs: List, trend: List) -> Any:
    strong: List[Dict[str, Any]] = []
    weak: List[Dict[str, Any]] = []
    known = sorted((p for p in phases if p["count"] >= MIN_MOVES), key=lambda p: p["value"])
    if len(known) >= 2 and known[-1]["value"] - known[0]["value"] >= 3:
        low, high = known[0], known[-1]
        target = {"abertura": "aberturas", "meio-jogo": "problemas", "final": "finais"}[low["id"]]
        strong.append({"text": f"{high['name']}: precisão de {_pt(high['value'])}%, sua melhor fase."})
        weak.append(
            {"text": f"{low['name']}: precisão de {_pt(low['value'])}%, sua fase mais fraca.", "go": target}
        )
    for t in themes:
        if t["count"] < MIN_TRIES or t["id"] == "mine":
            continue
        text = f"{t['name']}: {t['value']}% de acerto em {t['count']} problemas."
        if t["value"] >= 80:
            strong.append({"text": text})
        elif t["value"] < 60:
            weak.append({"text": text, "level": THEME_LEVEL[t["id"]]})
    if motifs and motifs[0]["count"] >= 2:
        top = motifs[0]
        weak.insert(0, {"text": f"{top['name']}: {top['count']} vezes nas suas partidas.", "mine": True})
    if len(trend) >= 6:
        half = len(trend) // 2
        delta = _mean([t["accuracy"] for t in trend[half:]]) - _mean([t["accuracy"] for t in trend[:half]])
        if delta >= 2:
            strong.append({"text": f"Evolução: sua precisão subiu {_pt(round(delta, 1))} pontos nas partidas recentes."})
        elif delta <= -2:
            weak.append({"text": f"Sua precisão caiu {_pt(round(-delta, 1))} pontos nas partidas recentes."})
    return strong[:4], weak[:4]


def _journal(sessions: List[Dict[str, Any]], training: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Um registro por dia de treino, com a anotação do usuário."""
    days: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"win": 0, "draw": 0, "loss": 0, "solved": 0, "tried": 0, "studies": [], "mistakes": 0}
    )
    for s in sessions:
        for r in s.get("results", []):
            days[r["at"][:10]]["tried"] += 1
            days[r["at"][:10]]["solved"] += r["ok"]
        if s["status"] != "finished" or s["kind"] in ("puzzles", "import"):
            continue
        day = days[s["finished_at"][:10]]
        if s["kind"] == "play":
            day[_result(s)] += 1
            day["mistakes"] += sum(m["code"] in ("mistake", "blunder") for m in judged_moves(s))
        elif s["title"] not in day["studies"]:
            day["studies"].append(s["title"])
    for date in training["notes"]:
        days[date]  # um dia só com anotação também aparece
    return [
        {"date": d, **v, "note": training["notes"].get(d, "")} for d, v in sorted(days.items(), reverse=True)
    ][:60]
