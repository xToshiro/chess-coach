"""Nomes do catálogo de aberturas, que vem em inglês, em espanhol, francês e alemão.

Os nomes comuns estão em NAMES. O resto segue o padrão "sobrenome + tipo": Najdorf Variation vira
Variante Najdorf, variante Najdorf ou Najdorf-Variante. O português fica em books.py.
"""
from __future__ import annotations

from typing import Dict, Tuple

# nome em inglês: (espanhol, francês, alemão)
NAMES: Dict[str, Tuple[str, str, str]] = {
    "Ruy Lopez": ("Ruy López", "Partie espagnole", "Spanische Partie"),
    "Italian Game": ("Apertura Italiana", "Partie italienne", "Italienische Partie"),
    "English Opening": ("Apertura Inglesa", "Partie anglaise", "Englische Eröffnung"),
    "Scotch Game": ("Apertura Escocesa", "Partie écossaise", "Schottische Partie"),
    "Four Knights Game": ("Cuatro Caballos", "Quatre cavaliers", "Vierspringerspiel"),
    "Three Knights Opening": ("Tres Caballos", "Trois cavaliers", "Dreispringerspiel"),
    "Two Knights Defense": ("Defensa de los Dos Caballos", "Défense des deux cavaliers", "Zweispringerspiel im Nachzuge"),
    "Vienna Game": ("Apertura Vienesa", "Partie viennoise", "Wiener Partie"),
    "Center Game": ("Apertura del Centro", "Partie du centre", "Mittelgambit"),
    "Bishop's Opening": ("Apertura del Alfil", "Partie du fou", "Läuferspiel"),
    "King's Pawn Game": ("Apertura de Peón de Rey", "Partie du pion roi", "Königsbauernspiel"),
    "King's Pawn Opening": ("Apertura de Peón de Rey", "Partie du pion roi", "Königsbauernspiel"),
    "King's Knight Opening": ("Apertura del Caballo de Rey", "Partie du cavalier roi", "Königsspringerspiel"),
    "Queen's Pawn Game": ("Apertura de Peón de Dama", "Partie du pion dame", "Damenbauernspiel"),
    "Queen's Gambit": ("Gambito de Dama", "Gambit dame", "Damengambit"),
    "Queen's Gambit Accepted": ("Gambito de Dama Aceptado", "Gambit dame accepté", "Angenommenes Damengambit"),
    "Queen's Gambit Declined": ("Gambito de Dama Rehusado", "Gambit dame refusé", "Abgelehntes Damengambit"),
    "King's Gambit": ("Gambito de Rey", "Gambit du roi", "Königsgambit"),
    "King's Gambit Accepted": ("Gambito de Rey Aceptado", "Gambit du roi accepté", "Angenommenes Königsgambit"),
    "King's Gambit Declined": ("Gambito de Rey Rehusado", "Gambit du roi refusé", "Abgelehntes Königsgambit"),
    "Bishop's Gambit": ("Gambito del Alfil", "Gambit du fou", "Läufergambit"),
    "Knight's Gambit": ("Gambito del Caballo", "Gambit du cavalier", "Springergambit"),
    "Wing Gambit": ("Gambito del Ala", "Gambit de l'aile", "Flügelgambit"),
    "King's Indian Defense": ("Defensa India de Rey", "Défense est-indienne", "Königsindische Verteidigung"),
    "King's Indian Attack": ("Ataque Indio de Rey", "Attaque est-indienne", "Königsindischer Angriff"),
    "Queen's Indian Defense": ("Defensa India de Dama", "Défense ouest-indienne", "Damenindische Verteidigung"),
    "Old Indian Defense": ("Defensa India Antigua", "Défense vieille-indienne", "Altindische Verteidigung"),
    "Indian Defense": ("Defensa India", "Défense indienne", "Indische Verteidigung"),
    "Nimzo-Indian Defense": ("Defensa Nimzoindia", "Défense nimzo-indienne", "Nimzoindische Verteidigung"),
    "Bogo-Indian Defense": ("Defensa Bogoindia", "Défense bogo-indienne", "Bogoindische Verteidigung"),
    "Anglo-Indian Defense": ("Defensa Angloindia", "Défense anglo-indienne", "Anglo-indische Verteidigung"),
    "Sicilian Defense": ("Defensa Siciliana", "Défense sicilienne", "Sizilianische Verteidigung"),
    "French Defense": ("Defensa Francesa", "Défense française", "Französische Verteidigung"),
    "Dutch Defense": ("Defensa Holandesa", "Défense hollandaise", "Holländische Verteidigung"),
    "Slav Defense": ("Defensa Eslava", "Défense slave", "Slawische Verteidigung"),
    "Semi-Slav Defense": ("Defensa Semieslava", "Défense semi-slave", "Halbslawische Verteidigung"),
    "Scandinavian Defense": ("Defensa Escandinava", "Défense scandinave", "Skandinavische Verteidigung"),
    "Modern Defense": ("Defensa Moderna", "Défense moderne", "Moderne Verteidigung"),
    "Benoni Defense": ("Defensa Benoni", "Défense Benoni", "Benoni-Verteidigung"),
    "Petrov's Defense": ("Defensa Petrov", "Défense Petrov", "Russische Verteidigung"),
    "Alekhine Defense": ("Defensa Alekhine", "Défense Alekhine", "Aljechin-Verteidigung"),
    "Berlin Defense": ("Defensa Berlinesa", "Défense berlinoise", "Berliner Verteidigung"),
    "Latvian Gambit": ("Gambito Letón", "Gambit letton", "Lettisches Gambit"),
    "Catalan Opening": ("Apertura Catalana", "Partie catalane", "Katalanische Eröffnung"),
    "Polish Opening": ("Apertura Polaca", "Ouverture polonaise", "Polnische Eröffnung"),
    "Hungarian Opening": ("Apertura Húngara", "Ouverture hongroise", "Ungarische Eröffnung"),
    "London System": ("Sistema Londres", "Système de Londres", "Londoner System"),
    "Vienna Gambit": ("Gambito Vienés", "Gambit viennois", "Wiener Gambit"),
    "Scotch Gambit": ("Gambito Escocés", "Gambit écossais", "Schottisches Gambit"),
    "Budapest Defense": ("Defensa Budapest", "Défense de Budapest", "Budapester Verteidigung"),
    "Budapest Gambit": ("Gambito Budapest", "Gambit de Budapest", "Budapester Gambit"),
    "Benko Gambit": ("Gambito Benko", "Gambit Benko", "Wolga-Gambit"),
    "Portuguese Gambit": ("Gambito Portugués", "Gambit portugais", "Portugiesisches Gambit"),
    "Fried Liver Attack": ("Ataque Fegatello", "Attaque Fegatello", "Fegatello-Angriff"),
    "Yugoslav Attack": ("Ataque Yugoslavo", "Attaque yougoslave", "Jugoslawischer Angriff"),
    "Austrian Attack": ("Ataque Austríaco", "Attaque autrichienne", "Österreichischer Angriff"),
    "English Attack": ("Ataque Inglés", "Attaque anglaise", "Englischer Angriff"),
    "Knight Attack": ("Ataque del Caballo", "Attaque du cavalier", "Springerangriff"),
    "Four Pawns Attack": ("Ataque de los Cuatro Peones", "Attaque des quatre pions", "Vierbauernangriff"),
    "Accelerated Dragon": ("Dragón Acelerado", "Dragon accéléré", "Beschleunigter Drache"),
    "King's English Variation": ("Variante Siciliana Invertida", "Sicilienne inversée", "Sizilianisch im Anzug"),
    "Giuoco Piano": ("Giuoco Piano", "Giuoco Piano", "Giuoco Piano"),
    "Main Line": ("Línea Principal", "Ligne principale", "Hauptvariante"),
    "Closed": ("Cerrada", "Fermée", "Geschlossen"),
    "Open": ("Abierta", "Ouverte", "Offen"),
}
# Qualificativos antes do tipo: (espanhol, francês, alemão). Em alemão, "~" junta numa palavra só
# (Abtauschvariante) e "*" recebe a terminação do gênero (Klassische Variante, Klassisches System).
QUALIFIERS: Dict[str, Tuple[str, str, str]] = {
    "Classical": ("Clásica", "classique", "Klassisch*"), "Modern": ("Moderna", "moderne", "Modern*"),
    "Old": ("Antigua", "ancienne", "Alt*"), "Open": ("Abierta", "ouverte", "Offen*"),
    "Closed": ("Cerrada", "fermée", "Geschlossen*"), "Exchange": ("del Cambio", "d'échange", "Abtausch~"),
    "Advance": ("del Avance", "d'avance", "Vorstoß~"), "Symmetrical": ("Simétrica", "symétrique", "Symmetrie~"),
    "Dragon": ("del Dragón", "du dragon", "Drachen~"),
    "Accelerated Dragon": ("del Dragón Acelerado", "du dragon accéléré", "Beschleunigt* Drachen~"),
    "Fianchetto": ("del Fianchetto", "du fianchetto", "Fianchetto~"), "Normal": ("Normal", "normale", "Normal~"),
    "Four Knights": ("de los Cuatro Caballos", "des quatre cavaliers", "Vierspringer~"),
    "Three Knights": ("de los Tres Caballos", "des trois cavaliers", "Dreispringer~"),
    "Two Knights": ("de los Dos Caballos", "des deux cavaliers", "Zweispringer~"),
    "Orthodox": ("Ortodoxa", "orthodoxe", "Orthodox*"), "Russian": ("Rusa", "russe", "Russisch*"),
    "Berlin": ("Berlinesa", "berlinoise", "Berliner"), "Traditional": ("Tradicional", "traditionnelle", "Traditionell*"),
    "Kingside": ("del Flanco de Rey", "de l'aile roi", "Königsflügel~"),
    "Queenside": ("del Flanco de Dama", "de l'aile dame", "Damenflügel~"),
    "Bishop's": ("del Alfil", "du fou", "Läufer~"), "Knight's": ("del Caballo", "du cavalier", "Springer~"),
    "Central": ("Central", "centrale", "Zentral~"), "English": ("Inglesa", "anglaise", "Englisch*"),
    "Italian": ("Italiana", "italienne", "Italienisch*"), "Spanish": ("Española", "espagnole", "Spanisch*"),
    "Hungarian": ("Húngara", "hongroise", "Ungarisch*"), "Sicilian": ("Siciliana", "sicilienne", "Sizilianisch*"),
    "Scandinavian": ("Escandinava", "scandinave", "Skandinavisch*"), "Czech": ("Checa", "tchèque", "Tschechisch*"),
    "Anglo-Slav": ("Angloeslava", "anglo-slave", "Anglo-slawisch*"), "Positional": ("Posicional", "positionnelle", "Positionell*"),
    "Quiet": ("Tranquila", "tranquille", "Ruhig*"), "Retreat": ("de la Retirada", "de la retraite", "Rückzugs~"),
}
# Tipo em inglês: (espanhol, francês, alemão, gênero em alemão)
KINDS = [
    ("Countergambit", "Contragambito", "Contre-gambit", "Gegengambit", "n"), ("Gambit", "Gambito", "Gambit", "Gambit", "n"),
    ("Variation", "Variante", "Variante", "Variante", "f"), ("Defense", "Defensa", "Défense", "Verteidigung", "f"),
    ("Attack", "Ataque", "Attaque", "Angriff", "m"), ("System", "Sistema", "Système", "System", "n"),
    ("Opening", "Apertura", "Ouverture", "Eröffnung", "f"), ("Line", "Línea", "Ligne", "Variante", "f"),
    ("Formation", "Formación", "Formation", "Aufstellung", "f"), ("Game", "Apertura", "Partie", "Partie", "f"),
]
LANGS = ("es", "fr", "de")
ENDINGS = {"f": "e", "m": "er", "n": "es"}
RESULTS = {" Accepted": ("Aceptado", "accepté", "angenommen"), " Declined": ("Rehusado", "refusé", "abgelehnt")}
WITH = ("con", "avec", "mit")
# Tipos femininos: só com eles o qualificativo da tabela concorda em espanhol e em francês.
FEMININE = (
    {"Variante", "Defensa", "Apertura", "Línea", "Formación"},
    {"Variante", "Défense", "Attaque", "Ouverture", "Ligne", "Formation", "Partie"},
)


