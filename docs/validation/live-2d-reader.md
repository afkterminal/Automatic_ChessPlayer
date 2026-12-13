# Automatic calibrated 2D board reader

Historical evidence for earlier revisions; current work is recorded in [the maintenance report](../maintenance-report.md).

The live-screen computer-bot profile recognizes board images locally using
starting-position sprite templates. No model/server is used by this path, and
no keyboard input is emitted. Captures require the selected board region to be
visible according to native window hit tests; browser focus is not required.

53 automated tests passed before packaging. New coverage includes 50 successive
rendered game positions with captures/highlights, White/Black board orientations,
castled positions and promotions, resized and obscured frames, visible background
window capture, occlusion rejection before capture, no-key enforcement, calibration
requirements, and automatic recognition/commit of a two-ply image transition that
requests analysis without any manually entered moves.

The fixtures use generated 2D piece graphics. This is evidence for the calibrated
reader and controller, not a claim that the user's actual browser/theme has been
tested. Calibration requires a flat, square board and a known initial position.
The reader rejects ambiguous tiles rather than inventing moves. It cannot handle
arbitrary 3D cameras, unknown themes without calibration, or multiple untracked
plies beyond a unique legal two-move transition.

The earlier Ollama failures remain recorded separately. They do not describe this
new deterministic reader. The packaged runtime check also verifies calibration
and recognition of the bundled labeled 2D board fixture.

An additional controller regression verifies that an observed board change hides
the old recommendation and blocks copying it until the new position is confirmed.
