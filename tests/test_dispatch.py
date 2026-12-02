import json
import pathlib
import tempfile
import unittest
from datetime import datetime

from dispatch import board, classify, clock, engine, intake, reports, schedule

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"


def req(subject, body=""):
    return {"subject": subject, "body": body}


class ClockTests(unittest.TestCase):
    def test_before_opening_starts_at_830(self):
        self.assertEqual(clock.next_open(clock.parse("2026-12-07 07:10")), clock.parse("2026-12-07 08:30"))

    def test_minutes_roll_over_to_next_day(self):
        self.assertEqual(clock.add_business_minutes(clock.parse("2026-12-07 17:00"), 60),
                         clock.parse("2026-12-08 09:00"))

    def test_friday_rolls_to_monday(self):
        self.assertEqual(clock.add_business_minutes(clock.parse("2026-12-11 17:00"), 60),
                         clock.parse("2026-12-14 09:00"))

    def test_weekend_request_waits_for_monday(self):
        self.assertEqual(clock.next_open(clock.parse("2026-12-12 10:00")), clock.parse("2026-12-14 08:30"))


class ClassifyTests(unittest.TestCase):
    def test_whole_office_down_is_p1_field(self):
        c = classify.classify(req("Internet down", "Whole office offline. Please send someone."))
        self.assertEqual((c["category"], c["priority"], c["mode"]), ("network", "P1", "field"))

    def test_phishing_with_password_is_p1(self):
        c = classify.classify(req("Odd email", "I clicked the link and typed my password."))
        self.assertEqual((c["category"], c["priority"]), ("security", "P1"))

    def test_spanish_request(self):
        c = classify.classify(req("Impresora", "La impresora no imprime, cuando puedan."))
        self.assertEqual((c["category"], c["urgency"], c["priority"]), ("printers", "low", "P4"))

    def test_no_false_match_inside_words(self):
        c = classify.classify(req("Shared mailbox access", "Please add Jess."))
        self.assertEqual(c["category"], "accounts")

    def test_reasons_are_kept(self):
        c = classify.classify(req("Two staff locked out", "Deadline today."))
        self.assertTrue(any("deadline today" in w for w in c["why"]))
        self.assertEqual(c["priority"], "P2")


