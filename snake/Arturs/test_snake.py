import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import SnakeEnv, basic_features, load_map, next_cell
from q_learning.agent import act, features
from q_learning.learning import QTable


class SnakeEnvironmentTests(unittest.TestCase):
    def test_all_maps_load_and_have_valid_start(self):
        for name in ("karte_1", "karte_2", "karte_3", "karte_4"):
            height, width, walls, body = load_map(name)
            self.assertEqual(len(body), 3)
            self.assertTrue(all(0 <= r < height and 0 <= c < width for r, c in body))
            self.assertFalse(any(cell in walls for cell in body))

    def test_step_reward_and_invalid_action(self):
        env = SnakeEnv("karte_1", seed=42)
        _, reward, done = env.step(0)
        self.assertEqual(reward, -0.01)
        self.assertFalse(done)
        with self.assertRaises(ValueError):
            env.step(5)

    def test_food_and_wall_rewards(self):
        env = SnakeEnv("karte_1", seed=42)
        env.food = next_cell(env.view(), 0)
        _, reward, done = env.step(0)
        self.assertEqual(reward, 10.0)
        self.assertFalse(done)
        self.assertEqual(env.score, 1)

        env.reset()
        env.snake = [(0, 8), (1, 8), (2, 8)]
        env.direction = 0
        _, reward, done = env.step(0)
        self.assertEqual(reward, -10.0)
        self.assertTrue(done)

    def test_feature_shapes(self):
        view = SnakeEnv("karte_1", seed=42).view()
        self.assertEqual(len(basic_features(view)), 11)
        self.assertEqual(len(features(view, "enhanced")), 17)
        self.assertIn(act(view), (0, 1, 2))

    def test_terminal_q_update_has_no_future_value(self):
        table = QTable({"state": [1.0, 0.0, 0.0]})
        table.update("state", 0, -10.0, None, alpha=0.5, gamma=0.9)
        self.assertEqual(table.values["state"][0], -4.5)


if __name__ == "__main__":
    unittest.main()
