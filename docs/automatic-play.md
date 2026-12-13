# Automatic typing in local games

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

The app reads the game screen only when you explicitly enable a screen-reading mode. It does
not send a reset command to your game.
Typing an opponent move into the bot does not type that move into your game.
Pausing permits entering an opponent move, but the bot replies only when resumed.

