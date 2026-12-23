import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


snake = runpy.run_path(str(Path(__file__).resolve().parents[1] / "Snake.pyw"))


class SnakeTests(unittest.TestCase):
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

    def test_local_high_score(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Admin" / "SnakeGame.High.txt"
            with patch.dict(snake["load_high_score"].__globals__, HIGH_SCORE_FILE=str(path)):
                self.assertEqual(snake["load_high_score"](), 0)
                snake["save_high_score"](12)
                self.assertEqual(snake["load_high_score"](), 12)
