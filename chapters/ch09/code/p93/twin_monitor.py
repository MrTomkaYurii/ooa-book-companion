"""Section 9.3.4. The "delivery twin" monitor: the analysis model (state machine v6) at run time.

A stream of platform events (a log of several orders, interleaved in time) is fed to the interpreter of
hierarchical state machines tools/hsm.py (PSSM semantics, section 6.3). The monitor keeps a separate instance
of the machine for every order and records the divergences between the model and reality:

  D1 — the event is rejected: impossible in the current configuration of the model (a defect of the system or the model);
  D2 — the event is deferred longer than the threshold (a wait the model allows but the business does not);
  D3 — the model took a time event transition (after), while the real system keeps sending events of the order
       (the twin has diverged from the original);
  D4 — the order is not finished at the end of the log for longer than the SLA.

  python chapters/ch09/code/p93/twin_monitor.py            # out/twin_report.txt, out/twin_report.json

The event log is synthetic (out/twin_events.json is created by the script), built so that it contains both
normal flows (w1, w2 of 6.3) and deviations typical of operation.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[2]
sys.path.insert(0, str(BOOK.parent / "tools"))
from hsm import Machine, Run  # noqa: E402

SM = BOOK / "ch06/code/p63/order_states_v6.puml"
OUT = HERE / "out"
DEFER_LIMIT, SLA = 10, 90  # min

# (time, order, event); the context of an order is its payment method
ORDERS = {"O-101": "card", "O-102": "cash", "O-103": "card", "O-104": "cash",
          "O-105": "card", "O-106": "card"}
EVENTS = [
    (0, "O-101", "place"), (1, "O-102", "place"), (2, "O-101", "paymentConfirmed"),
    (3, "O-103", "place"), (4, "O-102", "merchantAccepted"), (5, "O-101", "merchantAccepted"),
    (6, "O-101", "acceptAssignment"), (7, "O-102", "acceptAssignment"),
    (8, "O-104", "place"), (9, "O-104", "paymentConfirmed"),        # cash: a payment is impossible
    (10, "O-105", "place"), (11, "O-105", "paymentConfirmed"), (12, "O-105", "merchantAccepted"),
    (14, "O-104", "merchantAccepted"),
    (15, "O-105", "acceptAssignment"),
    (16, "O-105", "courierPickedUp"),                                         # before it is ready: deferred
    (20, "O-106", "place"),
    (24, "O-103", "paymentConfirmed"),                                   # after the 15 min timeout: a divergence
    (25, "O-101", "merchantMarkedReady"), (26, "O-102", "merchantMarkedReady"),
    (28, "O-103", "merchantAccepted"),
    (30, "O-101", "courierPickedUp"), (31, "O-102", "courierPickedUp"),
    (35, "O-104", "acceptAssignment"),
    (38, "O-105", "merchantMarkedReady"),
    (40, "O-104", "confirmDelivery"),                                  # the courier has not picked it up yet
    (52, "O-102", "confirmDelivery"), (55, "O-101", "confirmDelivery"),
    (61, "O-105", "confirmDelivery"),
]
END = 130


def last_status(r):
    """The last state of the model (leaf states) before the machine completed."""
    for e in reversed(r.events_log):
        if e["after"] and not e["after"].startswith("⊙"):
            return e["after"]
        if "→" in e["result"]:
            dsts = [x.split("→")[-1] for x in e["result"].split("; ")]
            dsts = [d for d in dsts if d != "[*]" and not d.startswith("⊙")]
            if dsts:
                return dsts[-1] + " (completed)"
    return r.status()


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "twin_events.json").write_text(json.dumps({"orders": ORDERS, "events": EVENTS}, ensure_ascii=False,
                                                     indent=0), encoding="utf-8")
    m = Machine(str(SM))
    runs, findings, last_seen = {}, [], {}
    for tm, oid, ev in EVENTS:
        if oid not in runs:
            runs[oid] = Run(m, {"paymentMethod": ORDERS[oid]})
        r = runs[oid]
        r.advance(tm)
        if not r.started:
            r.start(ev)
            last_seen[oid] = tm
            continue
        status_before = last_status(r)
        n0 = len(r.events_log)
        r.dispatch(ev)
        res = r.events_log[n0]["result"] if len(r.events_log) > n0 else "?"
        timed_out = any(e["source"] == "time" and "cancelled" in e["result"] for e in r.events_log[:n0])
        if res == "discarded":
            code = "D3" if timed_out else "D1"
            findings.append({"code": code, "time": tm, "order": oid, "event": ev, "model_state": status_before})
        elif res == "deferred":
            r._deferred_at = getattr(r, "_deferred_at", {}) | {ev: tm}
        else:
            for dev, t0 in list(getattr(r, "_deferred_at", {}).items()):
                if dev not in r.deferred:
                    if tm - t0 > DEFER_LIMIT:
                        findings.append({"code": "D2", "time": tm, "order": oid, "event": dev,
                                         "model_state": f"deferred for {tm - t0} min"})
                    del r._deferred_at[dev]
        last_seen[oid] = tm
    for oid, r in runs.items():
        r.advance(END)
        st = last_status(r)
        if "(completed)" not in st and st not in ("delivered", "cancelled") and END - min(
                t for t, o, _ in EVENTS if o == oid) > SLA:
            findings.append({"code": "D4", "time": END, "order": oid, "event": "—", "model_state": st})
    lines = ["Delivery twin monitor: state machine order_states_v6.puml, log out/twin_events.json",
             f"Orders {len(ORDERS)}, events {len(EVENTS)}, end of log {END} min", "",
             "Final model state for each order:"]
    for oid, r in runs.items():
        lines.append(f"  {oid} ({ORDERS[oid]}): {last_status(r)}")
    lines += ["", "Divergences between model and reality:"]
    for f in sorted(findings, key=lambda f: (f["time"], f["order"])):
        lines.append(f"  {f['code']}  t={f['time']:>3}  {f['order']}  event \"{f['event']}\"  model: {f['model_state']}")
    cnt = {}
    for f in findings:
        cnt[f["code"]] = cnt.get(f["code"], 0) + 1
    lines.append(f"Total: {cnt}")
    (OUT / "twin_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "twin_report.json").write_text(json.dumps({"findings": findings, "final": {o: last_status(r) for o, r in runs.items()}},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
