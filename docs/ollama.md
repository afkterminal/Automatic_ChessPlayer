# Experimental local Ollama vision

**Experimental:** gemma3:4b failed recognition checks. It is retained for experimentation; use manual entry or calibrated 2D reading for supported workflows. No cloud inference is used.

## Experimental screen reading with local Ollama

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

