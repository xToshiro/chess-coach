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
- **Jogar:** oito adversários, de quem está começando ao Stockfish em força máxima. O treinador comenta cada lance, dá dicas em dois passos e deixa voltar jogadas.
- **Explicar:** vantagens, problemas, ameaças e plano da posição.
- **Checkpoints e variantes:** marque um momento da partida e jogue outras continuações a partir dele. A original não muda.
- **Revisão:** precisão, gráfico da partida e os momentos decisivos. Seus erros viram problemas.
- **Problemas:** táticas conferidas pelo Stockfish, com revisão espaçada. Se você erra, o tabuleiro mostra a resposta do adversário e volta para nova tentativa.
- **Aberturas e finais:** doze linhas para aprender e memorizar, e oito finais essenciais.
- **Progresso:** evolução da precisão, desempenho por fase, tipos de erro mais comuns, pontos fortes, pontos a melhorar e um diário de treino.
- **Análise:** tabuleiro livre com o motor, importação de PGN e FEN.

A precisão e a classificação dos lances são estimativas próprias, baseadas na avaliação do Stockfish. Elas não equivalem às notas de outros sites. O Elo dos adversários segue a escala do motor.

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
| `app/engine.py` | Stockfish e adversários |
| `app/content.py` | adversários, aberturas e finais |
| `app/static/` | interface, sem etapa de build |

## Créditos

- [Stockfish](https://stockfishchess.org/) (GPL-3.0), baixado do projeto oficial
- [python-chess](https://github.com/niklasf/python-chess) (GPL-3.0) e as peças de Colin M.L. Burnett incluídas nele
- [chess-openings](https://github.com/lichess-org/chess-openings) do Lichess (CC0)

Licença: [GPL-3.0](LICENSE).
