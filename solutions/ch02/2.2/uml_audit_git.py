"""Завдання 2.2-2. Доповнення uml_audit.py аналізом історії Git: «надгробки» — моделі, що не змінювалися
довше за код у тому самому каталозі.

  python solutions/ch02/2.2/uml_audit_git.py <корінь git-репозиторію> [--days 30] [--json out.json]

Для кожного файлу моделі (.puml/.plantuml/.mmd/.uml/.xmi) береться дата останнього коміту, що його змінив,
а для його каталогу (рекурсивно, без підкаталогів моделей) — дата останнього коміту, що змінив файл коду.
Критерій «надгробка» (обидві умови):
  1) код каталогу змінювався пізніше за модель більше ніж на --days днів (запас на звичайне відставання);
  2) після останньої зміни моделі в каталозі було щонайменше --min-commits комітів, що змінювали код
     (одна випадкова правка коду моделлю не «вбиває»).
Коміти лише з форматуванням або перейменуванням (git log --follow -M) не відрізняються від змістових — це
обмеження критерію, обговорене в 2.2.md.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

MODEL_EXT = {".puml", ".plantuml", ".mmd", ".uml", ".xmi"}
CODE_EXT = {".py", ".java", ".kt", ".ts", ".cs", ".rs", ".js", ".go", ".cpp", ".c"}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def історія(root):
    """Для кожного файлу — список часових міток комітів, що його змінили (від нових до старих)."""
    out = git(root, "log", "--name-only", "--format=@%ct", "-M", "--no-merges")
    h, t = {}, None
    for line in out.splitlines():
        if line.startswith("@"):
            t = int(line[1:])
        elif line.strip():
            h.setdefault(line.strip(), []).append(t)
    return h


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--days", type=float, default=30)
    ap.add_argument("--min-commits", type=int, default=2)
    ap.add_argument("--json")
    a = ap.parse_args()
    root = Path(a.root)
    h = історія(root)
    наявні = set(git(root, "ls-files").splitlines())
    моделі = [f for f in наявні if Path(f).suffix.lower() in MODEL_EXT and f in h]
    код = {f: ts for f, ts in h.items() if f in наявні and Path(f).suffix.lower() in CODE_EXT}
    рядки, надгробки = [], 0
    for m in sorted(моделі):
        dm = max(h[m])
        каталог = str(Path(m).parent).replace("\\", "/")
        if каталог.endswith("/models") or каталог.endswith("/diagrams"):    # моделі в окремій теці — порівнюємо з батьківською
            каталог = str(Path(каталог).parent).replace("\\", "/")
        prefix = "" if каталог == "." else каталог + "/"
        пізніше = sorted({t for f, ts in код.items() if f.startswith(prefix) for t in ts if t > dm})
        dc = max((t for f, ts in код.items() if f.startswith(prefix) for t in ts), default=None)
        відставання = ((dc - dm) / 86400) if dc else 0
        мертва = dc is not None and відставання > a.days and len(пізніше) >= a.min_commits
        надгробки += мертва
        рядки.append({"модель": m, "модель_змінено": datetime.fromtimestamp(dm, timezone.utc).date().isoformat(),
                      "код_змінено": datetime.fromtimestamp(dc, timezone.utc).date().isoformat() if dc else None,
                      "відставання_днів": round(відставання, 1), "комітів_коду_після": len(пізніше), "надгробок": мертва})
    print(f"Моделей з історією: {len(рядки)}; надгробків: {надгробки} (критерій: відставання > {a.days:g} дн. "
          f"і ≥ {a.min_commits} комітів коду після зміни моделі)")
    for r in sorted(рядки, key=lambda r: -r["відставання_днів"])[:15]:
        print(f"  {'НАДГРОБОК ' if r['надгробок'] else '          '}{r['модель']:<55} модель {r['модель_змінено']}, "
              f"код {r['код_змінено']}, відставання {r['відставання_днів']:>6} дн., комітів коду після {r['комітів_коду_після']}")
    if a.json:
        Path(a.json).write_text(json.dumps(рядки, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
