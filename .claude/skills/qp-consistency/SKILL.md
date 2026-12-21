---
name: qp-consistency
description: Sweep the whole QuadPix repo for contradictions (spec text vs figures vs package vs RTL vs readmes vs decisions), stale generated files (figures, PDFs), and branch conflicts with main. Use periodically, before a supervisor review, or before merging branches.
argument-hint: "[docs | branches | all]"
---

# /qp-consistency

1. In parallel (one message), unless `$ARGUMENTS` limits it:
   - **consistency-checker** over the whole repo (not only recent changes).
   - **branch-scout**: every branch against `main`, with predicted merge
     conflicts.
2. Relay three lists to the user:
   - **Contradictions**: A says X, B says Y, which one is right per the spec, the files to fix.
   - **Stale generated files**: figures to regenerate (`python3 -I tools/spec_figs.py docs/figs`)
     and PDFs to re-print from the HTML in Edge.
   - **Branches**: ahead/behind, predicted conflicts, a suggested merge order.
3. Offer to fix the contradictions. Fix the spec first if it's the spec that's
   wrong (`/qp-spec-sync`), then the code. Add a tracker task for anything
   left open (`/qp-track`).
