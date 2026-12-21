---
name: qp-review
description: Review QuadPix changes with three independent reviewers in parallel - spec traceability (no code "in the air"), RTL design rules and synthesizability, and cross-document consistency - and merge their findings into one ranked report. Use before committing RTL or spec changes, or when the user asks for a review.
argument-hint: "[git range, default: uncommitted changes or HEAD~1..HEAD]"
---

# /qp-review

1. Work out the range: `$ARGUMENTS`; else the uncommitted changes; else `HEAD~1..HEAD`.
   List the changed files (`git diff --stat`).
2. Launch these agents **in the same message, in parallel**, each with the range:
   - **spec-tracer**: every value traces to `docs/arch_spec.pdf`.
   - **rtl-reviewer**: design rules, CDC, handshake, Yosys, portability.
     Skip it if no `.sv` file changed.
   - **consistency-checker**, scoped to the changed files and everything
     that describes them.
3. Merge the reports. Remove duplicates, and keep the finding with the best
   evidence. Rank: contradictions with the spec and bugs first, then
   NO SOURCE values, then risks, then style.
4. Give the user one table: `severity | file:line | finding | source | fix`, plus
   counts. Don't apply fixes unless asked.
5. If the reviewers disagree (one says OK, another says it's a bug), say so. Don't pick silently.
