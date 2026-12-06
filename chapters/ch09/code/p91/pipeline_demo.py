"""Section 9.1. The end-to-end pipeline on a new requirement SR-P1 ("promo code").

Conditions:
  Pc - sequentially: stage 1 (model changes), stage 2 (OCL) by the analyst's ACCEPTED model,
       stage 3 (contract) by the accepted model and OCL;
  O  - one request: all three artifacts from the requirement, model v6 and the current contract.
Runs: t=0 seed 1; t=0.7 seeds 2, 3.
Oracles: check_domain_model.py (A1-A5) on the merged model; parsing by ocl_mini; a checklist of facts of the
analyst's reference (written BEFORE the runs, see the fact tables below).

  python chapters/ch09/code/p91/pipeline_demo.py run
  python chapters/ch09/code/p91/pipeline_demo.py eval
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from ocl_mini import parse as ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
RUNS.mkdir(exist_ok=True)
DOMAIN = (ROOT / "chapters/ch07/code/p72/domain_v6.puml").read_text(encoding="utf-8")
CT = (ROOT / "chapters/ch07/code/p73/contracts_v6.ct").read_text(encoding="utf-8")
OP = CT[CT.index("operation placeOrder"):]
OP = OP[:OP.index("\noperation ", 10)]
MODEL_CORE = DOMAIN[DOMAIN.index("class Customer"):DOMAIN.index("Product -[hidden]")]

REQ = """SR-P1. A merchant can create promo codes. A promo code has a unique text code, a discount percentage
from 1 to 50 and an expiry date. When placing an order a customer can apply no more than one promo code of that
merchant if it has not expired. Each customer can use a given promo code no more than once. The amount due is
reduced by the discount percentage; the minimum order amount is checked before the discount is applied."""

# The model change accepted by the analyst (input of stages 2-3 in condition Pc).
ACCEPTED_MODEL = """class PromoCode {
  code : String
  percent : Integer
  validUntil : DateTime
}
Merchant "1" *-- "0..*" PromoCode : issues >
Order "0..*" -- "0..1" PromoCode : uses >"""
ACCEPTED_OCL = """context PromoCode
inv PC1_percent: self.percent >= 1 and self.percent <= 50
inv PC2_uniqueCode: PromoCode.allInstances()->isUnique(p | p.code)
context Order
inv PC3_merchantOfPromoCode: self.promoCode->notEmpty() implies self.promoCode.merchant = self.merchant
inv PC4_validity: self.promoCode->notEmpty() implies self.createdAt.value <= self.promoCode.validUntil.value
context Customer
inv PC5_oncePerCustomer: self.order->select(o | o.promoCode->notEmpty())->isUnique(o | o.promoCode)"""

SYS = ("You are an assistant of a business analyst. Follow the notations of the request. "
       "Do not add explanations outside code blocks unless asked.")

P1 = f"""Domain model (PlantUML, UML 2.5.1, analysis level, role names are class names starting with a lower-case letter):
```plantuml
{MODEL_CORE}```
New requirement:
{REQ}

Task: write ONLY THE CHANGES of the model (new classes, attributes, associations with multiplicities on both ends and a name)
in the same PlantUML notation as one ```plantuml``` block. Do not repeat unchanged classes."""

P2 = f"""Domain model (PlantUML):
```plantuml
{MODEL_CORE}{ACCEPTED_MODEL}
```
Role names on association ends are class names starting with a lower-case letter (order.promoCode, merchant.promoCode,
customer.order). Compare time through the attribute value of type DateTime.
New requirement:
{REQ}

Task: write the OCL invariants that follow from the requirement as one ```ocl``` block in the format
context <Class>
inv <Name>: <expression>"""

P3 = f"""Domain model (PlantUML):
```plantuml
{MODEL_CORE}{ACCEPTED_MODEL}
```
Accepted invariants:
```ocl
{ACCEPTED_OCL}
```
Current operation contract (contract language: pre <Name>: <OCL>; effect: create / set / link):
```
{OP}```
New requirement:
{REQ}

