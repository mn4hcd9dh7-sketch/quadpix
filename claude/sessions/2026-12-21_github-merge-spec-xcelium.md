# Session 2026-12-21: GitHub setup, package docs, spec v0.3.1, merge, Xcelium, skills, tracker

Machine: Technion server, `/users/prj11093` (no sudo, Linux RHEL 8, Cadence tools).
Commits from this session: `6ce1257`, `09c88c5`, `6932101`, `45fa66c`, `4eed30b`,
`b5a7587`, `66e161a`, and the commit that added the skills, tracker and daily report.

## What was done

1. **GitHub access.** Installed the GitHub CLI without sudo in `~/.local/bin/gh`
   (v2.108.0, checksum verified). Logged in as `mn4hcd9dh7-sketch`, and git
   uses gh for HTTPS logins (`gh auth setup-git`). The repo is private:
   `mn4hcd9dh7-sketch/quadpix`.
2. **Repo location.** It was cloned to `/users/prj11093/quadpix`, then the user
   moved the files up to `/users/prj11093`, which left them without `.git`. Re-linked
   with `git init` + `fetch` + `reset origin/main`, keeping every file unchanged;
   restored `.gitignore`. **The working copy is `/users/prj11093` itself.**
3. **`rtl/quadpix_pkg.sv` documented (`6ce1257`).** Every parameter, register,
   bit, step code and error code says what it is, plus the section and page of
   `docs/arch_spec.pdf`. The user's rule: *no code "in the air"*: every value
   must trace to a spec line. Code unchanged (checked with the comments
   removed).
4. **Spec contradictions fixed, v0.3.1 (`09c88c5`).**
   - Figure 33 showed step 4 as `(|r|+2)>>2`, but the text, decision 29 and the
     RTL use `(|r|+1)>>2` (ties toward zero). The script already had `+1`; the
     SVG had never been regenerated.
   - Figure 21 said `FIFO_DEPTH` was OPEN; decision 6 made it AGREED at 64.
   - `uarch_plan.html` stage E1 had the same old `+2` formula.
   - Revision row 0.3.1 added. **PDFs not re-printed yet**: they come from
     Edge headless on Windows, and this server has no matching print tool.
5. **Merged `rtl-skeleton` into `main` (`6932101`).** The full RTL (encoder,
   decoder, control, common blocks, ROM, 11 testbenches, Makefile,
   `rtl/README.md`), plus `docs/uarch_spec`, schematics and the mid-project deck.
   Conflicts: `quadpix_pkg.sv` (comments only: kept main's spec references and
   rtl-skeleton's Yosys-friendly code) and `.gitignore` (kept both).
   `closed-loop-tables` has nothing beyond main.
6. **Tidy-up (`45fa66c`).** Requirement PDFs and the description image are in
   `docs/requirements/`, the deck in `docs/presentations/` (`tools/mid_deck.py`
   follows). The README now has the folder table and spec Table 6 ratios. The old
   `arch_spec_v0.*` stay in `docs/`: moving them breaks their `figs/` links.
7. **Everything compiles and passes under Xcelium (`4eed30b`).** Icarus is not on
   this server; Xcelium 24.03 is (`xrun`). `make SIM=xcelium` (from `rtl/`):
   lint 0 errors, 0 warnings; all 13 test builds pass. Fixes were in
   testbenches only:
   - `tb_enc_front`: signals declared after their use (IEEE requires before).
   - `tb_ctrl` T8/T9: force/release and counting happened on the rising edge,
     racing the FIFO (9/10, 5/6 words). Moved to the falling edge, as the TB
     convention says.
   Not re-run under Icarus since then.

8. **Session log (`b5a7587`).** `CLAUDE.md` imports `claude/INDEX.md`; one
   summary per session in `claude/sessions/`.
9. **Skills, agents, tracker, daily report.**
   - 8 agents in `.claude/agents/`, 12 skills in `.claude/skills/`. The spec
     for them is `docs/claude_tooling_spec.md`, with rules R1–R10. The user
     wants subagents for doing, verifying, reviewing, summarising, pushing
     and finding conflicts.
   - Tracker: `tracker/tasks.csv` and `milestones.csv` through
     `tools/tracker.py` (Python 3.6-compatible: the server has 3.6). Seeded
     with 30 tasks from git history and the next steps, plus 3 added after.
   - Daily report: `.github/workflows/daily-status.yml` at 05:00 UTC
     installs Icarus, runs `make -k`, builds the tracker report and posts it as
     an issue (label `status-report`) assigned to and mentioning the repo
     owner, so GitHub e-mails it. No e-mail address in the repo.
   - `rtl/Makefile` picks the simulator automatically; lint now writes its
     PASS line to `build/lint.log`.

## Decisions the user made

- Every value traces to the spec (no code "in the air").
- Session summaries live in git so every future session sees them.
- A project tracker with a daily status report, with the database in git.
- Skills based on subagents (doing, verifying, reviewing, summarising,
  pushing, conflict finding), plus a spec for the tooling itself.

## Facts worth knowing next time

- gvim is often open on `rtl/quadpix_pkg.sv`. Check the swap file for
  unsaved edits before writing (dirty flag = byte 1007 of
  `rtl/.quadpix_pkg.sv.swp`, 0x55 = unsaved), and tell the user to `:e`
  afterwards.
- The file server's clock runs ~10 min ahead, so `make` prints "clock skew"
  warnings. They are harmless.
- Git prints a warning about expiring tokens (git 2.43 < 2.46). Harmless: no
  caching credential helper is set.
- Page references in the package point at `arch_spec.pdf` (34 pages). Adding a
  revision row does not move pages: page 3 starts with a page break.

## Open at the end of the session

See `claude/INDEX.md`, section "Current state and next steps".
