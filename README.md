# Games

Two desktop games written in Python. Each runs independently from the repository root.

| Game | Start | Dependencies |
| --- | --- | --- |
| [TetriX](TetriX.py) | `python3 TetriX.py` | Pygame and optional NumPy audio |
| [Snake](Snake.pyw) | `python3 Snake.pyw` | Tkinter |

## Snake

Use the arrow keys or **WASD** to collect food and avoid the walls and your own tail. Fill the board to win. Press **P** to pause or resume and **R** to restart. The game saves your best score locally in `Admin/SnakeGame.High.txt`.

On Linux Mint and Ubuntu, install Tkinter with `sudo apt install python3-tk` if your Python installation does not include it.

## TetriX

> A Tetris-inspired desktop game built with Python and Pygame, focused on game-loop design, piece generation, input handling, persistence, and visual/audio effects.

### Current implementation

The game currently includes:

- Seven-piece bag randomization
- Piece movement and rotation with wall kicks
- Soft drop and hard drop
- Hold piece
- Ghost-piece preview
- Next-piece preview
- Line-clear scoring and progressive levels
- Combo scoring
- Pause and game-over states
- Persistent top-10 high scores in `tetris_scores.json`
- Real-time pieces-per-second (PPS) and lines-per-second (LPS) statistics
- Particle effects, flashes, glow effects, screen shake, and animated line clears
- Procedurally generated sound effects

### Installation

Install Pygame to play. NumPy enables the generated sound effects and is optional.

```bash
python -m pip install pygame numpy
```

Python 3.8+ is recommended.

### Run

```bash
python TetriX.py
```

### Controls

| Key | Action |
|---|---|
| ← / → | Move piece |
| ↓ | Soft drop |
| ↑ | Rotate |
| Space | Hard drop |
| C | Hold piece |
| P | Pause / resume |
| R | Restart after game over |
| Q | Quit after game over |

### Game mechanics

#### Scoring

The current scoring values are:

- Single: `100 × level`
- Double: `300 × level`
- Triple: `500 × level`
- Four-line clear: `800 × level`
- Combo bonus: `50 × combo × level`
- Hard-drop bonus: `2 points` per dropped cell

Levels increase every 10 cleared lines, with faster falling speed at higher levels.

#### Seven-piece bag

Each bag contains one I, O, T, S, Z, J, and L piece. The bag is shuffled before pieces are consumed, reducing long runs without a given piece.

### Technical structure

The main implementation is centered around:

- `TetrisGame` — game state, event handling, rendering, scoring, and loop management
- `Tetrimino` — piece state, movement, rotation, and collision behavior
- `SoundManager` — procedural audio
- `Particle` — visual effects

TetriX keeps its gameplay and rendering code in `TetriX.py`.

### Persistence

The game records a score once when a new or held piece cannot spawn. It keeps the ten highest scores in `tetris_scores.json` next to `TetriX.py`. Time spent paused or on the game-over screen is excluded from performance statistics.

## Development

Run `python -m unittest discover -s tests -v` for the same checks used in CI. The tests use SDL's dummy video and audio drivers.

### Platform notes

This is a desktop game prototype and learning project. Performance and behavior can vary by operating system, Pygame version, audio backend, and hardware.

## License

See [LICENSE](LICENSE).