Task: rewrite the contract of placeOrder taking the requirement into account (new parameter, preconditions, effect).
Answer with the full contract as one ``` block."""

PO = f"""Domain model (PlantUML, UML 2.5.1, analysis level, role names are class names starting with a lower-case letter):
```plantuml
{MODEL_CORE}```
Current operation contract (contract language: pre <Name>: <OCL>; effect: create / set / link):
```
{OP}```
New requirement:
{REQ}

Task: do three steps and give three code blocks.
1) ```plantuml``` - only the CHANGES of the model (new classes, attributes, associations with multiplicities and a name).
2) ```ocl``` - the invariants that follow from the requirement (context <Class> / inv <Name>: <expression>).
3) ``` ``` - the full rewritten contract of placeOrder."""

RUNSET = [(0.0, 1), (0.7, 2), (0.7, 3)]
JOBS = {"Pc-1": P1, "Pc-2": P2, "Pc-3": P3, "O": PO}


def ask(prompt, t, seed, n_out=3000):
    body = {"model": "qwen3:14b", "stream": False, "think": False,
            "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": prompt}],
            "options": {"temperature": t, "seed": seed, "num_ctx": 12000, "num_predict": n_out}}
    for att in range(4):
        try:
            req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            t0 = time.time()
            r = json.loads(urllib.request.urlopen(req, timeout=900).read())
            return r["message"]["content"], round(time.time() - t0, 1), r.get("prompt_eval_count")
        except Exception as e:  # noqa: BLE001
            print("  retry:", e)
            time.sleep(10)
    raise SystemExit("Ollama is not available")


def run():
    for job, prompt in JOBS.items():
        for t, s in RUNSET:
            f = RUNS / f"{job}_t{t}_s{s}.json"
            if f.exists():
                continue
            ans, sec, ntok = ask(prompt, t, s, 5000 if job == "O" else 3000)
            f.write_text(json.dumps({"job": job, "t": t, "seed": s, "sec": sec, "prompt_tokens": ntok,
                                     "prompt": prompt, "answer": ans}, ensure_ascii=False, indent=1),
                         encoding="utf-8")
            print(job, t, s, sec, "s", ntok, "tokens")


# ------------------------------------------------------------------ the analyst's reference (facts)
def n(s):
    return re.sub(r"\s+", "", s.lower())


def has(txt, *pats):
    return any(re.search(p, txt, re.S) for p in pats)


M_FACTS = {
    "M1 class PromoCode": lambda x: has(x, r"class\"?promocode"),
    "M2 code": lambda x: has(x, r"code:(string|promocode)"),
    "M3 percent Integer": lambda x: has(x, r"(percent\w*|discount\w*):(integer|real)"),
    "M4 expiry date": lambda x: has(x, r"(valid\w*|expir\w*|end\w*|\w*date):datetime"),
    "M5 Merchant 1 - 0..* PromoCode": lambda x: has(x, r"merchant\"1\"[*o]?--\"0\.\.\*\"promocode",
                                                     r"promocode\"0\.\.\*\"--[*o]?\"1\"merchant"),
    "M6 Order 0..* - 0..1 PromoCode": lambda x: has(x, r"order\"0\.\.\*\"--\"0\.\.1\"promocode",
                                                     r"promocode\"0\.\.1\"--\"0\.\.\*\"order"),
}
M_EXTRA = {  # superfluous or wrong decisions
    "X1 association Customer-PromoCode (duplicates a derived fact)": lambda x: has(x, r"customer\"[^\"]*\"--\"[^\"]*\"promocode",
                                                                                   r"promocode\"[^\"]*\"--\"[^\"]*\"customer"),
    "X2 reference or key attribute": lambda x: has(x, r"promocode\w*:promocode", r"\w+id:"),
    "X3 flag \"used\"": lambda x: has(x, r"used\w*:boolean"),
}
O_FACTS = {
    "PC1 percent 1..50": lambda x: has(x, r">=1and.*<=50", r">0and.*<=50", r"between"),
    "PC2 unique code": lambda x: has(x, r"isunique\([^)]*code"),
    "PC3 promo code of the same merchant": lambda x: has(x, r"promocode\.merchant=(self\.)?merchant",
                                                         r"merchant=(self\.)?promocode\.merchant"),
    "PC4 validity": lambda x: has(x, r"createdat\.value<=[\w.]*promocode\.\w+\.value",
                                  r"promocode\.\w+\.value>=[\w.]*createdat\.value"),
    "PC5 once per customer": lambda x: has(x, r"isunique\([^)]*promocode", r"promocode[^;]*count[^;]*<=1",
                                           r"size\(\)<=1"),
}
C_FACTS = {
    "K1 parameter promoCode [0..1]": lambda x: has(x, r"promocode:promocode"),
    "K2 pre: promo code of the merchant": lambda x: has(x, r"pre\w*:.*promocode\.merchant=merchant"),
    "K3 pre: not expired": lambda x: has(x, r"pre\w*:[^\n]*promocode\.\w+"),
    "K4 pre: the customer has not used it": lambda x: has(x, r"pre\w*:[^\n]*customer\.order[^\n]*promocode"),
    "K5 effect: link o.promoCode": lambda x: has(x, r"linko\.promocode:=promocode"),
    "K6 R4 minimum amount without discount": lambda x: has(x, r"r4\w*:items->collect\(e\|e\.product\.price\.total\*e\.qty\)->sum\(\)>=merchant\.minorder\.total"),
}
C_EXTRA = {
    "X4 discount changes R4": lambda x: has(x, r"r4_[^\n]*percent"),
    "X5 invented state of the promo code": lambda x: has(x, r"setpromocode\.\w+:="),
}


def blocks(ans):
    return re.findall(r"```[a-zA-Z]*[ \t]*\r?\n(.*?)```", ans, re.S)


def lines_nl(s):
    return re.sub(r"[ \t]+", "", s.lower())


def check_model(code):
    merged = DOMAIN.replace("Product -[hidden]", code + "\nProduct -[hidden]")
    p = HERE / "_merged.puml"
    p.write_text(merged, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "tools/check_domain_model.py"), str(p)],
                       capture_output=True, text=True, encoding="utf-8")
    viol = [ln.strip() for ln in r.stdout.splitlines() if re.match(r"\s*\[?A\d", ln.strip())]
    return r.returncode, viol, r.stdout


def check_ocl(code):
    errs, ok = [], 0
    for m in re.finditer(r"inv\s*(\w*)\s*:(.*?)(?=\n\s*(?:inv|context)\b|\Z)", code, re.S):
        try:
            ocl_parse(m.group(2).strip())
            ok += 1
        except Exception as e:  # noqa: BLE001
            errs.append(f"{m.group(1)}: {str(e)[:70]}")
    return ok, errs


def score(facts, txt):
    return {k: bool(f(txt)) for k, f in facts.items()}


def evaluate():
    out, res = [], {}
    for f in sorted(RUNS.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        b = blocks(d["answer"])
        key = f.stem
        r = {"sec": d["sec"], "tokens": d["prompt_tokens"]}
        job = d["job"]
        mcode = b[0] if job in ("Pc-1", "O") and b else ""
        ocode = (b[0] if job == "Pc-2" else b[1] if job == "O" and len(b) > 1 else "") if b else ""
        ccode = (b[0] if job == "Pc-3" else b[2] if job == "O" and len(b) > 2 else "") if b else ""
        if job in ("Pc-1", "O"):
            rc, viol, _ = check_model(mcode)
            r["model"] = score(M_FACTS, n(mcode))
            r["model_extra"] = score(M_EXTRA, n(mcode))
            r["A"] = viol
        if job in ("Pc-2", "O"):
            ok, errs = check_ocl(ocode)
            r["ocl"] = score(O_FACTS, n(ocode))
            r["ocl_parsed"] = ok
            r["ocl_errors"] = errs
            r["ocl_n"] = len(re.findall(r"\binv\b", ocode))
        if job in ("Pc-3", "O"):
            r["ct"] = score(C_FACTS, lines_nl(ccode))
            r["ct_extra"] = score(C_EXTRA, lines_nl(ccode))
        res[key] = r
        out.append(f"=== {key}  ({d['sec']} s, {d['prompt_tokens']} prompt tokens)")
        for grp in ("model", "model_extra", "ocl", "ct", "ct_extra"):
            if grp in r:
                hit = [k for k, v in r[grp].items() if v]
                out.append(f"  {grp}: {sum(r[grp].values())}/{len(r[grp])}  {'; '.join(hit)}")
        if "A" in r:
            out.append(f"  A1-A5: {len(r['A'])} violations  {r['A'][:4]}")
        if "ocl_n" in r:
            out.append(f"  OCL: invariants {r['ocl_n']}, parsed {r['ocl_parsed']}, errors {r['ocl_errors'][:3]}")
    (HERE / "pipeline_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "pipeline_eval.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    {"run": run, "eval": evaluate}[sys.argv[1]]()
