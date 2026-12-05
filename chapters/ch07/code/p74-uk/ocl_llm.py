"""FOR UKRAINIAN TEXT: the recorded experiment works on the Ukrainian model, specifications and logs (runs/);
it uses the frozen Ukrainian files of sections 7.1–7.3 (p71-uk, p72-uk, p73-uk). Messages are Ukrainian.

Підрозділ 7.4. Генерація OCL за допомогою великої мовної моделі та її перевірка.

  python -I chapters/ch07/code/p74/ocl_llm.py prompts                      — розміри запитів і повнота відбору контексту
  python -I chapters/ch07/code/p74/ocl_llm.py run <конфігурація> [...]     — запити до LLM (Ollama), кеш у runs/
  python -I chapters/ch07/code/p74/ocl_llm.py eval [конфігурація ...]      — перевірка: Eclipse OCL + оракул знімків
  python -I chapters/ch07/code/p74/ocl_llm.py show <конфігурація> <id>     — запит, відповідь і вердикт одного завдання
  python -I chapters/ch07/code/p74/ocl_llm.py oracle                       — самоперевірка оракула (еталон і мутанти)

Конфігурація — «мова-стратегія[-tT-sS]»: мова uk | en; стратегія
  Б  — базовий запит: лише специфікація (як «basic prompt» у [Abukhalaf et al. 2023]);
  М  — повна модель класів у тексті PlantUML (UML-augmentation);
  Ш  — шлях: підмножина класів уздовж найкращого простого шляху графа класів (ідея PathOCL, Jaccard за основами слів);
  Шп — те саме, але шлях ранжується за покриттям слів специфікації (модифікація, запропонована в 7.4);
  П  — повна модель + три приклади «специфікація → OCL» (few-shot) з тієї самої моделі, не з тестового набору;
  Р  — П + до трьох ітерацій ремонту за діагностикою Eclipse OCL (генерація — перевірка — ремонт);
  РА — Р + до двох ітерацій за відповіддю аналітика на контрприклад-знімок (людина в контурі; відповідь
       імітує еталон, тому РА показує верхню межу, а не самостійну якість моделі).
  -tT — температура (типово 0), -sS — зерно (типово 1).
Перевірка: (1) розбір і типізація Eclipse OCL проти domain_v6.ecore (як у 7.1); (2) семантика — значення
обмеження на кожному знімку простору 7.3 (1008), точкових і граничних збурень; кандидат еквівалентний еталону,
якщо на всіх знімках обидва дають однакову відповідь «знімок допустимий / недопустимий».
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
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73-uk"))
sys.stdout.reconfigure(encoding="utf-8")
from ocl_mini_uk import Evaluator, OclError, Ref, parse as ocl_parse  # noqa: E402
from ssd_check_uk import Model, World, check_multiplicities, load_ocl, parse_contracts  # noqa: E402
from model_evolution_uk import parse_domain  # noqa: E402
import model_validate as mv  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
DOMAIN = ROOT / "chapters/ch07/code/p72-uk/domain_v6.puml"
CT = ROOT / "chapters/ch07/code/p73-uk/contracts_v6.ct"
REF_OCL = ROOT / "chapters/ch07/code/p73-uk/delivery_v7.ocl"
ECORE = HERE / "domain_v6.ecore"
LLM = "qwen3:14b"
OLLAMA = "http://localhost:11434/api/chat"
W = r"[^\W\d][\wʼ]*"
DATA = json.loads((HERE / "dataset.json").read_text(encoding="utf-8"))["завдання"]

# ------------------------------------------------------------------------------------------ модель
DOM = parse_domain(str(DOMAIN))
ROLES = parse_contracts(str(CT))[0]
MODEL = Model(DOM, ROLES)


def model_text(classes=None):
    """Модель класів у текстовому поданні PlantUML з іменами ролей на кінцях асоціацій.
    classes — підмножина класів (стратегія Ш); типи даних і переліки атрибутів додаються автоматично."""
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


# ---------------------------------------------------------------- відбір контексту (стратегія Ш)
def stems(text):
    """Основи слів: нижній регістр, розбиття camelCase, перші 5 літер (грубий стемінг для української)."""
    text = re.sub(r"([a-zа-яіїєґʼ])([A-ZА-ЯІЇЄҐ])", r"\1 \2", text)
    return {w[:5] for w in re.findall(r"[^\W\d_][\wʼ]*", text.lower()) if len(w) > 2}


def class_props(c):
    """Слова класу для ранжування: імʼя класу, атрибути, ролі, літерали переліків атрибутів."""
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
    """Найкращий простий шлях: jaccard — |E∩P|/|E∪P| (як у PathOCL); cover — частка слів специфікації,
    покритих властивостями шляху |E∩P|/|E| (за рівності — вищий Jaccard, тобто коротший шлях)."""
    e = stems(spec)
    best = None
    for p in PATHS:
        props = set().union(*(class_props(c) for c in p))
        j = len(e & props) / len(e | props)
        key = (j,) if metric == "jaccard" else (len(e & props) / len(e), j)
        if best is None or key > best[0]:
            best = (key, p)
    return best[0][-1], best[1]


# --------------------------------------------------------------------------------------- запити
SYS = {
    "uk": ("Ти — системний аналітик, експерт з UML 2.5.1 і OCL 2.4. Твоє завдання — записати бізнес-правило, "
           "сформульоване природною мовою, як інваріант OCL для заданої моделі класів. Використовуй лише імена класів, "
           "атрибутів і ролей асоціацій з моделі. Відповідь — лише одне обмеження у вигляді «context <Клас> inv: <вираз>» "
           "між тегами <OCL> і </OCL>, без пояснень."),
    "en": ("You are a systems analyst, an expert in UML 2.5.1 and OCL 2.4. Your task is to write a business rule stated in "
           "natural language as an OCL invariant for the given class model. Use only the class, attribute and association "
           "role names of the model. Answer with exactly one constraint of the form 'context <Class> inv: <expression>' "
           "between the tags <OCL> and </OCL>, without explanations."),
}
SYS_BASIC = {
    "uk": "Запиши бізнес-правило як інваріант OCL. Відповідь — лише обмеження між тегами <OCL> і </OCL>.",
    "en": "Write the business rule as an OCL invariant. Answer only with the constraint between the tags <OCL> and </OCL>.",
}
LBL = {"uk": ("Модель класів (PlantUML)", "Специфікація", "Обмеження OCL", "Приклади"),
       "en": ("Class model (PlantUML)", "Specification", "OCL constraint", "Examples")}
SHOTS = [  # приклади для П: та сама модель, правила поза тестовим набором
    {"uk": "Ціна кожного товару, який пропонує продавець, додатна.",
     "en": "The price of every product offered by a seller is positive.",
     "ocl": "context Продавець inv: self.товари->forAll(т | т.ціна.сума > 0)"},
    {"uk": "Замовлення, оплачене карткою, яке вже готується, має хоча б один платіж.",
     "en": "An order paid by card that is already being prepared has at least one payment.",
     "ocl": ("context Замовлення inv: (self.спосібОплати = СпосібОплати::картка and "
             "self.статус = СтатусЗамовлення::готується) implies self.платежі->notEmpty()")},
    {"uk": "Час кожного платежу не пізніший за плановий час доставки його замовлення.",
     "en": "The time of every payment is not later than the planned delivery time of its order.",
     "ocl": "context Платіж inv: self.час.значення <= self.замовлення.доставка.плановийЧас.значення"},
]


def build_prompt(task, lang, strat):
    spec = task[lang]
    m, s, o, ex = LBL[lang]
    if strat == "Б":
        return SYS_BASIC[lang], f"-- {s}\n{spec}\n-- {o}"
    if strat in ("Ш", "Шп"):
        ctx = model_text(select_path(spec, "jaccard" if strat == "Ш" else "cover")[1])
    else:
        ctx = model_text()
    user = f"-- {m}\n{ctx}\n"
    if strat in ("П", "Р", "РА"):
        user += f"-- {ex}\n" + "\n".join(f"{s}: {x[lang]}\n<OCL>{x['ocl']}</OCL>" for x in SHOTS) + "\n"
    user += f"-- {s}\n{spec}\n-- {o}"
    return SYS[lang], user


def ollama(messages, temp, seed):
    body = json.dumps({"model": LLM, "think": False, "stream": False, "messages": messages,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 512, "num_ctx": 8192}}).encode()
    for attempt in range(6):                       # сервер Ollama інколи перезапускається — повтор із паузою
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
    """Текст обмеження з відповіді: тег <OCL>, інакше блок коду, інакше вся відповідь."""
    m = re.search(r"<OCL>(.*?)</OCL>", text, re.S | re.I) or re.search(r"<OCL>(.*)$", text, re.S | re.I)
    if not m:
        m = re.search(r"```(?:ocl)?\s*(.*?)```", text, re.S)
    s = (m.group(1) if m else text).strip()
    s = re.sub(r"```(?:ocl)?", "", s)
    s = re.sub(r"^\s*(end)?package\b.*$", "", s, flags=re.M)
    return s.strip()


def parse_conf(conf):
    m = re.fullmatch(r"(uk|en)-(Б|М|Шп|Ш|П|Р|РА)(?:-t([\d.]+))?(?:-s(\d+))?", conf)
    if not m:
        raise SystemExit(f"Невідома конфігурація «{conf}»")
    return m.group(1), m.group(2), float(m.group(3) or 0), int(m.group(4) or 1)


def run_file(conf):
    return RUNS / f"{conf}.jsonl"


def load_run(conf):
    f = run_file(conf)
    if not f.exists():
        return {}
    return {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines()) if r}


# ------------------------------------------------------------------------------- Eclipse OCL
def split_constraints(text):
    """[(контекст, вид, тіло)] з тексту кандидата; кілька inv одного контексту допускаються."""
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
    """items: [(імʼя, текст)] → {імʼя: (True, тип) | (False, повідомлення)}. Один запуск JVM на весь набір."""
    if not items:
        return {}
    blocks = []
    for name, text in items:
        cs = split_constraints(text)
        if not cs:
            blocks.append(f"# {name}#0\n{text if text.strip() else '(порожньо)'}")
            continue
        defs = [f"context {h} {k} {b}" for h, k, b in cs if k.startswith("def")]
        for i, (h, k, b) in enumerate(cs):
            if k.startswith("def"):
                continue
            blocks.append(f"# {name}#{i}\n" + "\n".join(defs + [f"context {h}\n{k} {b}"]))
    jobs = HERE / "_jobs.txt"
    jobs.write_text("\n====\n".join(blocks) + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-I", str(ROOT / "chapters/ch07/code/p71-uk/run_ocl.py"), "OclTypeCheck.java",
                        str(ECORE), str(jobs)], capture_output=True, text=True, encoding="utf-8")
    res = {}
    lines = r.stdout.splitlines()
    for i, ln in enumerate(lines):
        m = re.match(r"(ТАК|ПОМ)\s+(.+?)#\d+(?:\s+:\s+(\S+))?\s*$", ln)
        if not m:
            continue
        name = m.group(2)
        if m.group(1) == "ТАК":
            ok = m.group(3) == "Boolean"
            prev = res.get(name, (True, ""))
            res[name] = (prev[0] and ok, prev[1] if not ok or not prev[0] else m.group(3)) if prev[0] else prev
            if not ok and prev[0]:
                res[name] = (False, f"тип тіла {m.group(3)}, а не Boolean")
        else:
            msg = lines[i + 1].strip() if i + 1 < len(lines) else "?"
            if res.get(name, (True,))[0]:
                res[name] = (False, msg)
    for name, text in items:
        res.setdefault(name, (False, "обмеження не знайдено у відповіді"))
        m = NONSTD.search(text)
        if res[name][0] and m:          # рушій приймає, але типізує вираз як null (п. 7.4.6, Г10)
            res[name] = (False, f"нестандартний ітератор ->{m.group(1)}(змінна | вираз): в OCL 2.4 немає; "
                                f"Eclipse OCL типізує його як null і пропускає порівняння «=»")
    return res


NONSTD = re.compile(r"->\s*(sum|max|min|size|count)\s*\(\s*" + W + r"\s*(?::\s*" + W + r"\s*)?\|")


# ----------------------------------------------------------------------------- оракул знімків
class OracleWorld(World):
    """World з обчисленням похідного атрибута /сума : Гроші (сумаЗначення + валюта продавця, як С1 у 7.2)."""

    def nav(self, r, name, pre):
        if name == "сума" and r.oid in self.objs and self.cls_of(r) == "Замовлення":
            items = self.targets(r, "позиції")
            s = sum(self.objs[p.oid]["attrs"]["ціна"]["сума"] * self.objs[p.oid]["attrs"]["кількість"] for p in items)
            sel = self.targets(r, "продавець")
            cur = self.objs[sel[0].oid]["attrs"]["мінімальнаСума"]["валюта"] if sel else None
            return {"сума": s, "валюта": cur}
        return super().nav(r, name, pre)


def boundary():
    """Граничні збурення (підрозділ 7.4): значення на межі порівнянь, яких немає в просторі 7.3."""
    B, P = mv.BASE, mv.PAID
    sa, both, t, money = mv.set_attr, mv.both, mv.t, mv.money

    def other_done(o, links):          # курʼєр має ще одну, вже завершену доставку
        mv.busy_courier(o, links)
        o["дос9"]["фактичнийЧас"] = t("12:30")
        o["з9"]["статус"] = "доставлено"

    def partial_refund(o, links):       # скасоване: оплата 225, повернення 100
        o["пл2"]["сума"] = money(100)

    def over_refund(o, links):          # оплата 100 < повернення 225
        o["пл1"]["сума"] = money(100)

    def second_distinct(o, links):
        mv.second_order("З-0002", "7300")(o, links)

    can = dict(P, статус="скасовано", платежі="оплата+повернення")
    return {
        "ціна позиції 0 (перша ×2)": (B, both(sa("пз1", "кількість", 2), sa("пз2", "ціна", money(0)))),
        "сума дорівнює мінімальній (200)": (B, both(sa("пз1", "ціна", money(155)))),
        "фактичний час = час створення": (dict(B, статус="доставлено", фактичнийЧас="12:00"), None),
        "плановий час = час створення": (dict(B, плановийЧас="12:00"), None),
        "платіж у момент створення": (P, sa("пл1", "час", t("12:00"))),
        "код з трьох цифр": (B, sa("з1", "код", {"значення": "620"})),
        "код з пʼяти цифр": (B, sa("з1", "код", {"значення": "62001"})),
        "скасоване, часткове повернення": (can, partial_refund),
        "повернення перевищує оплату (скасоване)": (can, over_refund),
        "курʼєр має ще одну завершену доставку": (B, other_done),
        "друге замовлення з іншими номером і кодом": (B, second_distinct),
        "оплата гаманцем, оплачено": (dict(P, спосіб="гаманець"), None),
        "готівка, доставлено, недоплата": (dict(B, статус="доставлено", фактичнийЧас="13:30", платежі="часткова"), None),
    }


def snapshots():
    out = []
    for combo in itertools.product(*mv.DIMS.values()):
        p = dict(zip(mv.DIMS, combo))
        out.append((f"{p['статус']}/{p['спосіб']}/курʼєр {p['курʼєр'] or '—'}/фактЧас {p['фактичнийЧас'] or '—'}/"
                    f"платежі «{p['платежі']}»/плановий {p['плановийЧас']}",
                    mv.order_snapshot(p["статус"], p["спосіб"], p["курʼєр"], p["фактичнийЧас"], p["платежі"],
                                      p["плановийЧас"])))
    for name, f in list(mv.PERTURB.items()) + list(boundary().items()):
        b, f = f if isinstance(f, tuple) else (mv.BASE, f)
        out.append((f"збурення: {name}", mv.order_snapshot(*b.values(), extra=f)))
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
    """Знімки для порівняння з еталоном: усі, що задовольняють кратності моделі, і ті з порушеною кратністю,
    які забороняє сам еталон (І1 повторює кратність 1..*). Знімок «доставки немає» не є станом моделі,
    і розбіжність на ньому не робить кандидата хибним (рішення п. 7.4.4)."""
    worlds()
    return [ok or v is False for ok, v in zip(STRUCT_OK, ref_vec)]


def one(ev, ast, env):
    """Значення на одному обʼєкті. За OCL 2.4 інваріант, що обчислюється в invalid (навігація від null,
    порівняння з null), не виконується — тому помилки через null дають False, а інші — «E»."""
    try:
        return bool(ev.ev(ast, env))
    except OclError as e:
        if "null" in str(e) or "невизначен" in str(e):
            return False
        raise


def holds(cls, ast, w):
    """Значення обмеження на знімку: True / False / 'E' (не обчислюється)."""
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
            raise OclError(f"клас {cls} відсутній")
        return all(one(ev, ast, {"self": r}) for r in w.all_instances(cls))
    except (OclError, KeyError, TypeError, ZeroDivisionError, RecursionError):
        return "E"


def vector(text):
    """Вектор значень кандидата на всіх знімках (кон'юнкція всіх inv); def враховуються."""
    cs = split_constraints(text)
    invs = [(h, b) for h, k, b in cs if k.startswith("inv")]
    if not invs:
        raise OclError("немає інваріанта")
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
        defs = "context Замовлення def: сумаЗначення : Real = " \
               "self.позиції->collect(п | п.ціна.сума * п.кількість)->sum()\n"
        for cls, name, _, body in m.invs:
            REF[name.split("_")[0]] = {"name": name, "text": defs + f"context {cls} inv {name}: {body}"}
        for k, r in REF.items():
            r["vec"] = vector(r["text"])
    return REF


def verdict(cand_vec, ref_vec):
    m = mask(ref_vec)
    cand_vec = [v for v, k in zip(cand_vec, m) if k]
    ref_vec = [v for v, k in zip(ref_vec, m) if k]
    if "E" in cand_vec:
        return "не обчислюється"
    if cand_vec == ref_vec:
        return "еквівалентне"
    c = {i for i, v in enumerate(cand_vec) if v}
    r = {i for i, v in enumerate(ref_vec) if v}
    if c < r:
        return "сильніше"
    if c > r:
        return "слабше"
    return "інше"


def counterexample(cand_vec, ref_vec):
    for i, (a, b, k) in enumerate(zip(cand_vec, ref_vec, mask(ref_vec))):
        if k and a != b:
            return i
    return None


# --------------------------------------------------------------------------- текстова схожість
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


# --------------------------------------------------------------------------------- команди
def cmd_prompts():
    print(f"Простих шляхів у графі класів (довжина ≤ 4 вузлів): {len(PATHS)}")
    full = len(model_text())
    print(f"Повна модель (М): {full} символів")
    for metric, code in (("jaccard", "Ш"), ("cover", "Шп")):
        print(f"\nСтратегія {code} ({metric}):")
        print(f"{'id':5} {'символів':>8}  {'повнота':>7}  вибраний шлях (оцінка)")
        rec, size = [], []
        for t in DATA:
            j, p = select_path(t["uk"], metric)
            need = set(t["класи"])
            r = len(need & set(p)) / len(need) if need else 1.0
            rec.append(r)
            size.append(len(model_text(p)))
            print(f"{t['id']:5} {size[-1]:8}  {r:7.2f}  {' – '.join(p)} ({j:.3f})")
        print(f"Середня повнота відбору класів: {sum(rec) / len(rec):.2f}; повних відборів {sum(r == 1 for r in rec)} "
              f"з {len(rec)}; середній розмір {sum(size) / len(size):.0f} символів ({100 * sum(size) / len(size) / full:.0f} % від М)")


def cmd_run(confs):
    RUNS.mkdir(exist_ok=True)
    for conf in confs:
        lang, strat, temp, seed = parse_conf(conf)
        done = load_run(conf)
        base = None
        if strat == "Р":
            base = load_run(f"{lang}-П" + conf[len(f"{lang}-Р"):])
        if strat == "РА":
            base = load_run(f"{lang}-Р" + conf[len(f"{lang}-РА"):])
        with run_file(conf).open("a", encoding="utf-8") as f:
            for t in DATA:
                if t["id"] in done:
                    continue
                rec = run_one(t, lang, strat, temp, seed, base)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                print(f"{conf} {t['id']:4} {rec['rounds']} раунд(и) {rec['sec']:6.1f} с  {rec['ocl'][:90]!r}")


def run_one(t, lang, strat, temp, seed, base):
    sys_p, user = build_prompt(t, lang, "П" if strat in ("Р", "РА") else strat)
    msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
    hist = []
    if base and t["id"] in base:                      # продовжуємо з результату попередньої стратегії
        prev = base[t["id"]]
        msgs, hist = prev["messages"], prev["history"]
    else:
        r = ollama(msgs, temp, seed)
        msgs = msgs + [{"role": "assistant", "content": r["text"]}]
        hist = [dict(r, ocl=extract(r["text"]), kind="генерація")]
    limit = {"Р": 3, "РА": 2}.get(strat, 0)
    rounds = 0
    while rounds < limit:
        cur = hist[-1]["ocl"]
        ok, msg = typecheck([("к", cur)])["к"]
        if not ok:
            fb = (f"Обмеження не проходить перевірку Eclipse OCL: {msg}\nВиправ обмеження. Відповідь — лише "
                  f"<OCL>…</OCL>.") if lang == "uk" else (
                  f"The constraint fails the Eclipse OCL check: {msg}\nFix the constraint. Answer only <OCL>…</OCL>.")
            kind = "ремонт (Eclipse OCL)"
        elif strat == "РА":
            ref = reference()[t["id"]]
            try:
                cv = vector(cur)
            except OclError as e:
                break
            i = counterexample(cv, ref["vec"])
            if i is None:
                break
            desc, want = SNAPS[i][0], ref["vec"][i]
            got = cv[i]
            fb = (f"Аналітик перевірив обмеження на знімку обʼєктів: {desc}. Твоє обмеження дає "
                  f"«{'допустимо' if got is True else 'недопустимо' if got is False else 'помилка обчислення'}», "
                  f"а за правилом знімок {'допустимий' if want else 'недопустимий'}. Виправ обмеження. "
                  f"Відповідь — лише <OCL>…</OCL>.") if lang == "uk" else (
                  f"The analyst checked the constraint on an object snapshot: {desc}. Your constraint says "
                  f"'{'valid' if got is True else 'invalid' if got is False else 'evaluation error'}', but by the rule "
                  f"the snapshot is {'valid' if want else 'invalid'}. Fix the constraint. Answer only <OCL>…</OCL>.")
            kind = "ремонт (аналітик)"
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
                row["verdict"] = "не обчислюється"
                row["witness"] = str(e)
        else:
            row["verdict"] = "недійсне"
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
        c = sum(r["verdict"] == "еквівалентне" for r in rows)
        cnt = collections.Counter(r["verdict"] for r in rows)
        toks = [r["prompt_tokens"] for r in rows if r["prompt_tokens"]]
        summary[conf] = {"n": n, "valid": v, "correct": c, "verdicts": dict(cnt),
                         "prompt_tokens": round(sum(toks) / len(toks)) if toks else None,
                         "rounds": round(sum(r["rounds"] for r in rows) / n, 2) if n else 0, "rows": rows}
        print(f"\n=== {conf}: дійсних {v}/{n} ({100 * v / n:.1f} %), еквівалентних еталону {c}/{n} "
              f"({100 * c / n:.1f} %); точність серед дійсних {100 * c / v if v else 0:.1f} %; "
              f"середній запит {summary[conf]['prompt_tokens']} лексем; раундів {summary[conf]['rounds']}")
        print("    вердикти: " + ", ".join(f"{k} {x}" for k, x in cnt.most_common()))
        for r in rows:
            mark = {"еквівалентне": "✓", "недійсне": "✗"}.get(r["verdict"], "≠")
            print(f"  {mark} {r['id']:4} [{r['verdict']}] схожість {r['sim']:.2f}  {r['ocl'][:110]!r}")
            if r["msg"]:
                print(f"         Eclipse OCL: {r['msg'][:150]}")
            elif r.get("witness"):
                print(f"         розбіжність: {r['witness'][:150]}")
    out = HERE / "eval_summary.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    old.update(summary)
    out.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")


def nav_depth(n, env):
    """(глибина, тип): кількість переходів асоціаціями від контекстного класу (як у [Attarwala et al. 2026])."""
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
            return d + 1, None          # сумаЗначення: позиції — один перехід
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
        a["ok"] += rows[k]["verdict"] == "еквівалентне"
    print("Глибина навігації еталонів: " + ", ".join(f"{k} {d}" for k, d in deps.items()))
    for d in sorted(agg):
        a = agg[d]
        a["pct"] = round(100 * a["ok"] / a["n"], 1)
        print(f"  глибина {d}: правильних {a['ok']}/{a['n']} ({a['pct']} %) у {conf}")
    agg["_conf"] = conf
    out = HERE / "eval_summary.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    old["_depth"] = agg
    out.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_guard(conf):
    """Вибір серед спроб діалогу РА з «фіксацією відповідей»: приймається остання дійсна спроба, яка
    узгоджена з усіма знімками, про які аналітика вже запитали (без звернення до повного еталона)."""
    run, ref = load_run(conf), reference()
    hist_items = [(f"{tid}@{i}", h["ocl"]) for tid, r in run.items() for i, h in enumerate(r["history"])]
    tc = typecheck(hist_items)
    rows, last_ok = [], 0
    for t in DATA:
        r = run[t["id"]]
        asked = []                    # індекси знімків, показаних аналітикові
        for h in r["history"]:
            m = re.search(r"знімку обʼєктів: (.*?)\. Твоє обмеження", h.get("feedback", ""), re.S) or                 re.search(r"object snapshot: (.*?)\. Your constraint", h.get("feedback", ""), re.S)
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
        final = verdict(chosen[1], ref[t["id"]]["vec"]) if chosen else "недійсне"
        last = evaluate_one(r["ocl"], t["id"])
        rows.append((t["id"], last, final, chosen[0] if chosen else None, len(r["history"])))
    c_last = sum(x[1] == "еквівалентне" for x in rows)
    c_guard = sum(x[2] == "еквівалентне" for x in rows)
    for tid, last, fin, i, n in rows:
        if last != fin:
            print(f"  {tid:4} остання спроба: {last:15} → з фіксацією відповідей: {fin} (спроба {i} з {n})")
    print(f"{conf}: еквівалентних — остання спроба {c_last}/25, з фіксацією відповідей {c_guard}/25")


def evaluate_one(text, tid):
    ok, msg = typecheck([("x", text)])["x"]
    if not ok:
        return "недійсне"
    try:
        return verdict(vector(text), reference()[tid]["vec"])
    except OclError:
        return "не обчислюється"


def cmd_show(conf, tid):
    r = load_run(conf)[tid]
    for m in r["messages"]:
        print(f"--- {m['role']}\n{m['content']}")
    print("--- вердикт")
    for row in evaluate(conf):
        if row["id"] == tid:
            print(json.dumps(row, ensure_ascii=False, indent=1))


def cmd_oracle():
    ref = reference()
    ws = worlds()
    print(f"Знімків оракула: {len(ws)} (простір 7.3 — 1008, збурення 7.3 — {len(mv.PERTURB)}, "
          f"граничні збурення 7.4 — {len(boundary())})")
    print(f"{'еталон':6} {'допустимих':>10} {'недопустимих':>12}")
    for k, r in ref.items():
        v = r["vec"]
        print(f"{k:6} {sum(x is True for x in v):10} {sum(x is False for x in v):12}" + ("  ПОМИЛКИ" if "E" in v else ""))
    # мутанти-контрольні: оракул мусить розрізняти типові «майже правильні» варіанти
    muts = {
        "І2": "context Замовлення inv: self.позиції->forAll(п | п.кількість >= 0)",
        "І3": "context Замовлення inv: self.позиції->forAll(п | п.ціна.сума > 0)",
        "В6": "context Замовлення inv: self.сума.сума > self.продавець.мінімальнаСума.сума",
        "Д1а": "context Доставка inv: self.фактичнийЧас.значення >= self.замовлення.часСтворення.значення",
        "К1": "context КодЗамовлення inv: self.значення.size() = 4",
        "П2": "context Замовлення inv: self.статус = СтатусЗамовлення::скасовано implies self.платежі->exists(п | п.вид = ВидПлатежу::повернення)",
        "Кр1": "context Курʼєр inv: self.доставки->size() <= 1",
        "Т1": "context Доставка inv: self.плановийЧас.значення >= self.замовлення.часСтворення.значення",
        "Т2": "context Платіж inv: self.час.значення > self.замовлення.часСтворення.значення",
        "Ж5": "context Замовлення inv: self.спосібОплати <> СпосібОплати::готівка implies self.платежі->notEmpty()",
        "Ж9": "context Замовлення inv: self.статус = СтатусЗамовлення::оплачено implies self.спосібОплати = СпосібОплати::картка",
        "У1": "context Замовлення inv: Замовлення.allInstances()->forAll(a, b | a <> b implies a.номер <> b.номер)",
    }
    print("\nКонтрольні варіанти (очікується: розрізнено, крім еквівалентного запису У1):")
    for k, text in muts.items():
        v = vector(text)
        i = counterexample(v, ref[k]["vec"])
        print(f"  {k:4} {verdict(v, ref[k]['vec']):14} {('розбіжність: ' + SNAPS[i][0]) if i is not None else ''}")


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
