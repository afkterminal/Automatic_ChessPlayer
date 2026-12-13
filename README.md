# Chess Sparring for Windows

Engine assistance in rated games against humans is cheating and violates site
rules. This tool is for bot games, local games and analysis.

A local training partner for your own chess game. Python, Tk, python-chess and
Stockfish are packaged into one Windows x64 executable. Stockfish 17.1 is pinned
to the generic x64 build so AVX2 is not required.

SmartScreen or antivirus may warn because this unsigned one-file app uses global hotkeys,
SendInput keyboard injection and screen capture. Verify the checksum before running it;
Windows version information identifies the project but is not a code signature.

## Verify your download

Clone with Git LFS installed (`git lfs install`), or download `starter.exe` from
the GitHub file page or a Release; a clone without LFS gets a small pointer file
instead of the exe. Only future executable versions use LFS; history is unchanged.
GitHub currently includes 10 GiB storage and 10 GiB monthly download bandwidth
on Free/Pro (the old 1 GB/1 GB allowance is outdated). Each roughly 85 MB download
uses bandwidth, and each distinct version uses storage. Consider Release assets
for distribution. See [current LFS billing](https://docs.github.com/en/billing/concepts/product-billing/git-lfs).

Download `starter.exe.sha256` alongside `starter.exe` and run in PowerShell:

```powershell
Get-FileHash starter.exe -Algorithm SHA256
```

Compare the hash with `starter.exe.sha256` (letter case does not matter).
`BUILD_INFO.txt` records the source commit, build date and tool versions for the
committed executable. A checksum detects changed downloads; it does not establish
publisher identity.
CI verifies the committed checksum and smoke-tests both the committed and freshly
built executables separately. Its job summary includes the new build's SHA-256,
and the downloadable artifact includes checksum, build information and provenance.
Use Actions → Build Windows executable → Run workflow → `refresh_exe=true` to
open a refresh PR. GitHub's repository setting must allow Actions to create PRs;
the workflow dispatches validation on that PR branch without pushing to main.

## Rebuild the executable

Analysis uses one managed Stockfish process, up to four CPU threads by default
and 128 MB Hash; both can be changed in the UI. Sparring always uses one thread.
**Beginner** uses Skill Level 0–19 and a configurable depth cap, independently
of the Elo setting; it has no claimed Elo. Full-strength and Beginner are exclusive.

The committed `starter.exe` may lag behind `main`; check its source commit in
`BUILD_INFO.txt`. On Windows, run `build_exe.bat` with Python 3.12–3.14 installed.
It tests the source and creates `dist/starter.exe` as one file, plus checksum and
build information. To update the committed download, copy all three files from
`dist` to the repo root together. Keep the root executable committed.

## Move the pieces directly on the app's board

Click **Move both sides manually** above the displayed board, or choose **Manual
board — move both sides** in Practice profile. This pauses screen watching and
automatic play. No external game window, typing, calibration or Ollama is needed.

- **Drag and drop** a piece onto its destination, or **click the piece then click
  its destination**. Move both your pieces and the opponent's pieces in turn.
- The label above the board shows **White/Black to move** and whether that is
  your move or the opponent's. Selected pieces show legal destinations.
- Legal moves immediately update the position, PGN, suggestions, opponent review
  and winning ideas. Analysis updates while you continue interacting with the board.
- A **red arrow** shows Stockfish's best move for the side to move, from the
  piece's square to its destination. It follows either board orientation and
  refreshes after each move; old arrows disappear while the new position is analyzed.
- Illegal moves and drops outside the board snap back without changing the game.
  Right-click or press Esc to cancel a selection.
- Castling moves the rook automatically. En passant removes the captured pawn.
  Promotions open a **Queen / Rook / Bishop / Knight** chooser; Cancel keeps the
  original position.
- **Undo last move** corrects either side's last recorded move, updates the PGN,
  restores the side to move and refreshes analysis. It also works after checkmate.

The board follows your selected side's orientation, so playing as Black works as
well. Use **New game** for the initial position or **Sync current game** with a
complete FEN for a game already in progress. These gestures record moves on the
bot's own displayed board; they do not click or move pieces in another application.

## Automatic live board watching — no move typing

Select your **Your game window**, then click **Start live view**. This switches
out of manual-entry mode and opens calibration if needed. Completing calibration
starts watching automatically. The app mirrors both sides' detected moves; on
your turn a red arrow suggests your best reply. Make your move in the actual
game, and the app detects it too. Temporary covered/unclear frames hide the arrow
and keep retrying without changing the tracked game. Keep both boards visible
side by side. F8 pauses/resumes watching.

Choose **Chess.com computer bots — live screen** for the automatic, read-only 2D
watcher. It captures the selected visible board, recognizes both players' moves,
and refreshes move suggestions, bot-move review and winning ideas automatically.
You make the moves yourself. This reader uses calibrated piece templates, not
Ollama, browser DOM access, account credentials, or a remote API.

1. Open your computer-bot game with **flat 2D pieces**, at the initial position.
   If playing Black, calibrate before starting the bot so White has not moved yet.
   Avoid 3D/rotating boards, arrows, popups and animations during calibration.
2. Open `starter.exe`, choose your side, then
   select the browser window from **Your game window**.
3. Click **Start live view**. Choose White or Black at the
   bottom to match the actual displayed board. Verify the starting position,
   then drag around the exact 8×8 board in the snapshot. Exclude outer margins.
   All 12 piece types and empty squares must be recognized unambiguously before
   calibration succeeds. The previous PGN is preserved and a new tracked game begins.
4. Watching starts after calibration. Keep the board visible and play against the computer
   bot. The app observes both your moves and its replies without typed input.
   Place the analysis window beside the board or on another monitor. The browser
   need not have focus, but the board must not be covered by another window.
5. **Live analysis** refreshes after stable matching readings and legal-position
   validation. You still choose/click moves on the bot board yourself. **F8**
   pauses/resumes watching and **F9** stops it. The profile cannot send keys.

Calibrate again after a window resize, browser zoom, board flip, theme change or
layout change. Moving the window without resizing is supported. Templates and
calibration screenshots stay in memory and are not uploaded or saved. Recalibrate
on each app launch or when selecting a different browser window. Saved profile
settings do not automatically start capture.

The watcher samples the board in a worker, with a 250 ms minimum polling interval;
actual speed depends on board size and CPU. It requires fresh matching readings
over at least half a second, then a unique legal sequence of one or two moves.
Animations/unclear tiles are allowed to settle. Persistent uncertainty, occlusion,
or a changed board size hides suggestions while watching continues. Clear the
obstruction or recalibrate the changed board. If several moves were missed, use
**Sync current game** with a verified FEN; the learned piece templates can be reused
while the theme and geometry stay unchanged. Uncertain readings and ambiguous
move sequences are rejected.

Tests cover generated board frames, both orientations, captures, highlights,
castling, promotions, resize/overlay rejection and the automatic image-to-move
controller. Your actual Chess.com theme/browser layout still needs calibration
and a supervised first game. This does not establish compatibility with every
piece theme. Use the manual profile if calibration fails. Chess.com's separate
[automated-access terms](https://www.chess.com/legal/user-agreement) remain relevant
to automatic screen reading; bot-game engine-assistance rules are a separate issue.

## Chess.com computer-bot practice: manual suggestions

For the computer-bot matches you requested, choose **Chess.com computer bots —
manual** in **Practice profile**. This profile provides local analysis of positions
and moves you enter. It does not connect to Chess.com, read its screen, or send
keyboard input. Ollama and a selected game window are not needed.

1. Open a computer-bot match on Chess.com yourself. In `starter.exe`, choose your
   side and **New game**, or use **Sync current game** to paste a complete FEN.
2. Read the **Live analysis** tab. On your turn it shows a move such as **Nf3:
   g1 → f3**, its evaluation and candidate continuations. Play it manually on the
   bot board. **Copy best input** copies SAN notation in this profile.
3. Record your played move and the bot's response in order using the entry on
   **Live analysis**. Standard notation (`e4`, `Nf3`, `O-O`, `exd5`, `e8=Q`) and
   coordinates (`e2e4`) are accepted. Illegal or ambiguous moves are rejected.
4. Each recorded move automatically refreshes the analysis, even without F8.
   **Winning ideas / threats** describes checks, captures, promotions or castling
   in the best line, the expected response and attacked pieces to watch. When the
   bot is to move, its best expected action and a possible defense are shown.
5. The opponent review compares the bot's latest recorded move with an engine
   alternative and estimates the evaluation lost. Suggestions and move-quality
   estimates depend on search time; an engine line is not a guarantee of winning.

This is live analysis of the **manually updated tracked position**. It does not
automatically observe the bot's actions. Enter each move or update the FEN to keep
it synchronized. The separate local-game profile retains the experimental vision
features described below.

Chess.com's [Fair Play Policy](https://www.chess.com/legal/fair-play) exempts games
against its computer bots. Its separate [User Agreement](https://www.chess.com/legal/user-agreement)
addresses automated access and AI-related use; this profile uses manually supplied
positions and provides suggestions for you to play yourself.

## Live coaching: see the game, suggest inputs, review the opponent

The app now starts in **Advice only** mode. It watches the selected game window,
tracks both players' moves, and shows the best coordinate input to enter yourself.
It does not type while Advice only is enabled. Automatic sparring remains available
by unchecking that option.

1. Start Ollama with an installed vision model (default `gemma3:4b`). Select your
   game's window and choose **your side** in the main window.
2. For a fresh game, use **New game**. For a game already in progress, use **Sync
   current game**: paste its complete FEN, or click **Read current board from
   screen** to obtain two matching visual readings. The latter appends the turn,
   castling rights, en-passant target and move counters you supply in the dialog.
   Verify/correct the full FEN and confirm it before applying. These history
   fields cannot be recovered from a board image. Sync starts a new PGN with
   `SetUp`/`FEN` headers; it preserves the previous log and does not invent earlier
   moves or repetition history.
3. Configure **Vision settings / board crop**, then enable **Watch game from
   screen (local Ollama)** and press F8. Keep the game foreground and the board
   visible. Both your moves and the opponent's moves are checked against legal
   successors and require two fresh matching readings. Coaching can recover a
   unique pair of consecutive moves between readings; if more moves pass or
   several sequences fit the board, pause and synchronize again.
4. On **Live analysis**, your turn shows `e2e4 + Enter`-style input, SAN, evaluation,
   up to three candidate moves and six-ply continuations. **Copy best input**
   copies coordinates only, for you to paste and submit. When it is the opponent's
   turn, the panel shows their expected best move and copying your input is blocked.
5. After an observed opponent move, the panel compares it with a full-strength
   Stockfish search, shows the preferred alternative and estimated evaluation
   loss from the opponent's perspective. The review is also added to that move's
   PGN comment. Mate scores are displayed as mate evaluations instead of an
   artificial centipawn loss.

Coaching always uses full-strength Stockfish, independently of the sparring Elo.
Think time controls the current-position search; reviewing an opponent move adds
two searches at half that time each. All searches run in background threads.
**Analyze now** can analyze the tracked/imported position while paused, without
a game window or Ollama. In screen mode, automatic analysis waits for visual
confirmation. Manual observed-move entry supports either side in Advice only
mode. No prior opponent move can be reviewed immediately after a midgame sync;
reviews begin with the next observed opponent move.

Move-quality labels are informal: estimated loss up to 0.20 pawns is close to
best, up to 0.60 is an inaccuracy, up to 1.20 a mistake, and larger losses a large
mistake. Short searches can disagree; these are estimates, not certified grades.

## Automatic sparring mode

Launch the included `starter.exe` in the repository root, or `dist/starter.exe` after building from source. Manual opponent entry needs no Python
installation, engine download, or network connection. Optional screen reading
uses a separately installed local Ollama server and vision model (see below).

1. Open your game and reset it to the standard initial chess position. Its move
   input must accept ordinary keyboard events such as `e2e4` followed by Enter.
   Focus the input field in your game once so that it remembers keyboard focus.
2. Select **White** or **Black**, then click **New game**. The setting selects the
   bot's side. New game resets this app; reset your game separately.
3. Uncheck **Advice only** to let the bot type its moves. Select your game's exact
   window from the dropdown. **Refresh** updates the list.
4. Set Elo (1320–3190, default 2000), key delay (10–2000 ms, default 80), and
   thinking time (0.05–10 seconds per move, default 1). Settings are remembered.
5. Press **F8** to start. When the bot is White it plays first. When it is Black,
   enter White's first move in the app's opponent-move box and press Enter.
6. After each opponent move in your game, enter that move in the bot's window.
   For example `e7e5`. Illegal moves leave the position unchanged and request a
   corrected move. Only enter opponent moves; the bot records its own moves.

Enable **Full-strength Stockfish** to remove the Elo limit. It sets
`UCI_LimitStrength=false` and `Skill Level=20`; the Elo field is then ignored by
Stockfish. The bot chooses its best move found within the configured thinking
time, with one engine thread. Uncheck it to return to the adjustable training
strength. The checkbox applies to the next search. Full-strength games omit a
claimed numeric bot Elo; per-move PGN comments record the actual mode.

## Automatic screen reading with local Ollama

This mode sends images of your selected game's visible client area to a **local**
Ollama vision model. It can attempt to read moving, rotating, or 3D boards without
fixed square templates. Its accuracy depends on your game's camera, visible
coordinates, piece graphics, occlusion, and model; arbitrary 3D recognition is
not guaranteed. It has not yet been validated against your game's actual board.

1. Install [Ollama for Windows](https://ollama.com/download/windows) and start its
   app/server. Run `setup_vision.bat`, or run `ollama pull gemma3:4b` yourself.
   This separate model download is approximately 3.4 GB and is not embedded in
   the EXE. Hardware and model size affect inference speed; CPU inference can be
   slow. You can select another installed image-capable model in the app.
2. Reset both games to their initial position and select the correct bot side
   and game window as usual. Full-strength mode is optional.
3. Open **Vision settings / board crop**. The default URL is
   `http://127.0.0.1:11434`, model `gemma3:4b`, interval 2 seconds. Only loopback
   HTTP endpoints are accepted. Proxies and HTTP redirects are disabled.
4. Optionally select the board in a preview of your game's window. Include the
   entire board and its coordinate labels, allowing room for camera movement.
   The crop is relative to the client area, so it follows window moves/resizes.
   Use the whole game window if the board moves outside a small crop.
5. Choose **Auto (visible coordinate labels)** for a rotating camera. The model
   must be able to determine actual a–h/1–8 coordinates from the image; if labels
   are absent, Auto is intentionally asked to report uncertainty. Use White or
   Black at bottom only with a camera that stays in that orientation.
6. Enable **Watch game from screen (local Ollama)** and press **F8**.
   Keep the game foreground, fully visible, and unobscured. The app verifies the
   initial screen before allowing automatic moves or live coaching. Manual entry
   remains available as a fallback.

Ollama reports an explicit eight-by-eight piece grid, converted locally to a
piece-placement FEN. It does not choose a move. The app checks
the result against the tracked board and legal successors (both sides in Advice
only mode, the opponent only in automatic mode). Two
separate captures/inferences must agree before a move is accepted. Castling,
en passant, and underpromotions are matched through the complete board layout.
Turn, castling rights, and move counters remain tracked by python-chess. Three
invalid/uncertain readings without a confirmed position pause the app. Stop,
pause, reset, or a changed board invalidate outstanding readings. Inference
runs in a worker thread, so hotkeys and controls remain responsive.

These checks reduce errors; they cannot rule out a model repeatedly hallucinating
a legal successor. Start with supervised games. If the camera cannot show all
pieces clearly, reset/synchronize and use manual entry. A wrong screen position
is never accepted merely because the model called it confident. A game reset or
multiple untracked moves must be resynchronized rather than inferred.

**Current recognition limitation:** the installed `gemma3:4b` model failed the
generated 2D board recognition checks during development. Its malformed or
impossible layouts were rejected, and its other output did not reliably identify
the moved pawns. Local inference also took tens of seconds on this machine.
Automatic screen tracking should be treated as experimental, including for 3D
boards. Verify the position and use FEN/manual observed-move entry for dependable
coaching. Installing a model establishes availability, not recognition accuracy.

Only the selected game client/crop is captured, while it is foreground. Images
stay in memory and are sent to your local Ollama endpoint; screenshots are not
written to PGNs or logs. Model/crop settings persist, but screen capture starts
disabled on each app launch. PGNs identify moves detected through Ollama. The
EXE includes Pillow for capture/preview; Ollama and its model are separate runtime
requirements for screen mode. Manual mode still works without them.

Ollama's [vision API](https://docs.ollama.com/capabilities/vision) accepts images,
and its [structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
support JSON schemas. The default [Gemma 3 4B model](https://ollama.com/library/gemma3:4b)
is image-capable; its smaller text-only variants are unsuitable.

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

The app reads the game screen only when you enable Ollama screen mode. It does
not send a reset command to your game.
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

Use 64-bit **Windows CPython 3.12–3.14 with Tcl/Tk** on PATH, not MSYS2 Python. Run:

```bat
build_exe.bat
```

If an older EXE is still running, `build_exe.bat dist\vision` builds the new
version into a separate directory without replacing the running file.

The script creates/reuses `.venv`, installs `requirements.txt`, downloads the
pinned engine if absent, verifies Tk, runs regression tests, and creates
`dist\starter.exe` with PyInstaller's `--onefile --windowed` mode. Build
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
dist\starter.exe --verify-package test-output\packaged-white white
dist\starter.exe --verify-package test-output\packaged-black black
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
`validation/match_20261210_212148.json` and its PGN. This is consistent
with equal strength under the tested settings. It does not establish an absolute
2000 rating. Twenty games have substantial sampling uncertainty, and the quick
50 ms move time differs from the app's default and Stockfish's calibration.

Stockfish describes `UCI_Elo` as an approximate target calibrated at 120s+1s,
anchored to CCRL 40/4. See the
[official UCI documentation](https://official-stockfish.github.io/docs/stockfish-wiki/UCI-&-Commands.html)
and [FAQ](https://official-stockfish.github.io/docs/stockfish-wiki/Stockfish-FAQ.html).
In Elo mode the app enables `UCI_LimitStrength=true` and sets `UCI_Elo` explicitly.
Default match mode uses the calibration clock; fixed move time is an alternative
for quicker functional testing. Ratings depend on hardware, version, time
control, and opponent pool.

## Project files and licensing

`sparring/app.py`: UI and state controller. `core.py`: chess rules, PGN and UCI.
`windows.py`: window selection, SendInput and global hotkeys. `vision.py`:
Ollama protocol, placement validation, legal successor matching, and consensus.
`capture.py`: selected-window capture. `vision_ui.py`: crop/configuration and
nonblocking screen-reading controller. `verify.py`: isolated keyboard fixture.
`analysis.py`: full-strength candidate searches, FEN validation and opponent
review. `analysis_ui.py`: coaching controls and current-game synchronization.
`strength_test.py`: 20-game runner. `tests/`: rules, controller, live engine, and
local HTTP protocol regressions. The HTTP test uses a fixture response; it does
not measure a real vision model's accuracy.

This repository stores source, licenses, engine download URLs/hash manifest,
and validation PGNs. Large engine binaries and model files are not tracked.
`build_exe.bat` fetches the pinned official engine and matching source before
bundling them. GitHub Actions builds a Windows EXE artifact on pushes to `main`.

Original source is GPL-3.0-or-later. Stockfish and python-chess are GPL software.
See `LICENSE`, `THIRD_PARTY_NOTICES.md`, and `engine/Stockfish-COPYING.txt`. When
redistributing, provide this project's source and dependency notices along with
the executable. The matching Stockfish source is already included.
