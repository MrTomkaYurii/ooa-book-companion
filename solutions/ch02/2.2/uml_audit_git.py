"""Exercise 2.2-2. uml_audit.py extended with an analysis of Git history: "tombstones" are models that have
not changed for much longer than the code in the same directory.

  python solutions/ch02/2.2/uml_audit_git.py <git repository root> [--days 30] [--json out.json]

For every model file (.puml/.plantuml/.mmd/.uml/.xmi) the date of the last commit that changed it is taken,
and for its directory (recursively, without model subfolders) the date of the last commit that changed a code file.
The "tombstone" criterion (both conditions):
  1) the code of the directory changed more than --days days later than the model (a margin for the usual lag);
  2) after the last change of the model there were at least --min-commits commits that changed the code
     (one accidental code edit does not "kill" a model).
Commits that only reformat or rename are not told apart from substantive ones — a limitation of the criterion,
discussed in 2.2.md.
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


def history(root):
    """For every file, the timestamps of the commits that changed it (newest first)."""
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
    h = history(root)
    tracked = set(git(root, "ls-files").splitlines())
    models = [f for f in tracked if Path(f).suffix.lower() in MODEL_EXT and f in h]
    code = {f: ts for f, ts in h.items() if f in tracked and Path(f).suffix.lower() in CODE_EXT}
    rows, tombstones = [], 0
    for m in sorted(models):
        dm = max(h[m])
        folder = str(Path(m).parent).replace("\\", "/")
        if folder.endswith("/models") or folder.endswith("/diagrams"):    # models in their own folder: compare with the parent
            folder = str(Path(folder).parent).replace("\\", "/")
        prefix = "" if folder == "." else folder + "/"
        later = sorted({t for f, ts in code.items() if f.startswith(prefix) for t in ts if t > dm})
        dc = max((t for f, ts in code.items() if f.startswith(prefix) for t in ts), default=None)
        lag = ((dc - dm) / 86400) if dc else 0
        dead = dc is not None and lag > a.days and len(later) >= a.min_commits
        tombstones += dead
        rows.append({"model": m, "model_changed": datetime.fromtimestamp(dm, timezone.utc).date().isoformat(),
                      "code_changed": datetime.fromtimestamp(dc, timezone.utc).date().isoformat() if dc else None,
                      "lag_days": round(lag, 1), "code_commits_after": len(later), "tombstone": dead})
    print(f"Models with history: {len(rows)}; tombstones: {tombstones} (criterion: lag > {a.days:g} days "
          f"and ≥ {a.min_commits} code commits after the model change)")
    for r in sorted(rows, key=lambda r: -r["lag_days"])[:15]:
        print(f"  {'TOMBSTONE ' if r['tombstone'] else '          '}{r['model']:<55} model {r['model_changed']}, "
              f"code {r['code_changed']}, lag {r['lag_days']:>6} days, code commits after {r['code_commits_after']}")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
