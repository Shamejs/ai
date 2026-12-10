import unittest

from live import EXPLORATION_DECAY_GAMES, GAMES, epsilon_for_game


class TrainingScheduleTests(unittest.TestCase):
    def test_exploration_decay_is_independent_of_game_limit(self):
        self.assertEqual(GAMES, 10000)
        self.assertEqual(EXPLORATION_DECAY_GAMES, 3000)
        self.assertEqual(epsilon_for_game(0), 1.0)
        self.assertEqual(epsilon_for_game(1500), 0.5)
        self.assertEqual(epsilon_for_game(3000), 0.02)
        self.assertEqual(epsilon_for_game(9999), 0.02)


if __name__ == "__main__":
    unittest.main()
