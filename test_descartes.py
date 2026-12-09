import unittest

from descartes import Con, Interpreter, as_bool


def load(path):
    interp = Interpreter()
    with open(path, encoding="utf-8") as f:
        interp.load(f.read())
    return interp


class ReadmeExamples(unittest.TestCase):
    def test_reduce_and_type_map(self):
        ex = load("examples/readme.rene")
        self.assertEqual(ex.lookup("total", {}), 55)
        self.assertEqual(ex.lookup("squares", {}), 385)
        self.assertEqual(ex.lookup("true_cells", {}), 100)


class Tetris(unittest.TestCase):
    def setUp(self):
        self.game = load("tetris_imp.rene")

    def drop_o_at(self, state, x):
        moves = x - 3
        for _ in range(abs(moves)):
            state = self.game.call("step", *state, Con("Left" if moves < 0 else "Right"), Con("O"))
        return self.game.call("step", *state, Con("Drop"), Con("O"))

    def test_full_rows_clear(self):
        state = self.game.call("start", Con("O"))
        for x in (-1, 1, 3, 5, 7):
            state = self.drop_o_at(state, x)
        self.assertEqual(state[5], 2)
        board = state[0]
        self.assertFalse(any(as_bool(v) for v in board.values()))

    def test_stacking_to_the_top_ends_the_game(self):
        state = self.game.call("start", Con("O"))
        for _ in range(12):
            if state[0] == "Over":
                break
            state = self.game.call("step", *state, Con("Drop"), Con("O"))
        self.assertEqual(state[0], "Over")


if __name__ == "__main__":
    unittest.main()
