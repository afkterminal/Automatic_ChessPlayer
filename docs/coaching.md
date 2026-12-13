# Coaching and game records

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

The app starts in **Advice only** mode, with screen capture off. When explicitly enabled it watches the selected game window,
tracks both players' moves, and shows the best coordinate input to enter yourself.
It does not type while Advice only is enabled. Automatic sparring remains available
by unchecking that option and confirming automatic typing for this session.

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

Move-quality labels use modeled winning-chance loss, with thresholds of 2, 6 and 12 percentage points. The pinned python-chess sf16.1 WDL model is an approximation, not an exact Stockfish 17.1 calibration. Mate lines are reviewed separately. Threat warnings use legal least-valuable-attacker exchanges; they are material heuristics, not tactical proofs.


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

