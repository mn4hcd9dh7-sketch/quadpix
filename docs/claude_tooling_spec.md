# QuadPix Claude Tooling Specification

| | |
|---|---|
| Document | QuadPix-TOOL-001 |
| Version | 0.1, 21 December 2026 |
| Scope | Claude Code memory, session log, skills, subagents, tracker, daily report |
| Status | Built and committed. Agents are checked for format, not yet tested end to end (§9). |

This document is to the tooling what `arch_spec` is to the chip. It says
what each part does, what it may touch, how the parts connect, and the
rules they must keep. If a skill or agent file disagrees with this document,
fix one of them. Don't leave them apart.

---

## 1. Purpose and goals

| Goal | Means |
|---|---|
| **Easier**: one command per job | Skills: `/qp-verify`, `/qp-implement`, `/qp-ship`, … |
| **Portable**: works for both partners, on any machine | Everything in git (`.claude/`, `claude/`, `tracker/`, `.github/`); simulator auto-detected; no absolute paths |
| **Understandable**: anyone can see why and from where | Every value cites the spec (§ + page); session summaries; daily report |
| **Faster**: parallel work, fewer mistakes | Independent agents run in parallel; checks run before pushing |
| **Continuity**: a new session knows the old ones | `CLAUDE.md` loads `claude/INDEX.md` automatically |

## 2. Architecture

```
                         ┌──────────────── you ────────────────┐
                         │  /qp-… commands, questions, approval │
                         └──────────────────┬───────────────────┘
 CLAUDE.md ──@import──► claude/INDEX.md     │       (loaded at session start)
                                            ▼
              ┌───────────────── Skills (.claude/skills/) ─────────────────┐
              │ verify review consistency implement new-tb spec-sync       │
              │ explain setup summary ship vectors track                   │
              └──────┬──────────────┬──────────────┬───────────────┬───────┘
                     ▼              ▼              ▼               ▼
              ┌──────────── Subagents (.claude/agents/) ────────────┐
              │ implementer │ tb-verifier spec-tracer rtl-reviewer │
              │ (writes)    │ consistency-checker branch-scout     │
              │             │ (read-only)        summarizer shipper│
              └──────┬──────┴──────────────┬───────────────────────┘
                     ▼                     ▼
       rtl/ docs/ tools/ (project)   claude/ tracker/ (records) ──► git ──► GitHub
                                                                           │
                         .github/workflows/daily-status.yml ◄──────────────┘
                         (07:00 every day: Icarus regression + tracker
                          report → issue that mentions you → e-mail)
```

### 2.1 Layers

| Layer | Files | Loaded | Role |
|---|---|---|---|
| L0 Memory | `CLAUDE.md` | every session, automatically | project rules, pointers |
| L1 Session log | `claude/INDEX.md`, `claude/sessions/*.md` | INDEX automatically; sessions on demand | what earlier sessions did |
| L2 Skills | `.claude/skills/<name>/SKILL.md` | the name and description always; the body when used | workflows: what to do, in what order |
| L3 Agents | `.claude/agents/<name>.md` | when a skill launches one | workers with a narrow job and their own context |
| L4 Tracker | `tracker/*.csv`, `tools/tracker.py` | on demand | tasks, milestones, plan |
| L5 CI | `.github/workflows/daily-status.yml` | GitHub, daily | independent regression + report |

## 3. Components

### 3.1 Subagents

| Agent | Job | May write | Input | Output contract |
|---|---|---|---|---|
| `implementer` | write or change one block or testbench from the spec | `rtl/`, `rtl/README.md` | plan, spec sections, files | files changed; values with no spec source; commands run with PASS/FAIL |
| `tb-verifier` | run the regression, triage failures | `rtl/build/` only | targets, simulator | `n/m PASS`; each FAIL → race / tool / DUT bug + evidence + fix |
| `spec-tracer` | every value traces to the spec | nothing | git range | table `file:line, value, §/page, OK / NO SOURCE / CONTRADICTS / PROPOSED ONLY` |
| `rtl-reviewer` | design rules, CDC, handshake, Yosys, portability | nothing | git range | findings `severity, file:line, rule, scenario, fix` |
| `consistency-checker` | contradictions between documents and code; stale figures and PDFs | nothing | scope | rows `A says X, B says Y, which is right, files to fix` |
| `branch-scout` | branches vs main; predicted conflicts | nothing (no checkout, merge or push) | — | table per branch + merge order |
| `summarizer` | session summary, index, tracker | `claude/`, `tracker/` | session facts | files written |
| `shipper` | pre-push checklist, commit, push only if approved | git | files, message, approval flag | checklist + commit + pushed / not pushed |

