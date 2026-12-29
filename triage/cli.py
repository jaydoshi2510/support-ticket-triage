"""Command-line interface: python -m triage.cli <command> [options]"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .db import TicketStore


EXPORT_FIELDS = ["id", "requester", "subject", "category", "priority",
                 "score", "status", "assigned_team", "created_at",
                 "sla_deadline"]


def export_csv(store: TicketStore, path: str) -> int:
    """Write open tickets (highest priority first) to a CSV file.

    Returns the number of tickets written. Useful for sharing the
    queue with a team lead or importing into a spreadsheet/BI tool.
    """
    tickets = store.list_open()
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=EXPORT_FIELDS,
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(tickets)
    return len(tickets)


def _fmt(ticket: dict) -> str:
    return (f"#{ticket['id']:<3} [{ticket['priority']}] score={ticket['score']:<3} "
            f"{ticket['category']:<14} {ticket['subject']} "
            f"(from {ticket['requester']}, "
            f"team {ticket.get('assigned_team', 'Service Desk')}, "
            f"SLA {ticket['sla_deadline'][:16]})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Support ticket triage tool")
    parser.add_argument("--db", default="tickets.db", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add and triage a ticket")
    p_add.add_argument("--requester", required=True)
    p_add.add_argument("--subject", required=True)
    p_add.add_argument("--body", default="")

    p_import = sub.add_parser("import", help="Import tickets from a JSON file")
    p_import.add_argument("file")

    p_list = sub.add_parser("list", help="List open tickets, highest priority first")
    p_list.add_argument("--team", help="Only show tickets routed to this team")
    sub.add_parser("sla", help="Show SLA report (breached / at risk / on track)")
    sub.add_parser("stats", help="Show counts by category and priority")

    p_export = sub.add_parser("export", help="Export open tickets to CSV")
    p_export.add_argument("file", help="CSV file to write")

    p_resolve = sub.add_parser("resolve", help="Mark a ticket resolved")
    p_resolve.add_argument("id", type=int)

    args = parser.parse_args(argv)
    store = TicketStore(args.db)
    try:
        if args.command == "add":
            print(_fmt(store.add(args.requester, args.subject, args.body)))
        elif args.command == "import":
            tickets = json.loads(Path(args.file).read_text(encoding="utf-8"))
            for t in tickets:
                print(_fmt(store.add(t["requester"], t["subject"], t.get("body", ""))))
            print(f"Imported {len(tickets)} tickets.")
        elif args.command == "list":
            open_tickets = store.list_open(team=args.team)
            print("\n".join(_fmt(t) for t in open_tickets) or "No open tickets.")
        elif args.command == "sla":
            report = store.sla_report()
            for state in ("breached", "at_risk", "on_track"):
                print(f"{state.replace('_', ' ').title()}: {len(report[state])}")
                for t in report[state]:
                    print("  " + _fmt(t))
        elif args.command == "stats":
            stats = store.stats()
            print(f"Total tickets: {stats['total']}")
            for row in stats["breakdown"]:
                print(f"  {row['category']:<14} {row['priority']}  {row['n']}")
        elif args.command == "export":
            n = export_csv(store, args.file)
            print(f"Exported {n} open ticket(s) to {args.file}")
        elif args.command == "resolve":
            ticket = store.resolve(args.id)
            print(_fmt(ticket) if ticket else f"No ticket #{args.id}")
            return 0 if ticket else 1
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
