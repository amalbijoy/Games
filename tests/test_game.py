import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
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

    def test_import_does_not_initialize_pygame(self):
        repo_root = Path(__file__).resolve().parents[1]
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import pygame, TetriX; "
                "assert not pygame.get_init(); "
                "assert not pygame.mixer.get_init(); "
                "assert TetriX.SOUND_AVAILABLE is None",
            ],
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr or result.stdout)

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

    def test_hold_does_not_count_toward_total_pieces_and_lock_does(self):
        board = self.board
        self.assertEqual(board.total_pieces, 0)
        board.hold_current_piece()
        self.assertEqual(board.total_pieces, 0)
        board.lock_piece()
        self.assertEqual(board.total_pieces, 1)
        self.assertEqual(sum(board.stats.values()), 1)
        board.hold_current_piece()
        self.assertEqual(board.total_pieces, 1)

    def test_hard_drop_does_not_spam_move_sound(self):
        board = self.board
        board.current_piece = game.Tetrimino("O")
        board.current_piece.y = 0
        expected_distance = game.GRID_HEIGHT - len(board.current_piece.shape)
        with patch.object(board.sound_manager, "play_sound") as play:
            board.hard_drop()
        played = [call.args[0] for call in play.call_args_list]
        self.assertNotIn("move", played)
        self.assertEqual(played.count("drop"), 1)
        self.assertEqual(board.score, expected_distance * 2)

    def test_action_guards_when_not_playing(self):
        board = self.board
        piece = game.Tetrimino("T")
        board.current_piece = piece
        for state in (game.GameState.PAUSED, game.GameState.GAME_OVER):
            board.state = state
            board.hard_drop()
            board.hold_current_piece()
            board.lock_piece()
            self.assertIs(board.current_piece, piece)
            self.assertEqual(board.total_pieces, 0)
            self.assertEqual(board.score, 0)

    def test_wall_kicks_and_rotation_state(self):
        board = self.board
        # Vertical I piece hugging the right wall should kick left and advance rotation_state
        piece = game.Tetrimino("I")
        piece.shape = piece.rotate()
        piece.rotation_state = 1
        piece.x = game.GRID_WIDTH - 1
        piece.y = 5
        board.current_piece = piece
        with patch.object(board.sound_manager, "play_sound") as play:
            self.assertTrue(board.move_piece(0, 0, rotate=True))
        self.assertEqual(piece.x, game.GRID_WIDTH - 4)
        self.assertEqual(piece.y, 5)
        self.assertEqual(piece.rotation_state, 2)
        play.assert_called_once_with("rotate")

        # Horizontal I piece at y=0 blocked below must not kick above the top edge
        piece = game.Tetrimino("I")
        piece.x = 3
        piece.y = 0
        for x in range(game.GRID_WIDTH):
            board.grid[1][x] = 1
        board.current_piece = piece
        with patch.object(board.sound_manager, "play_sound") as play:
            self.assertFalse(board.move_piece(0, 0, rotate=True))
        self.assertEqual(piece.rotation_state, 0)
        self.assertEqual((piece.x, piece.y), (3, 0))
        play.assert_not_called()

    def test_multiple_lines_clear_without_removing_surviving_blocks(self):
        board = self.board
        bottom = game.GRID_HEIGHT - 1
        for rows in [(bottom - 1, bottom), (bottom - 2, bottom), tuple(range(bottom - 3, bottom + 1))]:
            with self.subTest(rows=rows):
                board.grid = [[0] * game.GRID_WIDTH for _ in range(game.GRID_HEIGHT)]
                board.locked_positions = {}
                for y in rows:
                    for x in range(game.GRID_WIDTH):
                        board.grid[y][x] = 1
                        board.locked_positions[(x, y)] = 1
                survivor = min(rows) - 1
                board.grid[survivor][0] = 6
                board.locked_positions[(0, survivor)] = 6
                self.assertEqual(board.clear_lines(), len(rows))
                expected = {(0, survivor + len(rows)): 6}
                self.assertEqual(board.locked_positions, expected)
                self.assertEqual(len(board.grid), game.GRID_HEIGHT)
                occupied = {(x, y): v for y, row in enumerate(board.grid)
                            for x, v in enumerate(row) if v}
                self.assertEqual(occupied, expected)

    def test_locked_positions_and_line_clear_animation_preserve_fallen_rows(self):
        board = self.board
        bottom = game.GRID_HEIGHT - 1
        above = bottom - 1
        # Insert surviving row before cleared row to catch dict-order overwrites
        board.grid[above][0] = 6
        board.locked_positions[(0, above)] = 6
        for x in range(game.GRID_WIDTH):
            board.grid[bottom][x] = 1
            board.locked_positions[(x, bottom)] = 1

        self.assertEqual(board.clear_lines(), 1)
        self.assertEqual(board.locked_positions, {(0, bottom): 6})
        self.assertEqual(board.grid[bottom][0], 6)
        self.assertEqual(board.line_clear_snapshots[bottom], [1] * game.GRID_WIDTH)

        board.current_piece = None
        board.flash_effect = 0
        board.screen_shake = 0
        calls = []
        original_draw = board.draw_enhanced_block

        def record_draw(x, y, color, alpha=255, glow=False):
            calls.append((x, y, color, alpha))
            return original_draw(x, y, color, alpha, glow)

        with patch.object(board, "draw_enhanced_block", side_effect=record_draw):
            board.draw_grid()

        # Fallen block at (0, bottom) must be drawn solid (alpha=255)
        self.assertIn((0, bottom * game.BLOCK_SIZE, 6, 255), calls)
        # Cleared row snapshot should render as a fading overlay of color 1
        self.assertTrue(any(color == 1 and y == bottom * game.BLOCK_SIZE for _, y, color, _ in calls))

    def test_draw_enhanced_block_caches_surfaces(self):
        board = self.board
        real_surface = game.pygame.Surface
        allocations = 0

        def counting_surface(*args, **kwargs):
            nonlocal allocations
            allocations += 1
            return real_surface(*args, **kwargs)

        with patch.object(game.pygame, "Surface", side_effect=counting_surface):
            board.draw_enhanced_block(0, 0, 1, 255, glow=True)
            first_count = allocations
            board.draw_enhanced_block(40, 0, 1, 255, glow=True)
            board.draw_enhanced_block(80, 0, 1, 255, glow=True)
            self.assertEqual(allocations, first_count)

    def test_high_scores_validation_path_and_non_clobber(self):
        self.assertEqual(
            Path(game.HIGH_SCORES_FILE),
            Path(game.__file__).resolve().parent / "tetris_scores.json",
        )
        board = self.board
        with tempfile.TemporaryDirectory() as temp:
            score_path = Path(temp) / "tetris_scores.json"
            with patch.object(game, "HIGH_SCORES_FILE", str(score_path)):
                score_path.write_text(
                    json.dumps([50, True, -10, "bad", 900, 100, 200, 300, 400, 500, 600, 700, 800, 1000]),
                    encoding="utf-8",
                )
                loaded = board.load_high_scores()
                self.assertEqual(loaded, [1000, 900, 800, 700, 600, 500, 400, 300, 200, 100])

                # Saving merges with existing disk scores and keeps top 10
                board.high_scores = []
                board.score = 950
                board.save_high_score()
                self.assertEqual(
                    json.loads(score_path.read_text(encoding="utf-8")),
                    [1000, 950, 900, 800, 700, 600, 500, 400, 300, 200],
                )

                # Invalid JSON or non-list JSON must never be clobbered
                for raw in ("{not valid json", json.dumps({"note": "keep"})):
                    score_path.write_text(raw, encoding="utf-8")
                    board.score = 1234
                    board.save_high_score()
                    self.assertEqual(score_path.read_text(encoding="utf-8"), raw)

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
