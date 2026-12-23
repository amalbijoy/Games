import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import TetriX as game


class GameTests(unittest.TestCase):
    def setUp(self):
        clock = patch.object(game.pygame.time, "get_ticks", return_value=100)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        with patch.object(game, "SOUND_AVAILABLE", False), \
                patch.object(game.TetrisGame, "load_high_scores", return_value=[]):
            self.board = game.TetrisGame()
        self.board.state = game.GameState.PLAYING

    def press(self, key):
        event = game.pygame.event.Event(game.pygame.KEYDOWN, key=key)
        with patch.object(game.pygame.event, "get", return_value=[event]):
            self.assertTrue(self.board.handle_events())

    def test_pause_freezes_statistics_and_gravity(self):
        board = self.board
        self.now.return_value = 400
        self.press(game.pygame.K_p)
        self.now.return_value = 10400
        self.assertEqual(board.calculate_performance_metrics()[2], 0.3)
        self.press(game.pygame.K_p)
        board.update()
        self.assertEqual(board.current_piece.y, 0)
        self.now.return_value += 201
        board.update()
        self.assertEqual(board.current_piece.y, 1)
        self.assertAlmostEqual(board.calculate_performance_metrics()[2], 0.501)

    def test_blocked_hold_records_one_score_and_freezes_time(self):
        board = self.board
        board.hold_piece = game.Tetrimino("O")
        board.grid[0][board.hold_piece.x] = 1
        self.now.return_value = 2100
        with patch.object(board, "save_high_score") as save:
            board.hold_current_piece()
            self.assertEqual(board.state, game.GameState.GAME_OVER)
            self.now.return_value += 5000
            board.check_spawn()
            self.assertEqual(board.calculate_performance_metrics()[2], 2)
            save.assert_called_once_with()

    def test_normal_spawn_and_restart(self):
        board = self.board
        board.grid[0] = [1] * game.GRID_WIDTH
        with patch.object(board, "save_high_score") as save:
            board.spawn_next_piece()
            save.assert_called_once_with()
        board.level = 9
        board.drop_speed = 100
        board.particles = [object()]
        board.flash_effect = 3
        self.now.return_value = 9000
        self.press(game.pygame.K_r)
        self.assertEqual(board.state, game.GameState.PLAYING)
        self.assertEqual(board.drop_time, 9000)
        self.assertEqual(board.drop_speed, 500)
        self.assertEqual(board.particles, [])
        self.assertEqual(board.flash_effect, 0)
        self.assertIsNone(board.game_over_time)

    def test_large_combo_renders(self):
        self.board.combo = 100
        self.board.draw_side_panel()

    def test_optional_audio_dependency(self):
        with patch.object(game, "SOUND_AVAILABLE", True), patch.object(game, "np", None):
            self.assertFalse(game.SoundManager().sfx_enabled)
