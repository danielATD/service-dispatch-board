"""Run the whole desk for one morning: inbox in, plan and reports out."""
import json
import pathlib
from datetime import timedelta

from . import classify, clock, intake, notices, reports, schedule, sla

RESPOND_BY = {"P1": 15, "P2": 30, "P3": 120, "P4": 240}  # business minutes to first human reply
DEFAULT_NOW = "2026-12-07 09:00"


def load(data_dir):
    d = pathlib.Path(data_dir)
    clients = json.loads((d / "clients.json").read_text(encoding="utf-8"))
    techs = json.loads((d / "technicians.json").read_text(encoding="utf-8"))
    old = json.loads((d / "open_tickets.json").read_text(encoding="utf-8"))
    maint = json.loads((d / "maintenance.json").read_text(encoding="utf-8"))
    return clients, techs, old, maint


def run(data_dir, now=DEFAULT_NOW):
    data_dir = pathlib.Path(data_dir)
    now = clock.parse(now)
    clients, tech_cfg, old, maint = load(data_dir)
    by_id = {c["id"]: c for c in clients["clients"]}
    policy = clients["sla_start_by_business_minutes"]

    tickets = []
    for n, req in enumerate(intake.load_inbox(data_dir / "inbox", clients["clients"]), start=1060):
        client = by_id[req["client"]]
        t = dict(req, **classify.classify(req))
        t.update(id=f"T-{n}", client_name=client["name"], zone=client["zone"], tier=client["tier"])
        t["lang"] = t["language"] if t["language"] == "es" else client["language"] if t["channel"] == "phone" else "en"
        t["start_by"] = sla.start_by(t["received"], t["tier"], t["priority"], policy)
        # the first reply goes out when the desk reads it, so the promise counts from then
        t["respond_by"] = clock.add_business_minutes(max(t["received"], now), RESPOND_BY[t["priority"]])
        tickets.append(t)

    techs = [schedule.Tech(raw, now.date(), tech_cfg["lunch"]) for raw in tech_cfg["technicians"]]
    schedule.plan_day(tickets, techs, now)

    call_by = now + timedelta(minutes=30)
    for t in tickets:
        msgs = [("Received", lambda lg: notices.received(t, lg))]
        if t["status"] == "Scheduled":
            msgs.append(("Scheduled", lambda lg: notices.scheduled(t, lg)))
        elif t["status"] == "Escalated":
            msgs.append(("Delay", lambda lg: notices.delay(t, lg, call_by)))
        t["notices"] = [{"kind": k, "lang": t["lang"], "en": f("en"), "es": f("es")} for k, f in msgs]

    for o in old:
        o["created"] = clock.parse(o["created"])
    extra = []
    for o in old:
        if o["status"] == "Resolved":
            c = by_id[o["client"]]
            extra.append({"kind": "Resolved", "ticket": o["id"], "client": c["name"], "lang": c["language"],
                          "en": notices.resolved(o, o["contact"], "en"), "es": notices.resolved(o, o["contact"], "es")})
    for m in maint:
        c = by_id[m["client"]]
        extra.append({"kind": "Maintenance", "ticket": None, "client": c["name"], "lang": c["language"],
                      "en": notices.maintenance(m, c, "en"), "es": notices.maintenance(m, c, "es")})

    status, ages = reports.status_and_age(old, tickets, now)
    return {
        "company": clients["company"],
        "now": now,
        "tickets": sorted(tickets, key=lambda t: (t["priority"], t["start_by"])),
        "techs": techs,
        "old_tickets": old,
        "utilization": reports.utilization(techs),
        "status": status,
        "ages": ages,
        "licenses": reports.licenses(data_dir / "licenses.csv", data_dir / "users.csv"),
        "notices": extra,
        "clients": by_id,
    }
