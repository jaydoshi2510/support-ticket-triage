# Support Ticket Triage

A Python CLI that categorizes IT support tickets, scores their priority, and tracks SLA deadlines in SQLite, the first-pass triage a help desk does on every incoming ticket, automated with transparent rules.

## The problem

Support queues fill up faster than analysts can read them. Someone has to decide, for every ticket: *what kind of issue is this, how urgent is it, and when does it breach SLA?* Doing that consistently by hand is slow, and inconsistent priority calls are how urgent outages end up behind printer jams.

## Features

- **Automatic categorization**, authentication, network, hardware, software, email, account, or general, based on keyword matching
- **Priority scoring (P1 to P4)**, urgency and impact signals ("outage", "entire team cannot work", "locked out", "battery swelling") produce a 0 to 100 score
- **Explainable decisions**, every classification records which keywords matched, so routing can be justified, not just asserted
- **Team routing**, each category routes to an owning team (network to Network Operations, authentication and account to Identity and Access, hardware to Desktop Support, software to Application Support, email to Messaging Support, general stays with the Service Desk), stored on the ticket and filterable with `list --team`
- **SLA tracking**, deadline set from priority (P1: 4h, P2: 8h, P3: 24h, P4: 72h), with breached / at-risk / on-track reporting
- **SQLite storage**, no server, no dependencies; the database is a single file
- **Bulk import**, load tickets from JSON, plus sample data included

## Tech

Python 3.10+ standard library only (`argparse`, `sqlite3`, `json`, `re`). Zero external dependencies.

## Setup

```bash
git clone https://github.com/jaydoshi2510/support-ticket-triage.git
cd support-ticket-triage
python3 -m triage.cli --help
```

## Usage

Import the sample tickets and see them triaged:

```bash
python3 -m triage.cli import data/sample_tickets.json
```

```
#1   [P1] score=100 network        VPN down for everyone in the office (from priya.sharma, team Network Operations, SLA 2026-12-29T04:02)
#2   [P3] score=30  authentication Locked out after password change (from marcus.lee, team Identity and Access, SLA 2026-12-30T00:02)
#3   [P4] score=15  email          Outlook calendar invite not sending (from sara.ahmed, team Messaging Support, SLA 2027-01-01T00:02)
#4   [P3] score=35  hardware       Laptop battery swelling (from tom.becker, team Desktop Support, SLA 2026-12-30T00:02)
#5   [P4] score=20  account        New hire account setup for Monday (from nina.patel, team Identity and Access, SLA 2027-01-01T00:02)
#6   [P4] score=20  software       App closes with error on export (from alex.roy, team Application Support, SLA 2027-01-01T00:02)
#7   [P3] score=40  network        Wi-Fi connection drops in meeting room (from julia.kim, team Network Operations, SLA 2026-12-30T00:02)
#8   [P4] score=10  hardware       Printer on third floor jammed (from omar.haddad, team Desktop Support, SLA 2027-01-01T00:02)
Imported 8 tickets.
```

List the open queue, highest priority first:

```bash
python3 -m triage.cli list
python3 -m triage.cli list --team "Network Operations"   # one team queue only
```

Add a single ticket, check SLA health, view stats, resolve a ticket:

```bash
python3 -m triage.cli add --requester jane.doe --subject "Cannot log in" --body "Password reset loop, locked out"
python3 -m triage.cli sla
python3 -m triage.cli stats
python3 -m triage.cli resolve 1
python3 -m triage.cli export queue.csv   # Exported N open ticket(s) to queue.csv
```

Use `--db path/to/file.db` to point at a different database.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

15 tests covering classification, priority scoring, team routing (including migration of older databases), SLA deadline calculation, queue ordering and team filtering, resolution, breach detection, stats, and CSV export.

## Project structure

```
triage/
  classifier.py   # category + priority rules (transparent keyword scoring)
  db.py           # SQLite storage, SLA report, stats
  cli.py          # argparse command-line interface
data/
  sample_tickets.json
tests/
  test_triage.py
```

## What this demonstrates

- Translating a real support workflow (triage, prioritization, SLA management) into working software
- Python CLI design with `argparse`, dataclasses, and type hints
- SQL schema design and queries with SQLite
- Writing explainable rule-based logic instead of a black box
- Unit testing with `unittest`, including time-based SLA behaviour

## Future improvements

- REST API layer (FastAPI) so tickets can be submitted over HTTP
- Email ingestion to create tickets from a support inbox

## License

MIT
