"""Exercise 2.2-3. corpus_stats.py extended with counting mentions of C4, BPMN and entity-relationship notation.

  python solutions/ch02/2.2/corpus_stats_ext.py [<articles folder>]

The article corpus (articles/) is not published with the repository (PDF copyright), so the path is given
as an argument; by default OOA_ARTICLES or ../articles next to the repository (the book project layout).
The "mention" criterion is the same as in corpus_stats.py: in the title/abstract ("focus") or ≥ 3 times in the full text.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import corpus_stats as cs  # noqa: E402

NEW = {
    "C4": r"\bC4[- ]model\b|\bC4 diagram|\bC4\b(?=.{0,40}(architecture|context|container|component))",
    "BPMN": r"\bBPMN\b|business process model(?:ling|ing)? and notation",
    "ER (entity-relationship)": r"entity[- ]relationship|\bER[- ]diagram|\bERD\b",
}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cs.ART = Path(sys.argv[1])
    cs.NOTATIONS.update(NEW)
    sys.argv = sys.argv[:1]
    cs.main()
