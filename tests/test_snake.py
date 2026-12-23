import os
import runpy
import tempfile
import tkinter as tk
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


snake = runpy.run_path(str(Path(__file__).resolve().parents[1] / "Snake.pyw"))
snake_globals = snake["next_turn"].__globals__


class FakeCanvas:
    def __init__(self, width=1, height=1):
        self._width = width
        self._height = height
        self._next_id = 1
        self.items = {}
        self.texts = []

    def winfo_width(self):
        return self._width

    def winfo_height(self):
        return self._height

    def create_rectangle(self, x1, y1, x2, y2, **kwargs):
        item_id = self._next_id
        self._next_id += 1
        self.items[item_id] = {"kind": "rect", "coords": (x1, y1, x2, y2), **kwargs}
        return item_id

    def create_oval(self, x1, y1, x2, y2, **kwargs):
        item_id = self._next_id
        self._next_id += 1
        self.items[item_id] = {"kind": "oval", "coords": (x1, y1, x2, y2), **kwargs}
        return item_id

    def create_text(self, x, y, **kwargs):
        item_id = self._next_id
        self._next_id += 1
        entry = {"kind": "text", "coords": (x, y), **kwargs}
        self.items[item_id] = entry
        self.texts.append(entry)
        return item_id

    def delete(self, target):
        if target == "all":
            self.items.clear()
            self.texts.clear()
        elif isinstance(target, int):
            self.items.pop(target, None)
        else:
            to_remove = [k for k, v in self.items.items() if v.get("tag") == target]
            for key in to_remove:
                self.items.pop(key, None)


class FakeWindow:
    def __init__(self):
        self.scheduled = []
        self.cancelled = []
        self._next_token = 1

    def after(self, delay, func, *args):
        token = f"after-{self._next_token}"
        self._next_token += 1
        self.scheduled.append((token, delay, func, args))
        return token

    def after_cancel(self, token):
        self.cancelled.append(token)


class FakeLabel:
    def __init__(self):
        self.text = ""

    def config(self, **kwargs):
        if "text" in kwargs:
            self.text = kwargs["text"]