### 3.2 Skills

| Skill | Agents (‖ = in parallel) | Typical use |
|---|---|---|
| `/qp-verify [targets] [--both]` | tb-verifier (‖ one per simulator with `--both`) | after any RTL change |
| `/qp-review [range]` | spec-tracer ‖ rtl-reviewer ‖ consistency-checker | before committing |
| `/qp-consistency [docs\|branches\|all]` | consistency-checker ‖ branch-scout | weekly; before a supervisor meeting; before merging |
| `/qp-implement <block\|§\|T…>` | implementer → (tb-verifier ‖ spec-tracer ‖ rtl-reviewer) × up to 3 rounds | new RTL or testbench |
| `/qp-new-tb <module>` | — | testbench skeleton + Makefile target |
| `/qp-spec-sync` | consistency-checker | after editing the spec or the figure script |
| `/qp-explain <topic> [--page]` | — | teaching the partner or supervisor, slides |
| `/qp-setup` | — | new machine or account |
| `/qp-summary` | summarizer | end of session |
| `/qp-ship [--push]` | shipper | commit and push (**you must start it yourself**) |
| `/qp-vectors [small\|full]` | — | golden vectors from MATLAB |
| `/qp-track [...]` | — | status, next tasks, update the tracker |

### 3.3 Tracker database

- `tracker/milestones.csv`: `id,title,due,notes`
- `tracker/tasks.csv`: `id,milestone,title,status,priority,owner,due,depends,spec_ref,done_date,notes`
  - `status`: `todo | doing | blocked | done`; `priority`: 1 (high) to 3 (low)
  - `depends`: task ids separated by spaces; dates are `YYYY-MM-DD`
  - Commas are not allowed inside a field. Use `;` (the CSV writer would quote
    them, but plain fields keep diffs readable).
- `tools/tracker.py`: `report`, `next`, `list`, `add`, `set`, `done`, `check`.
  It validates before saving (unique ids, known milestones, valid
  status, priority and dates, dependencies that exist, `done` has a `done_date`).
- **Ready** = `todo` with every dependency `done`; sorted by priority, then
  due date, then id.

### 3.4 Daily report (CI)

| Item | Value |
|---|---|
| When | 05:00 UTC daily (07:00 Israel in winter, 08:00 in summer), and by hand: `gh workflow run daily-status.yml` |
| Steps | checkout (full history) → install Icarus → `make -k SIM=icarus` → `tracker.py check` → `tracker.py report` → close yesterday's issue → open today's issue, label `status-report`, assigned to and mentioning the repo owner |
| Delivery | GitHub e-mails the owner because of the assignment and the mention. No e-mail address is stored anywhere in the repo. |
| Run marked failed | if the regression fails (the report is still posted) |
| Reads | `main` as pushed. Local, unpushed changes don't show up. |

## 4. Rules (invariants)

R1. **No code "in the air".** Every value in RTL cites `docs/arch_spec.pdf`
    (§ + page). Agents report missing sources; they never invent values.
    Only the user decides, and the spec is updated first.
R2. **Spec authority order:** `arch_spec` > `decisions_*.md` > `uarch_spec` >
    `quadpix_pkg.sv` > readmes. `arch_spec.html` is the source and the PDF is its print.
R3. **A writer never checks its own work.** The implementer's output is
    checked by different agents (tb-verifier, spec-tracer, rtl-reviewer).
R4. **Reviewers are read-only.** They report; the parent decides and fixes.
R5. **Nothing is pushed without the user's explicit yes**, given in that
    conversation for that change. `/qp-ship` has `disable-model-invocation`,
    so Claude cannot start it on its own.
R6. **Testbench convention:** drive and sample on the falling edge; one
    `PASS`/`FAIL` line; declare before use; both simulators must accept it.
R7. **The tracker is edited through `tools/tracker.py`**, which validates.
    Due dates and owners come from the user, never from Claude.
R8. **Every session ends with `/qp-summary`**, so the next session knows what happened.
R9. **No personal data in the repo** (e-mail addresses, tokens). The daily
    report reaches the owner through GitHub's own notifications.
R10. **Loops are bounded.** `/qp-implement` stops after 3 fix rounds and hands
    the rest to the user.

## 5. Typical flows

