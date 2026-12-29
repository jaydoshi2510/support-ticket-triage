import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from triage.classifier import classify, route_for
from triage.cli import export_csv
from triage.db import TicketStore


class ClassifierTests(unittest.TestCase):
    def test_authentication_category(self):
        r = classify("Locked out", "password login fails, MFA never arrives")
        self.assertEqual(r.category, "authentication")

    def test_network_category(self):
        self.assertEqual(classify("VPN connection drops").category, "network")

    def test_outage_is_p1(self):
        r = classify("VPN outage", "down for everyone, entire team cannot work, urgent")
        self.assertEqual(r.priority, "P1")
        self.assertGreaterEqual(r.score, 70)

    def test_minor_issue_is_low_priority(self):
        r = classify("Printer jammed", "just me affected")
        self.assertIn(r.priority, ("P3", "P4"))

    def test_unknown_is_general(self):
        self.assertEqual(classify("Question about the office party").category, "general")


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = TicketStore(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_add_sets_sla_deadline_by_priority(self):
        ticket = self.store.add("a.user", "VPN outage for everyone",
                                "entire team cannot work, urgent")
        created = datetime.fromisoformat(ticket["created_at"])
        deadline = datetime.fromisoformat(ticket["sla_deadline"])
        self.assertEqual(ticket["priority"], "P1")
        self.assertEqual(deadline - created, timedelta(hours=4))

    def test_list_open_sorted_by_score(self):
        self.store.add("a", "Printer jammed", "just me")
        self.store.add("b", "Outage", "down for everyone, urgent, cannot work")
        self.assertEqual(self.store.list_open()[0]["requester"], "b")

    def test_resolve_removes_from_open(self):
        ticket = self.store.add("a", "Password reset help")
        self.store.resolve(ticket["id"])
        self.assertEqual(self.store.list_open(), [])

    def test_sla_report_breached(self):
        old = datetime.now(timezone.utc) - timedelta(days=4)
        self.store.add("a", "Password issue", created_at=old)
        report = self.store.sla_report()
        self.assertEqual(len(report["breached"]), 1)

    def test_export_csv_writes_open_tickets(self):
        import csv as csv_module
        self.store.add("a", "VPN down for everyone", "urgent, cannot work")
        resolved = self.store.add("b", "Printer jammed")
        self.store.resolve(resolved["id"])
        out = Path(self.tmp.name) / "queue.csv"
        self.assertEqual(export_csv(self.store, str(out)), 1)
        rows = list(csv_module.DictReader(out.open()))
        self.assertEqual(rows[0]["requester"], "a")
        self.assertEqual(rows[0]["category"], "network")
        self.assertIn("sla_deadline", rows[0])
        self.assertEqual(rows[0]["assigned_team"], "Network Operations")

    def test_team_routing_by_category(self):
        self.assertEqual(route_for("network"), "Network Operations")
        self.assertEqual(route_for("authentication"), "Identity and Access")
        self.assertEqual(route_for("general"), "Service Desk")
        self.assertEqual(route_for("unknown-thing"), "Service Desk")
        self.assertEqual(classify("VPN connection drops").team,
                         "Network Operations")

    def test_add_stores_assigned_team(self):
        ticket = self.store.add("a", "Laptop battery swelling")
        self.assertEqual(ticket["assigned_team"], "Desktop Support")

    def test_list_open_filters_by_team(self):
        self.store.add("a", "VPN down for everyone", "urgent, cannot work")
        self.store.add("b", "Printer jammed", "just me")
        network = self.store.list_open(team="network operations")
        self.assertEqual([t["requester"] for t in network], ["a"])
        self.assertEqual(len(self.store.list_open()), 2)

    def test_old_database_gets_team_column(self):
        import sqlite3
        old_path = Path(self.tmp.name) / "old.db"
        conn = sqlite3.connect(old_path)
        conn.execute(
            "CREATE TABLE tickets (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " requester TEXT NOT NULL, subject TEXT NOT NULL,"
            " body TEXT NOT NULL DEFAULT '', category TEXT NOT NULL,"
            " priority TEXT NOT NULL, score INTEGER NOT NULL,"
            " status TEXT NOT NULL DEFAULT 'open',"
            " created_at TEXT NOT NULL, sla_deadline TEXT NOT NULL,"
            " resolved_at TEXT)")
        conn.execute(
            "INSERT INTO tickets (requester, subject, category, priority,"
            " score, created_at, sla_deadline) VALUES"
            " ('a', 'VPN down', 'network', 'P2', 60,"
            " '2026-12-28T00:00:00+00:00', '2026-12-28T08:00:00+00:00')")
        conn.commit(); conn.close()
        store = TicketStore(old_path)
        try:
            self.assertEqual(store.list_open()[0]["assigned_team"],
                             "Network Operations")
        finally:
            store.close()

    def test_stats_counts(self):
        self.store.add("a", "VPN down")
        self.store.add("b", "Wi-Fi drops")
        self.assertEqual(self.store.stats()["total"], 2)


if __name__ == "__main__":
    unittest.main()
