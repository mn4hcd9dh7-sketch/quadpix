---
name: qp-summary
description: Write the end-of-session summary for the QuadPix repo (claude/sessions/), update claude/INDEX.md and the tracker, so the next Claude session knows what this one did. Use at the end of a session or when the user asks for a summary.
---

# /qp-summary

1. Collect from this conversation: what was done, the commits (`git log` since
   the session started), decisions the user made (and why), problems hit
   and how they were solved, facts worth knowing next time, and what is still open.
2. Launch the **summarizer** agent with that material. It writes
   `claude/sessions/<date>_<topic>.md`, updates `claude/INDEX.md` (table row +
   "Current state and next steps"), and marks tracker tasks done or adds new ones.
3. Read what it wrote. Check it against the conversation: nothing invented,
   commit hashes real (`git cat-file -t <sha>`), next steps consistent with
   `python3 tools/tracker.py next`.
4. Offer `/qp-ship` to commit it. Push only if the user says so.
