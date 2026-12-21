---
name: qp-ship
description: Commit QuadPix work safely and push it to GitHub after the user approves - checks tests, unsaved gvim buffers, swap files, large files and secrets first. Only when the user asks to commit, push or ship.
argument-hint: "[what to ship] [--push]"
disable-model-invocation: true
---

# /qp-ship

1. Decide what belongs in this change (ask if unclear). If RTL or testbenches
   changed and there's no all-PASS `/qp-verify` result for the current tree,
   run `/qp-verify` first.
2. Launch the **shipper** agent with: the files to commit, a draft commit
   message (what, why, spec sections, how it was checked), the commit
   attribution line from your instructions if any, and **whether the user approved
   the push**. Pass "push approved" only if the user said so in this
   conversation for this change (`--push` in `$ARGUMENTS` counts).
3. If push is not approved yet, show the user the commit and ask, in a
   paragraph of its own: "Push <n> commits (<hashes>) to <remote>/<branch>?"
   When they say yes, push (`git push origin <branch>`).
4. After pushing, if a tracker task was finished, make sure it's marked done
   (`/qp-track`). The tracker CSVs ship with the work.
