"""Завдання 2.2-3. corpus_stats.py, доповнений підрахунком згадок C4, BPMN і нотації «сутність — зв’язок».

  python solutions/ch02/2.2/corpus_stats_ext.py [<тека articles>]

Корпус статей (articles/) не публікується разом з репозиторієм (авторські права на PDF), тому шлях
задається аргументом; типово — ../articles поруч із репозиторієм (структура проєкту книги).
Критерій «згадки» той самий, що в corpus_stats.py: у назві/анотації («фокус») або ≥ 3 рази в повному тексті.
"""
import sys
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
import corpus_stats as cs  # noqa: E402

НОВІ = {
    "C4": r"\bC4[- ]model\b|\bC4 diagram|\bC4\b(?=.{0,40}(architecture|context|container|component))",
    "BPMN": r"\bBPMN\b|business process model(?:ling|ing)? and notation",
    "ER (сутність — зв’язок)": r"entity[- ]relationship|\bER[- ]diagram|\bERD\b",
}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cs.ART = Path(sys.argv[1])
    cs.NOTATIONS.update(НОВІ)
    sys.argv = sys.argv[:1]
    cs.main()