class SnakeTests(unittest.TestCase):
    def test_no_wildcard_tkinter_import(self):
        for leaked in ("Tk", "Canvas", "Label", "END", "LEFT", "RIGHT"):
            self.assertNotIn(leaked, snake)
        self.assertIs(snake["tk"], tk)

    def test_initial_snake_is_unstacked_and_in_bounds(self):
        step = snake["SPACE_SIZE"]
        for direction in ("up", "down", "left", "right"):
            coords = snake["initial_snake_coordinates"](snake["BODY_PARTS"], direction)
            self.assertEqual(len(coords), snake["BODY_PARTS"])
            self.assertEqual(len({tuple(c) for c in coords}), len(coords))
            for x, y in coords:
                self.assertEqual(x % step, 0)
                self.assertEqual(y % step, 0)
                self.assertGreaterEqual(x, 0)
                self.assertLess(x, snake["GAME_WIDTH"])
                self.assertGreaterEqual(y, 0)
                self.assertLess(y, snake["GAME_HEIGHT"])

        with patch.dict(snake_globals, GAME_WIDTH=90, GAME_HEIGHT=90):
            small_coords = snake["initial_snake_coordinates"](3, "down")
        self.assertEqual(small_coords, [[30, 60], [30, 30], [30, 0]])

    def test_food_avoids_body_and_handles_a_full_board(self):
        step = snake["SPACE_SIZE"]
        cells = [[x, y] for x in range(0, snake["GAME_WIDTH"], step)
                 for y in range(0, snake["GAME_HEIGHT"], step)]
        generate = snake["Food"].generate_food
        self.assertIsNone(generate(None, cells))
        self.assertEqual(generate(None, cells[:-1]), cells[-1])

    def test_self_and_wall_collisions(self):
        check = snake["check_collisions"]
        for body, collision in [([[30, 0], [0, 0]], False),
                                ([[0, 0], [30, 0], [0, 0]], True),
                                ([[snake["GAME_WIDTH"], 0]], True)]:
            self.assertEqual(check(SimpleNamespace(coordinates=body)), collision)

    def test_direction_queue_allows_fast_turn_and_respects_guards(self):
        queue = deque(maxlen=2)
        with patch.dict(snake_globals, direction="right", direction_queue=queue, paused=False, game_ended=False):
            snake["change_direction"]("left")  # immediate 180° reversal ignored
            self.assertEqual(list(queue), [])
            snake["change_direction"]("right")  # duplicate ignored
            self.assertEqual(list(queue), [])
            snake["change_direction"]("down")
            snake["change_direction"]("down")  # duplicate doesn't waste buffer slot
            snake["change_direction"]("left")  # tight U-turn buffered!
            snake["change_direction"]("up")  # exceeds maxlen 2
            self.assertEqual(list(queue), ["down", "left"])

        with patch.dict(snake_globals, direction="right", direction_queue=deque(maxlen=2), paused=True, game_ended=False):
            snake["change_direction"]("up")
            self.assertEqual(list(snake_globals["direction_queue"]), [])

        with patch.dict(snake_globals, direction="right", direction_queue=deque(maxlen=2), paused=False, game_ended=True):
            snake["change_direction"]("up")
            self.assertEqual(list(snake_globals["direction_queue"]), [])

    def test_next_turn_tags_snake_and_allows_chasing_tail(self):
        fake_canvas = FakeCanvas(width=1, height=1)
        fake_window = FakeWindow()
        fake_label = FakeLabel()
        step = snake["SPACE_SIZE"]
        body = SimpleNamespace(
            coordinates=[[step, 0], [step, step], [0, step], [0, 0]],
            squares=[
                fake_canvas.create_rectangle(x, y, x + step, y + step, fill="#00FF00", tag="snake")
                for x, y in [[step, 0], [step, step], [0, step], [0, 0]]
            ],
        )
        food = SimpleNamespace(coordinates=[step * 5, step * 5])
        queue = deque(["left"], maxlen=2)

        with patch.dict(
            snake_globals,
            canvas=fake_canvas,
            window=fake_window,
            label=fake_label,
            snake=body,
            food=food,
            direction="up",
            direction_queue=queue,
            score=0,
            high_score=0,
            after_id=None,
            paused=False,
            game_ended=False,
        ):
            snake["next_turn"](body, food)
            self.assertFalse(snake_globals["game_ended"])
            self.assertEqual(body.coordinates[0], [0, 0])
            self.assertEqual(snake_globals["direction"], "left")
            self.assertEqual(fake_canvas.items[body.squares[0]].get("tag"), "snake")
            self.assertEqual(len(fake_window.scheduled), 1)

            # Non-tail body collision triggers game over and centers text on board dimensions
            body.coordinates = [
                [step, 0], [step * 2, 0], [step * 2, step], [step, step], [0, step]
            ]
            body.squares = [
                fake_canvas.create_rectangle(x, y, x + step, y + step, fill="#00FF00", tag="snake")
                for x, y in body.coordinates
            ]
            snake["change_direction"]("down")
            snake["next_turn"](body, food)
            self.assertTrue(snake_globals["game_ended"])
            self.assertEqual(fake_canvas.texts[0]["text"], "GAME OVER")
            # Centered using board dimensions, not unmapped winfo_width()==1
            self.assertEqual(
                fake_canvas.texts[0]["coords"],
                (snake["GAME_WIDTH"] / 2, snake["GAME_HEIGHT"] / 2),
            )

    def test_resume_after_eating_uses_the_visible_food(self):
        win = FakeWindow()
        with patch.dict(
            snake_globals, window=win, canvas=FakeCanvas(), label=FakeLabel(),
            direction_queue=deque(maxlen=2), after_id=None,
        ):
            x, y = snake["initial_snake_coordinates"]()[0]
            step = snake["SPACE_SIZE"]
            placements = [[x, y + step], [x, y + 2 * step], [0, 0]]
            with patch.object(snake["Food"], "generate_food", side_effect=placements):
                snake["restart_game"]()
                _, _, tick, args = win.scheduled[-1]
                tick(*args)
                self.assertEqual(snake_globals["score"], 1)
                snake["toggle_pause"]()
                snake["toggle_pause"]()
                _, _, tick, args = win.scheduled[-1]
                tick(*args)
                self.assertEqual(snake_globals["score"], 2)

    def test_pause_toggle_and_win_center_coordinates(self):
        fake_canvas = FakeCanvas(width=1, height=1)
        fake_window = FakeWindow()
        with patch.dict(
            snake_globals,
            canvas=fake_canvas,
            window=fake_window,
            snake=SimpleNamespace(coordinates=[[30, 30]]),
            food=SimpleNamespace(coordinates=[60, 60]),
            score=5,
            high_score=5,
            after_id="after-existing",
            paused=False,
            game_ended=False,
            direction_queue=deque(maxlen=2),
        ):
            snake["toggle_pause"]()
            self.assertTrue(snake_globals["paused"])
            self.assertIn("after-existing", fake_window.cancelled)
            self.assertEqual(fake_canvas.texts[0]["tag"], "pause")
            self.assertEqual(
                fake_canvas.texts[0]["coords"],
                (snake["GAME_WIDTH"] / 2, snake["GAME_HEIGHT"] / 2 - 20),
            )

            snake["toggle_pause"]()
            self.assertFalse(snake_globals["paused"])
            self.assertEqual(len(fake_canvas.items), 0)
            self.assertEqual(len(fake_window.scheduled), 1)

            snake["game_win"]()
            self.assertTrue(snake_globals["game_ended"])
            self.assertEqual(fake_canvas.texts[0]["text"], "YOU WIN!")
            self.assertEqual(
                fake_canvas.texts[0]["coords"],
                (snake["GAME_WIDTH"] / 2, snake["GAME_HEIGHT"] / 2),
            )

    def test_local_high_score_and_safe_persistence(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Admin" / "SnakeGame.High.txt"
            with patch.dict(snake_globals, HIGH_SCORE_FILE=str(path)):
                self.assertEqual(snake["load_high_score"](), 0)
                snake["save_high_score"](12)
                self.assertEqual(snake["load_high_score"](), 12)
                # Lower score must not overwrite an existing higher score
                snake["save_high_score"](5)
                self.assertEqual(snake["load_high_score"](), 12)
                # Negative values load as 0
                path.write_text("-7", encoding="utf-8")
                self.assertEqual(snake["load_high_score"](), 0)
                # Non-numeric user data must never be clobbered
                path.write_text("personal note", encoding="utf-8")
                snake["save_high_score"](99)
                self.assertEqual(path.read_text(encoding="utf-8"), "personal note")

                path.write_bytes(b"\xff")
                snake["save_high_score"](99)
                self.assertEqual(path.read_bytes(), b"\xff")

            # Bare filename (empty dirname) must save cleanly in CWD
            with patch.dict(snake_globals, HIGH_SCORE_FILE="SnakeGame.High.txt"):
                old_cwd = os.getcwd()
                os.chdir(temp)
                try:
                    snake["save_high_score"](7)
                    self.assertEqual(snake["load_high_score"](), 7)
                finally:
                    os.chdir(old_cwd)

    def test_tk_canvas_integration_when_display_available(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("No display available for Tk integration check")
        try:
            root.withdraw()
            cv = tk.Canvas(root, width=snake["GAME_WIDTH"], height=snake["GAME_HEIGHT"])
            lbl = tk.Label(root, text="Score: 0")
            with patch.dict(
                snake_globals,
                window=root,
                canvas=cv,
                label=lbl,
                direction="down",
                direction_queue=deque(maxlen=2),
                score=0,
                high_score=0,
                after_id=None,
                paused=False,
                game_ended=False,
            ):
                snake["restart_game"]()
                if snake_globals["after_id"] is not None:
                    root.after_cancel(snake_globals["after_id"])
                    snake_globals["after_id"] = None
                body = snake_globals["snake"]
                food = snake_globals["food"]
                snake["next_turn"](body, food)
                if snake_globals["after_id"] is not None:
                    root.after_cancel(snake_globals["after_id"])
                    snake_globals["after_id"] = None
                tagged = set(cv.find_withtag("snake"))
                self.assertEqual(tagged, set(body.squares))
                self.assertEqual(len(body.coordinates), snake["BODY_PARTS"])
        finally:
            root.withdraw()
            root.destroy()