def _part(part: str, i: int) -> str:
    if part in NAMES:
        return NAMES[part][i]
    if part.startswith("with "):
        return f"{WITH[i]} {_part(part[5:], i)}"
    for english, words in RESULTS.items():
        if part.endswith(english):
            base = _part(part[: -len(english)], i)
            return f"{base}, {words[i]}" if LANGS[i] == "de" else f"{base} {words[i]}"
    for english, *kinds, gender in KINDS:
        if not part.endswith(" " + english):
            continue
        rest, kind = part[: -len(english) - 1], kinds[i]
        word = QUALIFIERS[rest][i] if rest in QUALIFIERS else None
        if LANGS[i] == "de":
            if word is None:
                return f"{rest.replace(' ', '-')}-{kind}" if not rest.endswith("'s") else f"{rest[:-2]}-{kind}"
            word = word.replace("*", ENDINGS[gender])
            return word[:-1] + kind.lower() if word.endswith("~") else f"{word} {kind}"
        fits = word and (kind in FEMININE[i] or word.startswith(("de", "du", "d'")))
        return f"{kind} {word if fits else rest[:-2] if rest.endswith(chr(39) + 's') else rest}"
    return part


def translate(name: str, lang: str) -> str:
    """Nome em inglês -> nome em `lang`. Um idioma sem tabela fica com o nome em inglês."""
    if lang not in LANGS:
        return name
    i = LANGS.index(lang)
    return ": ".join(", ".join(_part(p, i) for p in block.split(", ")) for block in name.split(": "))
