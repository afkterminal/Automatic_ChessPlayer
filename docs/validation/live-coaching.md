# Live coaching validation

Historical evidence for earlier revisions; current work is recorded in [the maintenance report](../maintenance-report.md).

The coaching update passes 38 automated tests. New coverage includes complete
FEN validation, correct centipawn-loss perspective for Black, mate-aware review,
legal MultiPV candidates from real Stockfish, retained opponent review after a
following user move, no-key guards in advice mode, unique two-ply visual matching,
stale-analysis rejection, and PGN synchronization from a midgame FEN.

Ollama 0.40.21 was already installed locally but not running. Its server was
started on 127.0.0.1:11434 and gemma3:4b was downloaded (3,350,272,403 bytes).
The server advertises vision support and passes the readiness check.

Real-model accuracy checks used a generated, labeled 2D chessboard after e4 c5,
without capturing any user screen. Gemma 3 4B returned malformed FEN, an impossible
piece grid, and an incorrect pawn description. Invalid board outputs were
rejected. Availability of the model is confirmed; accurate board recognition is
not. No actual 3D game has been validated. A larger preinstalled model was briefly
tested but unloaded because available memory was limited; it is not a dependency.

Full-strength Stockfish coaching is independently usable with verified FEN and
manual move entry. UI and documentation explicitly distinguish this from the
experimental screen reader. Do not interpret fixture HTTP tests or the runtime
smoke check as proof of visual recognition accuracy.
