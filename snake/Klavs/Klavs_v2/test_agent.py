import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

from core import (  # noqa: E402
    VisitMemory,
    legal_actions,
    load_model,
    make_policy,
    safe_actions,
    save_model,
    shaped_reward,
    state_features,
)
from snake_env import ACTIONS, SnakeEnv, View, is_deadly, next_cell  # noqa: E402


class KlavsV2Tests(unittest.TestCase):
    def test_features_are_compact_integer_state(self):
        view = SnakeEnv("karte_1", 42).view()
        memory = VisitMemory()
        memory.update(view)
        state = state_features(view, memory)
        self.assertEqual(len(state), 14)
        self.assertTrue(all(isinstance(value, int) for value in state))

    def test_local_space_feature_distinguishes_open_and_tight_moves(self):
        open_view = View(
            height=8,
            width=8,
            walls=frozenset(),
            snake=((3, 2), (3, 1), (3, 0)),
            food=(7, 7),
            direction=1,
        )
        tight_view = replace(
            open_view,
            walls=frozenset({
                (1, 3), (2, 2), (2, 3), (2, 4),
                (3, 4), (4, 2), (4, 3), (4, 4),
            }),
        )
        open_memory, tight_memory = VisitMemory(), VisitMemory()
        open_memory.update(open_view)
        tight_memory.update(tight_view)
        open_state = state_features(open_view, open_memory)
        tight_state = state_features(tight_view, tight_memory)
        self.assertGreater(open_state[1], tight_state[1])
        self.assertEqual(open_state[0], 3)

    def test_memory_resets_when_food_changes(self):
        env = SnakeEnv("karte_1", 42)
        memory = VisitMemory()
        view = env.view()
        memory.update(view)
        memory.visits[(1, 1)] = 5
        memory.last_food = (view.food[0] + 1, view.food[1])
        memory.update(view)
        self.assertEqual(memory.visits, {view.snake[0]: 1})

    def test_memory_does_not_reset_on_a_straight_right_move(self):
        view = SnakeEnv("karte_1", 42).view()
        memory = VisitMemory()
        memory.update(view)
        head_row, head_column = view.snake[0]
        next_view = replace(
            view,
            snake=((head_row, head_column + 1),
                   (head_row, head_column),
                   (head_row, head_column - 1)),
        )
        memory.update(next_view)
        self.assertEqual(memory.visits[view.snake[0]], 1)
        self.assertEqual(memory.visits[next_view.snake[0]], 1)

        memory.update(view)
        self.assertEqual(memory.visits, {view.snake[0]: 1})

    def test_policy_returns_a_non_deadly_action_when_available(self):
        view = SnakeEnv("karte_1", 42).view()
        action = make_policy({})(view)
        safe = [candidate for candidate in ACTIONS
                if not is_deadly(view, next_cell(view, candidate))]
        self.assertIn(action, safe)

    def test_legal_actions_excludes_wall_and_body_collisions(self):
        view = SnakeEnv("karte_1", 42).view()
        for action in legal_actions(view):
            self.assertFalse(is_deadly(view, next_cell(view, action)))

    def test_safe_actions_avoids_moves_with_no_safe_continuation(self):
        view = View(
            height=6,
            width=6,
            walls=frozenset({(1, 3), (3, 3), (2, 4)}),
            snake=((2, 2), (2, 1), (2, 0)),
            food=(5, 5),
            direction=1,
        )
        self.assertIn(0, legal_actions(view))
        self.assertNotIn(0, safe_actions(view))

    def test_model_round_trip_preserves_q_values(self):
        state = (0, 1, 2, 3)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            save_model(path, {state: [1.0, 2.0, 3.0]}, {})
            q_table, metadata = load_model(path)
        self.assertEqual(q_table[state], [1.0, 2.0, 3.0])
        self.assertEqual(metadata, {})

    def test_shaped_reward_rewards_progress_and_food(self):
        env = SnakeEnv("karte_1", 42)
        view = env.view()
        next_view = replace(view, snake=((view.snake[0][0], view.snake[0][1] + 1),))
        toward_food = replace(
            view,
            food=(view.snake[0][0], view.snake[0][1] + 2),
        )
        progressed_view = replace(
            toward_food,
            snake=((toward_food.snake[0][0], toward_food.snake[0][1] + 1),),
        )
        self.assertEqual(shaped_reward(toward_food, progressed_view, -0.01, False), 1.0)
        self.assertEqual(shaped_reward(view, next_view, 10.0, False), 12.0)


if __name__ == "__main__":
    unittest.main()
