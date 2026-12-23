from tkinter import *
import random
import os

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

# Load the high score from the file
def load_high_score():
    try:
        with open(HIGH_SCORE_FILE, 'r') as file:
            return int(file.read().strip())  # Added strip() for better file handling
    except (OSError, ValueError):  # Handle both file and conversion errors
        return 0

# Save the high score to the file
def save_high_score(score):
    try:
        os.makedirs(os.path.dirname(HIGH_SCORE_FILE), exist_ok=True)
        with open(HIGH_SCORE_FILE, 'w') as file:
            file.write(str(score))
    except IOError:
        print("Warning: Could not save high score to file")

# Snake class
class Snake:
    def __init__(self):
        self.body_size = BODY_PARTS
        self.coordinates = []
        self.squares = []

        for i in range(0, BODY_PARTS):
            self.coordinates.append([0, 0])

        for x, y in self.coordinates:
            square = canvas.create_rectangle(x, y, x + SPACE_SIZE, y + SPACE_SIZE,
                                           fill=SNAKE_COLOR, tag="snake")
            self.squares.append(square)

# Food class
class Food:
    def __init__(self, snake_coordinates):
        self.coordinates = self.generate_food(snake_coordinates)
        if self.coordinates is not None:
            canvas.create_oval(self.coordinates[0], self.coordinates[1],
                              self.coordinates[0] + SPACE_SIZE, self.coordinates[1] + SPACE_SIZE,
                              fill=FOOD_COLOR, tag="food")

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
    global direction, direction_changed, score, high_score, after_id

    after_id = None
    x, y = snake.coordinates[0]

    if direction == "up":
        y -= SPACE_SIZE
    elif direction == "down":
        y += SPACE_SIZE
    elif direction == "left":
        x -= SPACE_SIZE
    elif direction == "right":
        x += SPACE_SIZE

    direction_changed = False

    # Fixed: Using consistent list data type for coordinates
    snake.coordinates.insert(0, [x, y])
    square = canvas.create_rectangle(x, y, x + SPACE_SIZE, y + SPACE_SIZE, fill=SNAKE_COLOR)
    snake.squares.insert(0, square)

    if food.coordinates is not None and x == food.coordinates[0] and y == food.coordinates[1]:
        score += 1
        label.config(text="Score: {}".format(score))
        canvas.delete("food")
        food = Food(snake.coordinates)  # Create new food
        if food.coordinates is None:
            game_win()
            return
    else:
        # If no food eaten, remove the last square of the snake's body
        del snake.coordinates[-1]
        canvas.delete(snake.squares[-1])
        del snake.squares[-1]

    if check_collisions(snake):
        game_over()
    else:
        after_id = window.after(SPEED, next_turn, snake, food)

# Change snake direction
def change_direction(new_direction):
    global direction, direction_changed

    if direction_changed:
        return

    # Ensure the snake cannot turn directly into itself
    if new_direction == 'left' and direction != 'right':
        direction = new_direction
        direction_changed = True
    elif new_direction == 'right' and direction != 'left':
        direction = new_direction
        direction_changed = True
    elif new_direction == 'up' and direction != 'down':
        direction = new_direction
        direction_changed = True
    elif new_direction == 'down' and direction != 'up':
        direction = new_direction
        direction_changed = True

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

# Win screen when the entire board is filled
def game_win():
    global high_score, score, after_id

    if after_id is not None:
        window.after_cancel(after_id)
        after_id = None

    if score > high_score:
        high_score = score
        save_high_score(high_score)

    canvas.delete("all")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2,
                      font=('consolas', 70), text="YOU WIN!", fill="lime", tag="gameover")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2 + 80,
                      font=('consolas', 30), text=f"Final Score: {score}", fill="white", tag="gameover")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2 + 120,
                      font=('consolas', 30), text=f"High Score: {high_score}", fill="white", tag="gameover")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2 + 170,
                      font=('consolas', 20), text="Press R to Restart", fill="yellow", tag="gameover")

# End the game and show score
def game_over():
    global high_score, score, after_id

    if after_id is not None:
        window.after_cancel(after_id)
        after_id = None

    if score > high_score:
        high_score = score
        save_high_score(high_score)

    canvas.delete("all")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2,
                      font=('consolas', 70), text="GAME OVER", fill="red", tag="gameover")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2 + 80,
                      font=('consolas', 30), text=f"Final Score: {score}", fill="white", tag="gameover")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2 + 120,
                      font=('consolas', 30), text=f"High Score: {high_score}", fill="white", tag="gameover")
    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2 + 170,
                      font=('consolas', 20), text="Press R to Restart", fill="yellow", tag="gameover")

# Restart the game
def restart_game(event=None):
    global snake, food, direction, direction_changed, score, after_id
    if after_id is not None:
        window.after_cancel(after_id)
        after_id = None
    score = 0
    direction = 'down'
    direction_changed = False
    label.config(text="Score: 0")
    canvas.delete("all")
    snake = Snake()
    food = Food(snake.coordinates)
    next_turn(snake, food)

def main():
    global window, label, canvas, score, high_score, direction, direction_changed, after_id
    high_score = load_high_score()
    # Set up the main window
    window = Tk()
    window.title("Enhanced Snake Game")
    window.resizable(False, False)

    # Initialize game state
    score = 0
    direction = 'down'
    direction_changed = False
    after_id = None

    # UI Elements
    label = Label(window, text="Score: {}".format(score), font=('consolas', 40))
    label.pack()

    canvas = Canvas(window, bg=BACKGROUND_COLOR, height=GAME_HEIGHT, width=GAME_WIDTH)
    canvas.pack()

    # Center the window on the screen
    window.update()
    window_width = window.winfo_width()
    window_height = window.winfo_height()
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()

    x = int((screen_width / 2) - (window_width / 2))
    y = int((screen_height / 2) - (window_height / 2))

    window.geometry(f"{window_width}x{window_height}+{x}+{y}")

    # Bind keys for game control
    window.bind('<Left>', lambda event: change_direction('left'))
    window.bind('<Right>', lambda event: change_direction('right'))
    window.bind('<Up>', lambda event: change_direction('up'))
    window.bind('<Down>', lambda event: change_direction('down'))
    window.bind('<KeyPress-r>', restart_game)
    window.bind('<KeyPress-R>', restart_game)  # Capital R also works

    # Allow window to receive key events
    window.focus_set()

    restart_game()
    window.mainloop()


if __name__ == "__main__":
    main()
