# Validation evidence

Historical evidence for earlier revisions; current work is recorded in [the maintenance report](../maintenance-report.md).

**Smoke test, not a strength estimate:** the archived 20-game/50 ms run below
does not meet the new default of 40 games at 1 second per move. Its historical
relative Elo values must not be interpreted as a current strength claim.
Run `python strength_test.py` for the default comparison; use
`--games 2 --move-time 0.05` only for a quick smoke run. Incomplete games remain
unfinished in PGN and are excluded from completed-game scores.

The original quick 20-game match used Stockfish 17.1 limited to Elo 2000 on both
sides, 50 ms per move, ten paired openings. Result: 7 wins, 6 draws, 7 losses.
The JSON report records options, engine hash, every result, and uncertainty.
This checks operation under that time control; it cannot certify absolute Elo.

The expanded version passes 26 automated tests covering chess rules/PGN replay,
pause/stop/reset, keyboard commit timing and focus failure, full-strength and
limited live Stockfish searches, vision-response validation, castling/en passant/
underpromotion matching, two-reading consensus, controller gating, and a real
loopback HTTP request against an Ollama-shaped fixture server.

The HTTP fixture does **not** test a vision model's image-recognition accuracy.
No local Ollama server was listening at development time (connection refused on
127.0.0.1:11434). Actual moving/3D-board recognition requires the user's game and
an installed vision model; it remains unverified. The prior foreground keyboard
full-game fixture paused on focus loss. It has not been claimed as passing.

Re-run tests with `python -m unittest discover -s tests -v`. Use
`python -m tools.check_vision` to check Ollama/model readiness and optionally add
`--image path\to\game.png` to test a saved board image locally.
