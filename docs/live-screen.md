# Calibrated live 2D screen viewing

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

