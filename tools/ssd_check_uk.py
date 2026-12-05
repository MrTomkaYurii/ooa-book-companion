"""Перевірка системних діаграм послідовності (SSD) і контрактів системних операцій (підрозділ 6.2).

Статичні правила SSD (СП1–СП10) — щодо моделі прецедентів і специфікацій прецедентів;
статичні правила контрактів (КО1–КО4) — щодо моделі предметної області й автомата станів;
динамічні правила (КО5–КО8) — виконання сценаріїв: кожен крок сценарію викликає системну
операцію, перевіряються передумови, застосовується ефект (створення/знищення екземплярів,
утворення/розрив звʼязків, зміна атрибутів), потім перевіряються постумови (з @pre),
кратності моделі, інваріанти OCL, відповідність зміни стану переходу автомата
і (підрозділ 7.2) рамку операції — розділ «зміни:» контракту (правило КО10).

Запуск (приклад):
  python -I tools/ssd_check.py --model D.puml --sm SM.puml --ocl X.ocl --uc UC.puml \
      --specs specs.md --contracts c.ct --ssd s1.puml s2.puml --scenario sc1.json --json out.json
"""
import argparse
import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_evolution_uk import parse_domain, parse_sm  # noqa: E402
from ocl_mini_uk import Evaluator, OclError, Ref, names_in, parse as ocl_parse  # noqa: E402

W = r"[^\W\d][\wʼ]*"
UI_WORDS = ["натисн", "клік", "кнопк", "екран", "форм", "сторінк", "меню", "ввест", "ввів", "поле",
            "click", "button", "screen", "page", "submit"]
OUTPUT_WORDS = ["показ", "повідом", "надісл", "відобраз", "вивест", "сповіст"]
PRIM = {"Integer", "Real", "String", "Boolean"}


def upper(m):
    m = m.split("..")[-1].strip()
    return 10 ** 9 if m in ("*", "n") else int(m)


def lower(m):
    m = m.split("..")[0].strip()
    return 0 if m == "*" else int(m)


# ----------------------------------------------------------------------------- модель
class Model:
    def __init__(self, dom, roles):
        self.d = dom
        self.roles = {}      # (клас, роль) -> (індекс асоціації, напрям 'ab'|'ba', кратність цільового кінця, цільовий клас)
        self.assoc_of = []   # список асоціацій з іменами ролей
        for line in roles:
            m = re.match(r"(" + W + r")\s*--\s*(" + W + r")\s*:\s*(" + W + r")\s*/\s*(" + W + r")", line)
            if not m:
                raise SystemExit(f"Невірний рядок ролей: {line}")
            a, b, ra, rb = m.groups()
            idx = next((i for i, x in enumerate(dom["assocs"]) if {x["a"], x["b"]} == {a, b}), None)
            if idx is None:
                raise SystemExit(f"У моделі немає асоціації {a} -- {b}")
            x = dom["assocs"][idx]
            if x["a"] != a:      # нормалізуємо порядок за моделлю
                a, b, ra, rb = b, a, rb, ra
            self.roles[(b, ra)] = (idx, "ba", x["ma"], a)
            self.roles[(a, rb)] = (idx, "ab", x["mb"], b)
            self.assoc_of.append((idx, a, b, ra, rb))
        self.derive = {}
        self.defs = set()
        self.invs = []

    def attrs(self, cls):
        return self.d["classes"].get(cls, {})

    def has_feature(self, name):
        return (any(name in a for a in self.d["classes"].values()) or any(r == name for (_, r) in self.roles)
                or any(n == name for (_, n) in self.defs))

    def feature_of(self, cls, name):
        if name in self.attrs(cls):
            return "attr"
        if (cls, name) in self.roles:
            return "role"
        return None


def load_ocl(path, model):
    txt = Path(path).read_text(encoding="utf-8")
    txt = "\n".join(re.sub(r"--.*", "", ln) for ln in txt.splitlines())
    txt = re.sub(r"\b(end)?package\b[^\n]*", "", txt)
    for blk in re.split(r"\bcontext\b", txt)[1:]:
        hm = re.match(r"\s*(" + W + r")(?:::(" + W + r"))?(\([^)]*\))?", blk)
        cls, feat, op = hm.group(1), hm.group(2), hm.group(3)
        parts = re.split(r"\b(inv\s+" + W + r"\s*:|derive\s*:|init\s*:|pre\s*:|post\s*:|body\s*:|def\s*:)", blk[hm.end():])
        for i in range(1, len(parts), 2):
            kw, body = parts[i], parts[i + 1].strip()
            if kw.startswith("inv") and not op:
                model.invs.append((cls, kw[3:].strip(" :"), ocl_parse(body), body))
            elif kw.startswith("derive") and feat:
                model.derive[(cls, feat)] = ocl_parse(body)
            elif kw.startswith("def"):          # означення OCL: «імʼя : Тип = вираз» (підрозділ 7.2)
                dm = re.match(r"(" + W + r")\s*:\s*[^=]+=\s*(.*)$", body, re.S)
                model.derive[(cls, dm.group(1))] = ocl_parse(dm.group(2))
                model.defs.add((cls, dm.group(1)))


