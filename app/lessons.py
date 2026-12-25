"""Lições guiadas: explicação curta, setas no tabuleiro e lances para encontrar.

Cada passo parte de "fen" ou continua a posição anterior. Com "find", o usuário precisa achar um dos
lances; depois "done" explica por que funciona e "reply" responde pelo adversário. Uma seta de uma
casa para ela mesma é um círculo.
"""
from __future__ import annotations

from typing import Any, Dict, List

import chess

LESSONS: List[Dict[str, Any]] = [
    {"id": "principios", "group": "Começo da partida", "name": "Centro, peças e rei", "level": 1,
     "about": "O que fazer nos primeiros lances, mesmo sem decorar aberturas.", "steps": [
        {"fen": chess.STARTING_FEN, "text": "Toda abertura persegue três coisas: ocupar o centro, desenvolver as peças e proteger o rei. As casas marcadas são o centro.",
         "arrows": ["e4e4", "d4d4", "e5e5", "d5d5"]},
        {"text": "Comece pelo centro. Avance duas casas o peão que também abre caminho para a dama e para o bispo do rei.",
         "find": ["e2e4"], "hint": "É o peão à frente do rei.", "done": "O peão controla o centro e libera duas peças de uma vez.", "reply": "e7e5"},
        {"text": "Agora desenvolva um cavalo atacando alguma coisa. Um lance que cria ameaça ganha tempo.",
         "find": ["g1f3"], "hint": "O peão preto do centro está sem defesa.", "done": "O cavalo ataca o peão, e as pretas precisam defendê-lo.", "reply": "b8c6"},
        {"text": "Falta tirar o bispo do rei para poder rocar. Leve-o à casa de onde ele mira o peão mais frágil das pretas, ao lado do rei.",
         "find": ["f1c4"], "hint": "Siga a diagonal até a quarta fileira.", "done": "O bispo ficou ativo e o caminho do roque está livre.", "reply": "f8c5"},
        {"text": "Ponha o rei em segurança e traga a torre para o jogo no mesmo lance.",
         "find": ["e1g1"], "hint": "Mova o rei duas casas para o lado.", "done": "Em quatro lances você tem centro, duas peças em jogo e o rei protegido."},
        {"text": "Guarde a ordem: centro, peças leves, roque. Evite mover a mesma peça duas vezes e sair cedo com a dama sem um motivo claro."}]},

    {"id": "peao-isolado", "group": "Estruturas de peões", "name": "Peão isolado", "level": 2,
     "about": "Fraqueza ou força? Depende de quem consegue seguir o plano certo.", "steps": [
        {"fen": "r1bq1rk1/pp2bppp/2n1pn2/8/3P4/2N2N2/PP2BPPP/R1BQ1RK1 b - - 0 10",
         "text": "O peão branco marcado está isolado: não há peões brancos nas colunas vizinhas, então só peças podem defendê-lo.", "arrows": ["d4d4"]},
        {"text": "Quem joga contra ele quer bloquear a casa logo à frente. Um cavalo ali não pode ser expulso por peões. Você joga de pretas: ocupe essa casa.",
         "arrows": ["d5d5"], "find": ["f6d5"], "hint": "O cavalo da ala do rei chega lá em um lance.", "done": "O peão parou. Agora as pretas podem trocar peças e atacá-lo com calma: em finais, ele é uma fraqueza."},
        {"fen": "r1bq1rk1/1p2bppp/p1n1pn2/8/2BP4/2N2N2/PP2QPPP/R1BR2K1 w - - 0 11",
         "text": "Já quem tem o peão isolado ganha espaço, colunas abertas e peças ativas. O plano é atacar ou avançar o peão antes que ele seja bloqueado.", "arrows": ["d4d5", "d1d4"]},
        {"text": "Aqui nenhuma peça bloqueia o peão, e a torre já está atrás dele. Abra a posição.",
         "find": ["d4d5"], "hint": "O próprio peão isolado faz a ruptura.", "done": "As linhas se abrem quando as peças brancas estão mais ativas. O peão deixou de ser um problema e virou um ataque."},
        {"text": "Resumo: contra o peão isolado, bloqueie e troque peças. Com ele, mantenha as peças no tabuleiro e procure o avanço."}]},

    {"id": "peao-passado", "group": "Estruturas de peões", "name": "Peão passado", "level": 2,
     "about": "Como criar, apoiar e empurrar o peão que ninguém consegue parar.", "steps": [
        {"fen": "6k1/p4p1p/6p1/8/8/6P1/PP3P1P/6K1 w - - 0 1",
         "text": "Um peão é passado quando nenhum peão adversário pode bloqueá-lo ou capturá-lo no caminho. Na ala da dama você tem dois peões contra um.", "arrows": ["a2a2", "b2b2", "a7a7"]},
        {"text": "Para criar o passado, avance primeiro o peão que não tem adversário na mesma coluna. O outro o apoia depois.",
         "find": ["b2b4", "b2b3"], "hint": "As pretas têm um peão na coluna a. Qual dos seus está com a coluna livre?", "done": "Certo. Se começasse pelo peão da coluna a, um único peão preto poderia segurar os dois."},
        {"fen": "3r2k1/5ppp/8/3P4/8/8/5PPP/R5K1 w - - 0 1",
         "text": "O peão passado precisa de apoio. A torre fica melhor atrás dele: a cada avanço, ela ganha mais espaço.",
         "find": ["a1d1"], "hint": "Ponha a torre na mesma coluna do peão.", "done": "A torre defende o peão e empurra por trás, enquanto a torre preta fica presa na frente dele."},
        {"fen": "8/1P4k1/8/8/8/6K1/r7/3R4 w - - 0 1",
         "text": "Quando o peão está a um passo de promover, conte os lances antes de fazer qualquer outra coisa.",
         "find": ["b7b8q"], "hint": "Nada impede o último passo.", "done": "Dama nova. Um peão na sétima fileira costuma valer mais do que uma peça."},
        {"text": "Resumo: avance o peão sem adversário na frente, ponha a torre atrás e, quando ele estiver perto do fim, calcule a promoção primeiro."}]},

    {"id": "minoria", "group": "Estruturas de peões", "name": "Ataque da minoria", "level": 4,
     "about": "Dois peões atacam três para deixar uma fraqueza permanente.", "steps": [
        {"fen": "r1bqr1k1/pp1nbppp/2p2n2/3p2B1/3P4/2NBPN2/PPQ2PPP/R4RK1 w - - 0 11",
         "text": "Na ala da dama, as pretas têm três peões e as brancas, dois. Parece ruim atacar ali, mas a ideia é trocar um peão e deixar outro preto fraco.", "arrows": ["b2b4", "b4b5", "b5c6"]},
        {"text": "Prepare o avanço: ponha a torre atrás do peão que vai andar.",
         "find": ["a1b1"], "hint": "A torre da ala da dama vai para a coluna b.", "done": "A torre apoia o peão e já ocupa a coluna que vai se abrir.", "reply": "d7f8"},
        {"text": "Agora avance o peão duas casas.", "find": ["b2b4"], "hint": "É o peão à frente da torre.",
         "done": "O próximo passo do peão já é uma ameaça.", "reply": "a7a6"},
        {"text": "As pretas controlaram a casa seguinte. Traga mais um peão para insistir no avanço.",
         "find": ["a2a4"], "hint": "O peão da coluna a apoia o da coluna b.", "done": "Com o apoio, fica difícil impedir o avanço.", "reply": "g7g6"},
        {"text": "Está tudo pronto. Faça a ruptura.", "find": ["b4b5"], "hint": "Ofereça a troca de peões.",
         "done": "Se as pretas trocarem, sobra um peão fraco no centro. Se deixarem trocar, o fraco será o da coluna c."},
        {"text": "Um plano não precisa ganhar logo. Criar uma fraqueza que não se conserta dá às suas peças um alvo para o resto da partida."}]},

    {"id": "colunas", "group": "Peças no lugar certo", "name": "Colunas abertas e sétima fileira", "level": 2,
     "about": "Onde as torres trabalham melhor e como entrar no campo adversário.", "steps": [
        {"fen": "r4rk1/pp3ppp/2n1b3/8/8/2N1B3/PP3PPP/R4RK1 w - - 0 1",
         "text": "Torres precisam de colunas sem peões. Aqui há duas colunas abertas no centro, e quem chegar primeiro fica melhor.", "arrows": ["d1d8", "e1e6"]},
        {"text": "Ocupe a coluna da dama com uma das torres.", "find": ["f1d1", "a1d1"], "hint": "É a coluna d, que não tem nenhum peão.",
         "done": "A torre controla a coluna inteira. O próximo passo é entrar por ela."},
        {"fen": "1r4k1/p4ppp/1p6/8/8/1P6/P4PPP/2R3K1 w - - 0 1",
         "text": "O melhor destino da torre é a sétima fileira: ela ataca vários peões de lado e prende o rei. Entre lá.",
         "find": ["c1c7"], "hint": "A coluna c está livre até a sétima.", "done": "A torre ataca o peão da ponta, e a torre preta terá de ficar na defesa."},
        {"fen": "r4r1k/1R4pp/p4p2/8/P7/6P1/5P1P/3R2K1 w - - 0 1",
         "text": "Duas torres na sétima são ainda mais fortes. Traga a segunda.",
         "find": ["d1d7"], "hint": "A coluna d também está livre.", "done": "As duas atacam os mesmos peões de lado, e as peças pretas ficam presas à defesa."},
        {"text": "Resumo: ache a coluna aberta, ocupe-a antes do adversário e use-a para chegar à sétima fileira."}]},

    {"id": "posto", "group": "Peças no lugar certo", "name": "Casas fracas e postos avançados", "level": 3,
     "about": "Um cavalo que ninguém consegue expulsar.", "steps": [
        {"fen": "r2q1rk1/pp2bppp/3p1n2/4p1B1/4P3/2N5/PPP2PPP/R2Q1RK1 w - - 0 1",
         "text": "A casa marcada é fraca para as pretas: nenhum peão delas pode controlá-la. Para um cavalo branco, é um posto avançado.", "arrows": ["d5d5", "c3d5"]},
        {"text": "Antes de ocupar a casa, elimine a peça que a defende. Troque o bispo por ela.",
         "find": ["g5f6"], "hint": "O cavalo preto controla a casa.", "done": "Sem o cavalo, as pretas ficam com um bispo que não alcança a casa clara.", "reply": "e7f6"},
        {"text": "Agora ocupe o posto.", "find": ["c3d5"], "hint": "O cavalo vai para o centro.",
         "done": "O cavalo domina o centro e não pode ser expulso por peões. O bispo preto, da outra cor, também não consegue trocá-lo."},
        {"text": "Procure casas que os peões adversários já não podem defender. Primeiro tire os defensores, depois instale a peça. E pense bem antes de avançar os seus peões: eles não voltam."}]},

    {"id": "bispo-mau", "group": "Peças no lugar certo", "name": "Bispo bom e bispo mau", "level": 3,
     "about": "Os seus peões decidem se o bispo trabalha ou só assiste.", "steps": [
        {"fen": "rnbqk2r/p2nbppp/1p2p3/2ppP3/3P4/2PB1N2/PP3PPP/RNBQ1RK1 b kq - 0 8",
         "text": "O bispo preto marcado é mau: os peões do próprio time estão em casas da mesma cor e fecham o caminho dele. O bispo branco que aponta para a ala do rei é bom.", "arrows": ["c8c8", "e6e6", "d5d5", "d3h7"]},
        {"text": "Uma solução é trocar o bispo mau pelo bispo bom do adversário. Você joga de pretas: ofereça a troca.",
         "find": ["c8a6"], "hint": "Existe uma diagonal livre pelo lado da dama.", "done": "Se as brancas aceitarem, perdem a melhor peça de ataque e você se livra da pior."},
        {"fen": "5b2/5k2/4p1p1/3p2P1/3P1K2/3B4/8/8 w - - 0 1",
         "text": "Agora o outro lado da história: os peões pretos marcados estão parados na cor do bispo branco. Ele pode atacá-los a partida inteira, e o bispo preto, que anda pela outra cor, nunca vai defendê-los.", "arrows": ["d3g6", "g6g6", "e6e6", "d5d5"]},
        {"text": "Resumo: com um só bispo, ponha seus peões na cor oposta à dele. Se já estiverem na mesma cor, procure trocá-lo ou levá-lo para fora."}]},

    {"id": "sacrificio-grego", "group": "Ataque e planos", "name": "O sacrifício do bispo no roque", "level": 3,
     "about": "O ataque mais famoso contra o rei rocado, passo a passo.", "steps": [
        {"fen": "rnbq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 7",
         "text": "O rei preto rocou, mas nenhum cavalo protege a ala do rei. As brancas têm o bispo, o cavalo e a dama prontos para chegar lá.", "arrows": ["d3h7", "f3g5", "d1h5"]},
        {"text": "Entregue o bispo para arrancar o peão que cobre o rei.", "find": ["d3h7"], "hint": "O bispo captura com xeque.",
         "done": "O rei precisa sair do abrigo ou aceitar a perda do peão.", "reply": "g8h7"},
        {"text": "Traga o cavalo com xeque, para não dar tempo de defesa.", "find": ["f3g5"], "hint": "O cavalo também abre caminho para a dama.",
         "done": "Se o rei voltar para casa, a dama chega na coluna aberta.", "reply": "h7g8"},
        {"text": "Agora a peça que decide.", "find": ["d1h5"], "hint": "A dama vai para a coluna que o sacrifício abriu.",
         "done": "A ameaça é mate ao lado do rei. As pretas terão de devolver material para sobreviver."},
        {"text": "Antes de sacrificar, confira: o cavalo chega com xeque, a dama tem caminho e nenhum defensor cobre as casas de entrada. Se faltar um item, calcule de novo."}]},

    {"id": "trocas", "group": "Ataque e planos", "name": "Quando trocar peças", "level": 2,
     "about": "Trocar não é neutro: quase sempre ajuda um dos lados.", "steps": [
        {"fen": "3r4/4kppp/8/8/8/2N5/5PPP/3R2K1 w - - 0 1",
         "text": "Você tem um cavalo a mais. Com menos peças no tabuleiro, essa vantagem pesa mais e o adversário tem menos chances de confundir o jogo.", "arrows": ["c3c3"]},
        {"text": "Simplifique: troque as torres.", "find": ["d1d8"], "hint": "As torres estão frente a frente.",
         "done": "Agora só você tem uma peça.", "reply": "e7d8"},
        {"text": "Regra prática: com vantagem de material, troque peças, mas conserve os peões, porque um deles vai virar dama. Em desvantagem, faça o contrário: troque peões e guarde as peças."},
        {"text": "Também vale trocar quando a sua posição está apertada, quando a peça adversária é mais ativa que a sua ou quando ela defende uma casa importante. Se nenhuma dessas razões existe, talvez seja melhor manter a tensão."}]},

    {"id": "rei-ativo", "group": "Ataque e planos", "name": "O rei no final", "level": 2,
     "about": "Sem damas no tabuleiro, o rei vira uma peça de ataque.", "steps": [
        {"fen": "6k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1",
         "text": "Quando as damas e quase todas as peças saem, o perigo diminui e o rei precisa trabalhar. Leve o seu em direção ao centro.",
         "find": ["g1f1"], "hint": "Um passo para o lado do centro.", "done": "O rei a caminho do centro ajuda seus peões e ataca os do adversário."},
        {"fen": "4k3/8/8/4K3/4P3/8/8/8 w - - 0 1",
         "text": "Rei e peão contra rei: o que importa é a oposição. Quando os reis ficam frente a frente com uma casa entre eles, quem tem de jogar cede passagem. Tome a oposição.",
         "find": ["e5e6"], "hint": "Avance o rei, não o peão.", "done": "As pretas têm de sair da frente.", "reply": "e8d8"},
        {"text": "O rei preto cedeu um lado. Entre pelo outro para controlar o caminho do peão.",
         "find": ["e6f7"], "hint": "Vá na diagonal, para longe do rei preto.", "done": "Seu rei controla as casas que faltam para o peão.", "reply": "d8d7"},
        {"text": "Agora sim, é a vez do peão.", "find": ["e4e5"], "hint": "O caminho está protegido pelo seu rei.",
         "done": "Nada mais o detém: ele vai virar dama."},
        {"text": "Resumo: no final, primeiro o rei, depois o peão. Para praticar contra o motor, jogue as posições de peões na página Finais."}]},
]
LESSON_BY_ID = {x["id"]: x for x in LESSONS}
