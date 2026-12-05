"""A minimal interpreter of a subset of OCL for executing contracts of operations (section 6.2).

Supported: navigation by attributes and association roles (with implicit collect for collections),
@pre, enumeration literals (Enumeration::literal), numbers, strings, null, true/false;
operators and, or, not, implies, =, <>, <, <=, >, >=, +, -, *, /;
collection operations ->notEmpty, isEmpty, size, sum, forAll, exists, select, reject, collect,
includes, excludes, includesAll, count, any, one, isUnique, max, min, first, last, asSet;
object operations .oclIsNew(), .oclIsUndefined(), Class.allInstances();
string operations .size(), .characters(), .indexOf(s), .concat(s).

The module is deliberately small: it is not a full implementation of OCL 2.4 but a means of animating the
analysis model.
"""
import itertools
import re

ID = r"[^\W\d][\wʼ]*"
TOKEN = re.compile(r"\s*(?:(--[^\n]*)|(\d+(?:\.\d+)?)|('(?:[^'\\]|\\.)*')|(->|::|<>|<=|>=|@pre|[()\[\],.|=<>+\-*/{}:])|(" + ID + r"))")
KEYWORDS = {"and", "or", "not", "implies", "true", "false", "null", "self", "xor", "if", "then", "else", "endif"}
ITER_OPS = {"forAll", "exists", "select", "reject", "collect", "any", "one", "sortedBy", "isUnique"}


class OclError(Exception):
    pass


ESC = {"n": "\n", "t": "\t", "r": "\r"}


def unescape(s):
    return re.sub(r"\\(.)", lambda e: ESC.get(e.group(1), e.group(1)), s)


def tokenize(src):
    pos, out = 0, []
    while pos < len(src):
        if src[pos:].strip() == "":
            break
        m = TOKEN.match(src, pos)
        if not m or m.end() == pos:
            raise OclError(f"unrecognised character in \"{src[pos:pos + 15]}\"")
        pos = m.end()
        if m.group(1):
            continue
        if m.group(2):
            out.append(("num", m.group(2)))
        elif m.group(3):
            out.append(("str", unescape(m.group(3)[1:-1])))   # string escaping, OCL 2.4, clause 7.4
        elif m.group(4):
            out.append(("op", m.group(4)))
        else:
            w = m.group(5)
            out.append(("kw" if w in KEYWORDS else "id", w))
    out.append(("eof", ""))
    return out