# ----------------------------------------------------------------------------- знімок обʼєктів
class World:
    def __init__(self, model, snap, clock, step_min):
        self.m = model
        self.objs = {}
        self.links = set()
        self.new = set()
        self.pre = None
        self.clock = dt.datetime.fromisoformat(clock)
        self.step = step_min
        self.counter = {"номер": 0, "код": 0, "обʼєкт": 0}
        for oid, o in snap.get("обʼєкти", {}).items():
            o = dict(o)
            self.objs[oid] = {"cls": o.pop("клас"), "attrs": o}
        for a, role, b in snap.get("звʼязки", []):
            self.link(Ref(a), role, Ref(b))

    # --- службові
    def cls_of(self, r):
        return self.objs[r.oid]["cls"]

    def snapshot(self):
        w = copy.copy(self)
        w.objs = copy.deepcopy(self.objs)
        w.links = set(self.links)
        w.pre = None
        return w

    def _role(self, r, role):
        cls = self.cls_of(r)
        key = (cls, role)
        if key not in self.m.roles:
            raise OclError(f"клас {cls} не має ролі «{role}»")
        return self.m.roles[key]

    def targets(self, r, role):
        idx, d, mult, tcls = self._role(r, role)
        if d == "ab":
            return [Ref(b) for (i, a, b) in sorted(self.links) if i == idx and a == r.oid]
        return [Ref(a) for (i, a, b) in sorted(self.links) if i == idx and b == r.oid]

    def link(self, r, role, t):
        idx, d, mult, tcls = self._role(r, role)
        if self.cls_of(t) != tcls:
            raise OclError(f"роль «{role}» очікує {tcls}, отримано {self.cls_of(t)}")
        self.links.add((idx, r.oid, t.oid) if d == "ab" else (idx, t.oid, r.oid))

    def unlink(self, r, role, t=None):
        idx, d, mult, tcls = self._role(r, role)
        for (i, a, b) in list(self.links):
            if i != idx:
                continue
            mine, other = (a, b) if d == "ab" else (b, a)
            if mine == r.oid and (t is None or other == t.oid):
                self.links.discard((i, a, b))

    # --- інтерфейс для Evaluator
    def nav(self, r, name, pre):
        w = self.pre if (pre and self.pre is not None) else self
        if r.oid not in w.objs:
            return None
        cls = w.cls_of(r)
        if (cls, name) in w.m.defs:
            return Evaluator(w).ev(w.m.derive[(cls, name)], {"self": r})
        if name in w.m.attrs(cls):
            if (cls, name) in w.m.derive:
                return Evaluator(w).ev(w.m.derive[(cls, name)], {"self": r})
            return w.objs[r.oid]["attrs"].get(name)
        if (cls, name) in w.m.roles:
            ts = w.targets(r, name)
            return ts if upper(w.m.roles[(cls, name)][2]) > 1 else (ts[0] if ts else None)
        raise OclError(f"клас {cls} не має атрибута або ролі «{name}»")

    def all_instances(self, cls, pre=False):
        w = self.pre if (pre and self.pre is not None) else self
        if cls not in w.m.d["classes"]:
            raise OclError(f"клас «{cls}» відсутній у моделі")
        return [Ref(o) for o in sorted(w.objs) if w.objs[o]["cls"] == cls]

    def is_new(self, r):
        return isinstance(r, Ref) and r.oid in self.new

    def enum_ok(self, e, lit):
        return lit in self.m.d["enums"].get(e, [])

    def fn(self, name, args):
        if name == "тепер":
            return {"значення": self.clock.strftime("%Y-%m-%dT%H:%M")}
        if name == "черезХв":
            return {"значення": (self.clock + dt.timedelta(minutes=args[0])).strftime("%Y-%m-%dT%H:%M")}
        if name == "гроші":                      # значення типу даних Гроші в мові ефектів (підрозділ 7.2)
            return {"сума": args[0], "валюта": args[1]}
        if name == "новийНомер":
            self.counter["номер"] += 1
            return f"З-{self.counter['номер']:04d}"
        if name == "новийКод":
            self.counter["код"] += 1
            return {"значення": f"{(4821 + 1379 * self.counter['код']) % 10000:04d}"}
        raise OclError(f"невідома функція {name}()")

    def create(self, cls):
        if cls not in self.m.d["classes"] or cls in self.m.d["datatypes"]:
            raise OclError(f"клас «{cls}» відсутній у моделі (або є типом даних)")
        pref = cls[:3].lower()
        self.counter[pref] = self.counter.get(pref, 0) + 1
        oid = f"{pref}{self.counter[pref]}"
        self.objs[oid] = {"cls": cls, "attrs": {}}
        self.new.add(oid)
        return Ref(oid)

    def delete(self, r):
        self.links = {(i, a, b) for (i, a, b) in self.links if r.oid not in (a, b)}
        del self.objs[r.oid]


# ----------------------------------------------------------------------------- контракти
class Contract:
    def __init__(self, name, params, rtype, line):
        self.name, self.params, self.rtype, self.line = name, params, rtype, line
        self.uc, self.reqs, self.event, self.actor, self.changes = "", "", "", "", ""
        self.pre, self.post = [], []   # (імʼя, AST, текст, рядок)
        self.effect = []               # дерево дій: (рядок, текст, діти)


def split_top(s, sep=","):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out]


