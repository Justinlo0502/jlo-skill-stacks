---
name: block-diagram-rtl
description: Draw RTL and digital logic block diagrams as editable draw.io files, with modules and nested submodules, ports, muxes, flip-flops with clock and reset, adders, ALUs, gates, memories, FSM blocks and buses with bit widths. Use when the user wants Verilog, SystemVerilog or VHDL drawn as a schematic, or asks for a datapath, pipeline, microarchitecture or module diagram. Not for board-level diagrams of ICs (use block-diagram-embedded), timing diagrams, FSM state bubbles or transistor circuits.
---

# RTL block diagram

Draw the hardware the way a datapath figure in a computer architecture textbook or an FPGA user guide shows it: every register, mux and adder has its own shape, modules contain their submodules, and wires carry their width.

You write a JSON spec that says which symbols exist, roughly where they sit, and what connects them. `scripts/render.py` draws the symbols, lines up the pins and routes the wires. Never write draw.io XML or SVG by hand: hand-placed coordinates are what make agent-drawn diagrams look bad.

## Steps

1. **Read the RTL**, or the user's description if there is no code yet. For RTL, follow [references/translating.md](references/translating.md): it says how each construct becomes symbols. Every symbol and wire needs a source. Do not invent a reset, an enable or a width; ask or say what you assumed.
2. **Pick the level.** Decide what the reader should learn and draw only that. Expand the modules that matter and leave the rest as closed boxes.
3. **Write the spec** as `<name>.json` following [references/spec.md](references/spec.md). Start from the closest example:
   - [counter.json](examples/counter.json): register, mux, adder, feedback
   - [uart_tx.json](examples/uart_tx.json): a submodule drawn open inside its parent, FSM, shift register
   - [mac_pipeline.json](examples/mac_pipeline.json): pipeline registers
   - [riscv_single_cycle.json](examples/riscv_single_cycle.json): processor datapath with named control nets
   - [axis_scaler.json](examples/axis_scaler.json): AXI4-Stream interfaces and handshake logic
4. **Render** (use `py` or `python3` if `python` is missing; no packages are needed):

   ```
   python <this skill's folder>/scripts/render.py <name>.json
   ```

   It writes `<name>.drawio` and `<name>.svg` beside the spec. It writes nothing if an input is undriven, a pin has two drivers or a wire cannot be routed. Read the warnings too: a width mismatch or an unused output is often a mistake in the spec.
5. **Look at the result** if you have a browser or image tool. Is the main data path a mostly straight line from left to right? Does any wire take a long detour? Fix it by changing `at`, not by adding more wires.
6. **Check it against the RTL**, going back to the code, not to your spec: for every register, the next value, the enable, the reset value and whether the reset is used at all; every `!` and `~`; the order of the mux inputs; each bus width; and that each signal name is the one the RTL uses at that point. If subagents are available and the diagram matters, have a second one do this review.
7. **Deliver** the `.drawio` as the editable file and the `.svg` for documents. Say what you left out or assumed.

If the user has edited the `.drawio` by hand, do not re-render over it. Edit that file, or render under a new name with `-o`.

## Colour

Colour shows which parts belong together. It never shows what kind of symbol something is. Group the wires, name each group in the top-level `"groups"` field, and set `"group"` on each of its wires:

```json
"groups": {"s": "Input stream (s_axis)", "m": "Output stream (m_axis)"},
"wires": [{"from": "s_axis_tdata", "to": "fifo.d", "group": "s"}]
```

The renderer picks the colours, tints a block whose data wires are all in one group, and lists the names in the key. A block where two colours meet stays white, which shows where paths join. Control wires without a group turn grey.

Choose the groups by the first of these that fits the design:

1. **Interfaces.** All signals of one bus or protocol share a colour, handshakes included, even those that point backwards: `tready` has the colour of its `tvalid`. An AXI4 port is one colour for all five channels.
2. **Clock domains**, when there are two or more: one colour per domain. Leave the synchroniser crossing them white.
3. **Data paths.** One colour per path that runs in one direction: next program counter, operands to result, write-back, a forwarding or feedback path.

Use one kind of grouping per diagram, so that the reader can say what a colour means. Use at most four groups, and two or three if you can. Leave everything else dark: a lone signal, a shared constant, a configuration input. A diagram with only one group needs no colour. [axis_scaler.json](examples/axis_scaler.json) groups by interface, [riscv_single_cycle.json](examples/riscv_single_cycle.json) and [mac_pipeline.json](examples/mac_pipeline.json) by data path. Keep a group's colour the same across a set of diagrams by listing the groups in the same order.

Two other uses of colour replace the group colours while they are in use:

- **Before and after.** When the diagram explains a change (a pull request, a bug fix, a refactor), write one spec per version and let the script compare them:

  ```
  python <this skill's folder>/scripts/render.py after.json --before before.json
  ```

  It writes `after_diff.drawio` and `after_diff.svg` with both versions, one above the other. Removed parts are red and dashed in "Before", added parts are green in "After", and everything unchanged stays white. A part that was modified is red in the first and green in the second. Keep the same `id` and `at` for unchanged parts, so that they match and stay in place. [counter_basic.json](examples/counter_basic.json) and [counter.json](examples/counter.json) are such a pair.
- **One thing to notice**, such as a critical path or the block under discussion: set `"mark": "focus"` on it, and put the reason in the top-level `"focus"` field. The key shows that text. To mark a single diagram by hand, use `"mark": "added"` or `"mark": "removed"`.

Say in your reply what the colours stand for.

## Rules

- Registers are the landmarks. Draw each one as `reg` or `pipe`, never as a plain box. The clock triangle is at the lower left, the reset at the bottom.
- Draw each choice as a `mux`, with the real select value at each input. A `case` or `if` that picks data is a mux; do not hide it in a box called "logic".
- Clock and reset are never routed as wires. They appear as short named stubs.
- Colour means a relationship or a change, never a symbol type or decoration. See "Colour" above.
- Thick lines are buses. Without groups, dark lines are data and blue lines are control; with groups, ungrouped control is grey.
- Use names from the RTL. No tags, badges, icons or slogans inside blocks.
- Keep it compact. The symbols should dominate the picture, not the wires between them, and the text must be readable when the whole diagram fits on a page. Do not leave empty columns.
- If the renderer warns that the drawing is wide, fold it: put submodules above each other in one column instead of one long row, close a submodule, or tag control wires.
- Aim for 5 to 15 symbols per module. Above that, close a submodule or make a second diagram.
- Draw a one-line enable, valid or ready expression as its gates. Do not build adders, comparators or decoders out of gates.

[references/conventions.md](references/conventions.md) explains where these conventions come from. Read it when the user questions a symbol or wants a different house style.