class Parser:
    def __init__(self, src):
        self.t = tokenize(src)
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k]

    def eat(self, kind=None, val=None):
        tk = self.t[self.i]
        if (kind and tk[0] != kind) or (val is not None and tk[1] != val):
            raise OclError(f"\"{val or kind}\" expected, got \"{tk[1]}\"")
        self.i += 1
        return tk

    def accept(self, val):
        if self.t[self.i][1] == val and self.t[self.i][0] in ("op", "kw"):
            self.i += 1
            return True
        return False

    def parse(self):
        e = self.implies()
        if self.peek()[0] != "eof":
            raise OclError(f"extra text after the expression: \"{self.peek()[1]}\"")
        return e

    def implies(self):
        a = self.orx()
        while self.accept("implies"):
            a = ("bin", "implies", a, self.orx())
        return a

    def orx(self):
        a = self.andx()
        while True:
            if self.accept("or"):
                a = ("bin", "or", a, self.andx())
            elif self.accept("xor"):
                a = ("bin", "xor", a, self.andx())
            else:
                return a

    def andx(self):
        a = self.notx()
        while self.accept("and"):
            a = ("bin", "and", a, self.notx())
        return a

    def notx(self):
        if self.accept("not"):
            return ("not", self.notx())
        return self.cmp()

    def cmp(self):
        a = self.add()
        tk = self.peek()
        if tk[0] == "op" and tk[1] in ("=", "<>", "<", "<=", ">", ">="):
            self.i += 1
            return ("bin", tk[1], a, self.add())
        return a

    def add(self):
        a = self.mul()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.eat()[1]
            a = ("bin", op, a, self.mul())
        return a

    def mul(self):
        a = self.unary()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/"):
            op = self.eat()[1]
            a = ("bin", op, a, self.unary())
        return a

    def unary(self):
        if self.accept("-"):
            return ("neg", self.unary())
        return self.postfix()

    def args(self):
        out = []
        if self.accept(")"):
            return out
        while True:
            out.append(self.implies())
            if self.accept(")"):
                return out
            self.eat("op", ",")

    def postfix(self):
        e = self.primary()
        while True:
            if self.accept("."):
                name = self.eat("id")[1]
                if self.accept("("):
                    e = ("call", e, name, self.args())
                else:
                    pre = self.accept("@pre")
                    e = ("nav", e, name, pre)
            elif self.accept("->"):
                name = self.eat("id")[1]
                self.eat("op", "(")
                if name in ITER_OPS or (name in ("sum", "max", "min") and self.iter_vars_ahead()):
                    var = self.iter_vars()
                    body = self.implies()
                    self.eat("op", ")")
                    e = ("iter", e, name, var, body)
                else:
                    e = ("coll", e, name, self.args())
            else:
                return e

    def iter_vars(self):
        """Iterator variables: "x |", "x : Type |", "a, b |", "a : T, b : T |" (section 7.4).
        Returns None, a name or a tuple of names (for forAll/exists with several variables)."""
        j, names = self.i, []
        while True:
            if self.t[j][0] != "id":
                return None
            names.append(self.t[j][1])
            j += 1
            if self.t[j][1] == ":" and self.t[j][0] == "op":
                j += 1
                depth = 0
                while not (depth == 0 and self.t[j][1] in ("|", ",")) and self.t[j][0] != "eof":
                    depth += {"(": 1, ")": -1}.get(self.t[j][1], 0)
                    if depth < 0:
                        return None
                    j += 1
            if self.t[j][1] == "|":
                self.i = j + 1
                return names[0] if len(names) == 1 else tuple(names)
            if self.t[j][1] != ",":
                return None
            j += 1

    def iter_vars_ahead(self):
        """Does the argument list start with iterator variables (Eclipse OCL allows sum(p | expression))?"""
        save = self.i
        v = self.iter_vars()
        self.i = save
        return v is not None

    def skip_type(self):
        """Skips a type annotation ": Type" or ": Set(Type)" (for let and def)."""
        depth = 0
        while True:
            tk = self.peek()
            if tk[0] == "eof" or (depth == 0 and tk[1] in ("=",)):
                return
            depth += {"(": 1, ")": -1}.get(tk[1], 0)
            self.i += 1

    def primary(self):
        tk = self.peek()
        if tk[0] == "id" and tk[1] == "let":
            self.i += 1
            name = self.eat("id")[1]
            if self.accept(":"):
                self.skip_type()
            self.eat("op", "=")
            val = self.implies()
            if self.peek()[1] != "in":
                raise OclError("\"in\" expected in a let expression")
            self.i += 1
            return ("let", name, val, self.implies())
        if tk[0] == "id" and tk[1] in ("Set", "Sequence", "Bag", "OrderedSet") and self.peek(1)[1] == "{":
            self.i += 2
            items = []
            if not self.accept("}"):
                while True:
                    items.append(self.implies())
                    if self.accept("}"):
                        break
                    self.eat("op", ",")
            return ("colllit", tk[1], items)
        if tk[0] == "num":
            self.i += 1
            return ("lit", float(tk[1]) if "." in tk[1] else int(tk[1]))
        if tk[0] == "str":
            self.i += 1
            return ("lit", tk[1])
        if tk[0] == "kw":
            if tk[1] in ("true", "false"):
                self.i += 1
                return ("lit", tk[1] == "true")
            if tk[1] == "null":
                self.i += 1
                return ("lit", None)
            if tk[1] == "self":
                self.i += 1
                return ("var", "self")
            if tk[1] == "if":
                self.i += 1
                c = self.implies()
                self.eat("kw", "then")
                a = self.implies()
                self.eat("kw", "else")
                b = self.implies()
                self.eat("kw", "endif")
                return ("if", c, a, b)
        if tk[0] == "id":
            self.i += 1
            name = tk[1]
            if self.accept("::"):
                return ("enum", name, self.eat("id")[1])
            if self.peek()[1] == "(" and self.peek()[0] == "op":
                self.i += 1
                return ("fn", name, self.args())
            pre = self.accept("@pre")
            return ("var", name, pre) if pre else ("var", name)
        if self.accept("("):
            e = self.implies()
            self.eat("op", ")")
            return e
        raise OclError(f"unexpected element \"{tk[1]}\"")


def parse(src):
    return Parser(src).parse()


class Ref:
    """A reference to an object of the snapshot."""
    __slots__ = ("oid",)

    def __init__(self, oid):
        self.oid = oid

    def __eq__(self, o):
        return isinstance(o, Ref) and o.oid == self.oid

    def __hash__(self):
        return hash(self.oid)

    def __repr__(self):
        return "@" + self.oid


def _flat(v):
    out = []
    for x in v:
        if isinstance(x, list):
            out.extend(x)
        elif x is not None:
            out.append(x)
    return out


