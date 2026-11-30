"""Вибір інструмента моделювання методом зваженої суми з аналізом чутливості (підрозділ 2.4).

  python tools/tool_choice.py <criteria.json>

Оцінки інструментів (1–5) і профілі ваг задаються у JSON. Для кожного профілю виводиться рейтинг;
аналіз чутливості перевіряє, чи змінюється лідер, якщо вагу будь-якого критерію змінити на ±0,05
(з пропорційним перерозподілом решти ваг).
"""
import json
import sys


def score(marks, weights):
    return sum(marks[k] * w for k, w in weights.items())


def ranking(data, weights):
    return sorted(((score(m, weights), t) for t, m in data["оцінки"].items()), reverse=True)


def perturb(weights, key, delta):
    w = dict(weights)
    new = min(max(w[key] + delta, 0.0), 1.0)
    rest = sum(v for k, v in w.items() if k != key)
    for k in w:
        w[k] = new if k == key else (w[k] * (1 - new) / rest if rest else 0)
    return w


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    for name, weights in data["профілі_ваг"].items():
        print(f"Профіль {name}")
        rank = ranking(data, weights)
        for i, (s, t) in enumerate(rank, 1):
            print(f"  {i}. {t:<22}{s:5.2f}")
        leader = rank[0][1]
        flips = set()
        for key in weights:
            for delta in (-0.05, 0.05):
                new_leader = ranking(data, perturb(weights, key, delta))[0][1]
                if new_leader != leader:
                    flips.add(f"{key}{'+' if delta > 0 else '−'}0,05 → {new_leader}")
        gap = rank[0][0] - rank[1][0]
        print(f"  Відрив лідера: {gap:.2f}; зміна лідера при ±0,05: "
              + (", ".join(sorted(flips)) if flips else "немає"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
