---
name: technical-pdf-generation
description: Creates or revises print-ready technical PDFs, including tutorials, textbooks, engineering guides, and reports. Use when asked for a technical PDF with first-principles explanations, verified examples, citations, or original diagrams, or for a scoped revision to an existing edition.
---

# Technical PDF generation

Use this workflow for authoring and revising technical content, not for standalone OCR, forms, or file conversion.

## 1. Agree on the deliverable

- Identify the reader, prerequisites, learning or decision goal, exact scope, output path, and print constraints (paper size, page budget, and color or grayscale). Infer ordinary defaults; ask only about unresolved choices that materially affect the result.
- For a scoped revision, identify the prior edition or source and what the user wants changed. Preserve everything outside that scope, including worked examples when only exercises or their answer key are to be removed. Repaginate and repair links or numbering as needed; do not silently cut other content to fit. If existing source is missing, verify what can actually be preserved and state the limitation.
- Plan a short progression from intuition and prerequisites to the mechanism, a worked example, and interpretation or limitations. Add a roadmap, glossary, worked examples, exercises, or answers only where useful and within scope. A worked example demonstrates a method; it is not an exercise.

## 2. Research, write, and check the technical story

- Define terms before first use. Introduce notation and units, develop one idea at a time, and connect equations and figures to what the reader should understand. Give long documents a useful reading route.
- Prefer primary sources for claims and reputable textbooks or course materials for explanations. Open and verify the source and its relevant section; use nearby linked citations with enough title, section, or edition information to be useful on paper. Keep the bibliography selective and do not invent citations or copy figures.
- Label observations or measurements, published specifications, model predictions, and simplifying assumptions distinctly. Show inputs, intermediate steps, units, rounding, and interpretation in worked examples. Independently recompute from the stated inputs (e.g., a second derivation or small calculation) and reconcile the prose, figures, and results.
- For substantial projects, independent source/math review and original illustration work can run alongside drafting if delegation is available. Share a contract for values, notation, units, assumptions, and expected results. One author owns the manuscript and resolves discrepancies before the final build. Small PDFs do not need delegation.

## 3. Draw and build

- Choose figures that answer a reader question: a process or data-flow diagram, a plot, a timeline, a schematic, or a waveform as appropriate. Create original, editable vector art and link figures to nearby text with specific captions. Use the [visualization reference](references/visualization.md) for all topics; use its digital-design profile only when it fits.
- Prefer Typst plus SVG for a new build when available; use the existing source format or another suitable PDF-capable toolchain if it better serves the task. Use mostly white pages, restrained colors, readable type, and redundant labels, line styles, or patterns. Bound text and diagrams to the print page, and omit decorative filler and placeholders.
- When the reader supplies a visual reference or asks for the serif-led *Weights to Wires* look, opt into the [reference-driven booklet guide](references/reference-driven-booklet.md). Measure the reference's typography and page grid first, then proof the chosen fonts and page patterns on the actual content.
- Keep text selectable and structure the source with real headings. For longer documents, add a linked contents page and bookmarks when useful. Provide meaningful alt text and use tagged output when the toolchain supports it.

## 4. Verify before delivering

- Build the actual final PDF from the current manuscript. Check the output path, page count, intended paper size, links and destinations, and reading order as applicable. Render and inspect every page in color and grayscale at intended print size for clipping, unintended blanks, illegible details, orphaned captions, and distinctions conveyed only by color.
- Recheck numerical examples, figures and waveforms against their assumptions and text. For scoped revisions, compare to the prior edition, accounting for incidental pagination and numbering changes, and confirm retained content is intact.
- Deliver the actual PDF path, editable sources if requested, and any material verification limitations. See [production and validation](references/production.md) for practical checks and the [non-hardware Typst example](examples/batch-throughput.typ).
