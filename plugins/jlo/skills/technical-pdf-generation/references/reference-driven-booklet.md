# Reference-driven technical booklet

Use this **opt-in** profile when the reader supplies a PDF they like or asks for the serif-led *Weights to Wires* look. Use an attached PDF as a design reference, not as a source of prose, figures, artwork, or font files. Keep the manuscript, its evidence, and its accessibility structure independent of the reference. If the reader supplies a different reference, inspect it and replace the defaults below where its design differs.

## Measure the reference before styling

1. Run `pdfinfo reference.pdf`, `pdffonts reference.pdf`, and `pdftohtml -xml -i -zoom 1 -stdout reference.pdf`. Use `pdftotext -bbox-layout` if you need more precise line positions. In `pdffonts`, the prefix before `+` is a PDF subset identifier, not part of the family name. Associate reported families with actual page text positions: a figure's fonts need not be prose fonts. Outlined letters and raster labels have no identifiable font from these tools; label any visual guess as such. Never extract and redistribute an embedded subset.
2. Render the cover, contents, a chapter opener, a quiet prose page, and the densest figure/table or math page. Compare the top of the text column and its baseline step, white space around headings, the alignment of the figure/caption, and which details survive grayscale. Read actual pages, not only the thumbnail or font inventory.
3. Use a matching family if legitimately available to the build. With Typst, check `typst fonts --variants` (not only the system font list: Typst bundles font families). If the exact family is unavailable, choose a locally available face with a similar role, compare long headings and code/glyph coverage, then disclose the substitution. Verify the **output** fonts with `pdffonts`; no font install or source package should be required unless it materially improves the result.

## Measured signature: *From Weights to Wires — AI and the Memory Wall*

- US Letter, 612 × 792 pt. One ragged-right column runs from about x=68 to x=544 pt, with a running head at y≈29 pt and a thin rule below it. On sampled pages body baselines advance roughly 15–16 pt. The cover and contents omit the running head.
- The cover uses two lines of **Libertinus Serif Bold** around 60 pt; the teal subtitle is **Segoe UI Variable** around 23 pt. The cover introduces the subject visually with a single three-stage original flow and a short opening statement below a rust rule.
- The serif display and prose are different weights of **Libertinus Serif**: about 29 pt for chapter openers, 24 pt for full-page topic headings, 12 pt for body, and occasionally 14 pt for an opening lead. Small tracked sans labels sit above chapter titles; the rust chapter number is much smaller than the heading. **Segoe UI Variable** is used for the surrounding furniture and small labels, **DejaVu Sans Mono** for technical literals. Some selectable figure text uses Arial and Yu Gothic; those fonts are not the body families. These roles are supported by the embedded subsets and text positions, not by visual guesses about non-text artwork.
- The prose is near black (`#172329`), secondary sans text is slate (`#465760`), and emphasis is teal (`#185b63`) with rust (`#89462f`) used sparingly for contrast. Tables have pale headers and horizontal rules. Notes use a narrow left rule and often a small sans label. Illustrations use labeled boxes, arrows with clear direction, thin rules, discrete fills and explicit time axes for waveforms. The reference uses selectable, aligned monospaced displays for many calculations; it does not prescribe a separate mathematical font.

## Reusable defaults

