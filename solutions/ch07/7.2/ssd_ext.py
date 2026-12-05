"""tools/ssd_check.py with two extensions (exercises 7.2-2 and 7.2-3). The book's tool is not changed.

The arguments are the same as for ssd_check.py.
  1. Query operations: "context C::name() : Type body: expression" in the OCL file is evaluated on a call x.name().
     Restriction: a query without parameters; @pre on the call itself is not supported.
  2. A clock in the model: if the snapshot has an object of the class "System", its attribute currentTime equals,
     before every effect, the clock of the executor (the one returned by now()). This is the work of the
     environment, not of the operation, so the value is updated BEFORE the "@pre" state is recorded and does not
     violate the frame.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import ssd_check as ssd_check  # noqa: E402
from ocl_mini import Evaluator, Ref, parse as ocl_parse  # noqa: E402

QUERIES = {}
_load, _call, _snapshot = ssd_check.load_ocl, Evaluator.call, ssd_check.World.snapshot


def load_ocl(path, model):
    text = "\n".join(re.sub(r"--.*", "", x) for x in Path(path).read_text(encoding="utf-8").splitlines())
    text = re.sub(r"\b(end)?package\b[^\n]*", "", text)
    for block in re.split(r"\bcontext\b", text)[1:]:
        m = re.match(r"\s*(\w[\wʼ]*)::(\w[\wʼ]*)\(\)\s*:\s*\S+\s+body\s*:(.*)", block, re.S)
        if m:
            QUERIES[(m.group(1), m.group(2))] = ocl_parse(m.group(3).strip())
    return _load(path, model)


def call(self, base, name, args, node):
    if isinstance(base, Ref):
        key = (self.w.cls_of(base), name)
        if key in QUERIES:
            return self.ev(QUERIES[key], {"self": base})
    return _call(self, base, name, args, node)


def snapshot(self):
    for obj in self.objs.values():
        if obj["cls"] == "System" and "currentTime" in self.m.attrs("System"):
            obj["attrs"]["currentTime"] = self.fn("now", [])
    return _snapshot(self)


ssd_check.load_ocl, Evaluator.call, ssd_check.World.snapshot = load_ocl, call, snapshot

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ssd_check.main()
