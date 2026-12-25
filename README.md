# Chess Coach

**English** | [Português](README.pt-BR.md)

A chess trainer that runs on your own computer, from beginner to advanced. Play a game, understand your mistakes and train on them. Once installed it works offline (only importing online games needs the internet), and your games never leave your machine.

![A game with the coach explaining a mistake](docs/images/en/coach.png)

> The interface is available in English, Portuguese, Spanish, French and German. It starts in your browser's language, and you can change it at any time in **Appearance**. The translations are still in progress and may contain mistakes: if you find one or want to improve them, [contributions are welcome](#translations).

## Why it was made

Chess Coach started as a personal project, made to help its author train during the holidays. The idea is to have one place that closes the whole loop: play, see what went wrong and why, then practice exactly that. It is free and open source so anyone can download it and do the same.

## Install

### Windows, the easy way

The [Releases](https://github.com/xToshiro/chess-coach/releases/latest) page has two files. Neither needs Python.

- **`ChessCoachSetup.exe`** (recommended): installer. You choose where to install, where to keep your games, the shortcuts, whether it is just for you or for everyone on the computer, the OneDrive copy and the new version notice.
- **`ChessCoach.exe`**: the standalone program, with nothing to install. Just double-click it.

> **About false alarms.** Microsoft Defender used to block the `ChessCoach.exe` of version 2.8.2. Microsoft analyzed the file on December 25, 2026, determined that it is not malware and removed the detection. If it is still blocked, update Defender and download it again. The files do not have a [digital signature](#code-signing-policy) yet, so new versions and other antivirus programs may still give false alarms. Do not turn off your antivirus: [let us know here](https://github.com/xToshiro/chess-coach/issues).

The files are not digitally signed, so Windows may show a "Windows protected your PC" notice. If you downloaded them from this page, choose **More info > Run anyway**.

#### Check your download

Each release includes the SHA-256 hash of the files, in `SHA256SUMS.txt` and in the release notes. To get the hash of the file you downloaded, run in PowerShell:

```powershell
Get-FileHash .\ChessCoachSetup.exe
```

If they match, the file is the one GitHub built. When the notes have a VirusTotal link, it opens the report for that exact file. An antivirus or two may give a false alarm for unsigned programs.

### From the source code (Windows, Linux and macOS)

1. Have [Python](https://www.python.org/downloads/) 3.9 or newer. On Windows, if it is missing, `ChessCoach.bat` offers to install it.
2. Download this project with **Code > Download ZIP** and extract the folder (or use `git clone`).
3. Open it:
   - **Windows:** double-click `ChessCoach.bat`
   - **Linux and macOS:** run `sh chess-coach.sh`

### On the first run

The browser opens right away and shows what is missing: the dependencies (source code version only) and the download of the official [Stockfish 19](https://stockfishchess.org/), which can take a few minutes. While it downloads, you can do the initial setup and use whatever does not need the engine. A small window shows that the program is running (on Linux, macOS and in the source code version, it is the terminal). Close it to quit: the game in progress is saved, and the clock stops until you come back.

In the source code version, dependencies are stored in `.chess-coach` in your user folder, not inside the project. You can copy or sync the project folder between computers: each one prepares its own environment on the first run, and rebuilds it if it ever breaks.

## Tutorial

### 1. Tell it who you are

On the first run, choose the language, your name, an avatar, your level (*Beginner*, *Casual*, *Intermediate* or *Advanced*) and your goal, which sets your first daily targets. The home page then suggests a daily routine: puzzles, an opening and a game.

![Home page](docs/images/en/home.png)

**Change goals** sets how many puzzles, openings and games you want per day, and how many days per week.

If more people use the computer, click your name in the side menu, or **Switch user**, then **New user**. Each user has their own games, level, rating, goals and progress. There are no passwords: users keep training organised, not private.

![Users page](docs/images/en/users.png)

### 2. Play a game

Open **Play**, then choose a mode, an opponent, your color and a time control.

- **Coach**: comments on your moves, two-step hints and takebacks. Unrated.
- **Versus**: no help until the end. Rated.

There are ten opponents, from 400 rating to full-strength Stockfish. On the same page you can download other free full-strength engines (Berserk, PlentyChess and Reckless), each from its author's official page.

![Choosing a mode and an opponent](docs/images/en/play.png)

During a coached game:

| Button | What it does |
| --- | --- |
| **Hint** | Points you to the right idea. Press again for a more direct one |
| **Explain** | Explains the position: strengths, problems, threats and a plan |
| **Take back** | Takes back your move |
| **Checkpoint** | Marks this moment so you can return and try another continuation |
| **Show bar** | Shows the live evaluation bar |
| **Try again** | Retries the move the coach just criticised |

To plan on the board, drag with the **right mouse button** to draw an arrow, or right-click a square to circle it. Repeat to erase one, or left-click the board to clear them all. This works on every board.

### 3. Review it

When the game ends, press **Review game**. You get your accuracy, a graph of the game and the decisive moments. **Next mistake** jumps through your errors, and **Play from here** replays any position. Your mistakes become puzzles.

![Game review](docs/images/en/review.png)

### 4. Train with puzzles

**Puzzles** mixes tactics checked by Stockfish with positions from your own games, and brings them back over time with spaced repetition. If you miss, the board shows the opponent's reply and lets you try again. There is also a race against the clock: 3 or 5 minutes, three mistakes and it is over.

Pick what to train: checkmates, winning material, **sacrifices**, **long calculation** (four moves or more), forks, pins, skewers, discovered attacks, quiet moves, defense, trapped-king mates (back-rank and smothered), promotion or endgame tactics. **Mixed** mixes them all.

![A puzzle made from one of your own mistakes](docs/images/en/puzzle.png)

### 5. Learn openings and endgames

**Openings** has 69 lines for White and Black, grouped by family, with search and filters by color and level. *Learn* shows each move and *Practice* asks you to remember it. Lines come back for review: the next day if you slip, and further and further apart as you get them right.

**Master explorer**, inside Openings, shows what masters played in each position and how it went, with sample games. The data comes from Lichess. The main openings are included and the positions you visit are saved, so they work offline. The others are fetched from Lichess, which receives only the moves on the board.

**Lessons** has ten short classes on pawn structures, rooks, bishops, attacking the castled king and endgames, with moves for you to find.

**Endgames** has 21 endings to play against the engine: basic checkmates, king and pawns, rooks, queen and bishops.

![Openings](docs/images/en/openings.png)

### 6. Follow your progress

**Progress** shows your accuracy over time, results by game phase, most common mistakes, strengths, what to improve and a training diary.

![Progress page](docs/images/en/progress.png)

### 7. Make it yours

In **Appearance**, choose a dark theme (*Indigo*, *Graphite*), a light one (*Light*, *Paper*) or *Automatic*, which follows your system. The board has six color sets, and any board works with any theme. The language is chosen here too. These choices are saved per user.

![Appearance page in the light theme](docs/images/en/themes.png)

If another program already uses port 8765, choose a different one in **About > Local address**. If the port is busy, the program finds a free one by itself.

### More

- **Your chess.com and Lichess games**: in **Analysis**, type your username and import your latest games. The coach reviews them, and your mistakes become puzzles. Only the username is sent, and only to the site you pick.
- **Analysis** also has a free board with the engine, and accepts PGN and FEN.
- **History**: every saved game, ready to continue or review.
- **About** shows the version, the repository, the license and the credits.
- **Chess960**: play from a random starting position.

*The screenshots use demonstration games.*

## Play with a friend

1. In **Play > Invite a friend**, choose a color and create the invitation.
2. Send the link. Both of you must be on the same network. Your friend only needs a browser, and sees the game in their own language.
3. If the Windows firewall asks, allow access on **private networks**.

If the link does not open on the other device, check that you are not on a guest network, as many of them block traffic between devices. The game lives on the host's computer, which must keep the program open. There are no hints or takebacks during the game, but you can review it with the coach afterwards.

Network access exists only while the room is open and exposes only that game. The connection is not encrypted, so use networks you trust. To pick another address, set the `CHESS_COACH_LAN` variable.

## Your data

Everything is stored in files on your computer, with no database to install. The source code version uses the `games/` folder inside the project. The `.exe` uses `.chess-coach\games` in your user folder, or the `games` folder next to it if there is one. Additional users are in `usuarios/` inside that folder. To back up or move to another computer, copy that folder. To store it elsewhere, set the `CHESS_COACH_DATA` variable.

## About ratings and accuracy

Accuracy and move labels are this program's own estimates, based on Stockfish's evaluation. Ratings use the Glicko system, one per game type, and are not equivalent to FIDE or website ratings. Each opponent's rating is the range it represents. On purpose, they play about 100 to 250 points above it (`scripts/measure_bots.py`), so your rating here tends to be lower than it would be elsewhere.

## Updating

When it opens, the program asks GitHub for the latest version and tells you on the home page if there is a newer one. You can also check at any time in **About**. Your games and profile are not sent, and the new version is not downloaded on its own. You can turn the notice off in **About**.

- **With the installer:** download the new one, close the program and install over it. Your choices are remembered.
- **With `ChessCoach.exe`:** download the new one, close the program and replace the old file.
- **From the source code:** use `git pull`, or download the ZIP again and copy your `games/` folder to the new one.

Your games stay saved.

## Where your data is

**About** shows the folder and has a button to open it.

| How you use it | Folder |
| --- | --- |
| Installer | `Documents\Chess Coach`, or the one you choose |
| Standalone `ChessCoach.exe` | `.chess-coach\games`, in your user folder |
| Source code | `games/`, in the project folder |

If you already used the standalone program, the installed one brings a copy of your games the first time it opens. Downloaded engines and books stay in `.chess-coach`, outside Documents, so they do not fill your OneDrive.

**OneDrive copy:** if the folder is already in OneDrive, Windows syncs it. If not, turn on the daily copy in the installer or in **About**; each copy has the whole history, and the 7 most recent ones stay in `Chess Coach\backup`. To restore, close the program and extract the `.zip` into your data folder.

**Your games have no time limit:** they are kept until you delete them. **Uninstalling** does not delete them either.

## Opening books (optional)

The program works without them. With a Polyglot (`.bin`) book, opponents vary their openings more and the analysis shows the most played moves.

The initial setup offers to download three books (13 MB in total) from a [third-party repository](https://github.com/michaeldv/donna_opening_books). Uncheck the option if you don't want them.

Later, on the home page, under **Opening books**, you can download the missing ones, switch the book in use or click **Choose file** to use another one you already have.

You can also copy the file to the folder shown on the page (`books/polyglot/` in the project, or `.chess-coach\books\polyglot` in your user folder with the `.exe`).

These files are not included because their license has not been confirmed: the program only fetches them from the original page when you ask.

## Development

Use the Python from the environment created on the first run: `~/.chess-coach/venv/bin/python` or, on Windows, `%USERPROFILE%\.chess-coach\venv\Scripts\python.exe`.

```
python -m unittest                      # tests, using the installed Stockfish
python scripts/generate_puzzles.py      # adds more puzzles to the pack
python tests/check_colors.py            # checks contrast in every theme and board
python scripts/texts.py es             # lists texts with no Spanish translation
python scripts/build_exe.py             # builds the executable (requires pyinstaller)
python scripts/build_setup.py           # builds the Windows installer (needs Inno Setup 6)
python scripts/build_store.py           # builds the Microsoft Store package (needs the Windows SDK)
python scripts/verify_files.py <files>  # hashes and VirusTotal links, used when publishing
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
| `app/rivals.py` | other engines, downloaded on request |
| `app/explorer.py` | master games from Lichess (the included ones are built with `scripts/build_masters.py`) |
| `app/lessons.py` | guided lessons |
| `app/installer.py` | Stockfish download |
| `app/paths.py`, `app/prefs.py` | data folders, preferences and OneDrive copy |
| `app/content.py` | opponents, openings and endgames |
| `app/static/` | interface, no build step |
| `app/static/lang/` | translations, one file per language |
| `app/opening_names.py` | opening names in each language |

### Translations

The translations are still in progress and have not been reviewed by native speakers. If you find a mistake, [open an issue](https://github.com/xToshiro/chess-coach/issues) or send a pull request with the correction.

The texts are written in Portuguese in the code, and each file in `app/static/lang/` maps them to another language. Parts in braces, such as `{0}` or `{san}`, are filled in by the program and must be kept. To fix a translation, edit the file and reload the page. To add a language, copy one of the files, translate the right-hand side, add the language to `LANGS` in `app/static/i18n.js` and to the tests, and run `python scripts/texts.py` with its code to see what is missing. Opening names stay in English until you add them to `app/opening_names.py`.

## Privacy policy

The program has no account, advertising or tracking, and the author does not receive your data. The [privacy policy](PRIVACY.md) lists every use of the internet.

## Code signing policy

The files are **not signed yet**. The project intends to apply for the free open source signing offered by the [SignPath Foundation](https://signpath.org/). These are the rules it follows:

- Published files are built by [GitHub Actions](.github/workflows/release.yml) from the code in this repository. Nothing is built by hand.
- Author, reviewer and approver: [@xToshiro](https://github.com/xToshiro). Contributions from other people are reviewed before they are merged.
- Each release needs the approver's consent before it is signed.
- Only this project's own files are signed. Engines and books belong to third parties and are not included.

## Credits

- [Stockfish](https://stockfishchess.org/) (GPL-3.0), downloaded from the official project
- Optional: [Berserk](https://github.com/jhonnold/berserk) and [PlentyChess](https://github.com/Yoshie2000/PlentyChess) (GPL-3.0), [Reckless](https://github.com/codedeliveryservice/Reckless) (AGPL-3.0), downloaded from each project
- [python-chess](https://github.com/niklasf/python-chess) (GPL-3.0) and the Colin M.L. Burnett pieces included in it
- [chess-openings](https://github.com/lichess-org/chess-openings) by Lichess (CC0)

License: [GPL-3.0](LICENSE).
