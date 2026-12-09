"""Plays tetris_imp.rene. All game rules live in the .rene file; this only reads keys and draws.

python tetris.py                 play (arrows or WASD, space drops, q quits)
python tetris.py --script KEYS   run keys headless and print the last frame, e.g. "dd LL ..."
                                 (L R T D = left right turn down, space = drop, . = gravity tick)
"""
import os
import random
import sys
import time

from descartes import Con, Interpreter, as_bool

HERE = os.path.dirname(os.path.abspath(__file__))
PIECES = [Con(p) for p in "ILJOSZT"]
SCRIPT_KEYS = {"L": "Left", "R": "Right", "T": "Turn", "D": "Down", " ": "Drop", ".": "Down"}


def frame(game, state):
    if state[0] == "Over":
        return f"Game over. Lines: {state[1]}"
    rows = ["".join("[]" if as_bool(game.call("cell", *state, x, y)) else " ." for x in range(10)) for y in range(20)]
    return "\n".join(f"|{row}|" for row in rows) + f"\n+{'--' * 10}+\n Lines: {state[5]}"


def run_script(game, keys):
    state = game.call("start", random.choice(PIECES))
    for k in keys:
        if state[0] == "Over":
            break
        state = game.call("step", *state, Con(SCRIPT_KEYS[k]), random.choice(PIECES))
    print(frame(game, state))


def read_key():
    """Returns a key name or None, without blocking."""
    if os.name == "nt":
        import msvcrt
        if not msvcrt.kbhit():
            return None
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return {"K": "Left", "M": "Right", "H": "Turn", "P": "Down"}.get(msvcrt.getwch())
    else:
        import select
        if not select.select([sys.stdin], [], [], 0)[0]:
            return None
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            return {"D": "Left", "C": "Right", "A": "Turn", "B": "Down"}.get(sys.stdin.read(2)[-1:])
    return {"a": "Left", "d": "Right", "w": "Turn", "s": "Down", " ": "Drop", "q": "Quit"}.get(ch.lower())


def play(game):
    state = game.call("start", random.choice(PIECES))
    next_fall = time.time() + 0.6
    sys.stdout.write("\x1b[2J\x1b[?25l")
    try:
        while state[0] != "Over":
            key = read_key()
            if key == "Quit":
                break
            if key is None and time.time() >= next_fall:
                key = "Down"
            if key:
                if key == "Down":
                    next_fall = time.time() + max(0.15, 0.6 - 0.03 * state[5])
                state = game.call("step", *state, Con(key), random.choice(PIECES))
                sys.stdout.write("\x1b[H" + frame(game, state) + "\n")
                sys.stdout.flush()
            time.sleep(0.01)
        sys.stdout.write("\x1b[H\x1b[2J" + frame(game, state) + "\n")
    finally:
        sys.stdout.write("\x1b[?25h")


def main():
    game = Interpreter()
    with open(os.path.join(HERE, "tetris_imp.rene"), encoding="utf-8") as f:
        game.load(f.read())
    if sys.argv[1:2] == ["--script"]:
        run_script(game, sys.argv[2])
    elif os.name == "nt":
        os.system("")  # turns on ANSI escape codes in the Windows console
        play(game)
    else:
        import termios
        import tty
        old = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin)
        try:
            play(game)
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)


if __name__ == "__main__":
    main()
