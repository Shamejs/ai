import random
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for import_path in (HERE, ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from agent import SnakeAgent, choose_action, update_visit_memory
from snake_env import ACTIONS, SnakeEnv, is_deadly, next_cell


class LearningPolicyTests(unittest.TestCase):
    def setUp(self):
        self.view = SnakeEnv("karte_3", 42).view()

    def test_exploration_never_chooses_deadly_move_when_safe_move_exists(self):
        safe = [
            action for action in ACTIONS
            if not is_deadly(self.view, next_cell(self.view, action))
        ]
        self.assertTrue(safe)
        for seed in range(50):
            action = choose_action(
                self.view, {}, random.Random(seed), 1.0, {self.view.snake[0]}
            )
            self.assertIn(action, safe)

    def test_greedy_policy_prefers_unvisited_safe_cell_on_a_tie(self):
        safe = [
            action for action in ACTIONS
            if not is_deadly(self.view, next_cell(self.view, action))
        ]
        self.assertGreaterEqual(len(safe), 2)
        expected = safe[0]
        visited = {next_cell(self.view, action) for action in safe[1:]}
        action = choose_action(self.view, {}, random.Random(42), 0.0, visited)
        self.assertEqual(action, expected)

    def test_visit_memory_penalizes_repeats_and_resets_after_apple(self):
        previous = SimpleNamespace(food=(1, 1), snake=((2, 2),))
        revisit = SimpleNamespace(food=(1, 1), snake=((2, 2),))
        visited = {(2, 2)}
        self.assertTrue(update_visit_memory(previous, revisit, visited))

        ate_apple = SimpleNamespace(food=(4, 4), snake=((3, 3),))
        self.assertFalse(update_visit_memory(previous, ate_apple, visited))
        self.assertEqual(visited, {(3, 3)})

    def test_tournament_agent_returns_a_safe_action(self):
        agent = SnakeAgent({})
        action = agent.act(self.view)
        self.assertIn(action, ACTIONS)
        self.assertFalse(is_deadly(self.view, next_cell(self.view, action)))
        agent.reset()
        self.assertEqual(agent.visited, set())


if __name__ == "__main__":
    unittest.main()
