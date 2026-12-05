"""Section 7.4. Generating OCL with a large language model and checking it.

  python -I chapters/ch07/code/p74/ocl_llm.py prompts                  - prompt sizes and recall of context selection
  python -I chapters/ch07/code/p74/ocl_llm.py run <configuration> [...] - requests to the LLM (Ollama), cache in runs/
  python -I chapters/ch07/code/p74/ocl_llm.py eval [configuration ...]  - check: Eclipse OCL + snapshot oracle
  python -I chapters/ch07/code/p74/ocl_llm.py show <configuration> <id> - prompt, answer and verdict of one task
  python -I chapters/ch07/code/p74/ocl_llm.py oracle                    - self-check of the oracle (reference and mutants)

A configuration is "en-strategy[-tT-sS]"; the strategies are
  B   - basic prompt: the specification only (the "basic prompt" of [Abukhalaf et al. 2023]);
  M   - full class model as PlantUML text (UML augmentation);
  S   - path: the subset of classes along the best simple path of the class graph (the idea of PathOCL,
        Jaccard over word stems);
  Sm  - the same, but the path is ranked by coverage of the specification words (modification of 7.4);
  P   - full model + three examples "specification -> OCL" (few-shot) from the same model, outside the test set;
  R   - P + up to three repair iterations driven by Eclipse OCL diagnostics (generate - check - repair);
  RA  - R + up to two iterations driven by the analyst's answer about a counterexample snapshot (human in the
        loop; the answer is simulated by the reference, so RA shows an upper bound, not the model's own quality).
  -tT - temperature (default 0), -sS - seed (default 1).
Check: (1) parsing and typing by Eclipse OCL against domain_v6.ecore (as in 7.1); (2) semantics - the value of
the constraint on every snapshot of the 7.3 space (1008), point and boundary perturbations; a candidate is
equivalent to the reference if on all snapshots both give the same answer "snapshot admissible / inadmissible".
"""
import collections
import copy
import hashlib
import itertools
import json
import math
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73"))
sys.stdout.reconfigure(encoding="utf-8")
from ocl_mini import Evaluator, OclError, Ref, parse as ocl_parse  # noqa: E402
from ssd_check import Model, World, check_multiplicities, load_ocl, parse_contracts  # noqa: E402
from model_evolution import parse_domain  # noqa: E402
import model_validate as mv  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
DOMAIN = ROOT / "chapters/ch07/code/p72/domain_v6.puml"
CT = ROOT / "chapters/ch07/code/p73/contracts_v6.ct"
REF_OCL = ROOT / "chapters/ch07/code/p73/delivery_v7.ocl"
ECORE = HERE / "domain_v6.ecore"
LLM = "qwen3:14b"
OLLAMA = "http://localhost:11434/api/chat"
W = r"[^\W\d]\w*"
DATA = json.loads((HERE / "dataset.json").read_text(encoding="utf-8"))["tasks"]

# ------------------------------------------------------------------------------------------ model
DOM = parse_domain(str(DOMAIN))
ROLES = parse_contracts(str(CT))[0]
MODEL = Model(DOM, ROLES)


def model_text(classes=None):
    """Class model as PlantUML text with role names on association ends.
    classes - a subset of classes (strategy S); data types and enumerations of attributes are added automatically."""
    cl = list(DOM["classes"]) if classes is None else list(classes)
    cl = [c for c in cl if c not in DOM["datatypes"]]
    need = set()
    for c in cl:
        for a in DOM["classes"][c].values():
            need.add(a["type"])
    for dt in list(need):
        if dt in DOM["datatypes"]:
            need |= {a["type"] for a in DOM["classes"][dt].values()}
    out = []
    for c in cl:
        out.append(f"class {c} {{")
        for n, a in DOM["classes"][c].items():
            m = f" [{a['mult']}]" if a["mult"] != "1" else ""
            out.append(f"  {'/' if a['derived'] else ''}{n} : {a['type']}{m}")
        out.append("}")
    for dt in sorted(d for d in DOM["datatypes"] if d in need or classes is None):
        out.append(f"class {dt} <<dataType>> {{")
        for n, a in DOM["classes"][dt].items():
            out.append(f"  {n} : {a['type']}")
        out.append("}")
    for e, lits in DOM["enums"].items():
        if e in need or classes is None:
            out.append(f"enum {e} {{ {', '.join(lits)} }}")
    for idx, a, b, ra, rb in MODEL.assoc_of:
        if a in cl and b in cl:
            x = DOM["assocs"][idx]
            out.append(f'{a} "{ra} {x["ma"]}" {x["kind"]} "{rb} {x["mb"]}" {b}')
    return "\n".join(out)


