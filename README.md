# Chess Sparring for Windows

A local training partner for your own chess game. Python, Tk, python-chess and
Stockfish are packaged into one Windows x64 executable. Stockfish 17.1 is pinned
to the generic x64 build so AVX2 is not required.

## Run the app

Launch `dist/ChessSparring.exe`. No Python installation, engine download, or
network connection is needed to use the built executable.

1. Open your game and reset it to the standard initial chess position. Its move
   input must accept ordinary keyboard events such as `e2e4` followed by Enter.
   Focus the input field in your game once so that it remembers keyboard focus.
2. Select **White** or **Black**, then click **New game**. The setting selects the
   bot's side. New game resets this app; reset your game separately.
3. Select your game's exact window from the dropdown. **Refresh** updates the list.
4. Set Elo (1320–3190, default 2000), key delay (10–2000 ms, default 80), and
   thinking time (0.05–10 seconds per move, default 1). Settings are remembered.
5. Press **F8** to start. When the bot is White it plays first. When it is Black,
   enter White's first move in the app's opponent-move box and press Enter.
6. After each opponent move in your game, enter that move in the bot's window.
   For example `e7e5`. Illegal moves leave the position unchanged and request a
   corrected move. Only enter opponent moves; the bot records its own moves.

**F8** toggles start/pause globally, including while your game is focused. **F9**
stops and saves the game; **New game** is required after stopping. Buttons provide
the same controls. If another program owns either hotkey, the app reports it;
close that program and relaunch to enable hotkeys. Pausing during a search lets
the search finish, but its move is held until resumed. Stop/reset invalidate
outstanding search results.

Moves use standard UCI coordinates, including castling (`e1g1`, `e1c1`, `e8g8`,
`e8c8`) and promotions (`e7e8q`, `e7e8r`, `e7e8b`, `e7e8n`). En passant uses the
capturing pawn's destination. Standard chess is supported; Chess960 is not used.

## Keyboard delivery and recovery

The app activates only your selected window, waits 400 ms for focus/hotkey
release, then sends one key down/up pair per coordinate character and Enter.
The configured delay applies between characters and before Enter. It checks
the foreground window and process identity before every key. Caps Lock must be
off; release Shift, Ctrl, Alt and Windows keys. Both apps should run at the same
privilege level. The game's input must use the usual Windows keyboard layout
for the letters a–h and digits 1–8.

If focus changes or you pause during a partially typed move, sending halts.
Clear the incomplete move from your game's input field, click **Retry interrupted
input**, confirm that the move was not accepted, then press F8. The full move is
retried. The internal position advances only after Windows accepts the Enter
event. Windows cannot confirm that your game processed it: if the game rejects
or ignores a submitted move, stop and reset both games to avoid divergence.

The app does not read the game screen or send a reset command to your game.
Typing an opponent move into the bot does not type that move into your game.
Pausing permits entering an opponent move, but the bot replies only when resumed.

## Position, evaluation, and PGNs

The board is oriented toward the bot's side. The full FEN can be copied from its
field. The chosen coordinate move, search Elo, and engine search evaluation are
shown. Evaluation is before the move, in pawns from White's perspective; positive
favors White. A mate score is shown as a signed mate distance. Strength-limited
search evaluation is approximate and is not a separate full-strength analysis.

Every game gets a unique file under `%LOCALAPPDATA%\ChessSparring\games`.
Click **Open PGNs** to find it. A PGN is created immediately and atomically
replaced after every accepted move. Checkmate, stalemate, insufficient material,
fivefold/75-move draws, and claimable threefold/50-move draws end games. This app
automatically claims available draws. Reset/stop/close preserve an unfinished
game as result `*` with a termination reason. Per-bot-move comments record the
actual Elo used; the player Elo header records the initial setting. Use these
comments if changing Elo during a game. A disk error pauses the app and is shown
in the status; check it before continuing.

Settings and diagnostic `app.log` are in `%LOCALAPPDATA%\ChessSparring`.
PGNs stay outside the executable and survive rebuilds and moves of the EXE.