class IntakeTests(unittest.TestCase):
    def test_email_client_from_domain(self):
        clients = json.loads((DATA / "clients.json").read_text())["clients"]
        r = intake.load_request(DATA / "inbox" / "01-email-midtown-printers.txt", clients)
        self.assertEqual(r["client"], "midtown-dental")
        self.assertEqual(r["contact"], "Amy Chen")

    def test_language_detection(self):
        self.assertEqual(intake.detect_language("La computadora de la caja no enciende"), "es")
        self.assertEqual(intake.detect_language("The printer is offline"), "en")


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.day = datetime(2026, 12, 7).date()

    def tech(self, **kw):
        raw = {"id": "a", "name": "Ann Lee", "mode": "remote", "zones": [], "shift": ["08:30", "17:30"],
               "skills": ["network"], "booked": []}
        raw.update(kw)
        return schedule.Tech(raw, self.day, ["12:30", "13:00"])

    def ticket(self, **kw):
        t = {"id": "T-1", "subject": "x", "category": "network", "mode": "remote", "zone": "Midtown",
             "minutes": 60, "priority": "P2", "received": clock.parse("2026-12-07 08:40"),
             "start_by": clock.parse("2026-12-07 12:00")}
        t.update(kw)
        return t

    def test_no_overlaps(self):
        x = self.tech()
        ts = [self.ticket(id=f"T-{i}") for i in range(6)]
        schedule.plan_day(ts, [x], clock.parse("2026-12-07 09:00"))
        work = sorted((b["start"], b["end"]) for b in x.blocks)
        for (s1, e1), (s2, e2) in zip(work, work[1:]):
            self.assertLessEqual(e1, s2)

    def test_skips_lunch(self):
        x = self.tech(booked=[{"start": "09:00", "end": "12:00", "title": "b", "billable": True}])
        t = self.ticket(start_by=clock.parse("2026-12-07 17:00"))
        schedule.plan_day([t], [x], clock.parse("2026-12-07 09:00"))
        self.assertEqual(clock.hm(t["start"]), "13:00")

    def test_escalates_when_too_late(self):
        x = self.tech(booked=[{"start": "09:00", "end": "11:00", "title": "b", "billable": True}])
        t = self.ticket(start_by=clock.parse("2026-12-07 10:00"))
        schedule.plan_day([t], [x], clock.parse("2026-12-07 09:00"))
        self.assertEqual(t["status"], "Escalated")
        self.assertIn("after the SLA", t["escalation"])

    def test_field_zone_and_travel(self):
        x = self.tech(mode="field", zones=["Midtown"])
        t = self.ticket(mode="field")
        schedule.plan_day([t], [x], clock.parse("2026-12-07 09:00"))
        self.assertEqual(clock.hm(t["start"]), "09:30")
        far = self.ticket(id="T-2", mode="field", zone="Marietta")
        schedule.plan_day([far], [x], clock.parse("2026-12-07 09:00"))
        self.assertEqual(far["status"], "Escalated")
        self.assertIn("No technician", far["escalation"])

    def test_queued_when_sla_allows_tomorrow(self):
        x = self.tech(shift=["08:30", "09:30"])
        t = self.ticket(minutes=120, start_by=clock.parse("2026-12-09 12:00"))
        schedule.plan_day([t], [x], clock.parse("2026-12-07 09:00"))
        self.assertEqual(t["status"], "Queued")


class ReportTests(unittest.TestCase):
    def test_license_findings(self):
        rows = {(r["client"], r["product"]): r for r in reports.licenses(DATA / "licenses.csv", DATA / "users.csv")}
        luna = rows[("casa-luna", "Microsoft 365 Business Basic")]
        self.assertIn("over what was bought", luna["finding"])
        self.assertEqual(rows[("marietta-auto", "Microsoft 365 Business Basic")]["status"], "OK")


class SampleDayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = engine.run(DATA)

    def test_every_request_has_an_outcome(self):
        self.assertEqual(len(self.r["tickets"]), 14)
        for t in self.r["tickets"]:
            self.assertIn(t["status"], {"Scheduled", "Queued", "Escalated"})

    def test_scheduled_work_starts_inside_sla(self):
        for t in self.r["tickets"]:
            if t["status"] == "Scheduled":
                self.assertLessEqual(t["start"], t["start_by"], t["id"])

    def test_marietta_wifi_is_escalated_with_options(self):
        t = next(t for t in self.r["tickets"] if t["subject"].startswith("Wi-Fi"))
        self.assertEqual(t["status"], "Escalated")
        self.assertTrue(t["options"])

    def test_notices_in_both_languages_without_dashes(self):
        texts = [n[l] for t in self.r["tickets"] for n in t["notices"] for l in ("en", "es")]
        texts += [n[l] for n in self.r["notices"] for l in ("en", "es")]
        self.assertGreater(len(texts), 40)
        for s in texts:
            self.assertNotRegex(s, "[—–]")
            self.assertLess(max(len(x.split()) for x in s.split(". ")), 40)

    def test_utilization_never_over_100(self):
        for u in self.r["utilization"]:
            self.assertLessEqual(u["utilization"], 1.0)

    def test_board_html(self):
        with tempfile.TemporaryDirectory() as d:
            out = board.write(self.r, pathlib.Path(d) / "index.html")
            html = out.read_text()
        self.assertIn("T-1061", html)
        self.assertNotIn("/*DATA*/", html)
        self.assertNotIn("/*JS*/", html)


if __name__ == "__main__":
    unittest.main()