- **Grid:** start at 68 pt left/right (476 pt measure), 54 pt top and 50–52 pt bottom; white page, restrained 0.45–0.65 pt rules. Aim for 15–16 pt actual baseline distance and about 65–90 characters on an ordinary full prose line. Keep 6–9 pt between paragraphs; inspect the rendered result rather than treating a Typst `leading` value as a baseline distance. Put the header rule about 36–42 pt from the top and use a matching quiet footer rule if the document needs furniture; keep title, page number, and classification out of the main text flow.
- **Type roles:** Libertinus Serif 12 pt for prose; 13–14 pt for an occasional opening lead; bold 28–30 pt chapter start, 23–25 pt topic-page title, 14–16 pt in-page subhead. Use Segoe UI Variable, or a separately named humanist substitute such as Cantarell, for 20–23 pt cover deck, 8–9 pt running furniture and tracked labels, 9.5–10.5 pt captions/table labels. DejaVu Sans Mono at about 9–10 pt for literals and 9–11 pt for readable code blocks. Use semantic equations with the build's math face and text alternatives where supported. Don't pick a fourth family for decoration.
- **Palette:** ink `#172329`, secondary slate `#465760`, teal `#185b63` for links/labels, optional rust `#89462f` for numbered markers or one contrasting data category, pale table tint `#f2f6f6`, quiet rule `#9caeb3`. Never make a link, status or series identifiable solely by its hue; use wording, underlining, strokes, dashes or direct labeling as appropriate.
- **Cover and contents:** start a small tracked label around y=85–100 pt; let a 54–60 pt serif title breathe across one or two deliberately broken lines. Place the sans deck next, then either one original conceptual figure or a compact linked reading route if that serves the reader better. Use a short rule and a compact explanatory or imprint block below. Give the contents and links multiple routes only if they address real readers' needs. Generate page pointers from labels/locations.
- **Prose and transitions:** pair a small topic label with a real, bookmarked heading; keep the two together. Use a brief lead only when it previews what the chapter answers. Let ordinary topic pages start with the smaller heading. Use purposeful page breaks and whitespace; if a dense page spills, first adjust local spacing or use a genuine two-page spread. Do not solve overflow by deleting content or shrinking all type.
- **Figures, worked pages, and references:** place the evidence next to the claim. Use full column width for dense charts and waveforms, with 9–11 pt primary labels at final size and preferably at least 8 pt for secondary ones. Increase width, simplify labels, or split panels before reducing type. Link references, keep original/editable diagrams, separate reproduced material from teaching redraws, and keep each caption and note close to its subject. Give tables quiet rules and repeated headers on following pages; align values/units for comparison. Use the [visualization reference](visualization.md) for technical diagram conventions.

## Small Typst starting point

The recipe demonstrates font roles, a semantic opener, and the ruled note on one page. Prefer Typst 0.14.2 or newer and change values for the font and content you actually ship.

```typst
#let ink = rgb("#172329")
#let muted = rgb("#465760")
#let teal = rgb("#185b63")
#let rule = rgb("#9caeb3")
// Use "Segoe UI Variable" first only if `typst fonts` lists it.
#let ui = ("Cantarell", "Liberation Sans")
#set page(paper: "us-letter", margin: (x: 68pt, top: 54pt, bottom: 51pt),
  footer: context {
    line(length: 100%, stroke: 0.5pt + rule)
    set text(font: ui, size: 8pt, fill: muted)
    [FIELD GUIDE]
    h(1fr)
    counter(page).display("1")
  },
)
#set text(font: ("Libertinus Serif", "Liberation Serif"), lang: "en", size: 12pt, fill: ink)
#set par(leading: 0.62em, spacing: 0.65em, justify: false)
#show heading.where(level: 1): set text(size: 29pt)
#show heading.where(level: 2): set text(size: 15pt)
#show raw: set text(font: "DejaVu Sans Mono", size: 0.95em)
#show figure.caption: set text(font: ui, size: 9.5pt, fill: muted)
#let kicker(body) = block(sticky: true, below: 4pt,
  text(font: ui, size: 8.5pt, weight: "bold", tracking: 1pt, fill: teal, body))
#let note(body) = block(width: 100%, inset: (x: 11pt, y: 4pt),
  stroke: (left: 1pt + teal), above: 8pt, body)

#kicker[01 / WORKED EXAMPLE]
= Count records at the boundary
Start with `64` records in one batch. If each record carries 4 bytes, the
payload is 256 bytes.

#note[*Assumption:* This counts payload only, not descriptors or padding.]
```

## Proof the deliverable

- Verify the final PDF's actual font families and variants, body baseline, longest headline, width of code and numeric table cells, and glyphs such as `−`, `×`, `µ`, Greek symbols, and mathematical structure.
- Render all pages in color and grayscale. Inspect the smallest figure labels and lines at calibrated actual size or on a 100% print if available; also check text width, wraps, caption adjacency, orphaned paragraphs, page furniture and unintended blanks. State if proofing was digital only.
- Confirm bookmarks, outline/contents links, page-number cross-references, all internal and external destinations, alt text and tag reading order. When revising, compare normalized prior/new extracted text after removing or adapting furniture, wrapping, and page numbers. Re-run the numerical and diagram checks. See [production and validation](production.md) for practical commands and constraints.