class Evaluator:
    """world — an object with the methods nav(ref, name, pre), all_instances(cls, pre), cls_of(ref),
    is_new(ref), enum_ok(enum, lit), fn(name, args)."""

    def __init__(self, world):
        self.w = world

    def ev(self, n, env, pre=False):
        k = n[0]
        if k == "lit":
            return n[1]
        if k == "enum":
            if not self.w.enum_ok(n[1], n[2]):
                raise OclError(f"literal {n[1]}::{n[2]} is absent from the model")
            return n[2]
        if k == "var":
            name = n[1]
            p = pre or (len(n) > 2 and n[2])
            if p and (name + "@pre") in env:
                return env[name + "@pre"]
            if name in env:
                return env[name]
            for implicit in ("_it", "self"):   # the implicit iterator variable, then the implicit self (OCL 2.4, clause 7.4)
                if implicit in env and isinstance(env[implicit], (Ref, dict)):
                    try:
                        return self.nav(env[implicit], name, p)
                    except OclError:
                        pass
            raise OclError(f"unknown name \"{name}\"")
        if k == "nav":
            base = self.ev(n[1], env, pre)
            return self.nav(base, n[2], pre or n[3])
        if k == "call":
            if n[2] == "allInstances":
                if n[1][0] != "var":
                    raise OclError("allInstances() applies to a class name")
                return self.w.all_instances(n[1][1], pre)
            if n[2] in ("oclIsKindOf", "oclIsTypeOf", "oclAsType"):   # the argument is a class name, not an expression
                base = self.ev(n[1], env, pre)
                if len(n[3]) != 1 or n[3][0][0] != "var":
                    raise OclError(f"{n[2]} expects a class name")
                if n[2] == "oclAsType":
                    return base
                return isinstance(base, Ref) and self.w.cls_of(base) == n[3][0][1]
            base = self.ev(n[1], env, pre)
            args = [self.ev(a, env, pre) for a in n[3]]
            return self.call(base, n[2], args, n[1])
        if k == "fn":
            args = [self.ev(a, env, pre) for a in n[2]]
            return self.w.fn(n[1], args)
        if k == "not":
            v = self.ev(n[1], env, pre)
            return None if v is None else (not v)
        if k == "neg":
            return -self.ev(n[1], env, pre)
        if k == "if":
            return self.ev(n[2] if self.ev(n[1], env, pre) else n[3], env, pre)
        if k == "bin":
            return self.binop(n, env, pre)
        if k == "coll":
            c = self.as_coll(self.ev(n[1], env, pre))
            args = [self.ev(a, env, pre) for a in n[3]]
            return self.collop(c, n[2], args)
        if k == "let":
            e2 = dict(env)
            e2[n[1]] = self.ev(n[2], env, pre)
            return self.ev(n[3], e2, pre)
        if k == "colllit":
            return [self.ev(x, env, pre) for x in n[2]]
        if k == "iter" and isinstance(n[3], tuple):      # forAll(a, b | …), exists(a, b | …) — Cartesian product
            c = self.as_coll(self.ev(n[1], env, pre))
            if n[2] not in ("forAll", "exists"):
                raise OclError(f"several iterator variables are not allowed for {n[2]}")
            vals = []
            for combo in itertools.product(c, repeat=len(n[3])):
                e2 = dict(env)
                e2.update(zip(n[3], combo))
                vals.append(bool(self.ev(n[4], e2, pre)))
            return all(vals) if n[2] == "forAll" else any(vals)
        if k == "iter":
            c = self.as_coll(self.ev(n[1], env, pre))
            var = n[3] or "_it"
            res = []
            for x in c:
                e2 = dict(env)
                e2[var] = x
                res.append((x, self.ev(n[4], e2, pre)))
            op = n[2]
            if op == "forAll":
                return all(bool(r) for _, r in res)
            if op == "exists":
                return any(bool(r) for _, r in res)
            if op == "select":
                return [x for x, r in res if r]
            if op == "reject":
                return [x for x, r in res if not r]
            if op == "collect":
                return _flat([r for _, r in res]) if any(isinstance(r, list) for _, r in res) else [r for _, r in res]
            if op == "any":
                for x, r in res:
                    if r:
                        return x
                return None
            if op == "one":
                return sum(1 for _, r in res if r) == 1
            if op == "isUnique":
                vals = [r for _, r in res]
                return len(vals) == len(set(map(repr, vals)))
            if op in ("sum", "max", "min"):        # sum(p | expression) = collect(p | expression)->sum()
                vals = [r for _, r in res if r is not None]
                return sum(vals) if op == "sum" else ((max if op == "max" else min)(vals) if vals else None)
            if op == "sortedBy":
                return [x for x, _ in sorted(res, key=lambda p: p[1])]
        raise OclError(f"unsupported node {k}")

    def as_coll(self, v):
        if isinstance(v, list):
            return v
        return [] if v is None else [v]

    def nav(self, base, name, pre):
        if isinstance(base, list):
            return _flat([self.nav(x, name, pre) for x in base])
        if base is None:
            return None
        if isinstance(base, dict):
            if name not in base:
                raise OclError(f"the tuple has no field \"{name}\"")
            return base[name]
        if isinstance(base, Ref):
            return self.w.nav(base, name, pre)
        raise OclError(f"navigation \".{name}\" from the value {base!r}")

    def call(self, base, name, args, node):
        if name == "allInstances":
            if node[0] != "var":
                raise OclError("allInstances() applies to a class name")
            return self.w.all_instances(node[1])
        if name == "oclIsNew":
            return self.w.is_new(base)
        if name == "oclIsUndefined":
            return base is None
        if name == "oclIsKindOf" or name == "oclIsTypeOf":
            return False
        if isinstance(base, str):
            if name == "size":
                return len(base)
            if name == "characters":
                return list(base)
            if name == "indexOf":
                return base.find(args[0]) + 1
            if name == "concat":
                return base + str(args[0])
            if name == "matches":                # Eclipse OCL extension (a Java regular expression), section 7.4
                return re.fullmatch(args[0], base) is not None
            if name in ("toUpper", "toLower", "toUpperCase", "toLowerCase"):
                return base.upper() if "Upper" in name else base.lower()
            if name == "substring":
                return base[args[0] - 1:args[1]]
        if name == "abs":
            return abs(base)
        if name in ("max", "min") and args:
            return max(base, args[0]) if name == "max" else min(base, args[0])
        if name in ("floor", "round"):
            return int(base // 1) if name == "floor" else round(base)
        raise OclError(f"unsupported operation .{name}()")

    def binop(self, n, env, pre):
        op = n[1]
        a = self.ev(n[2], env, pre)
        if op == "and" and a is False:
            return False
        if op == "or" and a is True:
            return True
        if op == "implies" and not a:
            return True
        b = self.ev(n[3], env, pre)
        if op in ("and", "or", "implies", "xor"):
            return {"and": bool(a and b), "or": bool(a or b), "implies": bool(b), "xor": bool(a) != bool(b)}[op]
        if op == "=":
            return a == b
        if op == "<>":
            return a != b
        if a is None or b is None:
            raise OclError(f"operation {op} on an undefined value (null)")
        try:
            return {"<": lambda: a < b, "<=": lambda: a <= b, ">": lambda: a > b, ">=": lambda: a >= b,
                    "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "/": lambda: a / b}[op]()
        except TypeError:
            raise OclError(f"incompatible types for {op}: {a!r}, {b!r}")

    def collop(self, c, name, args):
        if name == "notEmpty":
            return len(c) > 0
        if name == "isEmpty":
            return len(c) == 0
        if name == "size":
            return len(c)
        if name == "sum":
            return sum(x for x in c if x is not None)
        if name == "includes":
            return args[0] in c
        if name == "excludes":
            return args[0] not in c
        if name == "includesAll":
            return all(x in c for x in self.as_coll(args[0]))
        if name == "count":
            return c.count(args[0])
        if name == "first":
            return c[0] if c else None
        if name == "last":
            return c[-1] if c else None
        if name == "asSet":
            out = []
            for x in c:
                if x not in out:
                    out.append(x)
            return out
        if name in ("asSequence", "asBag", "asOrderedSet"):
            return list(c)
        if name == "including":
            return c + [args[0]]
        if name == "excluding":
            return [x for x in c if x != args[0]]
        if name == "union":
            return c + self.as_coll(args[0])
        if name == "excludesAll":
            return all(x not in c for x in self.as_coll(args[0]))
        if name == "max" and c:
            return max(c)
        if name == "min" and c:
            return min(c)
        raise OclError(f"unsupported collection operation ->{name}()")


def names_in(node, acc=None):
    """Collects (kind, name) pairs from the AST for the static check of names."""
    if acc is None:
        acc = []
    if not isinstance(node, tuple):
        return acc
    k = node[0]
    if k == "nav":
        acc.append(("nav", node[2]))
    elif k == "enum":
        acc.append(("enum", node[1] + "::" + node[2]))
    elif k == "call" and node[2] == "allInstances" and node[1][0] == "var":
        acc.append(("class", node[1][1]))
    for x in node[1:]:
        if isinstance(x, tuple):
            names_in(x, acc)
        elif isinstance(x, list):
            for y in x:
                names_in(y, acc)
    return acc