def parse_contracts(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    roles, contracts, errors = [], [], []
    i = 0
    while i < len(lines):
        raw = re.sub(r"\s--\s.*$|^--.*$", "", lines[i]).rstrip()
        s = raw.strip()
        if s == "ролі:":
            i += 1
            while lines[i].strip() != "кінець":
                t = lines[i].strip()
                if t and not t.startswith("--"):
                    roles.append(t)
                i += 1
        elif s.startswith("операція "):
            m = re.match(r"операція\s+(" + W + r")\s*\((.*)\)\s*(?::\s*(" + W + r"))?\s*$", s)
            if not m:
                errors.append((i + 1, "не вдалося розібрати заголовок операції"))
                i += 1
                continue
            params = []
            for p in split_top(m.group(2)):
                pn, _, pt = p.partition(":")
                params.append((pn.strip(), pt.strip()))
            c = Contract(m.group(1), params, m.group(3), i + 1)
            i += 1
            stack = []
            while i < len(lines) and lines[i].strip() != "кінець":
                raw = re.sub(r"\s--\s.*$|^\s*--.*$", "", lines[i]).rstrip()
                t = raw.strip()
                ind = len(raw) - len(raw.lstrip())
                if not t:
                    i += 1
                    continue
                kv = re.match(r"(прецедент|вимоги|подія|актор|зміни)\s*:\s*(.*)", t)
                pp = re.match(r"(pre|post)\s+(" + W + r")\s*:\s*(.*)", t)
                if kv and ind <= 2:
                    setattr(c, {"прецедент": "uc", "вимоги": "reqs", "подія": "event", "актор": "actor", "зміни": "changes"}[kv.group(1)],
                            kv.group(2).strip())
                    stack = []
                elif pp and ind <= 2:
                    try:
                        ast = ocl_parse(pp.group(3))
                    except OclError as e:
                        errors.append((i + 1, f"синтаксис OCL: {e}"))
                        ast = None
                    (c.pre if pp.group(1) == "pre" else c.post).append((pp.group(2), ast, pp.group(3), i + 1))
                    stack = []
                elif t == "ефект:":
                    stack = [(ind, c.effect)]
                elif stack:
                    while stack and ind <= stack[-1][0]:
                        stack.pop()
                    if not stack:
                        errors.append((i + 1, f"рядок поза блоком ефекту: «{t}»"))
                    else:
                        node = (i + 1, t, [])
                        stack[-1][1].append(node)
                        if t.endswith(":"):
                            stack.append((ind, node[2]))
                else:
                    errors.append((i + 1, f"нерозпізнаний рядок контракту: «{t}»"))
                i += 1
            contracts.append(c)
        elif s:
            errors.append((i + 1, f"нерозпізнаний рядок: «{s}»"))
        i += 1
    return roles, contracts, errors


ACT = [
    ("create", re.compile(r"створити\s+(" + W + r")\s*:\s*(" + W + r")$")),
    ("delete", re.compile(r"знищити\s+(.+)$")),
    ("set", re.compile(r"встановити\s+(" + W + r")\.(" + W + r")\s*:=\s*(.+)$")),
    ("link", re.compile(r"звʼязати\s+(" + W + r")\.(" + W + r")\s*(:=|\+=)\s*(.+)$")),
    ("unlink", re.compile(r"розірвати\s+(" + W + r")\.(" + W + r")(?:\s*-=\s*(.+))?$")),
    ("let", re.compile(r"нехай\s+(" + W + r")\s*:=\s*(.+)$")),
    ("for", re.compile(r"для\s+(" + W + r")\s+in\s+(.+):$")),
    ("if", re.compile(r"якщо\s+(.+):$")),
    ("result", re.compile(r"результат\s*:=\s*(.+)$")),
]


def classify(text):
    for k, rx in ACT:
        m = rx.match(text)
        if m:
            return k, m.groups()
    return None, None


# ----------------------------------------------------------------------------- статичні перевірки контрактів
def static_contracts(model, sm, contracts, findings, fname):
    def add(rule, line, msg, sev="помилка"):
        findings.append({"правило": rule, "файл": fname, "рядок": line, "серйозність": sev, "опис": msg})

    dom = model.d
    for c in contracts:
        types = {}
        for pn, pt in c.params:
            types[pn] = pt
            base = re.sub(r"^(Sequence|Set|Bag)\((.*)\)$", r"\2", pt)
            if not base.startswith("Tuple") and base not in dom["classes"] and base not in dom["enums"] and base not in PRIM:
                add("КО1", c.line, f"{c.name}: тип параметра «{pn} : {pt}» відсутній у моделі")
        if c.changes == "немає":
            if c.effect:
                add("КО2", c.line, f"{c.name}: оголошено «зміни: немає», але задано ефект")
        elif not c.post:
            add("КО2", c.line, f"{c.name}: контракт без постумов — зміну стану системи не визначено")
        exprs = [(n, a, ln) for (n, a, _, ln) in c.pre + c.post if a is not None]

        set_status, created, sets, links, link_pairs, conds = [], {}, {}, {}, [], []

        def walk(nodes):
            for (ln, t, kids) in nodes:
                k, g = classify(t)
                if k is None:
                    if any(w in t.lower() for w in OUTPUT_WORDS):
                        add("КО2", ln, f"{c.name}: «{t}» — вивід інформації актору не є зміною стану; "
                                       f"його місце — у повідомленні-відповіді SSD")
                    else:
                        add("КО1", ln, f"{c.name}: нерозпізнана дія ефекту «{t}»")
                    continue
                try:
                    if k == "create":
                        types[g[0]] = g[1]
                        created[g[0]] = (g[1], ln)
                        if g[1] not in dom["classes"]:
                            add("КО1", ln, f"{c.name}: клас «{g[1]}» відсутній у моделі")
                    elif k == "set":
                        exprs.append(("ефект", ocl_parse(g[2]), ln))
                        cls = types.get(g[0])
                        sets.setdefault(g[0], set()).add(g[1])
                        if cls in dom["classes"] and g[1] not in model.attrs(cls):
                            add("КО1", ln, f"{c.name}: клас {cls} не має атрибута «{g[1]}»")
                        elif cls in dom["classes"] and model.attrs(cls)[g[1]]["derived"]:
                            add("КО2", ln, f"{c.name}: «{t}» — похідний атрибут /{g[1]} обчислюється, "
                                           f"а не встановлюється ефектом (підрозділ 7.2)")
                        if g[1] == "статус":
                            lit = re.match(r"(" + W + r")::(" + W + r")", g[2])
                            set_status.append((g[0], lit.group(2) if lit else None, ln))
                    elif k == "link":
                        exprs.append(("ефект", ocl_parse(g[3]), ln))
                        cls = types.get(g[0])
                        links.setdefault(g[0], set()).add(g[1])
                        link_pairs.append((g[0], g[1], g[3].strip()))
                        if cls in dom["classes"] and (cls, g[1]) not in model.roles:
                            add("КО1", ln, f"{c.name}: клас {cls} не має ролі «{g[1]}»")
                    elif k == "unlink":
                        cls = types.get(g[0])
                        if cls in dom["classes"] and (cls, g[1]) not in model.roles:
                            add("КО1", ln, f"{c.name}: клас {cls} не має ролі «{g[1]}»")
                    elif k in ("let", "result", "if", "delete"):
                        exprs.append(("ефект", ocl_parse(g[-1]), ln))
                        if k == "if":
                            conds.append((ln, g[0]))
                    elif k == "for":
                        exprs.append(("ефект", ocl_parse(g[1]), ln))
                        types[g[0]] = None
                except OclError as e:
                    add("КО1", ln, f"{c.name}: синтаксис виразу: {e}")
                walk(kids)

        walk(c.effect)
        # КО9 — параметр, не використаний ні в умовах, ні в ефекті
        used_txt = " ".join(t for (_, _, t, _) in c.pre + c.post)
        def texts(nodes):
            return " ".join(t + " " + texts(k) for (_, t, k) in nodes)
        used_txt += " " + texts(c.effect)
        for pn, pt in c.params:
            if not re.search(r"(?<![\wʼ])" + re.escape(pn) + r"(?![\wʼ])", used_txt):
                add("КО9", c.line, f"{c.name}: параметр «{pn}» не використано ні в умовах, ні в ефекті — "
                                   f"інформацію, передану актором, втрачено", "попередження")
        # КО1 — імена у виразах
        for (n, a, ln) in exprs:
            for kind, nm in names_in(a):
                if kind == "nav" and not model.has_feature(nm):
                    add("КО1", ln, f"{c.name}: «{nm}» не є атрибутом чи роллю жодного класу моделі")
                elif kind == "enum":
                    e, lit = nm.split("::")
                    if lit not in dom["enums"].get(e, []):
                        add("КО1", ln, f"{c.name}: літерал {nm} відсутній у моделі")
                elif kind == "class" and nm not in dom["classes"]:
                    add("КО1", ln, f"{c.name}: клас «{nm}» відсутній у моделі")
        # КО3 — повнота створення: обовʼязкові атрибути й кінці асоціацій
        for var, (cls, ln) in created.items():
            for an, a in model.attrs(cls).items():
                if not a["derived"] and lower(a["mult"]) >= 1 and an not in sets.get(var, set()):
                    add("КО3", ln, f"{c.name}: новий екземпляр {var} : {cls} — не встановлено обовʼязковий "
                                   f"атрибут «{an}» [{a['mult']}]")
            for (k_cls, role), (idx, d, mult, tcls) in model.roles.items():
                if k_cls == cls and lower(mult) >= 1 and role not in links.get(var, set()):
                    # звʼязок може бути утворено з протилежного кінця: «звʼязати y.r += var»
                    back = any(t == var and (types.get(y), r) in model.roles and model.roles[(types.get(y), r)][0] == idx
                               for (y, r, t) in link_pairs)
                    if not back:
                        add("КО3", ln, f"{c.name}: новий екземпляр {var} : {cls} — не утворено обовʼязковий "
                                       f"звʼязок «{role}» з {tcls} [{mult}]")
        # КО4 — зміна стану і автомат
        pre_txt = " ".join(t for (_, _, t, _) in c.pre)
        cond_txt = pre_txt + " " + " ".join(t for (_, t) in conds)
        for var, lit, ln in set_status:
            if not c.event:
                add("КО4", ln, f"{c.name}: змінює статус на «{lit}», але не вказано подію автомата")
                continue
            trs = [t for t in sm["transitions"] if t["event"] == c.event]
            if not trs:
                add("КО4", ln, f"{c.name}: подія «{c.event}» відсутня в автоматі станів")
                continue
            to = [t for t in trs if t["dst"] == lit]
            if not to:
                add("КО4", ln, f"{c.name}: автомат не має переходу за подією «{c.event}» у стан «{lit}» "
                               f"(є: {', '.join(sorted({t['dst'] for t in trs}))})")
                continue
            srcs = {t["src"] for t in to}
            allowed = set(re.findall(r"статус\s*=\s*" + W + r"::(" + W + r")", pre_txt))
            if "[*]" in srcs:
                continue
            if not allowed:
                add("КО4", c.line, f"{c.name}: передумови не обмежують стан; автомат допускає «{c.event}» → «{lit}» "
                                   f"лише зі станів {', '.join(sorted(srcs))}")
            elif allowed - srcs:
                add("КО4", c.line, f"{c.name}: передумова дозволяє стани {', '.join(sorted(allowed - srcs))}, "
                                   f"з яких автомат не має переходу «{c.event}» → «{lit}»")
            for t in to:
                if t["guard"] and t["src"] in (allowed or srcs):
                    gv = re.findall(W, t["guard"])
                    gattr = [g for g in gv if model.has_feature(g)]
                    if gattr and not any(g in cond_txt for g in gattr):
                        add("КО4", c.line, f"{c.name}: перехід {t['src']} → {lit} має сторожову умову "
                                           f"[{t['guard']}], не відображену в передумовах", "попередження")


# ----------------------------------------------------------------------------- SSD
class Frag:
    def __init__(self, kind, guard, line):
        self.kind, self.guard, self.line = kind, guard, line
        self.operands = [(guard, [])]


def parse_ssd(path):
    d = {"file": Path(path).name, "parts": {}, "msgs": [], "frags": [], "uc": None, "excluded": {},
         "root": [], "refs": []}
    stack = [d["root"]]
    fstack = []
    for no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        cm = re.match(r"'\s*прецедент\s*:\s*(UC\d+(?:\s*,\s*UC\d+)*)", s)
        if cm:
            d["uc"] = [u.strip() for u in cm.group(1).split(",")]
            continue
        ex = re.match(r"'\s*поза SSD\s*:\s*(\S+?)\s*[—-]\s*(.*)", s)
        if ex:
            d["excluded"][ex.group(1)] = ex.group(2)
            continue
        if not s or s.startswith("'") or s.startswith("@") or s.startswith("skinparam") or s.startswith("hide"):
            continue
        p = re.match(r"(actor|participant|boundary|control|entity|database|collections|queue)\s+"
                     r"(?:\"([^\"]+)\"|(\S+))(?:\s+as\s+(\S+))?\s*(<<\s*([^>]+?)\s*>>)?", s)
        if p:
            name = p.group(2) or p.group(3)
            alias = p.group(4) or name
            d["parts"][alias] = {"kind": p.group(1), "name": name.lstrip(":"), "st": (p.group(6) or "").strip(),
                                 "line": no}
            continue
        f = re.match(r"(alt|opt|loop|break|par|critical|group|neg)\b\s*(.*)", s)
        if f:
            fr = Frag(f.group(1), f.group(2).strip(), no)
            d["frags"].append(fr)
            stack[-1].append(("frag", fr))
            fstack.append(fr)
            stack.append(fr.operands[0][1])
            continue
        if re.match(r"else\b", s) and fstack:
            fr = fstack[-1]
            stack.pop()
            fr.operands.append((s[4:].strip(), []))
            stack.append(fr.operands[-1][1])
            continue
        if s == "end" and fstack:
            fstack.pop()
            stack.pop()
            continue
        r = re.match(r"ref\s+over\s+(.+?)\s*:\s*(.+)", s)
        if r:
            d["refs"].append((r.group(2), no))
            continue
        m = re.match(r"(\[|\S+?)\s*(->>|-->|->|<--|<-)\s*(\]|[^\s:]+)\s*:\s*(.*)$", s)
        if m:
            src, arrow, dst, label = m.groups()
            if arrow.startswith("<"):
                src, dst = dst, src
                arrow = "-->" if arrow == "<--" else "->"
            mm = re.match(r"(" + W + r")\s*(?:\((.*)\))?", label.strip())
            msg = {"src": src, "dst": dst, "arrow": arrow, "label": label.strip(), "line": no,
                   "op": mm.group(1) if mm else label.strip(),
                   "args": split_top(mm.group(2)) if mm and mm.group(2) is not None else []}
            d["msgs"].append(msg)
            stack[-1].append(("msg", msg))
    return d


def system_alias(d):
    sys_ = [a for a, p in d["parts"].items() if p["st"].lower() in ("система", "system")]
    return sys_


def traces(items, sysa, limit=200):
    """Множина трас системних операцій (повідомлень до системи) — семантика взаємодій UML: послідовна
    композиція; alt — обʼєднання операндів; opt — 0 або 1 раз; loop — 0, 1 або 2 рази; break — операнд і завершення."""
    res = [((), False)]
    for kind, x in items:
        if kind == "msg":
            if x["dst"] in sysa and x["arrow"] != "-->":
                res = [(t + (x["op"],), e) if not e else (t, e) for t, e in res]
            continue
        fr = x
        bodies = [traces(ops, sysa, limit) for _, ops in fr.operands]
        if fr.kind == "alt":
            opts = [b for body in bodies for b in body]
            has_else = any(not g.strip("[] ") or g.strip("[] ") == "else" for g, _ in fr.operands[1:])
            if not has_else:          # жодна умова не істинна — фрагмент пропускається
                opts = [((), False)] + opts
        elif fr.kind == "opt":
            opts = [((), False)] + bodies[0]
        elif fr.kind == "loop":
            b = bodies[0]
            opts = [((), False)] + b + [(t1 + t2, e2) for t1, e1 in b for t2, e2 in b if not e1]
        elif fr.kind == "break":
            opts = [((), False)] + [(t, True) for t, _ in bodies[0]]
        else:
            opts = [b for body in bodies for b in body]
        new = []
        for t, e in res:
            if e:
                new.append((t, e))
                continue
            for t2, e2 in opts:
                new.append((t + t2, e2))
        res = list(dict.fromkeys(new))[:limit]
    return res


def parse_specs(path):
    specs = {}
    cur = None
    in_ext = False
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        h = re.match(r"#\s+(UC\d+)\s+(.*)", line)
        if h:
            cur = h.group(1)
            specs[cur] = {"title": h.group(2), "ext": [], "actor": "", "steps": []}
            in_ext = False
            continue
        if not cur:
            continue
        a = re.match(r"Основний актор:\s*(.*)", line)
        if a:
            specs[cur]["actor"] = a.group(1).strip()
        if line.startswith("Розширення:"):
            in_ext = True
            continue
        if line.startswith("Вимоги:"):
            in_ext = False
        st = re.match(r"(\d+)\.\s+(.*)", line)
        if st and not in_ext:
            specs[cur]["steps"].append((st.group(1), st.group(2)))
        e = re.match(r"(\*?\d*[а-яa-z])\.\s+(.*)", line)
        if e and in_ext:
            specs[cur]["ext"].append((e.group(1), e.group(2)))
    return specs


def uc_actors(paths):
    acts = set()
    for p in paths:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*actor\s+(?:\"([^\"]+)\"|(\S+))", line)
            if m:
                acts.add((m.group(1) or m.group(2)).replace("\\n", " "))
    return acts


def check_ssd(d, contracts, actors, specs, findings):
    def add(rule, line, msg, sev="помилка"):
        findings.append({"правило": rule, "файл": d["file"], "рядок": line, "серйозність": sev, "опис": msg})

    sysa = system_alias(d)
    if len(sysa) != 1:
        add("СП1", 1, f"очікується рівно одна лінія життя системи зі стереотипом «система», знайдено {len(sysa)}")
    for a, p in d["parts"].items():
        if a in sysa:
            continue
        if p["kind"] != "actor":
            add("СП2", p["line"], f"лінія життя «{p['name']}» ({p['kind']}) — внутрішній елемент системи; "
                                  f"SSD розглядає систему як чорну скриньку")
        elif actors and p["name"] not in actors:
            add("СП3", p["line"], f"актор «{p['name']}» відсутній у моделі прецедентів")
    cmap = {c.name: c for c in contracts}
    seen, called = set(), set()
    for m in d["msgs"]:
        to_sys, from_sys = m["dst"] in sysa, m["src"] in sysa
        if from_sys and m["dst"] in d["parts"] and m["arrow"] != "-->":
            called.add(m["dst"])
        if to_sys and m["arrow"] == "-->" and m["src"] not in called:
            add("СП9", m["line"], f"«{m['label']}»: відповідь (пунктир) від актора до системи — "
                                  f"вхідна подія має бути викликом або сигналом")
        if to_sys and m["arrow"] != "-->":
            seen.add(m["op"])
            toks = [t.lower() for t in re.findall(r"[A-ZА-ЯҐЄІЇ]?[a-zа-яґєіїʼ]+", m["op"])]
            if any(t.startswith(w) for t in toks for w in UI_WORDS):
                add("СП5", m["line"], f"«{m['op']}» — назва описує дію в інтерфейсі, а не намір актора")
            c = cmap.get(m["op"])
            if not c:
                add("СП4", m["line"], f"системна операція «{m['op']}» не має контракту")
            elif len(c.params) != len(m["args"]):
                add("СП4", m["line"], f"«{m['op']}»: {len(m['args'])} аргумент(и) у SSD, {len(c.params)} у контракті")
            else:
                for a, (pn, _) in zip(m["args"], c.params):
                    if a != pn:
                        add("СП4", m["line"], f"«{m['op']}»: аргумент «{a}» не збігається з параметром контракту «{pn}»",
                            "попередження")
        if not to_sys and not from_sys and m["src"] != "[" and m["dst"] != "]":
            add("СП6", m["line"], f"«{m['label']}»: повідомлення між «{m['src']}» і «{m['dst']}» оминає лінію життя системи — "
                                  f"не є системною подією",
                "попередження")
    for fr in d["frags"]:
        if fr.kind == "alt":
            for k, (g, _) in enumerate(fr.operands):
                last_else = k == len(fr.operands) - 1 and k > 0 and not g.strip("[] ")
                if not g.strip("[] ") and not last_else:
                    add("СП7", fr.line, "операнд фрагмента alt без сторожової умови")
    if not d["uc"]:
        add("СП10", 1, "у SSD не зазначено прецедент (коментар «' прецедент: UCn»)")
    elif specs is not None:
        guards = " ".join(g for fr in d["frags"] for g, _ in fr.operands)
        for uc in d["uc"]:
            sp = specs.get(uc)
            if not sp:
                add("СП10", 1, f"прецедент {uc} не має специфікації — розширення неможливо звірити", "попередження")
                continue
            for eid, etxt in sp["ext"]:
                key = f"{uc}.{eid}" if len(d["uc"]) > 1 else eid
                if not re.search(r"(^|[\s\[(])" + re.escape(key) + r"($|[\s:\]),])", guards)                         and key not in d["excluded"]:
                    add("СП8", 1, f"розширення {uc} {eid} («{etxt[:60]}») не відображене фрагментом "
                                  f"і не виключене явно")
    return seen


# ----------------------------------------------------------------------------- виконання сценаріїв
def resolve(v, env):
    if isinstance(v, str) and v.startswith("@"):
        k = v[1:]
        if k in env:
            return env[k]
        return Ref(k)
    if isinstance(v, str) and "::" in v and re.fullmatch(W + "::" + W, v):
        return v.split("::")[1]
    if isinstance(v, list):
        return [resolve(x, env) for x in v]
    if isinstance(v, dict):
        return {k: resolve(x, env) for k, x in v.items()}
    return v


def _var(env, name):
    if name not in env:
        raise OclError(f"змінну «{name}» не означено в ефекті")
    if not isinstance(env[name], Ref):
        raise OclError(f"змінна «{name}» не посилається на обʼєкт (значення {env[name]!r})")
    return env[name]


def run_effect(world, nodes, env, log):
    ev = Evaluator(world)
    for (ln, t, kids) in nodes:
        k, g = classify(t)
        if k == "create":
            env[g[0]] = world.create(g[1])
            log.append(f"створено {env[g[0]]!r} : {g[1]}")
        elif k == "delete":
            r = ev.ev(ocl_parse(g[0]), env)
            world.delete(r)
            log.append(f"знищено {r!r}")
        elif k == "set":
            obj = _var(env, g[0])
            if g[1] not in world.m.attrs(world.cls_of(obj)):
                raise OclError(f"клас {world.cls_of(obj)} не має атрибута «{g[1]}»")
            val = ev.ev(ocl_parse(g[2]), env)
            old = world.objs[obj.oid]["attrs"].get(g[1])
            world.objs[obj.oid]["attrs"][g[1]] = val
            if g[1] == "статус":
                log.append(f"статус {obj!r}: {old} → {val}")
        elif k == "link":
            obj = _var(env, g[0])
            val = ev.ev(ocl_parse(g[3]), env)
            if g[2] == ":=":
                world.unlink(obj, g[1])
            for x in (val if isinstance(val, list) else [val]):
                if x is not None:
                    world.link(obj, g[1], x)
        elif k == "unlink":
            obj = _var(env, g[0])
            if g[2]:
                val = ev.ev(ocl_parse(g[2]), env)
                for x in (val if isinstance(val, list) else [val]):
                    world.unlink(obj, g[1], x)
            else:
                world.unlink(obj, g[1])
        elif k == "let":
            env[g[0]] = ev.ev(ocl_parse(g[1]), env)
        elif k == "result":
            env["result"] = ev.ev(ocl_parse(g[0]), env)
        elif k == "for":
            for x in ev.as_coll(ev.ev(ocl_parse(g[1]), env)):
                env[g[0]] = x
                run_effect(world, kids, env, log)
        elif k == "if":
            if ev.ev(ocl_parse(g[0]), env):
                run_effect(world, kids, env, log)
        else:
            log.append(f"пропущено нерозпізнану дію «{t}» (рядок {ln})")


def frame_violations(world, allowed):
    """Зміни стану, не охоплені рамкою операції. Рамка — множина «Клас» (створення/знищення обʼєктів класу)
    і «Клас.властивість» (зміна атрибута або звʼязків ролі обʼєктів, що існували до операції)."""
    out, pre, m = [], world.pre, world.m
    for oid in sorted(pre.objs):
        if oid not in world.objs and pre.objs[oid]["cls"] not in allowed:
            out.append(f"знищено {oid} : {pre.objs[oid]['cls']}")
    for oid in sorted(world.objs):
        cls = world.objs[oid]["cls"]
        if oid in world.new:
            if cls not in allowed:
                out.append(f"створено {oid} : {cls}")
            continue
        a0, a1 = pre.objs[oid]["attrs"], world.objs[oid]["attrs"]
        for an in sorted(set(a0) | set(a1)):
            if a0.get(an) != a1.get(an) and f"{cls}.{an}" not in allowed:
                out.append(f"{oid}.{an}: {fmt_val(a0.get(an))} → {fmt_val(a1.get(an))}")
    for (i, a, b) in sorted(world.links ^ pre.links):
        if a in world.new or b in world.new:
            continue
        ends = [(k_cls, role) for (k_cls, role), (idx, d, _, _) in m.roles.items() if idx == i]
        ok = any(f"{k}.{r}" in allowed for (k, r) in ends)
        if not ok:
            names = "/".join(r for (_, r) in ends)
            out.append(f"звʼязок {a}–{b} ({names}) {'утворено' if (i, a, b) in world.links else 'розірвано'}")
    return out


def check_multiplicities(world):
    out = []
    m = world.m
    for oid in sorted(world.objs):
        o = world.objs[oid]
        cls = o["cls"]
        for an, a in m.attrs(cls).items():
            if not a["derived"] and lower(a["mult"]) >= 1 and o["attrs"].get(an) is None:
                out.append(f"{oid} : {cls} — атрибут «{an}» [{a['mult']}] не має значення")
        for (k_cls, role), (idx, d, mult, tcls) in m.roles.items():
            if k_cls != cls:
                continue
            n = len(world.targets(Ref(oid), role))
            if n < lower(mult) or n > upper(mult):
                out.append(f"{oid} : {cls} — роль «{role}»: {n} звʼязк., кратність {mult}")
    return out


def check_invariants(world):
    out = []
    ev = Evaluator(world)
    for cls, name, ast, _ in world.m.invs:
        if cls in world.m.d["datatypes"]:
            vals = [(f"{oid}.{an}", o["attrs"].get(an)) for oid, o in sorted(world.objs.items())
                    for an, a in world.m.attrs(o["cls"]).items() if a["type"] == cls and o["attrs"].get(an) is not None]
            for where, v in vals:
                try:
                    if not ev.ev(ast, {"self": v}):
                        out.append(f"{name} порушено для {where} = {v}")
                except OclError as e:
                    out.append(f"{name} не обчислюється для {where}: {e}")
            continue
        for r in world.all_instances(cls):
            try:
                if not ev.ev(ast, {"self": r}):
                    out.append(f"{name} порушено для {r!r}")
            except OclError as e:
                out.append(f"{name} не обчислюється для {r!r}: {e}")
    return out


def fmt_val(v):
    if isinstance(v, dict):
        return v.get("значення") or ", ".join(str(x) for x in v.values())
    if isinstance(v, float):
        return f"{v:.2f}".replace(".", ",")
    return str(v)


def to_object_puml(world, title, keep=None):
    """Знімок як діаграма обʼєктів PlantUML; нові обʼєкти позначено стереотипом «новий»."""
    out = [f"@startuml {title}", "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 13", "hide circle"]
    ids = [o for o in sorted(world.objs) if keep is None or o in keep]
    for oid in ids:
        o = world.objs[oid]
        st = " <<новий>>" if oid in world.new else ""
        out.append(f'object "{oid} : {o["cls"]}" as {oid}{st} {{')
        for an, a in world.m.attrs(o["cls"]).items():
            if a["derived"]:
                try:
                    v = Evaluator(world).ev(world.m.derive[(o["cls"], an)], {"self": Ref(oid)})
                    out.append(f"  /{an} = {fmt_val(v)}")
                except (OclError, KeyError):
                    pass
            elif an in o["attrs"]:
                out.append(f"  {an} = {fmt_val(o['attrs'][an])}")
        out.append("}")
    old = world.pre.links if world.pre is not None else world.links
    for (idx, a, b) in sorted(world.links):
        if a in ids and b in ids:
            _, ca, cb, ra, rb = next(x for x in world.m.assoc_of if x[0] == idx)
            arrow = "-[bold]-" if (idx, a, b) not in old else "--"
            out.append(f"{a} {arrow} {b} : {rb}")
    out.append("@enduml")
    return "\n".join(out) + "\n"


def run_scenario(path, model, sm, contracts, ssds, findings, base, dump=None):
    sc = json.loads(Path(path).read_text(encoding="utf-8"))
    name = Path(path).name
    snap = json.loads((Path(path).parent / sc["знімок"]).read_text(encoding="utf-8"))
    world = World(model, snap, sc.get("годинник", "2026-11-28T12:00"), sc.get("крок_хв", 5))
    cmap = {c.name: c for c in contracts}
    env_vars = {}
    rows = []

    def add(rule, step, msg, sev="помилка"):
        findings.append({"правило": rule, "файл": name, "рядок": step, "серйозність": sev, "опис": msg})

    inv0 = check_invariants(world) + check_multiplicities(world)
    for x in inv0:
        add("КО6", 0, f"початковий знімок: {x}")
    stepno = 0
    for seg in sc["сегменти"]:
        ops = tuple(st["оп"] for st in seg["кроки"])
        d = ssds.get(seg["ssd"])
        if d is None:
            add("СП11", 0, f"SSD «{seg['ssd']}» не передано для перевірки трас")
        else:
            tr = traces(d["root"], system_alias(d))
            if ops not in {t for t, _ in tr}:
                add("СП11", stepno + 1, f"послідовність {' → '.join(ops)} не є допустимою трасою {seg['ssd']}")
        for st in seg["кроки"]:
            stepno += 1
            c = cmap.get(st["оп"])
            row = {"крок": stepno, "операція": st["оп"], "ssd": seg["ssd"], "pre": "", "ефект": "", "post": "",
                   "інваріанти": "", "автомат": "", "очікування": st.get("очікування", "успіх")}
            rows.append(row)
            if not c:
                add("КО7", stepno, f"операція «{st['оп']}» не має контракту — виконання неможливе")
                row["pre"] = "немає контракту"
                continue
            env = {pn: resolve(st["арг"].get(pn), env_vars) for pn, _ in c.params}
            missing = [pn for pn, _ in c.params if pn not in st["арг"]]
            if missing:
                add("КО7", stepno, f"{c.name}: у сценарії не задано аргументи {', '.join(missing)}")
            ev = Evaluator(world)
            failed = []
            for pn, ast, txt, ln in c.pre:
                try:
                    if ast is None or not ev.ev(ast, env):
                        failed.append(pn)
                except OclError as e:
                    failed.append(pn)
                    add("КО1", stepno, f"{c.name} {pn}: {e}")
            exp = st.get("очікування", "успіх")
            if failed:
                row["pre"] = "хибна: " + ", ".join(failed)
                if exp == "успіх":
                    add("КО7", stepno, f"{c.name}: не виконано передумови {', '.join(failed)} в основному сценарії")
                elif exp.startswith("відмова") and exp.split(":")[-1].strip() not in ("відмова", *failed):
                    add("КО7", stepno, f"{c.name}: очікувалася відмова за {exp.split(':')[-1].strip()}, "
                                       f"хибні {', '.join(failed)}")
                world.clock += dt.timedelta(minutes=world.step)
                continue
            row["pre"] = "істинна"
            if exp.startswith("відмова"):
                add("КО7", stepno, f"{c.name}: очікувалася відмова ({exp}), але всі передумови істинні — "
                                   f"контракт не відхиляє розширення сценарію")
            # статус до
            status_before = {o: world.objs[o]["attrs"].get("статус") for o in world.objs}
            world.pre = world.snapshot()
            world.new = set()
            log = []
            n_links0, n_objs0 = len(world.links), len(world.objs)
            try:
                run_effect(world, c.effect, env, log)
            except OclError as e:
                add("КО5", stepno, f"{c.name}: помилка виконання ефекту: {e}")
                row["ефект"] = "помилка"
                world.pre = None
                continue
            for pn, _ in c.params:
                env[pn + "@pre"] = env[pn]
            row["ефект"] = (f"+{len(world.new)} обʼєкт., звʼязків {n_links0}→{len(world.links)}"
                            + (f", обʼєктів {n_objs0}→{len(world.objs)}" if len(world.objs) - len(world.new) != n_objs0 else ""))
            bad = []
            ev = Evaluator(world)
            for pn, ast, txt, ln in c.post:
                try:
                    if ast is None or not ev.ev(ast, env):
                        bad.append(pn)
                except OclError as e:
                    bad.append(pn)
                    add("КО5", stepno, f"{c.name} {pn}: {e}")
            if c.changes == "немає":
                if world.objs != world.pre.objs or world.links != world.pre.links:
                    bad.append("Н0_безЗмін")
            elif c.changes:                      # рамка операції (підрозділ 7.2): «зміни: Клас.властивість, Клас, …»
                for x in frame_violations(world, {s.strip() for s in c.changes.split(",")}):
                    add("КО10", stepno, f"{c.name}: зміна поза рамкою — {x}")
            row["post"] = ("істинні" if c.post else "без змін") if not bad else "хибні: " + ", ".join(bad)
            if bad:
                add("КО5", stepno, f"{c.name}: ефект не забезпечує постумов {', '.join(bad)}")
            viol = check_multiplicities(world)
            invs = check_invariants(world)
            row["інваріанти"] = "так" if not (viol or invs) else f"{len(viol) + len(invs)} поруш."
            for x in viol:
                add("КО6", stepno, f"після {c.name}: {x}")
            for x in invs:
                add("КО6", stepno, f"після {c.name}: {x}")
            # автомат
            moves = []
            for o, before in status_before.items():
                if o in world.objs:
                    after = world.objs[o]["attrs"].get("статус")
                    if after != before:
                        moves.append((o, before, after))
            for o in world.new:
                if world.objs[o]["attrs"].get("статус") is not None and o not in status_before:
                    moves.append((o, "[*]", world.objs[o]["attrs"]["статус"]))
            labels = []
            for o, a, b in moves:
                ok = [t for t in sm["transitions"] if t["src"] == a and t["dst"] == b and
                      (t["event"] == c.event or (c.event.startswith("after") and t["event"].startswith("after")))]
                labels.append(f"{a}→{b}")
                if not ok:
                    add("КО8", stepno, f"{c.name}: зміна стану {o}: {a} → {b} за подією «{c.event or '—'}» "
                                       f"не є переходом автомата")
            row["автомат"] = ", ".join(labels) or "—"
            if "як" in st:
                env_vars[st["як"]] = env.get("result")
            if dump and dump[0] == name and dump[1] == stepno:
                keep = set(world.new) | {x for (i, a1, b1) in world.links for x in (a1, b1)
                                         if a1 in world.new or b1 in world.new}
                Path(dump[2]).write_text(to_object_puml(world, Path(dump[2]).stem, keep), encoding="utf-8")
            world.pre = None
            world.clock += dt.timedelta(minutes=world.step)
    return {"сценарій": name, "назва": sc.get("назва", ""), "кроки": rows,
            "обʼєктів": len(world.objs), "звʼязків": len(world.links)}


# ----------------------------------------------------------------------------- головна
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--sm", required=True)
    ap.add_argument("--ocl")
    ap.add_argument("--uc", nargs="*", default=[])
    ap.add_argument("--specs")
    ap.add_argument("--contracts", required=True)
    ap.add_argument("--ssd", nargs="*", default=[])
    ap.add_argument("--scenario", nargs="*", default=[])
    ap.add_argument("--json")
    ap.add_argument("--objects", nargs=3, metavar=("СЦЕНАРІЙ", "КРОК", "ФАЙЛ"),
                    help="записати знімок після кроку сценарію як діаграму обʼєктів PlantUML")
    a = ap.parse_args()
    dump = (a.objects[0], int(a.objects[1]), a.objects[2]) if a.objects else None

    dom = parse_domain(a.model)
    sm = parse_sm(a.sm)
    roles, contracts, perr = parse_contracts(a.contracts)
    model = Model(dom, roles)
    if a.ocl:
        load_ocl(a.ocl, model)
    findings = [{"правило": "КО0", "файл": Path(a.contracts).name, "рядок": ln, "серйозність": "помилка", "опис": msg}
                for ln, msg in perr]
    static_contracts(model, sm, contracts, findings, Path(a.contracts).name)
    actors = uc_actors(a.uc)
    specs = parse_specs(a.specs) if a.specs else None
    ssds = {}
    used = set()
    for p in a.ssd:
        d = parse_ssd(p)
        ssds[d["file"]] = d
        used |= check_ssd(d, contracts, actors, specs, findings)
    for c in contracts:
        if a.ssd and c.name not in used:
            findings.append({"правило": "СП4", "файл": Path(a.contracts).name, "рядок": c.line,
                             "серйозність": "попередження",
                             "опис": f"контракт «{c.name}» не відповідає жодному повідомленню SSD"})
    runs = [run_scenario(p, model, sm, contracts, ssds, findings, Path(p).parent, dump) for p in a.scenario]

    out = sys.stdout
    print(f"Модель: {Path(a.model).name} ({len(dom['classes'])} класів, {len(dom['assocs'])} асоціацій, "
          f"ролей {len(model.roles)}); автомат: {Path(a.sm).name} ({len(sm['transitions'])} переходів); "
          f"інваріантів OCL: {len(model.invs)}, похідних: {len(model.derive)}", file=out)
    print(f"Контракти: {Path(a.contracts).name} — {len(contracts)} операцій; SSD: {len(ssds)}; "
          f"сценаріїв: {len(runs)}", file=out)
    for r in runs:
        print(f"\nСценарій {r['сценарій']}: {r['назва']}", file=out)
        print("  крок | операція | pre | ефект | post | інваріанти | автомат", file=out)
        for row in r["кроки"]:
            print(f"  {row['крок']:>2} | {row['операція']} | {row['pre']} | {row['ефект']} | {row['post']} | "
                  f"{row['інваріанти']} | {row['автомат']}", file=out)
    print("\nЗауваження:", file=out)
    order = {"помилка": 0, "попередження": 1}
    for f in sorted(findings, key=lambda f: (f["правило"][:2], int(re.sub(r"\D", "", f["правило"]) or 0),
                                             f["файл"], f["рядок"])):
        print(f"  [{f['правило']}] {f['файл']}:{f['рядок']} {f['серйозність']}: {f['опис']}", file=out)
    errs = sum(1 for f in findings if f["серйозність"] == "помилка")
    warns = len(findings) - errs
    by_rule = {}
    for f in findings:
        by_rule[f["правило"]] = by_rule.get(f["правило"], 0) + 1
    print(f"\nПідсумок: помилок {errs}, попереджень {warns}; за правилами: "
          + (", ".join(f"{k} — {v}" for k, v in sorted(by_rule.items(), key=lambda kv: (kv[0][:2], int(kv[0][2:] or 0))))
             or "немає"), file=out)
    if a.json:
        Path(a.json).write_text(json.dumps({"помилок": errs, "попереджень": warns, "за_правилами": by_rule,
                                            "сценарії": runs, "зауваження": findings,
                                            "операцій": len(contracts), "ssd": len(ssds)},
                                           ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
