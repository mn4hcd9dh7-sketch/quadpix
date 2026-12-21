# QuadPix skills and subagents

The full specification (what each one does, what it may touch, rules, tips,
warnings) is **`docs/claude_tooling_spec.md`**.

| Folder | Contents |
|---|---|
| `.claude/skills/<name>/SKILL.md` | 12 skills: type `/<name>` in Claude Code |
| `.claude/agents/<name>.md` | 8 subagents that the skills launch |

## Skills at a glance

| Command | Does |
|---|---|
| `/qp-verify` | regression + failure triage (`--both` = both simulators in parallel) |
| `/qp-review` | 3 reviewers in parallel: spec traceability, RTL rules, consistency |
| `/qp-consistency` | whole-repo contradictions, stale figures/PDFs, branch conflicts |
| `/qp-implement <T…>` | plan → write → verify ‖ trace ‖ review → fix loop |
| `/qp-new-tb <module>` | testbench skeleton by the house rules + Makefile target |
| `/qp-spec-sync` | after a spec edit: figures, revision row, page references |
| `/qp-explain <topic>` | plain-language explanation with spec references |
| `/qp-setup` | new machine: simulator, gh, login, lint |
| `/qp-summary` | session summary + index + tracker |
| `/qp-ship` | checks → commit → ask → push (only you can start it) |
| `/qp-vectors` | golden vectors from MATLAB |
| `/qp-track` | status, next tasks, update the tracker |

Agents: `implementer`, `tb-verifier`, `spec-tracer`, `rtl-reviewer`,
`consistency-checker`, `branch-scout`, `summarizer`, `shipper`.
