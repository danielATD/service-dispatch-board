"""Write the dispatch board: one static HTML file with the day's data inside it."""
import json
import pathlib
from datetime import datetime

from . import clock

WEB = pathlib.Path(__file__).parent / "web"
CATEGORY_LABEL = {"security": "Security", "network": "Network", "printers": "Printers and scanners",
                  "onboarding": "New user", "licensing": "Licensing", "accounts": "Accounts and access",
                  "m365": "Microsoft 365", "hardware": "Hardware", "software": "Software"}


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M") if isinstance(dt, datetime) else dt


def board_data(result):
    tickets = []
    for t in result["tickets"]:
        tickets.append({
            "id": t["id"], "priority": t["priority"], "client": t["client_name"], "zone": t["zone"],
            "tier": t["tier"], "subject": t["subject"], "channel": t["channel"], "contact": t["contact"],
            "category": CATEGORY_LABEL[t["category"]], "mode": t["mode"], "minutes": t["minutes"],
            "impact": t["impact"], "urgency": t["urgency"], "why": t["why"], "lang": t["lang"],
            "received": _iso(t["received"]), "start_by": _iso(t["start_by"]), "status": t["status"],
            "tech": t.get("tech_name"), "start": _iso(t.get("start")), "end": _iso(t.get("end")),
            "escalation": t.get("escalation"), "options": t.get("options", []), "note": t.get("note"),
            "notices": t["notices"],
        })
    techs = []
    for x in result["techs"]:
        techs.append({"name": x.name, "mode": x.mode, "zones": x.zones, "skills": x.skills,
                      "shift": [_iso(x.shift[0]), _iso(x.shift[1])],
                      "blocks": [{"start": _iso(b["start"]), "end": _iso(b["end"]), "kind": b["kind"],
                                  "title": b["title"], "ticket": b.get("ticket"), "priority": b.get("priority")}
                                 for b in x.blocks]})
    return {
        "company": result["company"], "now": _iso(result["now"]),
        "day_start": _iso(datetime.combine(result["now"].date(), clock.DAY_START)),
        "day_end": _iso(datetime.combine(result["now"].date(), clock.DAY_END)),
        "tickets": tickets, "techs": techs, "utilization": result["utilization"],
        "status": result["status"], "ages": result["ages"], "licenses": result["licenses"],
        "clients": {k: v["name"] for k, v in result["clients"].items()},
        "notices": result["notices"],
    }


def render(result):
    html = (WEB / "board.html").read_text(encoding="utf-8")
    data = json.dumps(board_data(result), ensure_ascii=False).replace("</", "<\\/")
    return (html.replace("/*CSS*/", (WEB / "board.css").read_text(encoding="utf-8"))
                .replace("/*JS*/", (WEB / "board.js").read_text(encoding="utf-8"))
                .replace("/*DATA*/null", data))


def write(result, out):
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(result), encoding="utf-8")
    return out
