# Chess Coach

**English** | [Português](README.pt-BR.md)

A chess trainer that runs on your own computer, from beginner to advanced. Play a game, understand your mistakes and train on them. Once installed it works offline (only importing online games needs the internet), and your games never leave your machine.

![A game with the coach explaining a mistake](docs/images/coach.png)

> The interface is currently in Brazilian Portuguese. The tutorial below gives each button's name and what it means.

## Why it was made

Chess Coach started as a personal project, made to help its author train during the holidays. The idea is to have one place that closes the whole loop: play, see what went wrong and why, then practise exactly that. It is free and open source so anyone can download it and do the same.

## Install

### Windows, the easy way

Download `ChessCoach.exe` from the [Releases](https://github.com/xToshiro/chess-coach/releases/latest) page and double-click it. You do not need Python.

The file is not digitally signed, so Windows may show a "Windows protected your PC" notice. If you downloaded it from this page, choose **More info > Run anyway**.

### From the source code (Windows, Linux and macOS)

1. Have [Python](https://www.python.org/downloads/) 3.9 or newer. On Windows, if it is missing, `ChessCoach.bat` offers to install it.
2. Download this project with **Code > Download ZIP** and extract the folder (or use `git clone`).
3. Open it:
   - **Windows:** double-click `ChessCoach.bat`
   - **Linux and macOS:** run `sh chess-coach.sh`

### On the first run

It downloads what is missing: the dependencies (source code version only) and the official [Stockfish 19](https://stockfishchess.org/), which can take a few minutes. After that it opens straight in your browser. To quit, close the terminal window.

In the source code version, dependencies are stored in `.chess-coach` in your user folder, not inside the project. You can copy or sync the project folder between computers: each one prepares its own environment on the first run, and rebuilds it if it ever breaks.

## Tutorial

### 1. Pick your level

On the first run, choose between *Iniciante* (beginner), *Casual*, *Intermediário* (intermediate) and *Avançado* (advanced). The home page (*Início*) then suggests a daily routine: puzzles, an opening and a game.

![Home page](docs/images/home.png)

**Mudar metas** (Change goals) sets how many puzzles, openings and games you want per day, and how many days per week.

If more people use the computer, click your name in the side menu, or **Trocar usuário** (Switch user), then **Novo usuário** (New user). Each user has their own games, level, rating, goals and progress. There are no passwords: users keep training organised, not private.

![Users page](docs/images/users.png)

### 2. Play a game

Open **Jogar** (Play), then choose a mode, an opponent, your colour and a time control.

- **Treinador** (Coach): comments on your moves, two-step hints and takebacks. Unrated.
- **Versus**: no help until the end. Rated.

There are ten opponents, from 400 rating to full-strength Stockfish.

![Choosing a mode and an opponent](docs/images/play.png)

During a coached game:

| Button | What it does |
| --- | --- |
| **Dica** | Hint. Press again for a more direct one |
| **Explicar** | Explains the position: strengths, problems, threats and a plan |
| **Voltar lance** | Takes back your move |
| **Checkpoint** | Marks this moment so you can return and try another continuation |
| **Mostrar barra** | Shows the live evaluation bar |
| **Tentar de novo** | Retries the move the coach just criticised |

To plan on the board, drag with the **right mouse button** to draw an arrow, or right-click a square to circle it. Repeat to erase one, or left-click the board to clear them all. This works on every board.

### 3. Review it

When the game ends, press **Revisar partida** (Review game). You get your accuracy, a graph of the game and the decisive moments. **Próximo erro** (Next mistake) jumps through your errors, and **Jogar daqui** (Play from here) replays any position. Your mistakes become puzzles.

![Game review](docs/images/review.png)

### 4. Train with puzzles

**Problemas** (Puzzles) mixes tactics checked by Stockfish with positions from your own games, and brings them back over time with spaced repetition. If you miss, the board shows the opponent's reply and lets you try again. There is also a race against the clock: 3 or 5 minutes, three mistakes and it is over.

Pick what to train: checkmates, winning material, **sacrifices**, **long calculation** (four moves or more), forks, pins, skewers, discovered attacks, quiet moves, defence, trapped-king mates (back-rank and smothered), promotion or endgame tactics. **Variado** mixes them all.

![A puzzle made from one of your own mistakes](docs/images/puzzle.png)

### 5. Learn openings and endgames

**Aberturas** (Openings) has 69 lines for White and Black, grouped by family, with search and filters by colour and level. *Aprender* (Learn) shows each move and *Praticar* (Practise) asks you to remember it. Lines come back for review: the next day if you slip, and further and further apart as you get them right.

**Finais** (Endgames) has 21 endings to play against the engine: basic checkmates, king and pawns, rooks, queen and bishops.

![Openings](docs/images/openings.png)

### 6. Follow your progress

**Progresso** (Progress) shows your accuracy over time, results by game phase, most common mistakes, strengths, what to improve and a training diary.

![Progress page](docs/images/progress.png)

### 7. Make it yours

In **Aparência** (Appearance), choose a dark theme (*Índigo*, *Grafite*), a light one (*Claro*, *Papel*) or *Automático*, which follows your system. The board has six colour sets, and any board works with any theme. The choice is saved per user.

![Appearance page in the light theme](docs/images/themes.png)

### More

- **Your chess.com and Lichess games**: in **Análise** (Analysis), type your username and import your latest games. The coach reviews them, and your mistakes become puzzles. Only the username is sent, and only to the site you pick.
- **Análise** also has a free board with the engine, and accepts PGN and FEN.
- **Histórico** (History): every saved game, ready to continue or review.
- **Chess960**: play from a random starting position.

*The screenshots use demonstration games.*

## Play with a friend

1. In **Jogar > Convidar amigo** (Invite a friend), choose a colour and create the invitation.
2. Send the link. Both of you must be on the same network. Your friend only needs a browser.
3. If the Windows firewall asks, allow access on **private networks**.

If the link does not open on the other device, check that you are not on a guest network, as many of them block traffic between devices. The game lives on the host's computer, which must keep the program open. There are no hints or takebacks during the game, but you can review it with the coach afterwards.

Network access exists only while the room is open and exposes only that game. The connection is not encrypted, so use networks you trust. To pick another address, set the `CHESS_COACH_LAN` variable.

## Your data

Everything is stored in files on your computer, with no database to install. The source code version uses the `games/` folder inside the project. The `.exe` uses `.chess-coach\games` in your user folder, or the `games` folder next to it if there is one. Additional users are in `usuarios/` inside that folder. To back up or move to another computer, copy that folder. To store it elsewhere, set the `CHESS_COACH_DATA` variable.

## About ratings and accuracy

Accuracy and move labels are this program's own estimates, based on Stockfish's evaluation. Ratings use the Glicko system, one per game type, and are not equivalent to FIDE or website ratings. Opponents from 1500 up use Stockfish's limited Elo; the weaker ones were measured in short matches against it, with a margin of about 100 to 200 points (`scripts/measure_bots.py`).

## Opening books (optional)

The program works without them. With a Polyglot (`.bin`) book, opponents vary their openings more and the analysis shows the most played moves.

1. Get a `.bin` book. Several chess engines ship one, such as `rodent.bin`, `komodo.bin` or `gm2001.bin`. Check each one's license.
2. Create the `books/polyglot/` folder inside the project and put the file there.
3. Reopen Chess Coach. If there are several, it uses `komodo.bin`, then `rodent.bin`, then `gm2001.bin`; otherwise, the first in alphabetical order.

These files are not included because their license has not been confirmed.

## Development

Use the Python from the environment created on the first run: `~/.chess-coach/venv/bin/python` or, on Windows, `%USERPROFILE%\.chess-coach\venv\Scripts\python.exe`.

```
python -m unittest                      # tests, using the installed Stockfish
python scripts/generate_puzzles.py      # adds more puzzles to the pack
python tests/check_colors.py            # checks contrast in every theme and board
python scripts/build_exe.py             # builds the executable (requires pyinstaller)
python app/coach_cli.py live            # current position in the terminal
python app/coach_cli.py fen "<FEN>"     # analyses a position
```

| Path | Contents |
| --- | --- |
| `app/server.py` | API and sessions |
| `app/store.py` | users and saved data |
| `app/coach.py` | move classification and explanations |
| `app/progress.py` | statistics and diary |
| `app/lan.py` | local network games |
| `app/online.py` | public games from chess.com and Lichess |
| `app/rating.py` | ratings per game type |
| `app/engine.py` | Stockfish and opponents |
| `app/content.py` | opponents, openings and endgames |
| `app/static/` | interface, no build step |

## Credits

- [Stockfish](https://stockfishchess.org/) (GPL-3.0), downloaded from the official project
- [python-chess](https://github.com/niklasf/python-chess) (GPL-3.0) and the Colin M.L. Burnett pieces included in it
- [chess-openings](https://github.com/lichess-org/chess-openings) by Lichess (CC0)

License: [GPL-3.0](LICENSE).
