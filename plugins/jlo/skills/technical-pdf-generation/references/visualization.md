# Visualization reference

## For any technical subject

1. Pick a question each figure should answer: what changes, what flows, what happens first, or how quantities compare? Match the marks to that question. Use arrows for direction, actual axes for quantitative comparisons, and a time axis for events. Define units, axis scaling, keys, and uncertainty or thresholds where relevant.
2. Set one reading direction when possible. Use hierarchy to separate overview from detail. Name entities, stages, inputs, and outputs; distinguish different meanings by labels or shape/line style as well as color. Mark hypothetical data, simplified mechanisms, and reference designs so they are not mistaken for observations or actual implementations.
3. Compose at the size the figure will occupy, not at the zoom level of the drawing tool. Keep backgrounds white or very light, use color sparingly, and give strokes and labels enough weight and contrast for grayscale printing. Look for ambiguous intersections and cramped labels at actual size.
4. Put a caption close to the figure that states what to notice and which assumptions affect the reading. Provide alt text that conveys its purpose and key relationships. Keep editable vector source; create original art, even when an existing figure inspires the visual grammar.

## Digital-design profile (when relevant)

- Start with a functional overview, then unpack the blocks that matter. Follow one data path in a consistent direction; distinguish control, data, and clocks by line style and text. Label ports, arrow directions, bus widths and slices, and signedness or fixed-point scaling wherever they change interpretation. Make junctions and crossings unambiguous. Identify what is a teaching abstraction, a reference design, or the actual implementation.
- Use standard, consistent gate, multiplexer, flip-flop, and register notation when showing logic, with select, clock, reset or enable marked where they matter. Use schematic conventions if showing circuits; ordinary boxes are fine when the point is an interface rather than a circuit.
- For timing, draw actual high/low waveforms and bus-value intervals on aligned lanes, not a row-by-cycle table in place of waveforms. Mark the sampling edge and cycle boundaries, stable windows or setup and hold where relevant, and when values are unknown, invalid, or don't care (distinguish them when it matters). On handshake examples, show `valid`, `ready`, the transfer edge, and what holds steady through a stall under the stated protocol. Separate idealized traces from propagation delay or measured traces.
- Walk each edge once against the declared rules (or a suitable trace) and verify intervals, initial conditions, polarity, and annotations. Label cycles or time units and one or two key events in the figure itself; use the caption to explain why they matter.

Study the presentation conventions from these sources; do not reproduce their art:

- David Money Harris and Sarah L. Harris, [*Digital Design and Computer Architecture*, 2nd ed.](https://shop.elsevier.com/books/digital-design-and-computer-architecture/harris/978-0-12-394424-5), chapter 3, §§3.2 and 3.5: latch and flip-flop symbols, and timing of sequential logic.
- MIT OpenCourseWare, [*6.004 Computation Structures*, 5.1 Annotated Slides](https://ocw.mit.edu/courses/6-004-computation-structures-spring-2017/pages/c5/c5s1/), “D-Register Waveforms” and “D-Register Timing”: aligned waveforms, stable intervals, and the difference between ideal behavior and constraints.
