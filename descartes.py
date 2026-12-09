"""Descartes interpreter. Usage: python descartes.py FILE.rene

Prints every zero-argument definition in the file (e.g. `total = add * 0 / 1..10`).
Language rules are in README.md.
"""
import itertools
import re
import sys

TOKEN = re.compile(r"\s*(?:(#.*)|(->)|(\.\.)|(-?\d+)|([A-Za-z_][A-Za-z0-9_]*\??)|(.))")


class Con(str):
    """A constructor value such as True, I or R90."""


TRUE, FALSE = Con("True"), Con("False")


def as_bool(v):
    if v is TRUE or v == "True":
        return True
    if v == "False":
        return False
    raise TypeError(f"expected True or False, got {show(v)}")


def boolean(b):
    return TRUE if b else FALSE


class TypeRef:
    def __init__(self, interp, name):
        self.interp, self.name = interp, name

    def values(self):
        return type_values(self.interp, self.interp.types[self.name])


def type_values(interp, t):
    kind = t[0]
    if kind == "con":
        return [Con(t[1])]
    if kind == "ref":
        return TypeRef(interp, t[1]).values()
    if kind == "range":
        return list(range(t[1], t[2] + 1))
    if kind == "none":
        return [None]
    if kind == "sum":
        return [v for opt in t[1] for v in type_values(interp, opt)]
    if kind == "product":
        return list(itertools.product(*(type_values(interp, p) for p in t[1])))
    raise TypeError(f"type {kind} has no listable values")


class Closure:
    def __init__(self, pats, body, env):
        self.pats, self.body, self.env = pats, body, env


class Function:
    def __init__(self, name):
        self.name, self.clauses = name, []


