# Validation evidence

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
