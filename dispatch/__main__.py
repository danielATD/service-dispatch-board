"""Command line for the dispatch desk.

  python -m dispatch plan                 the day's plan in the terminal
  python -m dispatch board [--open]       write docs/index.html (and open it)
  python -m dispatch notices [--lang es]  every client notice, ready to send
  python -m dispatch licenses             license reconciliation
"""
import argparse
import pathlib
import sys
import webbrowser

from . import board, clock, engine

ROOT = pathlib.Path(__file__).resolve().parent.parent


def cmd_plan(r):
    print(f"{r['company']}, {r['now']:%A %B %d %Y}, board time {clock.hm(r['now'])} ET\n")
    for t in r["tickets"]:
        who = f"{t['tech_name']} {clock.hm(t['start'])}-{clock.hm(t['end'])}" if t.get("tech_name") else "-"
        due = t["start_by"].strftime("%a %H:%M")
        print(f"{t['id']}  {t['priority']}  {t['status']:<9}  start by {due:<9}  {who:<26}  "
              f"{t['client_name']}: {t['subject']}")
        if t.get("escalation"):
            print(f"         why: {t['escalation']}")
            for o in t["options"]:
                print(f"         option: {o}")
    print("\nUtilization")
    for u in r["utilization"]:
        print(f"  {u['tech']:<16} {u['billable_min'] / 60:4.1f} of {u['available_min'] / 60:4.1f} h  "
              f"{u['utilization'] * 100:3.0f}%")
    return 0


def cmd_notices(r, lang):
    for t in r["tickets"]:
        for n in t["notices"]:
            print(f"[{n['kind']}] {t['id']} to {t['contact']} ({t['client_name']})\n{n[lang or n['lang']]}\n")
    for n in r["notices"]:
        print(f"[{n['kind']}] to {n['client']}\n{n[lang or n['lang']]}\n")
    return 0


def cmd_licenses(r):
    for x in r["licenses"]:
        print(f"{r['clients'][x['client']]['name']:<28} {x['product']:<34} bought {x['purchased']:>2}  "
              f"active {x['active']:>2}  disabled {x['disabled']}  {x['finding']}")
    print(f"\nMonthly savings available: ${sum(x['monthly_waste'] for x in r['licenses']):.2f}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="dispatch", description="A small IT service dispatch desk.")
    p.add_argument("--data", default=str(ROOT / "data"), help="folder with the inbox and the CSV/JSON files")
    p.add_argument("--now", default=engine.DEFAULT_NOW, help='board time, "YYYY-MM-DD HH:MM" ET')
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    b = sub.add_parser("board")
    b.add_argument("--out", default=str(ROOT / "docs" / "index.html"))
    b.add_argument("--open", action="store_true", help="open the board in the browser")
    n = sub.add_parser("notices")
    n.add_argument("--lang", choices=["en", "es"])
    sub.add_parser("licenses")
    a = p.parse_args(argv)

    r = engine.run(a.data, a.now)
    if a.cmd == "plan":
        return cmd_plan(r)
    if a.cmd == "notices":
        return cmd_notices(r, a.lang)
    if a.cmd == "licenses":
        return cmd_licenses(r)
    out = board.write(r, a.out)
    print(f"Board written to {out}")
    if a.open:
        webbrowser.open(out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