def show(v):
    if v is None:
        return "?"
    if isinstance(v, tuple):
        return " * ".join(f"({show(x)})" if isinstance(x, tuple) else show(x) for x in v)
    if isinstance(v, list):
        return "[" + ", ".join(show(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{show(k)}: {show(x)}" for k, x in v.items()) + "}"
    return str(v)


def collection_values(v):
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        return list(v.values())
    if isinstance(v, TypeRef):
        return v.values()
    raise TypeError(f"cannot reduce over {show(v)}")


def b_add(a, b):
    if isinstance(a, tuple):
        return tuple(b_add(x, y) for x, y in zip(a, b))
    return a + b


def b_at(table, key):
    if isinstance(table, dict):
        return table.get(key)
    if isinstance(table, list) and isinstance(key, int) and 0 <= key < len(table):
        return table[key]
    return None


BUILTINS = {
    "add": lambda a, b: b_add(a, b),
    "sub": lambda a, b: a - b,
    "mul": lambda a, b: a * b,
    "div": lambda a, b: a // b,
    "mod": lambda a, b: a % b,
    "less_than": lambda a, b: boolean(a < b),
    "equal": lambda a, b: boolean(a == b),
    "and": lambda a, b: boolean(as_bool(a) and as_bool(b)),
    "or": lambda a, b: boolean(as_bool(a) or as_bool(b)),
    "not": lambda a: boolean(not as_bool(a)),
    "at": b_at,
    "default": lambda d, v: d if v is None else v,
}


def tokenize(line):
    out, pos = [], 0
    while pos < len(line):
        m = TOKEN.match(line, pos)
        pos = m.end()
        if m.group(1) or m.group(0).strip() == "":
            continue
        if m.group(4):
            out.append(("int", int(m.group(4))))
        elif m.group(5):
            out.append(("name", m.group(5)))
        else:
            out.append(("op", m.group(0).strip()))
    return out


def logical_lines(src):
    """Joins indented continuation lines onto the line above."""
    lines = []
    for raw in src.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[0] in " \t" and lines:
            lines[-1] += " " + raw.strip()
        else:
            lines.append(raw.strip())
    return lines


class Parser:
    def __init__(self, toks):
        self.toks, self.i = toks, 0

    def peek(self, k=0):
        return self.toks[self.i + k] if self.i + k < len(self.toks) else ("end", None)

    def take(self, want=None):
        tok = self.peek()
        if want and tok != ("op", want):
            raise SyntaxError(f"expected {want!r}, got {tok[1]!r}")
        self.i += 1
        return tok

    def at_op(self, op):
        return self.peek() == ("op", op)

    # types: sum of products of atoms
    def type_expr(self):
        opts = [self.type_product()]
        while self.at_op("|"):
            self.take()
            opts.append(self.type_product())
        return opts[0] if len(opts) == 1 else ("sum", opts)

    def type_product(self):
        parts = [self.type_atom()]
        while self.at_op("*"):
            self.take()
            parts.append(self.type_atom())
        t = parts[0] if len(parts) == 1 else ("product", parts)
        if self.at_op("^"):
            self.take()
            t = ("table", t, self.type_atom())
        return t

    def type_atom(self):
        kind, val = self.take()
        if kind == "int":
            self.take("..")
            return ("range", val, self.take()[1])
        if kind == "name":
            return ("name", val)
        if val == "?":
            return ("none",)
        if val == "(":
            t = self.type_expr()
            self.take(")")
            return t
        raise SyntaxError(f"bad type token {val!r}")

    # patterns
    def patterns(self, stop):
        pats = [self.pattern()]
        while self.at_op("*"):
            self.take()
            pats.append(self.pattern())
        if not self.at_op(stop):
            raise SyntaxError(f"expected {stop!r} after patterns, got {self.peek()[1]!r}")
        return pats

    def pattern(self):
        alts = [self.pattern_atom()]
        while self.at_op("|"):
            self.take()
            alts.append(self.pattern_atom())
        return alts[0] if len(alts) == 1 else ("alt", alts)

    def pattern_atom(self):
        kind, val = self.take()
        if kind == "int":
            return ("lit", val)
        if kind == "name":
            if val == "_":
                return ("any",)
            return ("lit", Con(val)) if val[0].isupper() else ("var", val)
        if val == "?":
            return ("lit", None)
        if val == "(":
            inner = [self.pattern()]
            while self.at_op("*"):
                self.take()
                inner.append(self.pattern())
            self.take(")")
            return inner[0] if len(inner) == 1 else ("tuple", inner)
        raise SyntaxError(f"bad pattern token {val!r}")

    # expressions: reduce > tuple/application > atom
    def expr(self):
        left = self.tuple_or_apply()
        while self.at_op("/"):
            self.take()
            left = ("reduce", left, self.tuple_or_apply())
        return left

    def starts_atom(self):
        kind, val = self.peek()
        return kind in ("int", "name") or val in ("(", "?")

    def tuple_or_apply(self):
        head = self.atom()
        if self.starts_atom():
            args = []
            while self.starts_atom():
                args.append(self.atom())
            while self.at_op("*"):
                self.take()
                args.append(self.element())
            return ("apply", head, args)
        items = [head]
        while self.at_op("*"):
            self.take()
            items.append(self.element())
        return head if len(items) == 1 else ("tuple", items)

    def element(self):
        head = self.atom()
        if not self.starts_atom():
            return head
        args = []
        while self.starts_atom():
            args.append(self.atom())
        return ("apply", head, args)

    def atom(self):
        kind, val = self.take()
        if kind == "int":
            if self.at_op(".."):
                self.take()
                return ("lit", list(range(val, self.take()[1] + 1)))
            return ("lit", val)
        if kind == "name":
            return ("name", val)
        if val == "?":
            return ("lit", None)
        if val == "(":
            if self.is_lambda():
                pats = self.patterns("->")
                self.take("->")
                body = self.expr()
                self.take(")")
                return ("lambda", pats, body)
            e = self.expr()
            self.take(")")
            return e
        raise SyntaxError(f"unexpected {val!r}")

    def is_lambda(self):
        depth, j = 0, self.i
        while j < len(self.toks):
            tok = self.toks[j]
            if tok == ("op", "("):
                depth += 1
            elif tok == ("op", ")"):
                if depth == 0:
                    return False
                depth -= 1
            elif tok == ("op", "->") and depth == 0:
                return True
            j += 1
        return False


class Interpreter:
    def __init__(self):
        self.types, self.functions, self.values = {}, {}, {}

    def load(self, src):
        for line in logical_lines(src):
            toks = tokenize(line)
            p = Parser(toks)
            name = p.take()[1]
            if name[0].isupper():
                p.take("=")
                self.types[name] = self.resolve(p.type_expr())
            elif p.at_op("="):
                p.take()
                if p.is_lambda():
                    continue  # top-level `->` makes this a signature: documentation only
                self.values[name] = (p.expr(), None)
            else:
                pats = p.patterns("=")
                p.take("=")
                self.functions.setdefault(name, Function(name)).clauses.append((pats, p.expr()))
            if p.peek()[0] != "end":
                raise SyntaxError(f"leftover {p.peek()[1]!r} in: {line}")

    def resolve(self, t):
        """Type names declared so far become refs; other capitalized names are constructors."""
        kind = t[0]
        if kind == "name":
            return ("ref", t[1]) if t[1] in self.types else ("con", t[1])
        if kind in ("sum", "product"):
            return (kind, [self.resolve(x) for x in t[1]])
        if kind == "table":
            return ("table", self.resolve(t[1]), self.resolve(t[2]))
        return t

    def lookup(self, name, env):
        if name in env:
            return env[name]
        if name in self.functions:
            return self.functions[name]
        if name in self.values:
            node, cached = self.values[name]
            if cached is None:
                cached = (self.eval(node, {}),)
                self.values[name] = (node, cached)
            return cached[0]
        if name in BUILTINS:
            return BUILTINS[name]
        if name in self.types:
            return TypeRef(self, name)
        if name[0].isupper():
            return Con(name)
        raise NameError(f"unknown name {name!r}")

    def eval(self, node, env):
        kind = node[0]
        if kind == "lit":
            return node[1]
        if kind == "name":
            return self.lookup(node[1], env)
        if kind == "tuple":
            return tuple(self.eval(x, env) for x in node[1])
        if kind == "lambda":
            return Closure(node[1], node[2], env)
        if kind == "apply":
            fn = self.eval(node[1], env)
            args = [self.eval(a, env) for a in node[2]]
            return self.apply(fn, args[0] if len(args) == 1 else tuple(args))
        if kind == "reduce":
            seed = self.eval(node[1], env)
            if not (isinstance(seed, tuple) and len(seed) == 2):
                raise TypeError("left of / must be function * start")
            fn, acc = seed
            for v in collection_values(self.eval(node[2], env)):
                acc = self.apply(fn, (acc, v))
            return acc
        raise ValueError(kind)

    def apply(self, fn, arg):
        if isinstance(fn, Function):
            for pats, body in fn.clauses:
                env = match_all(pats, arg)
                if env is not None:
                    return self.eval(body, env)
            raise ValueError(f"no clause of {fn.name} matches {show(arg)}")
        if isinstance(fn, Closure):
            env = match_all(fn.pats, arg)
            if env is None:
                raise ValueError(f"lambda does not match {show(arg)}")
            return self.eval(fn.body, {**fn.env, **env})
        if callable(fn):
            return fn(*arg) if isinstance(arg, tuple) else fn(arg)
        # A list, table or type applied to a function maps over it.
        if isinstance(fn, list):
            return [self.apply(arg, v) for v in fn]
        if isinstance(fn, dict):
            return {k: self.apply(arg, v) for k, v in fn.items()}
        if isinstance(fn, TypeRef):
            return {v: self.apply(arg, v) for v in fn.values()}
        raise TypeError(f"{show(fn)} is not a function")

    def call(self, name, *args):
        return self.apply(self.lookup(name, {}), args[0] if len(args) == 1 else tuple(args))


def match_all(pats, arg):
    env = {}
    return env if match_seq(pats, [arg], env) else None


def match_seq(pats, vals, env):
    """Matches patterns against values; a tuple value can bind whole or spread over several patterns."""
    if not pats:
        return not vals
    if not vals:
        return False
    v, rest = vals[0], vals[1:]
    saved = dict(env)
    if match_one(pats[0], v, env) and match_seq(pats[1:], rest, env):
        return True
    env.clear()
    env.update(saved)
    if isinstance(v, tuple):
        return match_seq(pats, list(v) + rest, env)
    return False


def match_one(p, v, env):
    kind = p[0]
    if kind == "any":
        return True
    if kind == "var":
        env[p[1]] = v
        return True
    if kind == "lit":
        return v == p[1]
    if kind == "alt":
        return any(match_one(a, v, env) for a in p[1])
    if kind == "tuple":
        return isinstance(v, tuple) and match_seq(p[1], list(v), env)
    raise ValueError(kind)


def main():
    interp = Interpreter()
    with open(sys.argv[1], encoding="utf-8") as f:
        interp.load(f.read())
    for name in interp.values:
        print(f"{name} = {show(interp.lookup(name, {}))}")


if __name__ == "__main__":
    main()
