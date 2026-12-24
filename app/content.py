"""Conteúdo do curso: adversários, aberturas e finais."""
from __future__ import annotations

# O Elo dos dois limitados pelo Stockfish é a escala do motor, não a de um site.
BOTS = [
    {"id": 1, "name": "Pepe", "tag": "Primeiros passos", "about": "Deixa muitas peças penduradas.", "depth": 1, "temperature": 260},
    {"id": 2, "name": "Lia", "tag": "Iniciante", "about": "Conhece as regras, mas erra bastante.", "depth": 2, "temperature": 130},
    {"id": 3, "name": "Téo", "tag": "Casual", "about": "Aproveita peças soltas e ainda se distrai.", "depth": 4, "temperature": 65},
    {"id": 4, "name": "Nina", "tag": "Intermediário", "about": "Joga com plano e erra em posições difíceis.", "depth": 6, "temperature": 32},
    {"id": 5, "name": "Raul", "tag": "Jogador de clube", "about": "Stockfish limitado a 1500.", "elo": 1500},
    {"id": 6, "name": "Iara", "tag": "Avançado", "about": "Stockfish limitado a 1900.", "elo": 1900},
    {"id": 7, "name": "Otto", "tag": "Especialista", "about": "Stockfish limitado a 2300.", "elo": 2300},
    {"id": 8, "name": "Stockfish", "tag": "Força máxima", "about": "Sem limite. Bom para testar finais e defesas.", "time": 0.4},
]

# rec: adversário sugerido e nível de problemas para cada perfil.
PROFILES = {
    "iniciante": {"name": "Iniciante", "about": "Sei mover as peças", "bot": 1, "puzzles": 1},
    "casual": {"name": "Casual", "about": "Jogo às vezes ou estou voltando", "bot": 3, "puzzles": 2},
    "intermediario": {"name": "Intermediário", "about": "Conheço táticas e aberturas", "bot": 4, "puzzles": 3},
    "avancado": {"name": "Avançado", "about": "Jogo em clube ou torneios", "bot": 6, "puzzles": 4},
}

OPENINGS = [
    {"id": "italiana", "name": "Abertura Italiana", "color": "white", "level": 1, "line": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O",
     "idea": "Desenvolva rápido, mire em f7 e prepare o avanço d4 com c3."},
    {"id": "londres", "name": "Sistema Londres", "color": "white", "level": 1, "line": "d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nd2 e6 Ngf3 Bd6 Bg3 O-O Bd3",
     "idea": "Uma estrutura firme que serve contra quase tudo: peões em d4, e3 e c3, com o bispo fora da cadeia."},
    {"id": "quatro-cavalos", "name": "Quatro Cavalos", "color": "white", "level": 1, "line": "e4 e5 Nf3 Nc6 Nc3 Nf6 Bb5 Bb4 O-O O-O d3 d6",
     "idea": "Desenvolvimento natural e simétrico. Ótima para treinar os princípios de abertura."},
    {"id": "escocesa", "name": "Abertura Escocesa", "color": "white", "level": 2, "line": "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5 Qe7 Qe2 Nd5 c4",
     "idea": "Abra o centro cedo e use o peão de e5 para expulsar o cavalo."},
    {"id": "gambito-dama", "name": "Gambito da Dama", "color": "white", "level": 2, "line": "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3",
     "idea": "Ofereça o peão de c4 para disputar o centro e pressione pela coluna c."},
    {"id": "espanhola", "name": "Ruy López (Espanhola)", "color": "white", "level": 3, "line": "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3",
     "idea": "Pressione o cavalo que defende e5 e construa o centro com c3 e d4, sem pressa."},
    {"id": "dois-cavalos", "name": "Defesa dos Dois Cavalos", "color": "black", "level": 1, "line": "e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 O-O d6 c3 a6 Re1 O-O",
     "idea": "Responda à Italiana atacando e4 e desenvolvendo tudo antes de abrir a posição."},
    {"id": "caro-kann", "name": "Caro-Kann", "color": "black", "level": 2, "line": "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6 Nf3 Nd7",
     "idea": "Conteste o centro com d5 e tire o bispo de casas claras antes de jogar e6."},
    {"id": "francesa", "name": "Defesa Francesa", "color": "black", "level": 2, "line": "e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6 a3 c4",
     "idea": "Ataque a base da cadeia de peões branca em d4 e jogue na ala da dama."},
    {"id": "gdr", "name": "Gambito da Dama Recusado", "color": "black", "level": 2, "line": "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6",
     "idea": "Segure o centro com e6, faça o roque cedo e resolva o bispo de c8 com b6."},
    {"id": "india-rei", "name": "Índia do Rei", "color": "black", "level": 3, "line": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7",
     "idea": "Deixe as brancas ocuparem o centro, contra-ataque com e5 e prepare f5."},
    {"id": "najdorf", "name": "Siciliana Najdorf", "color": "black", "level": 4, "line": "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Be7 Qd2 O-O",
     "idea": "Troque o peão c pelo d, controle b5 com a6 e busque jogo na coluna c."},
]

ENDGAMES = [
    {"id": "duas-torres", "name": "Mate com duas torres", "level": 1, "goal": "win", "color": "white", "fen": "8/8/8/3k4/8/8/8/R3K2R w - - 0 1",
     "idea": "Uma torre corta uma fileira, a outra dá xeque na seguinte. Repita, como uma escada."},
    {"id": "dama", "name": "Mate com a dama", "level": 1, "goal": "win", "color": "white", "fen": "8/8/8/4k3/8/8/8/3QK3 w - - 0 1",
     "idea": "Restrinja o rei com a dama, aproxime o seu rei e cuidado com o afogamento."},
    {"id": "torre", "name": "Mate com uma torre", "level": 2, "goal": "win", "color": "white", "fen": "8/8/8/4k3/8/8/8/R3K3 w - - 0 1",
     "idea": "Corte o rei com a torre e use a oposição dos reis para empurrá-lo até a borda."},
    {"id": "peao-oposicao", "name": "Rei à frente do peão", "level": 2, "goal": "win", "color": "white", "fen": "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1",
     "idea": "Com o rei na sexta fileira, à frente do peão, você sempre ganha. Conduza o rei antes do peão."},
    {"id": "peao-defesa", "name": "Segurar rei e peão", "level": 2, "goal": "draw", "color": "black", "fen": "4k3/8/8/3KP3/8/8/8/8 b - - 0 1",
     "idea": "Fique na frente do peão e recue em linha reta para tomar a oposição."},
    {"id": "lucena", "name": "Posição de Lucena", "level": 3, "goal": "win", "color": "white", "fen": "1K1k4/1P6/8/8/8/8/r7/2R5 w - - 0 1",
     "idea": "Construa a ponte: afaste o rei com um xeque e leve a torre à quarta fileira."},
    {"id": "philidor", "name": "Defesa de Philidor", "level": 3, "goal": "draw", "color": "black", "fen": "3k4/R7/8/3PK3/8/7r/8/8 b - - 0 1",
     "idea": "Mantenha a torre na sexta fileira. Quando o peão avançar, desça e dê xeques por trás."},
    {"id": "dama-torre", "name": "Dama contra torre", "level": 4, "goal": "win", "color": "white", "fen": "1k6/1r6/2K5/Q7/8/8/8/8 w - - 0 1",
     "idea": "Dê xeques até repetir esta posição com as pretas na vez. A torre terá de se afastar do rei e cairá num ataque duplo."},
]
