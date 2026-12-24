# Chess Coach

Treinador de xadrez que roda no seu computador, do iniciante ao avançado. Você joga, entende seus erros e treina em cima deles. Depois de instalado, funciona sem internet, e suas partidas ficam só na sua máquina.

## Instalar

1. Instale o [Python](https://www.python.org/downloads/) 3.9 ou mais novo. No Windows, marque **Add python.exe to PATH**.
2. Baixe este projeto em **Code > Download ZIP** e extraia a pasta (ou use `git clone`).
3. Abra:
   - **Windows:** dois cliques em `ChessCoach.bat`
   - **Linux e macOS:** `sh chess-coach.sh`

Na primeira vez ele baixa as dependências e o [Stockfish 19](https://stockfishchess.org/) oficial, o que leva alguns minutos. Depois abre direto no navegador. Para encerrar, feche a janela do terminal.

## O que dá para fazer

- **Treino de hoje:** problemas, uma abertura e uma partida, ajustados ao seu nível.
- **Jogar:** dez adversários, de iniciantes à elite. No modo **Treinador** há comentários, dicas em dois passos e voltar jogadas. No modo **Versus** não há ajuda e a partida vale rating.
- **Ritmos e Chess960:** blitz, rápida, longa ou sem relógio, com a posição clássica ou sorteada.
- **Rating:** um por modalidade, incluindo problemas, com o sistema Glicko.
- **Com um amigo:** partidas na mesma rede Wi-Fi. Seu amigo entra pelo navegador, sem instalar nada.
- **Barra de avaliação:** mostra em tempo real quem está melhor. Dá para ligar e desligar durante a partida.
- **Explicar:** vantagens, problemas, ameaças e plano da posição.
- **Checkpoints e variantes:** marque um momento da partida e jogue outras continuações a partir dele. A original não muda.
- **Revisão:** precisão, gráfico da partida e os momentos decisivos. Seus erros viram problemas.
- **Problemas:** táticas conferidas pelo Stockfish, com revisão espaçada. Se você erra, o tabuleiro mostra a resposta do adversário e volta para nova tentativa.
- **Contra o relógio:** treino para blitz, com 3 ou 5 minutos de problemas cada vez mais difíceis. Três erros encerram.
- **Aberturas e finais:** doze linhas para aprender e memorizar, e oito finais essenciais.
- **Progresso:** evolução da precisão, desempenho por fase, tipos de erro mais comuns, pontos fortes, pontos a melhorar e um diário de treino.
- **Análise:** tabuleiro livre com o motor, importação de PGN e FEN.

A precisão e a classificação dos lances são estimativas próprias, baseadas na avaliação do Stockfish. Elas não equivalem às notas de outros sites. O rating é uma estimativa deste programa e não equivale ao de sites ou da FIDE. Os adversários de 1500 em diante usam o Elo limitado do Stockfish; os mais fracos foram medidos em partidas curtas contra ele, com margem de cerca de 100 a 200 pontos (`scripts/measure_bots.py`).

## Jogar com um amigo

1. Em **Jogar > Convidar amigo**, escolha a cor e crie o convite.
2. Envie o link. Os dois precisam estar na mesma rede.
3. Se o firewall do Windows perguntar, permita o acesso em **redes privadas**.

Se o link não abrir no outro aparelho, confira se a rede não é de visitantes, porque muitas bloqueiam a conversa entre aparelhos. A partida fica no computador de quem convidou, que precisa continuar com o programa aberto. Durante o jogo não há dicas nem voltar lance. Depois, dá para revisar com o treinador.

O acesso pela rede só existe enquanto a sala está aberta e mostra apenas a partida. A conexão não é criptografada, então use em redes em que você confia. Para escolher outro endereço, defina a variável `CHESS_COACH_LAN`.

## Livros de abertura (opcional)

O programa funciona sem eles. Com um livro no formato Polyglot (`.bin`), os adversários variam mais as aberturas e a análise mostra os lances mais jogados.

1. Consiga um livro `.bin`. Vários motores de xadrez distribuem o seu, como `rodent.bin`, `komodo.bin` ou `gm2001.bin`. Confira a licença de cada um.
2. Crie a pasta `books/polyglot/` dentro do projeto e coloque o arquivo nela.
3. Abra o Chess Coach de novo. Se houver mais de um, ele usa `komodo.bin`, depois `rodent.bin`, depois `gm2001.bin`; na falta desses, o primeiro em ordem alfabética.

Esses arquivos não acompanham o projeto porque a licença deles não foi confirmada.

## Seus dados

Tudo fica na pasta `games/`. Para fazer backup ou trocar de computador, copie essa pasta. Para guardar em outro lugar, defina a variável `CHESS_COACH_DATA`.

## Desenvolvimento

```
python -m unittest                      # testes, usam o Stockfish instalado
python scripts/generate_puzzles.py      # recria o pacote de problemas
python app/coach_cli.py live            # posição atual no terminal
python app/coach_cli.py fen "<FEN>"     # analisa uma posição
```

| Caminho | Conteúdo |
| --- | --- |
| `app/server.py` | API e sessões |
| `app/coach.py` | classificação e explicação dos lances |
| `app/progress.py` | estatísticas e diário |
| `app/lan.py` | partidas na rede local |
| `app/rating.py` | rating por modalidade |
| `app/engine.py` | Stockfish e adversários |
| `app/content.py` | adversários, aberturas e finais |
| `app/static/` | interface, sem etapa de build |

## Créditos

- [Stockfish](https://stockfishchess.org/) (GPL-3.0), baixado do projeto oficial
- [python-chess](https://github.com/niklasf/python-chess) (GPL-3.0) e as peças de Colin M.L. Burnett incluídas nele
- [chess-openings](https://github.com/lichess-org/chess-openings) do Lichess (CC0)

Licença: [GPL-3.0](LICENSE).
