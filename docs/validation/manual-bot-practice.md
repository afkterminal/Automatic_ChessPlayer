# Manual computer-bot practice

Historical evidence for earlier revisions; current work is recorded in [the maintenance report](../maintenance-report.md).

The Chess.com computer-bot profile adds SAN move entry and automatically refreshed
local coaching after each recorded move. Its keyboard and screen-capture paths
are blocked independently of the advice/screen checkboxes. It needs neither an
Ollama server nor a selected browser window.

Tactical ideas describe actual legal moves in Stockfish's candidate principal
variation: captures, checks, mate, promotions, castling, likely replies and static
attacks on the user's pieces. They are explanations of searched lines, not a
promise that the computer opponent will choose those replies or that the user
has a forced win.

Regression coverage includes both-side SAN entry, rejected illegal notation,
mate and reply descriptions, opponent threats versus user plans, no-key/no-capture
profile guards, and analysis refresh after manually recorded moves. No website
access or automated browser interaction is used by this profile.
