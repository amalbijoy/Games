from collections import deque
import os
import random
import tempfile
import tkinter as tk

# Game settings (board dimensions divisible by SPACE_SIZE)
GAME_WIDTH = 690
GAME_HEIGHT = 690
SPEED = 120
SPACE_SIZE = 30  # Using the smaller value for better granularity
BODY_PARTS = 3
SNAKE_COLOR = "#00FF00"
FOOD_COLOR = "#FF0000"
BACKGROUND_COLOR = "#000000"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HIGH_SCORE_FILE = os.path.join(BASE_DIR, 'Admin', 'SnakeGame.High.txt')

DIRECTION_VECTORS = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}
OPPOSITE_DIRECTIONS = {
    "up": "down",
    "down": "up",
    "left": "right",
    "right": "left",
}

# Module-level game state (populated by main() when launched interactively)
window = None
label = None
canvas = None
snake = None
food = None
score = 0
high_score = 0
direction = "down"
direction_queue = deque(maxlen=2)
after_id = None
paused = False
game_ended = False


def initial_snake_coordinates(body_parts=BODY_PARTS, start_direction="down"):
    """Return unstacked, in-bounds starting coordinates centered on the board."""
    cols = GAME_WIDTH // SPACE_SIZE
    rows = GAME_HEIGHT // SPACE_SIZE
    step_x, step_y = DIRECTION_VECTORS[start_direction]

    if step_x > 0:
        head_col = max(body_parts - 1, cols // 2)
    elif step_x < 0:
        head_col = min(cols - body_parts, cols // 2)
    else:
        head_col = cols // 2

    if step_y > 0:
        head_row = max(body_parts - 1, rows // 2)
    elif step_y < 0:
        head_row = min(rows - body_parts, rows // 2)
    else:
        head_row = rows // 2

    return [
        [(head_col - step_x * i) * SPACE_SIZE, (head_row - step_y * i) * SPACE_SIZE]
        for i in range(body_parts)
    ]


# Load the high score from the file
def load_high_score():
    try:
        with open(HIGH_SCORE_FILE, 'r', encoding='utf-8') as file:
            return max(0, int(file.read().strip()))
    except (OSError, ValueError):
        return 0


# Save the high score to the file without clobbering higher or unreadable user data
def save_high_score(new_score):
    if type(new_score) is not int or new_score < 0:
        return

    existing_score = 0
    if os.path.exists(HIGH_SCORE_FILE):
        try:
            with open(HIGH_SCORE_FILE, 'r', encoding='utf-8') as file:
                raw = file.read().strip()
        except (OSError, UnicodeDecodeError):
            print("Warning: Could not read existing high score file; leaving it unchanged")
            return
        if raw:
            try:
                existing_score = max(0, int(raw))
            except ValueError:
                print("Warning: Existing high score file is invalid; leaving it unchanged")
                return

    if new_score <= existing_score:
        return

    parent_dir = os.path.dirname(HIGH_SCORE_FILE)
    target_dir = parent_dir or "."
    tmp_path = None
    try:
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            dir=target_dir,
            prefix='.snake_high_',
            delete=False,
        ) as file:
            tmp_path = file.name
            file.write(str(new_score))
        os.replace(tmp_path, HIGH_SCORE_FILE)
        tmp_path = None
    except OSError:
        print("Warning: Could not save high score to file")
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


# Snake class
class Snake:
    def __init__(self, body_size=BODY_PARTS, start_direction="down"):
        self.coordinates = initial_snake_coordinates(body_size, start_direction)
        self.body_size = len(self.coordinates)
        self.squares = []

        if canvas is not None:
            for x, y in self.coordinates:
                square = canvas.create_rectangle(
                    x, y, x + SPACE_SIZE, y + SPACE_SIZE,
                    fill=SNAKE_COLOR, tag="snake",
                )
                self.squares.append(square)


# Food class
class Food:
    def __init__(self, snake_coordinates):
        self.respawn(snake_coordinates)

    def respawn(self, snake_coordinates):
        # Pause and resume keep a reference to this same food object.
        self.coordinates = self.generate_food(snake_coordinates)
        if self.coordinates is not None and canvas is not None:
            canvas.create_oval(
                self.coordinates[0], self.coordinates[1],
                self.coordinates[0] + SPACE_SIZE, self.coordinates[1] + SPACE_SIZE,
                fill=FOOD_COLOR, tag="food",
            )

    def generate_food(self, snake_coordinates):
        occupied = {tuple(coord) for coord in snake_coordinates}
        free_cells = [
            [col * SPACE_SIZE, row * SPACE_SIZE]
            for col in range(GAME_WIDTH // SPACE_SIZE)
            for row in range(GAME_HEIGHT // SPACE_SIZE)
            if (col * SPACE_SIZE, row * SPACE_SIZE) not in occupied
        ]
        if not free_cells:
            return None
        return random.choice(free_cells)


# Game logic for the next move
def next_turn(snake, food):
    global direction, score, after_id

    after_id = None
    if paused or game_ended:
        return

    if direction_queue:
        direction = direction_queue.popleft()

    x, y = snake.coordinates[0]
    step_x, step_y = DIRECTION_VECTORS[direction]
    x += step_x * SPACE_SIZE
    y += step_y * SPACE_SIZE

    will_eat = (
        food.coordinates is not None
        and x == food.coordinates[0]
        and y == food.coordinates[1]
    )

    snake.coordinates.insert(0, [x, y])
    if not will_eat:
        # Remove the tail before checking collisions so chasing the vacated tail is safe
        del snake.coordinates[-1]
        canvas.delete(snake.squares[-1])
        del snake.squares[-1]

    if check_collisions(snake):
        game_over()
        return

    square = canvas.create_rectangle(
        x, y, x + SPACE_SIZE, y + SPACE_SIZE, fill=SNAKE_COLOR, tag="snake"
    )
    snake.squares.insert(0, square)

    if will_eat:
        score += 1
        label.config(text=f"Score: {score}")
        canvas.delete("food")
        food.respawn(snake.coordinates)
        if food.coordinates is None:
            game_win()
            return

    if window is not None:
        after_id = window.after(SPEED, next_turn, snake, food)


# Change snake direction (buffered up to 2 turns to handle fast cornering)
def change_direction(new_direction):
    if paused or game_ended or new_direction not in OPPOSITE_DIRECTIONS:
        return

    last_direction = direction_queue[-1] if direction_queue else direction
    if new_direction == last_direction:
        return
    if new_direction == OPPOSITE_DIRECTIONS[last_direction]:
        return
    if len(direction_queue) < direction_queue.maxlen:
        direction_queue.append(new_direction)


# Pause or resume active gameplay
def toggle_pause(event=None):
    global paused, after_id

    if game_ended or window is None or canvas is None:
        return

    if paused:
        canvas.delete("pause")
        paused = False
        after_id = window.after(SPEED, next_turn, snake, food)
    else:
        if after_id is not None:
            window.after_cancel(after_id)
            after_id = None
        paused = True
        center_x = GAME_WIDTH / 2
        center_y = GAME_HEIGHT / 2
        canvas.create_text(
            center_x, center_y - 20,
            font=('consolas', 56), text="PAUSED", fill="yellow", tag="pause",
        )
        canvas.create_text(
            center_x, center_y + 40,
            font=('consolas', 20), text="Press P to Resume", fill="white", tag="pause",
        )


# Check if the snake collided
def check_collisions(snake):
    x, y = snake.coordinates[0]

    # Check if the snake hits the walls
    if x < 0 or x >= GAME_WIDTH or y < 0 or y >= GAME_HEIGHT:
        return True

    # Check if the snake runs into itself
    for body_part in snake.coordinates[1:]:
        if x == body_part[0] and y == body_part[1]:
            return True

    return False


def _show_end_screen(title, title_color):
    global high_score, after_id, paused, game_ended

    if after_id is not None and window is not None:
        window.after_cancel(after_id)
    after_id = None
    paused = False
    game_ended = True
    direction_queue.clear()

    if score > high_score:
        high_score = score
        save_high_score(high_score)

    center_x = GAME_WIDTH / 2
    center_y = GAME_HEIGHT / 2
    canvas.delete("all")
    canvas.create_text(
        center_x, center_y,
        font=('consolas', 70), text=title, fill=title_color, tag="gameover",
    )
    canvas.create_text(
        center_x, center_y + 80,
        font=('consolas', 30), text=f"Final Score: {score}", fill="white", tag="gameover",
    )
    canvas.create_text(
        center_x, center_y + 120,
        font=('consolas', 30), text=f"High Score: {high_score}", fill="white", tag="gameover",
    )
    canvas.create_text(
        center_x, center_y + 170,
        font=('consolas', 20), text="Press R to Restart", fill="yellow", tag="gameover",
    )


# Win screen when the entire board is filled
def game_win():
    _show_end_screen("YOU WIN!", "lime")


# End the game and show score
def game_over():
    _show_end_screen("GAME OVER", "red")


# Restart the game
def restart_game(event=None):
    global snake, food, direction, score, after_id, paused, game_ended
    if after_id is not None and window is not None:
        window.after_cancel(after_id)
    after_id = None
    score = 0
    direction = "down"
    direction_queue.clear()
    paused = False
    game_ended = False
    label.config(text="Score: 0")
    canvas.delete("all")
    snake = Snake(start_direction=direction)
    food = Food(snake.coordinates)
    if window is not None:
        after_id = window.after(SPEED, next_turn, snake, food)


def on_close():
    global after_id
    if after_id is not None and window is not None:
        window.after_cancel(after_id)
        after_id = None
    if window is not None:
        window.destroy()


def main():
    global window, label, canvas, score, high_score, direction, after_id, paused, game_ended
    high_score = load_high_score()
    # Set up the main window
    window = tk.Tk()
    window.title("Enhanced Snake Game")
    window.resizable(False, False)

    # Initialize game state
    score = 0
    direction = "down"
    direction_queue.clear()
    after_id = None
    paused = False
    game_ended = False

    # UI Elements
    label = tk.Label(window, text=f"Score: {score}", font=('consolas', 40))
    label.pack()

    canvas = tk.Canvas(window, bg=BACKGROUND_COLOR, height=GAME_HEIGHT, width=GAME_WIDTH)
    canvas.pack()

    # Center the window on the screen
    window.update_idletasks()
    window_width = window.winfo_reqwidth()
    window_height = window.winfo_reqheight()
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()

    x = max(0, int((screen_width - window_width) / 2))
    y = max(0, int((screen_height - window_height) / 2))

    window.geometry(f"{window_width}x{window_height}+{x}+{y}")

    # Bind keys for game control (Arrow keys + WASD, P to pause, R to restart)
    for key, dir_name in (
        ('<Left>', 'left'), ('<KeyPress-a>', 'left'), ('<KeyPress-A>', 'left'),
        ('<Right>', 'right'), ('<KeyPress-d>', 'right'), ('<KeyPress-D>', 'right'),
        ('<Up>', 'up'), ('<KeyPress-w>', 'up'), ('<KeyPress-W>', 'up'),
        ('<Down>', 'down'), ('<KeyPress-s>', 'down'), ('<KeyPress-S>', 'down'),
    ):
        window.bind(key, lambda event, d=dir_name: change_direction(d))
    window.bind('<KeyPress-p>', toggle_pause)
    window.bind('<KeyPress-P>', toggle_pause)
    window.bind('<KeyPress-r>', restart_game)
    window.bind('<KeyPress-R>', restart_game)  # Capital R also works
    window.protocol("WM_DELETE_WINDOW", on_close)

    # Allow window to receive key events
    window.focus_set()

    restart_game()
    window.mainloop()


if __name__ == "__main__":
    main()
