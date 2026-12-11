import random
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import agent
from ance_features import VisitMemory, features, state_key
from learning import (
    QTable,
    build_q_backoff,
    ensemble_q_values,
    linear_epsilon,
    q_values_for_state,
    train_episode,
)
import snake_env
from snake_env import ACTIONS, basic_features, is_deadly, next_cell
from train import MAPS, make_env


class AnceSnakeTests(unittest.TestCase):
    def test_feature_modes_and_unknown_mode(self):
        view = make_env("karte_1", 42).view()
        self.assertEqual(len(basic_features(view)), 11)
        self.assertEqual(features(view, "basic"), basic_features(view))
        self.assertEqual(len(features(view, "enhanced")), 15)
        self.assertTrue(state_key(view, "enhanced"))
        with self.assertRaises(ValueError):
            features(view, "unknown")

    def test_visit_memory_resets_after_food_and_new_game(self):
        env = make_env("karte_1", 42)
        view = env.view()
        memory = VisitMemory()
        memory.observe(view)

        action = next(
            candidate
            for candidate in ACTIONS
            if not is_deadly(view, next_cell(view, candidate))
        )
        moved_view, _, done = env.step(action)
        self.assertFalse(done)
        memory.observe(moved_view)
        memory.visits[(0, 0)] = 5

        replacement_food = next(
            cell
            for cell in env.free
            if cell not in moved_view.snake and cell != moved_view.food
        )
        memory.observe(replace(moved_view, food=replacement_food))
        self.assertEqual(memory.visits, {moved_view.snake[0]: 1})

        memory.visits[(0, 0)] = 5
        memory.observe(view)
        self.assertEqual(memory.visits, {view.snake[0]: 1})

    def test_visit_memory_is_encoded_in_enhanced_state(self):
        view = make_env("karte_1", 42).view()
        memory = VisitMemory()
        memory.observe(view)
        original_key = state_key(view, "enhanced", memory)
        target = next(
            next_cell(view, candidate)
            for candidate in ACTIONS
            if not is_deadly(view, next_cell(view, candidate))
        )
        memory.visits[target] = 1
        self.assertNotEqual(original_key, state_key(view, "enhanced", memory))

    def test_unseen_q_state_uses_learned_neighbor_average(self):
        base = [1] * 14
        values = {
            ",".join(map(str, base + [0])): [1.0, 2.0, 3.0],
            ",".join(map(str, base + [4])): [3.0, 4.0, 5.0],
        }
        unseen = ",".join(map(str, base + [2]))
        backoff = build_q_backoff(values)
        self.assertEqual(
            q_values_for_state(unseen, values, backoff), [2.0, 3.0, 4.0]
        )

    def test_ensemble_combines_learned_q_values_by_weight(self):
        state = "1,2,3"
        first = {state: [10.0, 0.0, 0.0]}
        second = {state: [0.0, 10.0, 0.0]}
        models = (
            (first, build_q_backoff(first), 0.25),
            (second, build_q_backoff(second), 0.75),
        )
        self.assertEqual(
            ensemble_q_values(state, models), [2.5, 7.5, 0.0]
        )

    def test_linear_epsilon_reaches_floor_and_stays_there(self):
        self.assertEqual(linear_epsilon(0, 1.0, 0.01, 100), 1.0)
        self.assertAlmostEqual(linear_epsilon(100, 1.0, 0.01, 100), 0.01)
        self.assertAlmostEqual(linear_epsilon(120, 1.0, 0.01, 100), 0.01)

    def test_personal_map_is_valid_and_not_added_to_shared_maps(self):
        env = make_env("karte", 42)
        self.assertGreater(env.height, 0)
        self.assertEqual(len(env.start), 3)
        self.assertEqual(MAPS[:-1], tuple(snake_env.map_names()))
        self.assertEqual(MAPS[-1], "karte")

    def test_training_updates_q_values(self):
        env = make_env("karte_1", 1000)
        table = QTable()
        score, reward, steps = train_episode(
            env,
            table,
            "enhanced",
            1.0,
            0.1,
            0.95,
            random.Random(42),
        )
        self.assertGreaterEqual(score, 0)
        self.assertNotEqual(reward, 0)
        self.assertGreater(steps, 0)
        self.assertTrue(table.values)
        self.assertTrue(all(len(row) == len(ACTIONS) for row in table.values.values()))

    def test_tournament_agent_returns_legal_action(self):
        view = make_env("karte_1", 42).view()
        self.assertIn(agent.act(view), ACTIONS)
        self.assertEqual(agent.AGENT_NAME, "Ance — Nokia Q")


if __name__ == "__main__":
    unittest.main()
