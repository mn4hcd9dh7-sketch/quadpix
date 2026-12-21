#!/usr/bin/env python3
"""QuadPix project tracker and planner. The database is two CSV files in git:

  tracker/milestones.csv   id,title,due,notes
  tracker/tasks.csv        id,milestone,title,status,priority,owner,due,depends,spec_ref,done_date,notes

status: todo | doing | blocked | done      priority: 1 (high) .. 3 (low)
depends: task ids separated by spaces      dates: YYYY-MM-DD

Run from the repo root (standard library only, Python 3.6+):
  python3 tools/tracker.py report [--tests rtl/build] [--since 1] [--out FILE]
  python3 tools/tracker.py next                  tasks ready to start, best first
  python3 tools/tracker.py list [--status todo] [--milestone M4]
  python3 tools/tracker.py add --milestone M4 --title "..." [--priority 2] [--depends "T021 T022"]
                               [--spec "§7 p.10"] [--owner NAME] [--due 2027-01-10] [--notes "..."]
  python3 tools/tracker.py set T021 status=doing owner=Faleh
  python3 tools/tracker.py done T019 [--date 2026-12-22] [--notes "commit abc123"]
  python3 tools/tracker.py check                 validate the database (exit 1 on errors)
"""
import argparse, csv, datetime as dt, glob, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASKS = os.path.join(ROOT, "tracker", "tasks.csv")
MILES = os.path.join(ROOT, "tracker", "milestones.csv")
TASK_FIELDS = ["id", "milestone", "title", "status", "priority", "owner", "due", "depends", "spec_ref", "done_date", "notes"]
STATUSES = ["todo", "doing", "blocked", "done"]


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_tasks(tasks):
    with open(TASKS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=TASK_FIELDS, lineterminator="\n")
        w.writeheader()
        for t in tasks:
            w.writerow({k: t.get(k, "") for k in TASK_FIELDS})


def today():
    return dt.date.today()


def date(s):
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d").date() if s else None
    except ValueError:
        return None


def deps(t):
    return [d for d in t.get("depends", "").split() if d]


def problems(tasks, miles):
    ids, mids, errs = set(), {m["id"] for m in miles}, []
    for t in tasks:
        if t["id"] in ids:
            errs.append(f"{t['id']}: duplicate id")
        ids.add(t["id"])
        if t["status"] not in STATUSES:
            errs.append(f"{t['id']}: status '{t['status']}' not in {STATUSES}")
        if t["milestone"] not in mids:
            errs.append(f"{t['id']}: unknown milestone '{t['milestone']}'")
        if t["priority"] not in ("1", "2", "3"):
            errs.append(f"{t['id']}: priority must be 1, 2 or 3")
        for f in ("due", "done_date"):
            if t.get(f) and not date(t[f]):
                errs.append(f"{t['id']}: {f} '{t[f]}' is not YYYY-MM-DD")
        if t["status"] == "done" and not t.get("done_date"):
            errs.append(f"{t['id']}: done without done_date")
    for t in tasks:
        for d in deps(t):
            if d not in ids:
                errs.append(f"{t['id']}: depends on unknown task {d}")
    return errs


def ready(tasks):
    by = {t["id"]: t for t in tasks}
    out = [t for t in tasks if t["status"] == "todo" and all(by.get(d, {}).get("status") == "done" for d in deps(t))]
    return sorted(out, key=lambda t: (t["priority"], date(t["due"]) or dt.date.max, t["id"]))


def waiting_on(t, by):
    return [d for d in deps(t) if by.get(d, {}).get("status") != "done"]


def bar(done, total, width=20):
    n = round(width * done / total) if total else 0
    return "█" * n + "░" * (width - n)


def git(*args):
    try:
        return subprocess.run(["git", "-C", ROOT] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              universal_newlines=True, timeout=30).stdout.strip()
    except Exception:
        return ""


