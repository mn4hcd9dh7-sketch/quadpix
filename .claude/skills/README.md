# QuadPix skills and subagents: plan

Claude Code loads project skills from `.claude/skills/<name>/SKILL.md` (run
with `/<name>`) and subagents from `.claude/agents/<name>.md`. Both are in
git, so everyone who clones the repo gets the same ones.

Status: **proposed**. Nothing below is built yet. Build in the order of the
"First wave" list at the end.

## How they fit together

Skills are the workflows you type; agents are the workers they launch.
Workers run in parallel where they don't depend on each other. A worker that
writes code is never the one that checks it.

```
/qp-implement ──► implementer ──► ┬─ spec-tracer   ─┐
                                  ├─ tb-verifier   ─┼─► fix loop ─► /qp-summary ─► /qp-ship
                                  └─ rtl-reviewer  ─┘
/qp-consistency ──► consistency-checker (+ branch-scout)
```

## Subagents (`.claude/agents/`)

| Agent | Role | Writes? | Why it helps |
|---|---|---|---|
| `implementer` | Writes or changes one RTL block from a spec section. Every value cites section + page; if the spec is silent it stops and asks. | yes | easier; enforces "no code in the air" |
| `spec-tracer` | Verifier. Checks every constant, width, state and error code in a diff against `docs/arch_spec.pdf` and `quadpix_pkg.sv`. Lists any value with no spec line. | no | understandable; catches invented values |
| `tb-verifier` | Runs `make` (Xcelium or Icarus, whichever exists), reads the logs, and says whether a failure is in the DUT or is a testbench race (falling-edge rule). | build dir only | faster; portable across simulators |
| `rtl-reviewer` | Reviews against the 12 design rules in `rtl/README.md`: CDC, valid/ready, `ce` gating, one reset_sync per clock, synthesizable by Yosys, no Icarus traps. | no | catches what tests miss |
| `consistency-checker` | Looks for contradictions between spec text, figures (`tools/spec_figs.py` vs `docs/figs/`), `uarch_spec`, `quadpix_pkg.sv`, RTL and README, like the step-4 `+2` vs `+1` found on 2026-12-21. | no | understandable |
| `branch-scout` | `git fetch`, then for every branch: what it has that `main` lacks, and a dry-run merge (`git merge-tree`) to predict conflicts before anyone merges. | no | finds conflicts early |
| `summarizer` | Writes `claude/sessions/<date>_<topic>.md` and updates `claude/INDEX.md` (rules in `CLAUDE.md`). | `claude/` only | the next session knows this one |
| `shipper` | Pre-push checks: tests pass, no vim swap files or unsaved gvim edits, no files over 5 MB, no secrets, commit message names spec sections. Commits, and pushes only after the user says yes. | git | safe pushes |

## Skills (`.claude/skills/`)

| Skill | What it does | Agents | Easier | Portable | Understandable | Faster |
|---|---|---|:-:|:-:|:-:|:-:|
| `/qp-implement <block or spec §>` | Plan → implement → verify, trace and review in parallel → fix loop (max 3 rounds) → report | implementer, tb-verifier, spec-tracer, rtl-reviewer | ● | | ● | ● |
| `/qp-verify [test]` | Full regression or one test, with triage of each FAIL | tb-verifier | ● | ● | | ● |
| `/qp-review [commit range]` | Three reviewers in parallel; one merged report ranked by severity | spec-tracer, rtl-reviewer, consistency-checker | | | ● | ● |
| `/qp-consistency` | Spec ↔ figures ↔ package ↔ RTL ↔ README sweep, plus branch conflicts | consistency-checker, branch-scout | | | ● | |
| `/qp-new-tb <module>` | Testbench skeleton by the house rules (falling edge, one PASS/FAIL line, vectors relative to `rtl/`) plus its Makefile target | — | ● | ● | | ● |
| `/qp-spec-sync` | After a spec edit: regenerate figures, check that page references in `quadpix_pkg.sv` still match the PDF, list what needs re-printing | consistency-checker | ● | | ● | |
| `/qp-explain <module or topic>` | Plain-language explainer for the partner or supervisor, from RTL + spec + schematics, as an HTML page next to `explainers/` and `learn/` | — | | | ● | |
| `/qp-setup` | New machine: finds the simulator (xrun / iverilog), installs `gh` without sudo, checks the login and runs `make lint` | — | ● | ● | | |
| `/qp-summary` | End-of-session summary and index update | summarizer | ● | ● | ● | |
| `/qp-ship` | Checks, commit, ask, push | shipper | ● | | | ● |
| `/qp-vectors` | Exports golden vectors from MATLAB (the full 210-image regression, M4 step 6) | — | ● | | | ● |

## Portability rules for every skill

- No absolute paths or user names; paths are relative to the repo root.
- Detect tools, don't assume them: Xcelium on the Technion servers, Icarus elsewhere.
- Read project facts from the repo (`rtl/README.md`, `Makefile`, spec), not from the skill text, so the skills stay correct as the project changes.

## First wave (most value for least work)

1. `tb-verifier` + `/qp-verify`: used after every change.
2. `spec-tracer` + `rtl-reviewer` + `/qp-review`.
3. `/qp-summary` + `/qp-ship`: what this session did by hand.
4. `consistency-checker` + `branch-scout` + `/qp-consistency`.
5. `implementer` + `/qp-implement`, built on 1–2. Its first job: M4, `tb_quadpix_top`.
