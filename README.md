# service-dispatch-board

[![CI](https://github.com/danielATD/service-dispatch-board/actions/workflows/ci.yml/badge.svg)](https://github.com/danielATD/service-dispatch-board/actions/workflows/ci.yml)

A small IT dispatch desk for a managed service provider. It reads the morning's service requests
(emails, web forms and notes from phone calls, in English and Spanish), sets a priority, assigns each one
to a technician by skill, zone and free time, builds the day's schedule without overlaps, checks every
ticket against its SLA and escalates what cannot start in time, with the reason. It also writes the
client notices and the daily reports, and puts everything on one web board.

Live board with the sample day: https://danielatd.github.io/service-dispatch-board/

![Dispatch board at 1440 px](docs/board-1440.png)

Python 3.10+, standard library only. The board is plain HTML, CSS and JavaScript. 23 tests run in CI on
Python 3.10 to 3.13.

## The problem

A dispatcher at a small IT company spends the morning answering the same questions again and again:
what is most urgent, who can take it, when can they get there, and what do we tell the client. When the
answer is "nobody in time", the service manager should hear about it early, with options, not at 4 PM.
This project is how I would organize that work.

## What it does

**Intake.** Requests come from `data/inbox/`: emails (the client is found from the sender's domain), web
forms (JSON) and call notes typed by whoever answered the phone. The language is detected so the client
gets replies in English or Spanish.

**Priority.** Impact (one person, a team, the whole office) and urgency (can they work or not) go into a
standard matrix, P1 to P4. Security incidents go one level up. The rules are keyword lists in
`dispatch/classify.py` that a dispatcher can read and change, and every ticket keeps the words that
decided its priority (click any ticket on the board to see them).

**SLA.** Each client has a plan (Gold or Standard) with a start-by time per priority, counted in business
hours (8:30 AM to 5:30 PM Eastern, Monday to Friday). A request that arrives at 7:50 AM starts its clock
at 8:30.

**Assignment and schedule.** Tickets are placed by priority, then by deadline. For each one the engine
looks at every technician who has the skill, works that way (remote or field) and covers that zone, and
takes the earliest start. Field jobs carry 30 minutes of travel (15 inside the same zone). Lunch, earlier
bookings and short shifts are respected.

**Escalation.** If no one can start before the SLA deadline, the ticket is escalated with the reason and
with options for the service manager: who has the skill but is outside the rule (another zone, a remote
first look), or overtime. If there is no room today but the SLA allows tomorrow, it is queued instead.

**Client notices.** Received, scheduled, delay, resolved and planned maintenance, in short plain
sentences, in English and in Spanish. Each one says what happened, what comes next and when.

**Reports.** Billable hours against available hours per technician, tickets by status and by age, and a
license check that compares seats bought (`licenses.csv`) with the accounts that hold them (`users.csv`):
seats over what was bought, disabled accounts still holding a seat, and the monthly cost of unused seats.

## The sample day

Monday, December 7, 2026 at 9:00 AM, for Peachtree Tech Partners, a made-up IT company in Atlanta with
seven small clients and five technicians (two remote, three in the field). 14 requests came in before
9 AM. The result:

- 13 scheduled inside their SLA, including a whole-office internet outage (P1, on site) and an employee
  who typed her password into a phishing page (P1, remote).
- 1 escalated: the warehouse Wi-Fi at Marietta Auto Parts. Only one field technician covers Marietta,
  he is at the P1 outage until 11:30 and his shift ends at 1:30 PM. The board suggests a remote first look
  at 10:30 or sending a technician from another zone.
- Utilization shows one field technician at 18%, which is the first place to look for room.
- The license check finds Casa Luna over its Microsoft 365 seats while a disabled account still holds
  one, the same morning they asked to buy another seat.

## How to run it

```
python -m dispatch board --open     # build docs/index.html and open it
python -m dispatch plan             # the same plan in the terminal
python -m dispatch notices          # every client notice (add --lang es or --lang en)
python -m dispatch licenses         # the license check
python -m dispatch --now "2026-12-07 13:00" plan   # replan the day from another time
python -m unittest discover -s tests -v
```

To use your own data, copy `data/` and pass `--data your-folder`. Screenshots are made with
`scripts/screenshots.py` (needs Playwright).

## Layout

```
data/inbox/            14 sample requests (email .txt, web form .json, call notes .txt)
data/clients.json      clients, zones, plans and the SLA table
data/technicians.json  skills, zones, shifts and what was already booked
data/licenses.csv      seats bought per client and product
data/users.csv         accounts holding each license
dispatch/              intake, classify, sla, schedule, notices, reports, board
docs/                  the generated board (GitHub Pages) and screenshots
```

## What it is not

- It does not connect to a real ticketing system or PSA. In a real job the same rules would live inside
  the tool the team already uses; this shows the reasoning behind them.
- All clients, people, emails and numbers are made up.
- Travel time is a fixed estimate per zone, not a maps lookup, and durations are estimates per category.
- I built it with Claude Code as a coding assistant. I wrote the rules and the sample day, and checked
  every result by running it.

## License

MIT