# ------------------------------------------------------------- context selection (strategy S)
def stems(text):
    """Word stems: lower case, camelCase split, first 5 letters (rough stemming)."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return {w[:5] for w in re.findall(r"[^\W\d_]\w*", text.lower()) if len(w) > 2}


def class_props(c):
    """Words of a class used for ranking: class name, attributes, roles, literals of attribute enumerations."""
    words = [c] + list(DOM["classes"][c])
    for a in DOM["classes"][c].values():
        words += DOM["enums"].get(a["type"], [])
    words += [r for (cc, r) in MODEL.roles if cc == c]
    return stems(" ".join(words))


def simple_paths(max_len=4):
    g = collections.defaultdict(set)
    for _, a, b, _, _ in MODEL.assoc_of:
        g[a].add(b)
        g[b].add(a)
    nodes = [c for c in DOM["classes"] if c not in DOM["datatypes"]]
    paths = [(n,) for n in nodes]
    frontier = list(paths)
    while frontier:
        nxt = []
        for p in frontier:
            for n in sorted(g[p[-1]]):
                if n not in p and len(p) < max_len:
                    nxt.append(p + (n,))
        paths += nxt
        frontier = nxt
    return paths


PATHS = simple_paths()


def select_path(spec, metric="jaccard"):
    """Best simple path: jaccard - |E&P|/|E+P| (as in PathOCL); cover - the share of specification words covered
    by the properties of the path |E&P|/|E| (ties: higher Jaccard, that is, the shorter path)."""
    e = stems(spec)
    best = None
    for p in PATHS:
        props = set().union(*(class_props(c) for c in p))
        j = len(e & props) / len(e | props)
        key = (j,) if metric == "jaccard" else (len(e & props) / len(e), j)
        if best is None or key > best[0]:
            best = (key, p)
    return best[0][-1], best[1]


# --------------------------------------------------------------------------------------- prompts
SYS = ("You are a systems analyst, an expert in UML 2.5.1 and OCL 2.4. Your task is to write a business rule stated in "
       "natural language as an OCL invariant for the given class model. Use only the class, attribute and association "
       "role names of the model. Answer with exactly one constraint of the form 'context <Class> inv: <expression>' "
       "between the tags <OCL> and </OCL>, without explanations.")
SYS_BASIC = "Write the business rule as an OCL invariant. Answer only with the constraint between the tags <OCL> and </OCL>."
LBL = ("Class model (PlantUML)", "Specification", "OCL constraint", "Examples")
SHOTS = [  # examples for P: the same model, rules outside the test set
    {"en": "The price of every product offered by a merchant is positive.",
     "ocl": "context Merchant inv: self.products->forAll(p | p.price.total > 0)"},
    {"en": "An order paid by card that is already being prepared has at least one payment.",
     "ocl": ("context Order inv: (self.paymentMethod = PaymentMethod::card and "
             "self.status = OrderStatus::preparing) implies self.payments->notEmpty()")},
    {"en": "The time of every payment is not later than the planned delivery time of its order.",
     "ocl": "context Payment inv: self.time.value <= self.order.delivery.plannedTime.value"},
]


def build_prompt(task, strat):
    spec = task["en"]
    m, s, o, ex = LBL
    if strat == "B":
        return SYS_BASIC, f"-- {s}\n{spec}\n-- {o}"
    if strat in ("S", "Sm"):
        ctx = model_text(select_path(spec, "jaccard" if strat == "S" else "cover")[1])
    else:
        ctx = model_text()
    user = f"-- {m}\n{ctx}\n"
    if strat in ("P", "R", "RA"):
        user += f"-- {ex}\n" + "\n".join(f"{s}: {x['en']}\n<OCL>{x['ocl']}</OCL>" for x in SHOTS) + "\n"
    user += f"-- {s}\n{spec}\n-- {o}"
    return SYS, user


def ollama(messages, temp, seed):
    body = json.dumps({"model": LLM, "think": False, "stream": False, "messages": messages,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 512, "num_ctx": 8192}}).encode()
    for attempt in range(6):                       # the Ollama server sometimes restarts - retry after a pause
        try:
            req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read())
            break
        except OSError:
            if attempt == 5:
                raise
            time.sleep(30)
    return {"text": d["message"]["content"], "prompt_tokens": d.get("prompt_eval_count"),
            "out_tokens": d.get("eval_count"), "sec": round(d.get("total_duration", 0) / 1e9, 2)}


def extract(text):
    """Constraint text from an answer: the <OCL> tag, otherwise a code block, otherwise the whole answer."""
    m = re.search(r"<OCL>(.*?)</OCL>", text, re.S | re.I) or re.search(r"<OCL>(.*)$", text, re.S | re.I)
    if not m:
        m = re.search(r"```(?:ocl)?\s*(.*?)```", text, re.S)
    s = (m.group(1) if m else text).strip()
    s = re.sub(r"```(?:ocl)?", "", s)
    s = re.sub(r"^\s*(end)?package\b.*$", "", s, flags=re.M)
    return s.strip()


def parse_conf(conf):
    m = re.fullmatch(r"en-(B|M|Sm|S|P|RA|R)(?:-t([\d.]+))?(?:-s(\d+))?", conf)
    if not m:
        raise SystemExit(f"Unknown configuration \"{conf}\"")
    return m.group(1), float(m.group(2) or 0), int(m.group(3) or 1)


def run_file(conf):
    return RUNS / f"{conf}.jsonl"


def load_run(conf):
    f = run_file(conf)
    if not f.exists():
        return {}
    return {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines()) if r}


# ------------------------------------------------------------------------------- Eclipse OCL
def split_constraints(text):
    """[(context, kind, body)] from the candidate text; several inv of one context are allowed."""
    t = "\n".join(re.sub(r"--.*", "", ln) for ln in text.splitlines())
    out = []
    for blk in re.split(r"\bcontext\b", t)[1:]:
        hm = re.match(r"\s*(" + W + r"(?:::" + W + r")?(?:\([^)]*\))?(?:\s*:\s*" + W + r")?)", blk)
        head = hm.group(1).strip() if hm else blk.split()[0]
        rest = blk[hm.end():] if hm else blk
        parts = re.split(r"\b(inv(?:\s+" + W + r")?\s*:|def\s*:|pre(?:\s+" + W + r")?\s*:|post(?:\s+" + W +
                         r")?\s*:|derive\s*:|init\s*:|body\s*:)", rest)
        for i in range(1, len(parts), 2):
            out.append((head, parts[i].strip(), parts[i + 1].strip()))
    return out


def typecheck(items):
    """items: [(name, text)] -> {name: (True, type) | (False, message)}. One JVM start for the whole set."""
    if not items:
        return {}
    blocks = []
    for name, text in items:
        cs = split_constraints(text)
        if not cs:
            blocks.append(f"# {name}#0\n{text if text.strip() else '(empty)'}")
            continue
        defs = [f"context {h} {k} {b}" for h, k, b in cs if k.startswith("def")]
        for i, (h, k, b) in enumerate(cs):
            if k.startswith("def"):
                continue
            blocks.append(f"# {name}#{i}\n" + "\n".join(defs + [f"context {h}\n{k} {b}"]))
    jobs = HERE / "_jobs.txt"
    jobs.write_text("\n====\n".join(blocks) + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-I", str(ROOT / "chapters/ch07/code/p71/run_ocl.py"), "OclTypeCheck.java",
                        str(ECORE), str(jobs)], capture_output=True, text=True, encoding="utf-8")
    res = {}
    lines = r.stdout.splitlines()
    for i, ln in enumerate(lines):
        m = re.match(r"(YES|ERR)\s+(.+?)#\d+(?:\s+:\s+(\S+))?\s*$", ln)
        if not m:
            continue
        name = m.group(2)
        if m.group(1) == "YES":
            ok = m.group(3) == "Boolean"
            prev = res.get(name, (True, ""))
            res[name] = (prev[0] and ok, prev[1] if not ok or not prev[0] else m.group(3)) if prev[0] else prev
            if not ok and prev[0]:
                res[name] = (False, f"the body has type {m.group(3)}, not Boolean")
        else:
            msg = lines[i + 1].strip() if i + 1 < len(lines) else "?"
            if res.get(name, (True,))[0]:
                res[name] = (False, msg)
    for name, text in items:
        res.setdefault(name, (False, "no constraint found in the answer"))
        m = NONSTD.search(text)
        if res[name][0] and m:          # the engine accepts it but types the expression as null (7.4.6, GE10)
            res[name] = (False, f"non-standard iterator ->{m.group(1)}(variable | expression): not in OCL 2.4; "
                                f"Eclipse OCL types it as null and lets the \"=\" comparison pass")
    return res


NONSTD = re.compile(r"->\s*(sum|max|min|size|count)\s*\(\s*" + W + r"\s*(?::\s*" + W + r"\s*)?\|")


# ----------------------------------------------------------------------------- snapshot oracle
class OracleWorld(World):
    """World that computes the derived attribute /total : Money (totalValue + currency of the merchant, as S1 in 7.2)."""

    def nav(self, r, name, pre):
        if name == "total" and r.oid in self.objs and self.cls_of(r) == "Order":
            items = self.targets(r, "items")
            s = sum(self.objs[p.oid]["attrs"]["price"]["total"] * self.objs[p.oid]["attrs"]["qty"] for p in items)
            sel = self.targets(r, "merchant")
            cur = self.objs[sel[0].oid]["attrs"]["minOrder"]["currency"] if sel else None
            return {"total": s, "currency": cur}
        return super().nav(r, name, pre)


def boundary():
    """Boundary perturbations (7.4): values at the limits of comparisons that the 7.3 space does not contain."""
    B, P = mv.BASE, mv.PAID
    sa, both, t, money = mv.set_attr, mv.both, mv.t, mv.money

    def other_done(o, links):          # the courier has one more delivery, already finished
        mv.busy_courier(o, links)
        o["dlv9"]["actualTime"] = t("12:30")
        o["o9"]["status"] = "delivered"

    def partial_refund(o, links):       # cancelled: payment 225, refund 100
        o["pay2"]["amount"] = money(100)

    def over_refund(o, links):          # payment 100 < refund 225
        o["pay1"]["amount"] = money(100)

    def second_distinct(o, links):
        mv.second_order("O-0002", "7300")(o, links)

    can = dict(P, status="cancelled", payments="payment+refund")
    return {
        "item price 0 (first ×2)": (B, both(sa("oi1", "qty", 2), sa("oi2", "price", money(0)))),
        "total equals the minimum (200)": (B, both(sa("oi1", "price", money(155)))),
        "actual time = creation time": (dict(B, status="delivered", actualTime="12:00"), None),
        "planned time = creation time": (dict(B, plannedTime="12:00"), None),
        "payment at the moment of creation": (P, sa("pay1", "time", t("12:00"))),
        "code of three digits": (B, sa("o1", "code", {"value": "620"})),
        "code of five digits": (B, sa("o1", "code", {"value": "62001"})),
        "cancelled, partial refund": (can, partial_refund),
        "refund exceeds payment (cancelled)": (can, over_refund),
        "the courier has one more finished delivery": (B, other_done),
        "second order with a different number and code": (B, second_distinct),
        "wallet payment, paid": (dict(P, method="wallet"), None),
        "cash, delivered, underpaid": (dict(B, status="delivered", actualTime="13:30", payments="partial"), None),
    }


def snapshots():
    out = []
    for combo in itertools.product(*mv.DIMS.values()):
        p = dict(zip(mv.DIMS, combo))
        out.append((f"{p['status']}/{p['method']}/courier {p['courier'] or '—'}/actTime {p['actualTime'] or '—'}/"
                    f"payments \"{p['payments']}\"/planned {p['plannedTime']}",
                    mv.order_snapshot(p["status"], p["method"], p["courier"], p["actualTime"], p["payments"],
                                      p["plannedTime"])))
    for name, f in list(mv.PERTURB.items()) + list(boundary().items()):
        b, f = f if isinstance(f, tuple) else (mv.BASE, f)
        out.append((f"perturbation: {name}", mv.order_snapshot(*b.values(), extra=f)))
    return out


SNAPS = None
WORLDS = None
STRUCT_OK = None


def worlds():
    global SNAPS, WORLDS, STRUCT_OK
    if WORLDS is None:
        SNAPS = snapshots()
        WORLDS = [OracleWorld(MODEL, s, mv.CLOCK0, 5) for _, s in SNAPS]
        STRUCT_OK = [not check_multiplicities(w) for w in WORLDS]
    return WORLDS


def mask(ref_vec):
    """Snapshots compared with the reference: all that satisfy the model multiplicities, plus those with a broken
    multiplicity that the reference itself forbids (I1 repeats the multiplicity 1..*). A snapshot "no delivery"
    is not a state of the model, and a divergence on it does not make a candidate wrong (decision of 7.4.4)."""
    worlds()
    return [ok or v is False for ok, v in zip(STRUCT_OK, ref_vec)]


def one(ev, ast, env):
    """Value on one object. By OCL 2.4 an invariant that evaluates to invalid (navigation from null, comparison
    with null) does not hold, so errors caused by null give False and all others give "E"."""
    try:
        return bool(ev.ev(ast, env))
    except OclError as e:
        if "null" in str(e) or "undefined" in str(e):
            return False
        raise


def holds(cls, ast, w):
    """Value of the constraint on a snapshot: True / False / 'E' (not evaluable)."""
    ev = Evaluator(w)
    try:
        if cls in DOM["datatypes"]:
            for oid, o in w.objs.items():
                for an, a in MODEL.attrs(o["cls"]).items():
                    v = o["attrs"].get(an)
                    if a["type"] == cls and v is not None and not one(ev, ast, {"self": v}):
                        return False
            return True
        if cls not in DOM["classes"]:
            raise OclError(f"class {cls} is missing")
        return all(one(ev, ast, {"self": r}) for r in w.all_instances(cls))
    except (OclError, KeyError, TypeError, ZeroDivisionError, RecursionError):
        return "E"


def vector(text):
    """Vector of candidate values on all snapshots (conjunction of all inv); def are taken into account."""
    cs = split_constraints(text)
    invs = [(h, b) for h, k, b in cs if k.startswith("inv")]
    if not invs:
        raise OclError("no invariant")
    saved = dict(MODEL.derive), set(MODEL.defs)
    try:
        for h, k, b in cs:
            if k.startswith("def"):
                dm = re.match(r"(" + W + r")\s*(?:\([^)]*\))?\s*:\s*[^=]+=\s*(.*)$", b, re.S)
                MODEL.derive[(h, dm.group(1))] = ocl_parse(dm.group(2))
                MODEL.defs.add((h, dm.group(1)))
        asts = [(h.split("::")[0], ocl_parse(b)) for h, b in invs]
        vec = []
        for w in worlds():
            vals = [holds(c, a, w) for c, a in asts]
            vec.append("E" if "E" in vals else all(vals))
        return vec
    finally:
        MODEL.derive.clear()
        MODEL.derive.update(saved[0])
        MODEL.defs.clear()
        MODEL.defs.update(saved[1])


REF = {}


def reference():
    if not REF:
        m = Model(DOM, ROLES)
        load_ocl(str(REF_OCL), m)
        defs = "context Order def: totalValue : Real = " \
               "self.items->collect(i | i.price.total * i.qty)->sum()\n"
        for cls, name, _, body in m.invs:
            # two rules are numbered G1; the cash rule has the code GE1 in the dataset and the book
            key = "GE1" if name == "G1_cashNoPaymentBeforeHandover" else name.split("_")[0]
            REF[key] = {"name": name, "text": defs + f"context {cls} inv {name}: {body}"}
        for k, r in REF.items():
            r["vec"] = vector(r["text"])
    return REF


def verdict(cand_vec, ref_vec):
    m = mask(ref_vec)
    cand_vec = [v for v, k in zip(cand_vec, m) if k]
    ref_vec = [v for v, k in zip(ref_vec, m) if k]
    if "E" in cand_vec:
        return "not evaluable"
    if cand_vec == ref_vec:
        return "equivalent"
    c = {i for i, v in enumerate(cand_vec) if v}
    r = {i for i, v in enumerate(ref_vec) if v}
    if c < r:
        return "stronger"
    if c > r:
        return "weaker"
    return "other"


def counterexample(cand_vec, ref_vec):
    for i, (a, b, k) in enumerate(zip(cand_vec, ref_vec, mask(ref_vec))):
        if k and a != b:
            return i
    return None


# --------------------------------------------------------------------------- text similarity
def trigram_cos(a, b):
    def grams(s):
        s = re.sub(r"\s+", " ", s.strip())
        return collections.Counter(s[i:i + 3] for i in range(len(s) - 2))
    ga, gb = grams(a), grams(b)
    dot = sum(ga[k] * gb[k] for k in ga)
    na, nb = math.sqrt(sum(v * v for v in ga.values())), math.sqrt(sum(v * v for v in gb.values()))
    return dot / (na * nb) if na and nb else 0.0


def body_only(text):
    cs = split_constraints(text)
    return " and ".join(b for _, k, b in cs if k.startswith("inv")) or text


# --------------------------------------------------------------------------------- commands
def cmd_prompts():
    print(f"Simple paths in the class graph (length <= 4 nodes): {len(PATHS)}")
    full = len(model_text())
    print(f"Full model (M): {full} characters")
    for metric, code in (("jaccard", "S"), ("cover", "Sm")):
        print(f"\nStrategy {code} ({metric}):")
        print(f"{'id':5} {'chars':>8}  {'recall':>7}  selected path (score)")
        rec, size = [], []
        for t in DATA:
            j, p = select_path(t["en"], metric)
            need = set(t["classes"])
            r = len(need & set(p)) / len(need) if need else 1.0
            rec.append(r)
            size.append(len(model_text(p)))
            print(f"{t['id']:5} {size[-1]:8}  {r:7.2f}  {' – '.join(p)} ({j:.3f})")
        print(f"Mean class selection recall: {sum(rec) / len(rec):.2f}; full selections {sum(r == 1 for r in rec)} "
              f"of {len(rec)}; mean size {sum(size) / len(size):.0f} characters ({100 * sum(size) / len(size) / full:.0f} % of M)")


def cmd_run(confs):
    RUNS.mkdir(exist_ok=True)
    for conf in confs:
        strat, temp, seed = parse_conf(conf)
        done = load_run(conf)
        base = None
        if strat == "R":
            base = load_run("en-P" + conf[len("en-R"):])
        if strat == "RA":
            base = load_run("en-R" + conf[len("en-RA"):])
        with run_file(conf).open("a", encoding="utf-8") as f:
            for t in DATA:
                if t["id"] in done:
                    continue
                rec = run_one(t, strat, temp, seed, base)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                print(f"{conf} {t['id']:4} {rec['rounds']} round(s) {rec['sec']:6.1f} s  {rec['ocl'][:90]!r}")


def run_one(t, strat, temp, seed, base):
    sys_p, user = build_prompt(t, "P" if strat in ("R", "RA") else strat)
    msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
    hist = []
    if base and t["id"] in base:                      # continue from the result of the previous strategy
        prev = base[t["id"]]
        msgs, hist = prev["messages"], prev["history"]
    else:
        r = ollama(msgs, temp, seed)
        msgs = msgs + [{"role": "assistant", "content": r["text"]}]
        hist = [dict(r, ocl=extract(r["text"]), kind="generation")]
    limit = {"R": 3, "RA": 2}.get(strat, 0)
    rounds = 0
    while rounds < limit:
        cur = hist[-1]["ocl"]
        ok, msg = typecheck([("k", cur)])["k"]
        if not ok:
            fb = f"The constraint fails the Eclipse OCL check: {msg}\nFix the constraint. Answer only <OCL>…</OCL>."
            kind = "repair (Eclipse OCL)"
        elif strat == "RA":
            ref = reference()[t["id"]]
            try:
                cv = vector(cur)
            except OclError:
                break
            i = counterexample(cv, ref["vec"])
            if i is None:
                break
            desc, want = SNAPS[i][0], ref["vec"][i]
            got = cv[i]
            fb = (f"The analyst checked the constraint on an object snapshot: {desc}. Your constraint says "
                  f"'{'valid' if got is True else 'invalid' if got is False else 'evaluation error'}', but by the rule "
                  f"the snapshot is {'valid' if want else 'invalid'}. Fix the constraint. Answer only <OCL>…</OCL>.")
            kind = "repair (analyst)"
        else:
            break
        msgs = msgs + [{"role": "user", "content": fb}]
        r = ollama(msgs, temp, seed)
        msgs = msgs + [{"role": "assistant", "content": r["text"]}]
        hist.append(dict(r, ocl=extract(r["text"]), kind=kind, feedback=fb))
        rounds += 1
    return {"id": t["id"], "model": LLM, "ocl": hist[-1]["ocl"], "rounds": len(hist),
            "sec": round(sum(h["sec"] for h in hist), 2), "prompt_tokens": hist[0]["prompt_tokens"],
            "messages": msgs, "history": hist}


def evaluate(conf, verbose=False):
    run = load_run(conf)
    ref = reference()
    items = [(t["id"], run[t["id"]]["ocl"]) for t in DATA if t["id"] in run]
    tc = typecheck(items)
    rows = []
    for tid, text in items:
        ok, msg = tc[tid]
        row = {"id": tid, "ocl": text, "valid": ok, "msg": "" if ok else msg, "rounds": run[tid]["rounds"],
               "prompt_tokens": run[tid]["prompt_tokens"], "sim": round(trigram_cos(body_only(text),
                                                                                       body_only(ref[tid]["text"])), 3)}
        if ok:
            try:
                v = vector(text)
                row["verdict"] = verdict(v, ref[tid]["vec"])
                i = counterexample(v, ref[tid]["vec"])
                row["witness"] = SNAPS[i][0] if i is not None else ""
            except OclError as e:
                row["verdict"] = "not evaluable"
                row["witness"] = str(e)
        else:
            row["verdict"] = "invalid"
        rows.append(row)
    return rows


def cmd_eval(confs):
    confs = confs or sorted(p.stem for p in RUNS.glob("*.jsonl"))
    confs = [c for c in confs if not c.startswith("_")]
    summary = {}
    for conf in confs:
        rows = evaluate(conf)
        n = len(rows)
        v = sum(r["valid"] for r in rows)
        c = sum(r["verdict"] == "equivalent" for r in rows)
        cnt = collections.Counter(r["verdict"] for r in rows)
        toks = [r["prompt_tokens"] for r in rows if r["prompt_tokens"]]
        summary[conf] = {"n": n, "valid": v, "correct": c, "verdicts": dict(cnt),
                         "prompt_tokens": round(sum(toks) / len(toks)) if toks else None,
                         "rounds": round(sum(r["rounds"] for r in rows) / n, 2) if n else 0, "rows": rows}
        print(f"\n=== {conf}: valid {v}/{n} ({100 * v / n:.1f} %), equivalent to the reference {c}/{n} "
              f"({100 * c / n:.1f} %); accuracy among valid {100 * c / v if v else 0:.1f} %; "
              f"mean prompt {summary[conf]['prompt_tokens']} tokens; rounds {summary[conf]['rounds']}")
        print("    verdicts: " + ", ".join(f"{k} {x}" for k, x in cnt.most_common()))
        for r in rows:
            mark = {"equivalent": "✓", "invalid": "✗"}.get(r["verdict"], "≠")
            print(f"  {mark} {r['id']:4} [{r['verdict']}] similarity {r['sim']:.2f}  {r['ocl'][:110]!r}")
            if r["msg"]:
                print(f"         Eclipse OCL: {r['msg'][:150]}")
            elif r.get("witness"):
                print(f"         divergence: {r['witness'][:150]}")
    out = HERE / "eval_summary.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    old.update(summary)
    out.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")


def nav_depth(n, env):
    """(depth, type): number of association traversals from the context class (as in [Attarwala et al. 2026])."""
    if not isinstance(n, tuple):
        return 0, None
    k = n[0]
    if k == "var":
        return 0, env.get(n[1])
    if k == "nav":
        d, t = nav_depth(n[1], env)
        if (t, n[2]) in MODEL.roles:
            return d + 1, MODEL.roles[(t, n[2])][3]
        if (t, n[2]) in MODEL.defs:
            return d + 1, None          # totalValue: items - one traversal
        a = MODEL.attrs(t).get(n[2]) if t else None
        return d, a["type"] if a else None
    if k == "call" and n[2] == "allInstances":
        return 0, n[1][1]
    if k == "iter":
        d, t = nav_depth(n[1], env)
        e2 = dict(env)
        for v in (n[3] if isinstance(n[3], tuple) else (n[3] or "_it",)):
            e2[v] = t
        bd, _ = nav_depth(n[4], e2)
        return max(d, bd), t
    best = 0
    for x in n[1:]:
        if isinstance(x, tuple):
            best = max(best, nav_depth(x, env)[0])
        elif isinstance(x, list):
            best = max([best] + [nav_depth(y, env)[0] for y in x])
    return best, None


def ref_depths():
    out = {}
    for k, r in reference().items():
        cs = [(h, b) for h, kk, b in split_constraints(r["text"]) if kk.startswith("inv")]
        h, b = cs[-1]
        out[k] = nav_depth(ocl_parse(b), {"self": h})[0]
    return out


def cmd_depth(conf):
    deps = ref_depths()
    rows = {r["id"]: r for r in evaluate(conf)}
    agg = {}
    for k, d in deps.items():
        a = agg.setdefault(str(d), {"n": 0, "ok": 0})
        a["n"] += 1
        a["ok"] += rows[k]["verdict"] == "equivalent"
    print("Navigation depth of the references: " + ", ".join(f"{k} {d}" for k, d in deps.items()))
    for d in sorted(agg):
        a = agg[d]
        a["pct"] = round(100 * a["ok"] / a["n"], 1)
        print(f"  depth {d}: correct {a['ok']}/{a['n']} ({a['pct']} %) in {conf}")
    agg["_conf"] = conf
    out = HERE / "eval_summary.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    old["_depth"] = agg
    out.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_guard(conf):
    """Choice among the attempts of an RA dialogue with "answer fixation": the last valid attempt that agrees with
    all snapshots the analyst has already been asked about is accepted (without using the full reference)."""
    run, ref = load_run(conf), reference()
    hist_items = [(f"{tid}@{i}", h["ocl"]) for tid, r in run.items() for i, h in enumerate(r["history"])]
    tc = typecheck(hist_items)
    rows, last_ok = [], 0
    for t in DATA:
        r = run[t["id"]]
        asked = []                    # indices of the snapshots shown to the analyst
        for h in r["history"]:
            m = re.search(r"object snapshot: (.*?)\. Your constraint", h.get("feedback", ""), re.S)
            if m:
                asked.append(next(i for i, (d, _) in enumerate(SNAPS or snapshots()) if d == m.group(1)))
        worlds()
        chosen = None
        for i, h in enumerate(r["history"]):
            ok = tc[f"{t['id']}@{i}"][0]
            if not ok:
                continue
            try:
                v = vector(h["ocl"])
            except OclError:
                continue
            if all(v[j] == ref[t["id"]]["vec"][j] for j in asked):
                chosen = (i, v)
        final = verdict(chosen[1], ref[t["id"]]["vec"]) if chosen else "invalid"
        last = evaluate_one(r["ocl"], t["id"])
        rows.append((t["id"], last, final, chosen[0] if chosen else None, len(r["history"])))
    c_last = sum(x[1] == "equivalent" for x in rows)
    c_guard = sum(x[2] == "equivalent" for x in rows)
    for tid, last, fin, i, n in rows:
        if last != fin:
            print(f"  {tid:4} last attempt: {last:15} -> with answer fixation: {fin} (attempt {i} of {n})")
    print(f"{conf}: equivalent - last attempt {c_last}/25, with answer fixation {c_guard}/25")


def evaluate_one(text, tid):
    ok, msg = typecheck([("x", text)])["x"]
    if not ok:
        return "invalid"
    try:
        return verdict(vector(text), reference()[tid]["vec"])
    except OclError:
        return "not evaluable"


def cmd_show(conf, tid):
    r = load_run(conf)[tid]
    for m in r["messages"]:
        print(f"--- {m['role']}\n{m['content']}")
    print("--- verdict")
    for row in evaluate(conf):
        if row["id"] == tid:
            print(json.dumps(row, ensure_ascii=False, indent=1))


def cmd_oracle():
    ref = reference()
    ws = worlds()
    print(f"Oracle snapshots: {len(ws)} (7.3 space - 1008, 7.3 perturbations - {len(mv.PERTURB)}, "
          f"7.4 boundary perturbations - {len(boundary())})")
    print(f"{'ref':6} {'admissible':>10} {'inadmissible':>12}")
    for k, r in ref.items():
        v = r["vec"]
        print(f"{k:6} {sum(x is True for x in v):10} {sum(x is False for x in v):12}" + ("  ERRORS" if "E" in v else ""))
    # control mutants: the oracle must distinguish typical "almost correct" variants
    muts = {
        "I2": "context Order inv: self.items->forAll(i | i.qty >= 0)",
        "I3": "context Order inv: self.items->forAll(i | i.price.total > 0)",
        "B6": "context Order inv: self.total.total > self.merchant.minOrder.total",
        "D1a": "context Delivery inv: self.actualTime.value >= self.order.createdAt.value",
        "K1": "context OrderCode inv: self.value.size() = 4",
        "P2": "context Order inv: self.status = OrderStatus::cancelled implies self.payments->exists(p | p.kind = PaymentKind::refund)",
        "Cr1": "context Courier inv: self.deliveries->size() <= 1",
        "T1": "context Delivery inv: self.plannedTime.value >= self.order.createdAt.value",
        "T2": "context Payment inv: self.time.value > self.order.createdAt.value",
        "G5": "context Order inv: self.paymentMethod <> PaymentMethod::cash implies self.payments->notEmpty()",
        "G9": "context Order inv: self.status = OrderStatus::paid implies self.paymentMethod = PaymentMethod::card",
        "U1": "context Order inv: Order.allInstances()->forAll(a, b | a <> b implies a.number <> b.number)",
    }
    print("\nControl variants (expected: all distinguished except U1, an equivalent wording):")
    for k, text in muts.items():
        v = vector(text)
        i = counterexample(v, ref[k]["vec"])
        print(f"  {k:4} {verdict(v, ref[k]['vec']):14} {('divergence: ' + SNAPS[i][0]) if i is not None else ''}")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "prompts":
        cmd_prompts()
    elif cmd == "run":
        cmd_run(args)
    elif cmd == "eval":
        cmd_eval(args)
    elif cmd == "show":
        cmd_show(*args)
    elif cmd == "guard":
        cmd_guard(args[0])
    elif cmd == "depth":
        cmd_depth(args[0])
    elif cmd == "oracle":
        cmd_oracle()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
