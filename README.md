# Two-Player Pygame Chess

A two-player chess game for one computer, built with [pygame-ce](https://pyga.me/).

## Running it

```
pip install pygame-ce
python chess_game.py
```

Click one of your pieces to select it, then click one of the dots to move it. Click **FORFEIT** to give up, and press **Enter** after a game ends to start a new one.

## Files

| File | What it is |
|---|---|
| `chess_game.py` | The class-based version (`Piece`, `Board`, `Assets`, `Renderer`, `Game`). It has castling, en passant and pawn promotion. |
| `additions.py` + `constants.py` | The original version with castling, en passant and promotion. |
| `main.py` | The original basic version. |
| `assets/images/` | Piece images. |

A game ends when a king is captured. The game doesn't stop you from leaving your own king in check, so there's no checkmate.

## Credits

The original game (`main.py`, `additions.py`, `constants.py` and the piece images) comes from an existing two-player Pygame chess tutorial project; I didn't write those files. `chess_game.py` is a rewrite of it using classes.
