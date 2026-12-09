# Descartes
עיצבנו שפת תכנות שלוקחת עד הסוף את הקטע של מבני נתונים אלגבריים, וכמעט כל דבר בה הוא מכפלה קרטזית, ולכן שמה בישראל Descartes (מבוטא ״זה קל״, כדי להטעות את העוברים ושבים)
תכונה מעניינת של זהקל: שם של מבנה נתונים בלי פרמטרים הוא map על האפשרויות בו, למשל:
#if:
BoardCoords = 0..9 * 0..19
# then:
BoardCoords (a * b -> less_than a 5)
# gives a 2d array of Booleans where the first 5 columns are all True and the rest are all False
הפעולה / היא reduce
אז ככה סוכמים את המספרים מאחד עד עשר:
add * 0 / 1..10
וככה סוכמים את הריבועים שלהם:
add * 0 / 1..10 (x -> mul x x)




## English

Descartes (said "ze kal", Hebrew for "it's easy") is a small language where almost everything is a Cartesian product. A type name with no arguments maps over every value of that type, and `/` is reduce:

```
add * 0 / 1..10                 # 55
add * 0 / 1..10 (x -> mul x x)  # 385
```

`tetris_imp.rene` is a full Tetris written in Descartes. Python only reads the keys and draws the board.

```
python tetris.py                   # play: arrows or WASD, space drops, q quits
python descartes.py examples/readme.rene
python -m unittest test_descartes
```

Needs Python 3.9 or newer, nothing else.

### Rules

- `Name = A | B` declares a type. Capitalized names are types if declared, otherwise constructors. `0..9` is a range, `A * B` a product, `A ^ B` a table from B to A, `?` means nothing.
- `name = A * B -> C` is a signature. It's documentation only and isn't checked.
- `name p1 * p2 = expr` adds a clause. Clauses are tried in order. Patterns are `_`, numbers, constructors, variables, `(a | b)` alternatives and `(p * q)` tuples. A tuple argument can match one pattern whole or be spread over several, so `pixel t * c` and `pixel L * 2 * 1` both match `L * (2 * 1)`.
- `name = expr` is a value.
- `f a b` and `f a * b` both call `f` with `a * b`. After `*`, `g x` is a nested call: `pixel t * rotate_coord r c` calls `pixel` with `t * rotate_coord(r * c)`.
- A range, table or type followed by a function maps over it. `(f * start) / things` folds.
- Indented lines continue the line above. `#` starts a comment.
- Built in: `add sub mul div mod less_than equal and or not at default`. `add` works on tuples element by element, and `at` gives `?` for a missing key.
