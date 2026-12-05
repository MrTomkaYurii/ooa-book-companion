"""Choosing a modelling tool by the weighted sum method with sensitivity analysis (section 2.4).

  python tools/tool_choice.py <criteria.json>

Tool marks (1–5) and weight profiles are given in JSON. A ranking is printed for every profile; the sensitivity
analysis checks whether the leader changes when the weight of any criterion changes by ±0.05
(the other weights are redistributed proportionally).
"""
import json
import sys


def score(marks, weights):
    return sum(marks[k] * w for k, w in weights.items())


def ranking(data, weights):
    return sorted(((score(m, weights), t) for t, m in data["marks"].items()), reverse=True)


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
    for name, weights in data["weight_profiles"].items():
        print(f"Profile {name}")
        rank = ranking(data, weights)
        for i, (s, t) in enumerate(rank, 1):
            print(f"  {i}. {t:<22}{s:5.2f}")
        leader = rank[0][1]
        flips = set()
        for key in weights:
            for delta in (-0.05, 0.05):
                new_leader = ranking(data, perturb(weights, key, delta))[0][1]
                if new_leader != leader:
                    flips.add(f"{key}{'+' if delta > 0 else '−'}0.05 → {new_leader}")
        gap = rank[0][0] - rank[1][0]
        print(f"  Lead of the leader: {gap:.2f}; change of leader at ±0.05: "
              + (", ".join(sorted(flips)) if flips else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
