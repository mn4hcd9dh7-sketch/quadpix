---
name: qp-implement
description: Implement a QuadPix RTL block, testbench or feature end to end - plan from the spec, write it with the implementer agent, then verify, trace and review in parallel and loop on the findings. Use when the user asks to build, write or change RTL or a testbench (e.g. "/qp-implement tb_quadpix_top", "/qp-implement T019").
argument-hint: "<block, testbench, spec section or tracker task id>"
---

# /qp-implement

## 1. Plan (you, not an agent)

- If `$ARGUMENTS` is a tracker id (`T…`), read it: `python3 tools/tracker.py list | grep <id>`,
  and set it to doing (`python3 tools/tracker.py set <id> status=doing`).
- Read the spec sections, `rtl/README.md` and the modules involved. Write a
  short plan for the user: files to create or change, spec sections, how
  it will be tested. **If the spec doesn't define something the plan
  needs, ask the user before going on.** Never invent values.

## 2. Build

Launch **implementer** with the plan, the spec sections and the files to
touch. For independent pieces (e.g. a module and a separate testbench),
launch one implementer per piece in parallel.

## 3. Check: three agents in parallel, in one message

- **tb-verifier**: lint plus the affected tests (and the whole regression if
  shared files changed: `quadpix_pkg.sv`, `quadpix_top.sv`, `common/`).
- **spec-tracer** on the diff.
- **rtl-reviewer** on the diff.

## 4. Loop

If anything is FAIL, CONTRADICTS, NO SOURCE or a bug: send the findings back
to an implementer and repeat step 3. At most **3 rounds**; then stop and
show the user what is still open. NO SOURCE items go to the user, not to the
implementer: they need a spec decision.

## 5. Finish

Report: files changed, test results, review status. Offer `/qp-track` (mark the
task done) and `/qp-ship` (commit; push only with approval). Don't commit on your own.
