---
name: qp-spec-sync
description: After editing the QuadPix architecture spec or its figure generator - regenerate the figures, check that the page references in quadpix_pkg.sv still land on the right PDF pages, bump the revision history, and list what must be re-printed. Use whenever docs/arch_spec.html or tools/spec_figs.py changes.
argument-hint: "[short description of the spec change]"
---

# /qp-spec-sync

1. **Figures**: regenerate into the scratchpad,
   `python3 -I tools/spec_figs.py <scratch>/figs`, and compare each SVG with
   `docs/figs/` (`cmp`). Copy only the ones that differ, and list them. Some
   files in `docs/figs/` come from other scripts (e.g. `ratio_per_mode.svg`,
   `schem_top.svg`, `ua_*.svg`): never delete files the generator didn't produce.
2. **Revision history**: if the change is more than a typo, add a row to the
   revision table in `docs/arch_spec.html` and update the cover version and
   date. Ask the user for the version number if it isn't obvious.
3. **Page references**: `quadpix_pkg.sv` cites `§x p.N` of `docs/arch_spec.pdf`.
   The PDF can only be printed from Edge (Windows), so the page numbers can't
   be recomputed here. If the edit adds or removes content before a cited page
   (anything that is not inside its own `class="pb"` page-break section), warn
   the user that the page references must be rechecked after re-printing. To
   check them, run `pdftotext -layout docs/arch_spec.pdf` and search each cited
   item on its page.
4. **Downstream**: run the **consistency-checker** agent, scoped to the changed
   sections, so the package, RTL, uarch and readmes still agree.
5. Report: figures updated, revision row, PDFs to re-print (`arch_spec.pdf`,
   and `uarch_plan.pdf` or `uarch_spec.pdf` if those changed). Add a tracker
   task to re-print if needed (`/qp-track`).
