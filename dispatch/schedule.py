"""Assign tickets to technicians and build the day's agenda without overlaps.

Order: priority first, then the earliest start-by deadline. For each ticket the engine looks at
every technician with the skill (and the zone, for field work) and takes the earliest start;
ties go to whoever has less billable work booked. Field jobs carry travel time before them.
"""
from datetime import datetime, timedelta

from . import clock

TRAVEL_OTHER_ZONE = 30
TRAVEL_SAME_ZONE = 15


class Tech:
    def __init__(self, raw, day, lunch):
        self.id, self.name, self.mode = raw["id"], raw["name"], raw["mode"]
        self.zones, self.skills = raw["zones"], raw["skills"]
        self.shift = (clock.at(day, raw["shift"][0]), clock.at(day, raw["shift"][1]))
        self.blocks = []  # dicts with start, end, kind, title, billable, zone, ticket
        ls, le = clock.at(day, lunch[0]), clock.at(day, lunch[1])
        if self.shift[0] <= ls and le <= self.shift[1]:
            self.blocks.append({"start": ls, "end": le, "kind": "break", "title": "Lunch", "billable": False})
        for b in raw.get("booked", []):
            self.blocks.append({"start": clock.at(day, b["start"]), "end": clock.at(day, b["end"]),
                                "kind": "booked", "title": b["title"], "billable": b["billable"],
                                "zone": b.get("zone")})
        self.blocks.sort(key=lambda b: b["start"])

    def available_minutes(self):
        breaks = sum((b["end"] - b["start"]).seconds // 60 for b in self.blocks if b["kind"] == "break")
        return (self.shift[1] - self.shift[0]).seconds // 60 - breaks

    def billable_minutes(self):
        return sum((b["end"] - b["start"]).seconds // 60 for b in self.blocks if b["billable"])

    def can_take(self, ticket):
        if ticket["category"] not in self.skills or ticket["mode"] != self.mode:
            return False
        return self.mode == "remote" or ticket["zone"] in self.zones

    def _zone_before(self, when):
        zone = None
        for b in self.blocks:
            if b["end"] <= when and b.get("zone"):
                zone = b["zone"]
        return zone

    def earliest_slot(self, not_before, minutes, zone=None):
        """Earliest (travel_start, work_start, work_end) that fits today, or None."""
        cursor = max(not_before, self.shift[0])
        busy = sorted(self.blocks, key=lambda b: b["start"])
        while cursor < self.shift[1]:
            travel = 0
            if zone:
                travel = TRAVEL_SAME_ZONE if self._zone_before(cursor) == zone else TRAVEL_OTHER_ZONE
            start = cursor + timedelta(minutes=travel)
            end = start + timedelta(minutes=minutes)
            clash = next((b for b in busy if b["start"] < end and cursor < b["end"]), None)
            if clash is None and end <= self.shift[1]:
                return cursor, start, end
            if clash is None:
                return None
            cursor = clash["end"]
        return None

    def book(self, ticket, travel_start, start, end):
        if travel_start < start:
            self.blocks.append({"start": travel_start, "end": start, "kind": "travel",
                                "title": f"Travel to {ticket['zone']}", "billable": False, "zone": None})
        self.blocks.append({"start": start, "end": end, "kind": "ticket", "title": ticket["subject"],
                            "billable": True, "zone": ticket["zone"] if ticket["mode"] == "field" else None,
                            "ticket": ticket["id"], "priority": ticket["priority"]})
        self.blocks.sort(key=lambda b: b["start"])


def plan_day(tickets, techs, now):
    """Mutates each ticket with its outcome: Scheduled, Queued (later, inside SLA) or Escalated."""
    day_end = datetime.combine(now.date(), clock.DAY_END)
    order = sorted(tickets, key=lambda t: (t["priority"], t["start_by"], t["received"]))
    for t in order:
        not_before = max(now, clock.next_open(t["received"]))
        able = [x for x in techs if x.can_take(t)]
        if not able:
            t["status"] = "Escalated"
            t["escalation"] = (f"No technician covers {t['category']} work"
                               + (f" on site in {t['zone']}." if t["mode"] == "field" else " remotely."))
            t["options"] = _options(t, techs, not_before)
            continue
        best = None
        for x in able:
            slot = x.earliest_slot(not_before, t["minutes"], t["zone"] if t["mode"] == "field" else None)
            if slot and (best is None or (slot[1], x.billable_minutes()) < (best[1][1], best[0].billable_minutes())):
                best = (x, slot)
        if best and best[1][1] <= t["start_by"]:
            x, (travel_start, start, end) = best
            x.book(t, travel_start, start, end)
            t.update(status="Scheduled", tech=x.id, tech_name=x.name, start=start, end=end)
        elif best is None and t["start_by"] > day_end:
            t["status"] = "Queued"
            t["note"] = "No room today. Still inside the SLA: book it first thing on the next business day."
        else:
            t["status"] = "Escalated"
            names = ", ".join(x.name for x in able)
            if best:
                t["escalation"] = (f"Earliest start is {clock.hm(best[1][1])} with {best[0].name}, "
                                   f"after the SLA start-by of {clock.hm(t['start_by'])}.")
            else:
                t["escalation"] = (f"Only {names} can take it and there is no free slot today; "
                                   f"the SLA says work starts by {clock.hm(t['start_by'])}.")
            t["options"] = _options(t, techs, not_before)
    return tickets


def _options(t, techs, not_before):
    """Ideas for the service manager: people with the skill who are free but outside the rule."""
    ideas = []
    for x in techs:
        if t["category"] not in x.skills or x.can_take(t):
            continue
        if x.mode == "field":
            slot = x.earliest_slot(not_before, t["minutes"], t["zone"])
            where = "but does not cover " + t["zone"]
        else:
            slot = x.earliest_slot(not_before, min(t["minutes"], 30))
            where = "remotely for a first look"
        if slot:
            ideas.append(f"{x.name} could start at {clock.hm(slot[1])}, {where}.")
    ideas.append("Approve overtime, or agree a new time with the client and log it on the ticket.")
    return ideas
