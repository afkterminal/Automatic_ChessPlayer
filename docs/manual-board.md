# Manual board

## Move the pieces directly on the app's board

Click **Move both sides manually** above the displayed board, or choose **Manual
board — move both sides** in Practice profile. This pauses screen watching and
automatic play. No external game window, typing, calibration or Ollama is needed.

- **Drag and drop** a piece onto its destination, or **click the piece then click
  its destination**. Move both your pieces and the opponent's pieces in turn.
- The label above the board shows **White/Black to move** and whether that is
  your move or the opponent's. Selected pieces show legal destinations.
- Legal moves immediately update the position, PGN, suggestions, opponent review
  and winning ideas. Analysis updates while you continue interacting with the board.
- A **red arrow** shows Stockfish's best move for the side to move, from the
  piece's square to its destination. It follows either board orientation and
  refreshes after each move; old arrows disappear while the new position is analyzed.
- Illegal moves and drops outside the board snap back without changing the game.
  Right-click or press Esc to cancel a selection.
- Castling moves the rook automatically. En passant removes the captured pawn.
  Promotions open a **Queen / Rook / Bishop / Knight** chooser; Cancel keeps the
  original position.
- **Undo last move** corrects either side's last recorded move, updates the PGN,
  restores the side to move and refreshes analysis. It also works after checkmate.

The board follows your selected side's orientation, so playing as Black works as
well. Use **New game** for the initial position or **Sync current game** with a
complete FEN for a game already in progress. These gestures record moves on the
bot's own displayed board; they do not click or move pieces in another application.

