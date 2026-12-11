import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import agent
import train
from snake_env import ACTIONS, SnakeEnv, is_deadly, next_cell


class KlavsSnakeTests(unittest.TestCase):
    @staticmethod
    def _reference_free_ratio(view):
        blocked = set(view.walls) | set(view.snake[1:-1])
        stack = [view.snake[0]]
        reachable = set()
        while stack:
            row, column = stack.pop()
            if (row, column) in reachable or (row, column) in blocked:
                continue
            if not (0 <= row < view.height and 0 <= column < view.width):
                continue
            reachable.add((row, column))
            stack.extend(((row - 1, column), (row + 1, column),
                          (row, column - 1), (row, column + 1)))
        return min(9, len(reachable) // max(1, view.height * view.width // 10))

    def test_agent_contract(self):
        env = SnakeEnv("karte_1", 42)
        action = agent.act(env.reset())
        self.assertIn(action, (0, 1, 2))

    def test_q_table_is_optional_for_import(self):
        table = agent.load_q_table()
        self.assertIsInstance(table, dict)

    def test_agent_and_trainer_use_identical_features(self):
        for map_name in ("karte_1", "karte_2", "karte_3", "karte_klavs"):
            view = SnakeEnv(map_name, 42).view()
            self.assertEqual(agent.features(view), train.features(view))
            self.assertEqual(agent.safe_actions(view), train.safe_actions(view))

    def test_reachable_area_feature_includes_the_head(self):
        view = SnakeEnv("karte_1", 42).view()
        self.assertGreater(agent.features(view)[-1], 0)

    def test_optimized_reachable_area_matches_full_count(self):
        for map_name in ("karte_1", "karte_2", "karte_3", "karte_klavs"):
            env = SnakeEnv(map_name, 42)
            for _ in range(20):
                view = env.view()
                self.assertEqual(
                    agent.free_ratio(view), self._reference_free_ratio(view)
                )
                action = agent.act(view)
                _, _, done = env.step(action)
                if done:
                    break

    def test_old_q_values_warm_start_corrected_area_states(self):
        state = agent.features(SnakeEnv("karte_1", 42).view())
        old_state = state[:-1] + (0,)
        values = [1.0, 2.0, 3.0]
        self.assertEqual(agent.lookup_values({old_state: values}, state), values)

    def test_agent_avoids_immediate_collisions_when_possible(self):
        for map_name in ("karte_1", "karte_2", "karte_3", "karte_klavs"):
            env = SnakeEnv(map_name, 42)
            for _ in range(50):
                view = env.view()
                action = agent.act(view)
                safe_actions = [
                    candidate for candidate in ACTIONS
                    if not is_deadly(view, next_cell(view, candidate))
                ]
                if safe_actions:
                    self.assertIn(action, safe_actions)
                self.assertIn(action, agent.safe_actions(view))
                _, _, done = env.step(action)
                if done:
                    break


if __name__ == "__main__":
    unittest.main()