**Implement a task**
```
/qp-track next          → choose T019
/qp-implement T019      → plan → implementer → verify ‖ trace ‖ review → fix loop
/qp-track done T019     (offered automatically)
/qp-ship                → checks → commit → "push?" → yes → push
/qp-summary             → session recorded
```

**Before a supervisor meeting:** `/qp-consistency` → `/qp-track` (report) →
`/qp-explain <topic> --page` for anything to present.

**New machine:** `/qp-setup`.

## 6. Tips

- Name things exactly: `/qp-implement T021` is better than "do the next test".
  The tracker id carries the spec reference and the dependencies.
- Use `/qp-verify --both` when a test fails on one machine only. A pass on one
  simulator and a fail on the other almost always means a testbench race.
- Run `/qp-consistency` after any spec edit and before merging a branch. It
  found the step-4 `+2`/`+1` contradiction and the stale `FIFO_DEPTH OPEN`
  label on 2026-12-21.
- Keep `claude/INDEX.md` short. Details go in the session files, which load
  only on demand; INDEX is loaded into every session and costs space each time.
- Start Claude Code in the repo folder (`/users/prj11093`) or below it.
  Otherwise `CLAUDE.md`, the skills and the agents are not loaded.
- `git pull` before starting. The partner's sessions add summaries and
  tracker changes too.
- To see the report without waiting a day: `gh workflow run daily-status.yml`,
  or locally `python3 tools/tracker.py report --tests rtl/build`.

## 7. Warnings

| Warning | Why | What to do |
|---|---|---|
| **gvim keeps `quadpix_pkg.sv` open** | Saving an old buffer overwrites newer changes | Type `:e` in gvim after Claude edits a file; shipper refuses while a swap file shows unsaved edits |
| **Agents can be wrong** | They read and reason; they don't prove | Trust PASS lines and quoted evidence, not summaries. Ask for `file:line` |
| **Parallel agents cost more** | Each starts with a fresh context | Use `/qp-verify` alone for small changes; `/qp-review` and `/qp-implement` when it matters |
| **The daily report reads pushed `main` only** | CI never sees local work | Push (with `/qp-ship`) to see changes in the report |
| **The tracker can drift** | Nobody marks tasks done | `/qp-summary` and `/qp-implement` update it; check the report daily |
| **The PDF lags the HTML** | Printing only works from Edge on Windows | `/qp-spec-sync` lists what to re-print; page references point at the PDF |
| **Pushing workflow files needs the `workflow` scope** | The default `gh` login has `repo` only | `! gh auth refresh -h github.com -s workflow` |
| **GitHub Actions minutes** | Private repos have a monthly quota (2,000 minutes on the free plan) | One run is about 3 minutes, so about 90 minutes a month |
| **Timezones** | Cron is UTC | The report arrives an hour later in summer (Israel time) |
| **The server clock is ahead** | The NFS file times are about 10 minutes ahead | `make` prints "clock skew". It is harmless |

## 8. Extending

**Add a skill:** create `.claude/skills/<name>/SKILL.md` with front matter
`name` (= folder name) and `description` (what it does and when to use it;
this is how Claude picks it), and optionally `argument-hint` and
`disable-model-invocation: true` for anything that publishes or deletes. Add it
to §3.2 of this document and to `.claude/skills/README.md`.

**Add an agent:** create `.claude/agents/<name>.md` with `name`, `description` and
`tools` (the smallest set needed; reviewers get `Read, Bash` only). The body
must state what it may write and the exact shape of its final report. Add it
to §3.1.

**Change the tracker schema:** change `TASK_FIELDS` in `tools/tracker.py`, both
CSV headers, and §3.3, in the same commit. Then run `tracker.py check`.

## 9. Verification status and known limits

| Item | Status |
|---|---|
| Front matter of all 8 agents and 12 skills | checked (name = file or folder, description present) |
| Skills visible to Claude Code | confirmed in the session that built them (11 listed; `qp-ship` is user-only by design) |
| `tools/tracker.py` | tested on Python 3.6 (server): `check`, `next`, `report` with 13/13 test logs |
| `rtl/Makefile` auto-detection of the simulator | tested on the server (picks Xcelium) |
| Agents end to end | **not yet run**. First real use: `/qp-verify`, then `/qp-review` on the next change |
| Daily workflow | **not yet run** on GitHub. Trigger it once by hand after pushing |
| Icarus regression on GitHub | expected to work (`rtl/Makefile` was written for Icarus 12); first run will tell (tracker T018) |

## 10. Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-21 | First version: 8 agents, 12 skills, tracker, daily report |
