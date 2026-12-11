import importlib.util
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).with_name("10.uzdevums.py")
SPEC = importlib.util.spec_from_file_location("klavs_game_of_life", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class NextGenerationTests(unittest.TestCase):
    def test_blinker_oscillates(self):
        blinker = {(1, 0), (1, 1), (1, 2)}
        self.assertEqual(MODULE.next_generation(blinker), {(0, 1), (1, 1), (2, 1)})

    def test_block_is_still(self):
        block = {(0, 0), (0, 1), (1, 0), (1, 1)}
        self.assertEqual(MODULE.next_generation(block), block)

    def test_isolated_cell_dies(self):
        self.assertEqual(MODULE.next_generation({(5, 5)}), set())


if __name__ == "__main__":
    unittest.main()
