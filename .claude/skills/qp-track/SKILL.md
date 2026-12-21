---
name: qp-track
description: Read or update the QuadPix project tracker (tracker/*.csv, the database behind the daily status report) - show status and what's next, add tasks, mark tasks done, set owners, due dates and blockers. Use when the user asks about status, progress, what's left or what to do next, or after finishing a piece of work.
argument-hint: "[status | next | add ... | done <id> | set <id> field=value]"
---

# /qp-track

The database is `tracker/tasks.csv` and `tracker/milestones.csv`. Always go
through `tools/tracker.py`; it validates the data before saving. Run it from
the repo root. Python 3.6 or newer.

| User wants | Command |
|---|---|
| status / progress / what's left | `python3 tools/tracker.py report --tests rtl/build` (the test results are as recent as the last `make`) |
| what to do next | `python3 tools/tracker.py next` |
| list | `python3 tools/tracker.py list [--status todo] [--milestone M4]` |
| new task | `python3 tools/tracker.py add --milestone M4 --title "..." --priority 1 --depends "T021" --spec "§7.7 p.13"` |
| finished | `python3 tools/tracker.py done T019 --notes "commit <sha>"` |
| change | `python3 tools/tracker.py set T021 status=doing owner=<name> due=2027-01-10` |
| milestone due date | edit `tracker/milestones.csv` (the `due` column, `YYYY-MM-DD`), then run `check` |

Rules:
- Never invent due dates or owners. Ask the user.
- Every RTL task gets a `spec_ref` (`§x p.N`) when the spec covers it.
- `blocked` needs a reason in `notes` and who it waits for in `owner`.
- After a change, run `python3 tools/tracker.py check`. The CSVs are committed
  with the work (`/qp-ship`). The daily report on GitHub reads `main`, so
  changes show up there only after they're pushed.
