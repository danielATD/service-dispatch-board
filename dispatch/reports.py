"""Technician utilization, tickets by status and age, and license reconciliation."""
import csv
from collections import Counter, defaultdict

AGE_BUCKETS = [("Under 1 day", 1), ("1 to 3 days", 3), ("3 to 7 days", 7), ("Over 7 days", None)]
TARGET_UTILIZATION = 0.75


def utilization(techs):
    rows = []
    for x in techs:
        avail, billable = x.available_minutes(), x.billable_minutes()
        travel = sum((b["end"] - b["start"]).seconds // 60 for b in x.blocks if b["kind"] == "travel")
        rows.append({"tech": x.name, "mode": x.mode, "available_min": avail, "billable_min": billable,
                     "travel_min": travel, "utilization": round(billable / avail, 3) if avail else 0.0})
    return rows


def status_and_age(old_tickets, new_tickets, now):
    status = Counter()
    ages = Counter()
    for t in old_tickets:
        if t["status"] == "Resolved":
            status["Resolved today"] += 1
            continue
        status[t["status"]] += 1
        ages[_bucket((now - t["created"]).total_seconds() / 86400)] += 1
    for t in new_tickets:
        status[t["status"]] += 1
        ages[_bucket((now - t["received"]).total_seconds() / 86400)] += 1
    return dict(status), [{"bucket": name, "count": ages.get(name, 0)} for name, _ in AGE_BUCKETS]


def _bucket(days):
    for name, limit in AGE_BUCKETS:
        if limit is None or days < limit:
            return name


def licenses(licenses_csv, users_csv):
    assigned = defaultdict(lambda: {"active": 0, "disabled": 0})
    with open(users_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            assigned[(r["client"], r["product"])][r["account_status"]] += 1
    rows = []
    with open(licenses_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (r["client"], r["product"])
            bought, cost = int(r["seats_purchased"]), float(r["monthly_cost_per_seat"])
            act, dis = assigned[key]["active"], assigned[key]["disabled"]
            in_use = act + dis
            finding = []
            if in_use > bought:
                finding.append(f"{in_use - bought} seat(s) over what was bought")
            if dis:
                finding.append(f"{dis} disabled account(s) still hold a seat")
            if bought > in_use:
                finding.append(f"{bought - in_use} seat(s) unassigned")
            reclaim = dis + max(bought - in_use, 0)
            rows.append({"client": r["client"], "product": r["product"], "purchased": bought, "active": act,
                         "disabled": dis, "status": "Check" if finding else "OK",
                         "finding": "; ".join(finding) or "Matches",
                         "monthly_waste": round(min(reclaim, bought) * cost, 2) if bought >= in_use else 0.0})
    return rows