def test_results(build_dir):
    """PASS/FAIL lines from rtl/build/*.log (as written by rtl/Makefile)."""
    rows = []
    for log in sorted(glob.glob(os.path.join(build_dir, "*.log"))):
        txt = open(log, encoding="utf-8", errors="replace").read()
        m = re.search(r"^(PASS|FAIL)[^\n]*", txt, re.M)
        name = os.path.splitext(os.path.basename(log))[0]
        rows.append((name, m.group(0) if m else "NO RESULT (did not compile or run)"))
    return rows


def report(tasks, miles, tests_dir=None, since_days=1):
    by = {t["id"]: t for t in tasks}
    now = today()
    since = now - dt.timedelta(days=since_days)
    done = [t for t in tasks if t["status"] == "done"]
    L = [f"# QuadPix status, {now.isoformat()}", ""]
    L.append(f"**Overall:** `{bar(len(done), len(tasks))}` {len(done)}/{len(tasks)} tasks done "
             f"({100 * len(done) // max(1, len(tasks))}%), {len(tasks) - len(done)} remaining.")
    head = git("log", "-1", "--format=%h %ad %s", "--date=short")
    if head:
        L.append(f"**Latest commit on this branch:** {head}")
    L += ["", "## Milestones", "", "| Milestone | Progress | Done | Due | State |", "|---|---|---|---|---|"]
    for m in miles:
        mt = [t for t in tasks if t["milestone"] == m["id"]]
        if not mt:
            continue
        md = sum(t["status"] == "done" for t in mt)
        due = date(m.get("due", ""))
        if md == len(mt):
            state = "✅ complete"
        elif due and due < now:
            state = "🔴 overdue"
        elif any(t["status"] == "blocked" for t in mt):
            state = "🟠 has blocked tasks"
        elif any(t["status"] == "doing" for t in mt):
            state = "🔵 in progress"
        else:
            state = "⚪ not started" if md == 0 else "🔵 in progress"
        L.append(f"| **{m['id']}** {m['title']} | `{bar(md, len(mt), 10)}` | {md}/{len(mt)} | {m.get('due') or '-'} | {state} |")

    recent = [t for t in done if (date(t["done_date"]) or dt.date.min) >= since]
    L += ["", f"## Done in the last {since_days} day(s)", ""]
    L += [f"- {t['id']} {t['title']} ({t['done_date']})" for t in recent] or ["- nothing marked done"]
    log = git("log", f"--since={since.isoformat()}", "--format=- `%h` %ad %s", "--date=short")
    L += ["", f"## Commits since {since.isoformat()}", ""]
    L += [log] if log else ["- no commits"]

    if tests_dir is not None:
        rows = test_results(tests_dir)
        npass = sum(r.startswith("PASS") for _, r in rows)
        L += ["", f"## Regression: {npass}/{len(rows)} PASS", ""]
        L += [f"- {'✅' if r.startswith('PASS') else '❌'} `{n}`: {r}" for n, r in rows] or ["- no test logs found"]

    overdue = [t for t in tasks if t["status"] != "done" and date(t["due"]) and date(t["due"]) < now]
    if overdue:
        L += ["", "## 🔴 Overdue", ""]
        L += [f"- {t['id']} {t['title']} (due {t['due']})" for t in overdue]
    doing = [t for t in tasks if t["status"] == "doing"]
    L += ["", "## In progress", ""]
    L += [f"- {t['id']} [{t['milestone']}] {t['title']}" + (f" ({t['owner']})" if t["owner"] else "") for t in doing] or ["- none"]
    L += ["", "## Next: ready to start (dependencies done)", ""]
    L += [f"{i}. **{t['id']}** [{t['milestone']}, P{t['priority']}] {t['title']}" + (f" ({t['spec_ref']})" if t["spec_ref"] else "")
          for i, t in enumerate(ready(tasks), 1)] or ["- nothing ready"]
    blocked = [t for t in tasks if t["status"] == "blocked"]
    if blocked:
        L += ["", "## 🟠 Blocked", ""]
        L += [f"- {t['id']} {t['title']}" + (f" (waiting for: {t['owner']})" if t["owner"] else "") + (f": {t['notes']}" if t["notes"] else "") for t in blocked]
    waiting = [t for t in tasks if t["status"] == "todo" and waiting_on(t, by)]
    if waiting:
        L += ["", "## Waiting on other tasks", ""]
        L += [f"- {t['id']} {t['title']} (after {', '.join(waiting_on(t, by))})" for t in waiting]
    L += ["", "---", "_Generated by `tools/tracker.py report` from `tracker/*.csv`. "
          "Update tasks with `python3 tools/tracker.py done <id>` or the `/qp-track` skill._"]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("report"); r.add_argument("--tests"); r.add_argument("--since", type=int, default=1); r.add_argument("--out")
    sub.add_parser("next")
    li = sub.add_parser("list"); li.add_argument("--status"); li.add_argument("--milestone")
    a = sub.add_parser("add")
    a.add_argument("--milestone", required=True); a.add_argument("--title", required=True)
    for f in ("priority", "owner", "due", "depends", "spec", "notes", "status"):
        a.add_argument("--" + f, default="")
    s = sub.add_parser("set"); s.add_argument("id"); s.add_argument("pairs", nargs="+", help="field=value")
    d = sub.add_parser("done"); d.add_argument("id"); d.add_argument("--date", default=""); d.add_argument("--notes", default="")
    sub.add_parser("check")
    o = ap.parse_args()
    if not o.cmd:
        ap.print_help()
        sys.exit(2)

    tasks, miles = load(TASKS), load(MILES)
    by = {t["id"]: t for t in tasks}

    if o.cmd == "check":
        errs = problems(tasks, miles)
        print("\n".join(errs) if errs else f"OK: {len(tasks)} tasks, {len(miles)} milestones")
        sys.exit(1 if errs else 0)
    if o.cmd == "report":
        txt = report(tasks, miles, o.tests, o.since)
        if o.out:
            open(o.out, "w", encoding="utf-8").write(txt)
        else:
            sys.stdout.write(txt)
        return
    if o.cmd == "next":
        for t in ready(tasks):
            print(f"{t['id']}  P{t['priority']}  [{t['milestone']}]  {t['title']}")
        return
    if o.cmd == "list":
        for t in tasks:
            if (not o.status or t["status"] == o.status) and (not o.milestone or t["milestone"] == o.milestone):
                print(f"{t['id']}  {t['status']:<7} P{t['priority']}  [{t['milestone']}]  {t['title']}")
        return

    if o.cmd == "add":
        n = max([int(t["id"][1:]) for t in tasks if re.fullmatch(r"T\d+", t["id"])] or [0]) + 1
        t = dict(id=f"T{n:03d}", milestone=o.milestone, title=o.title, status=o.status or "todo",
                 priority=o.priority or "2", owner=o.owner, due=o.due, depends=o.depends, spec_ref=o.spec,
                 done_date="", notes=o.notes)
        tasks.append(t)
        msg = f"added {t['id']}"
    elif o.cmd == "set":
        if o.id not in by:
            sys.exit(f"no task {o.id}")
        for p in o.pairs:
            k, _, v = p.partition("=")
            if k not in TASK_FIELDS or k == "id":
                sys.exit(f"unknown field '{k}' (fields: {', '.join(TASK_FIELDS[1:])})")
            by[o.id][k] = v
        if by[o.id]["status"] == "done" and not by[o.id]["done_date"]:
            by[o.id]["done_date"] = today().isoformat()
        msg = f"updated {o.id}"
    elif o.cmd == "done":
        if o.id not in by:
            sys.exit(f"no task {o.id}")
        t = by[o.id]
        t["status"], t["done_date"] = "done", o.date or today().isoformat()
        if o.notes:
            t["notes"] = (t["notes"] + "; " if t["notes"] else "") + o.notes
        msg = f"{o.id} done"
    errs = problems(tasks, miles)
    if errs:
        sys.exit("not saved:\n" + "\n".join(errs))
    save_tasks(tasks)
    print(msg)


if __name__ == "__main__":
    main()