## Build from source

Use 64-bit **Windows CPython 3.12+ with Tcl/Tk**, not MSYS2 Python. Run:

```bat
build_exe.bat
```

The script creates/reuses `.venv`, installs `requirements.txt`, downloads the
pinned engine if absent, verifies Tk, runs regression tests, and creates
`dist\ChessSparring.exe` with PyInstaller's `--onefile --windowed` mode. Build
dependencies need Internet on the first build. The official engine, embedded
NNUE, license, exact matching Stockfish source archive, and hash manifest are
included in the executable. One-file startup extracts these into a temporary
directory; allow a few seconds and enough temporary disk space.

To run the source version after installing dependencies:

```bat
.venv\Scripts\python.exe main.py
```

To replace a missing engine and regenerate its recorded hashes:

```bat
.venv\Scripts\python.exe tools\fetch_stockfish.py
```

## Verification

Rules, PGN replay, input validation, pause/stop/reset, focus failure, and
commit-after-Enter regressions:

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

An opt-in packaged integration test launches a separate local chess receiver,
plays a full game through actual Windows keyboard events, enters its opponent
replies through the normal controller, and compares both final positions to a
replayed PGN. It temporarily focuses its own fixture windows; leave the keyboard
alone while it runs. It saves JSON evidence and PGNs in the specified folder.
Run White and Black **sequentially**, as they use the same global hotkeys:

```bat
dist\ChessSparring.exe --verify-package test-output\packaged-white white
dist\ChessSparring.exe --verify-package test-output\packaged-black black
```

Wait for the first pair of fixture windows to close before the second command.
Because this is a windowed EXE, read `verification.json` for the pass/fail result.
This fixture verifies the key contract; your own game's input focus/handling must
still be checked with that game.

The 20-game strength test uses two independent Stockfish processes, one limited
to the chosen Elo and the reference limited to 2000. Ten opening lines are played
in color-reversed pairs, with legal moves checked throughout. It saves all 20
PGNs plus a JSON report with W/D/L, score, relative Elo estimate, a conservative
score interval, engine hash, and options. Ply-capped games stay unfinished and
fail the functional check; they are never treated as draws.

```bat
rem Default: 20 games at 120 seconds + 1 second per move
.venv\Scripts\python.exe strength_test.py

rem Quick 20-game smoke match
.venv\Scripts\python.exe strength_test.py --move-time 0.05
```

The supplied quick-match result was **7 wins, 6 draws, 7 losses (50%)** against
2000-limited Stockfish, with all 20 games completed. See
`test-output/strength/match_20261210_212148.json` and its PGN. This is consistent
with equal strength under the tested settings. It does not establish an absolute
2000 rating. Twenty games have substantial sampling uncertainty, and the quick
50 ms move time differs from the app's default and Stockfish's calibration.

Stockfish describes `UCI_Elo` as an approximate target calibrated at 120s+1s,
anchored to CCRL 40/4. See the
[official UCI documentation](https://official-stockfish.github.io/docs/stockfish-wiki/UCI-&-Commands.html)
and [FAQ](https://official-stockfish.github.io/docs/stockfish-wiki/Stockfish-FAQ.html).
The app always enables `UCI_LimitStrength=true` and sets `UCI_Elo` explicitly.
Default match mode uses the calibration clock; fixed move time is an alternative
for quicker functional testing. Ratings depend on hardware, version, time
control, and opponent pool.

## Project files and licensing

`sparring/app.py`: UI and state controller. `core.py`: chess rules, PGN and UCI.
`windows.py`: window selection, SendInput and global hotkeys. `verify.py`: isolated
keyboard integration fixture. `strength_test.py`: 20-game runner. `tools/`:
engine download. `tests/`: rule and controller regressions.

Original source is GPL-3.0-or-later. Stockfish and python-chess are GPL software.
See `LICENSE`, `THIRD_PARTY_NOTICES.md`, and `engine/Stockfish-COPYING.txt`. When
redistributing, provide this project's source and dependency notices along with
the executable. The matching Stockfish source is already included.
