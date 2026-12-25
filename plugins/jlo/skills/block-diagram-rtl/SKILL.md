---
name: block-diagram-rtl
description: Draw RTL and digital logic block diagrams as editable draw.io files, with modules and nested submodules, ports, muxes, flip-flops with clock and reset, adders, ALUs, gates, memories, FSM blocks and buses with bit widths. Use when the user wants Verilog, SystemVerilog or VHDL drawn as a schematic, or asks for a datapath, pipeline, microarchitecture or module diagram. Not for board-level diagrams of ICs (use block-diagram-embedded), timing diagrams, FSM state bubbles or transistor circuits.
---

# RTL block diagram

Draw the hardware the way a datapath figure in a computer architecture textbook or an FPGA user guide shows it: every register, mux and adder has its own shape, modules contain their submodules, and wires carry their width.

You write a JSON spec that says which symbols exist, roughly where they sit, and what connects them. `scripts/render.py` draws the symbols, lines up the pins and routes the wires. Never write draw.io XML or SVG by hand: hand-placed coordinates are what make agent-drawn diagrams look bad.

## Steps

1. **Read the RTL**, or the user's description if there is no code yet. Every symbol and wire needs a source. Do not invent a reset, an enable or a width; ask or say what you assumed.
2. **Pick the level.** Decide what the reader should learn and draw only that. Expand the modules that matter and leave the rest as closed boxes.
3. **Write the spec** as `<name>.json` following [references/spec.md](references/spec.md). Start from the closest example:
   - [counter.json](examples/counter.json): register, mux, adder, feedback
   - [uart_tx.json](examples/uart_tx.json): a submodule drawn open inside its parent, FSM, shift register
   - [mac_pipeline.json](examples/mac_pipeline.json): pipeline registers
   - [riscv_single_cycle.json](examples/riscv_single_cycle.json): processor datapath with named control nets
4. **Render** (use `py` or `python3` if `python` is missing; no packages are needed):

   ```
   python <this skill's folder>/scripts/render.py <name>.json
   ```

   It writes `<name>.drawio` and `<name>.svg` beside the spec. It writes nothing if an input is undriven, a pin has two drivers or a wire cannot be routed. Read the warnings too: a width mismatch or an unused output is often a mistake in the spec.
5. **Look at the result** if you have a browser or image tool. Is the main data path a mostly straight line from left to right? Does any wire take a long detour? Fix it by changing `at`, not by adding more wires.
6. **Check it against the RTL**: each register's enable and reset, the order of the mux inputs, and each bus width.
7. **Deliver** the `.drawio` as the editable file and the `.svg` for documents. Say what you left out or assumed.

If the user has edited the `.drawio` by hand, do not re-render over it. Edit that file, or render under a new name with `-o`.

## Rules

- Registers are the landmarks. Draw each one as `reg` or `pipe`, never as a plain box. The clock triangle is at the lower left, the reset at the bottom.
- Draw each choice as a `mux`, with the real select value at each input. A `case` or `if` that picks data is a mux; do not hide it in a box called "logic".
- Clock and reset are never routed as wires. They appear as short named stubs.
- Colour means symbol type and nothing else. Blue lines are control, dark lines are data, thick lines are buses.
- Use names from the RTL. No tags, badges, icons or slogans inside blocks.
- Keep it compact. The symbols should dominate the picture, not the wires between them, and the text must be readable when the whole diagram fits on a page. Do not leave empty columns.
- If the renderer warns that the drawing is wide, fold it: put submodules above each other in one column instead of one long row, close a submodule, or tag control wires.
- Aim for 5 to 15 symbols per module. Above that, close a submodule or make a second diagram.
- Do not go down to gates unless the gates are the subject. One gate that forms an enable is fine; an adder made of gates is not.

[references/conventions.md](references/conventions.md) explains where these conventions come from. Read it when the user questions a symbol or wants a different house style.
