# Production and validation

## Plan the final pages

- Start with a map of what each section teaches and how many pages it can use. For a beginner textbook, a useful route may be “read the overview, follow one worked example, and return to later sections for details.” For a short guide, headings often suffice.
- Set page size, margins, typography, and figure widths in the source. Keep body text and figure labels readable at 100%; a large screen preview can hide tiny type. Keep vector assets editable, use semantic headings and actual text instead of screenshots, and add descriptive figure alternatives. When tagged output is supported, inspect the tags and reading order; tagged does not by itself mean the PDF meets an accessibility standard.
- For a targeted edit, compare source diffs and the prior PDF against the brief. If text extraction is reliable, compare retained passages after accounting for page furniture, line wrapping, and renumbering; inspect figures, captions, and structure visually as well. If preserving content and fitting a strict page count conflict, surface the tradeoff.

## Build and inspect

With Typst and Poppler tools on `PATH`, run these from the `technical-pdf-generation` skill directory to try the included example. The example is self-contained and was tested with Typst 0.14.2:

```sh
typst compile --pdf-standard 1.7 examples/batch-throughput.typ batch-throughput.pdf
pdfinfo batch-throughput.pdf
pdftotext -layout batch-throughput.pdf batch-throughput.txt
pdftoppm -r 150 -png batch-throughput.pdf batch-throughput-color
pdftoppm -r 150 -gray -png batch-throughput.pdf batch-throughput-gray
```

For a real deliverable, substitute the final manuscript and output names. Inspect every rendered page in both modes. A raster preview shows page content but is not physical-size proof: use a PDF viewer at calibrated actual size or print at 100% without “fit to page” to check the smallest diagram labels and strokes. Check real PDF destinations and external links separately, not just their visible text. Confirm the final path, correct size and count, no unexpected blanks or clipping, readable page furniture, and useful navigation. If a viewer, printer, or accessibility checker is unavailable, state which part of verification was limited.

## Non-hardware use example

> Create a one-page, US Letter, print-friendly technical PDF for first-time data pipeline operators. Explain a two-stage batch pipeline, show the stages in an original vector flow diagram, and demonstrate the bottleneck limit with one worked example. State when the capacity arithmetic does not describe actual throughput. No exercises.

Use the [Typst source](../examples/batch-throughput.typ) and [editable SVG](../examples/batch-pipeline.svg) as a small example, not a document template that requires a particular topic. Check that capacities (120 and 80 records/min) match the text and labels, that the 80 records/min upper bound is not presented as a measurement, and that material and direction remain clear in grayscale. An independent check: in 15 seconds the stages can handle at most 30 and 20 records, respectively; the latter caps the rate at 20 × 4 = 80 records/min.
