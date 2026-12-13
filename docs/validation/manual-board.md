# Direct board manipulation

Historical evidence for earlier revisions; current work is recorded in [the maintenance report](../maintenance-report.md).

Manual-board mode supports click-to-move and dragging pieces for both sides in
legal turn order. It pauses screen watching and automatic play, routes recorded
moves through the same python-chess/PGN validation as text input, and refreshes
full-strength analysis after each move. White and Black board orientations share
the same coordinate mapping for drawing and gestures.

Ten interaction regressions cover both-side click entry, drags without external
input, invalid/outside drops without PGN changes, Black orientation, underpromotion
and cancellation, castling, en passant, undo/PGN replay, undo after checkmate, and
stale gestures after position changes or resets to an identical FEN.

Undo removes the corrected move from the PGN's main line, resets the result for
a reopened game, and discards outdated analysis. These are in-app controls, not
automated moves in another game window.

The complete build passed 64 automated tests. A desktop visual inspection was
attempted, but its target window became unavailable before it could complete;
that inspection is not counted as passing. The gesture tests operate on native
Tk widgets and verify internal positions, PGNs and analysis requests.
