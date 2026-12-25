---
name: block-diagram
description: Draw embedded hardware block diagrams as editable draw.io files, with ICs as solid colour-coded blocks and the buses between them (I2C, SPI, UART, ADC, PWM, power, RF) as labelled lines. Use when the user wants a board, PCB, microcontroller, sensor node, robot or other electronics system drawn at block level, or asks for a high-level hardware architecture diagram. Not for software or cloud architecture, or pin-level schematics.
---

# Block diagram

Draw what is on the board and how the parts talk to each other. Think of a KiCad schematic with every pin, resistor and net name removed: only the ICs and the links between them remain.

You write a small JSON spec that says which blocks exist, where they sit on a grid, and what links them. `scripts/render.py` does the sizing, routing and drawing. Never write draw.io XML or SVG by hand: hand-placed coordinates are what make agent-drawn diagrams look bad.

## Levels

- **Embedded (high level):** ICs on a board. Read [references/embedded.md](references/embedded.md) before writing the spec.
- **RTL (low level):** modules, submodules and ports. Not covered yet. Tell the user so instead of forcing RTL into the embedded format.

## Steps

1. **Collect the parts.** Use the user's description, schematic, BOM, firmware pin map or devicetree. Every block and link needs a source. If a part number or bus is unknown, use a plain name ("Motion sensor") or leave the label out, and tell the user. Do not guess part numbers.
2. **Write the spec** as `<name>.json` following [references/embedded.md](references/embedded.md). Start from [examples/sensor-node.json](examples/sensor-node.json), or [examples/motor-controller.json](examples/motor-controller.json) when the board has clear sections.
3. **Render** from any folder (use `py` or `python3` if `python` is missing; no packages are needed):

   ```
   python <this skill's folder>/scripts/render.py <name>.json
   ```

   It writes `<name>.drawio` and `<name>.svg` beside the spec. If a line would run through a block or labels would collide, it writes nothing and says which block to move. Change `at` or `span` and run it again.
4. **Look at it** if you have a browser or image tool: open the `.svg` and check that the main signal path is easy to follow and no block looks stranded. Fix problems by moving blocks in the spec.
5. **Deliver** the `.drawio` as the editable file and the `.svg` for documents and READMEs. Say what you left out.

If the user has edited the `.drawio` by hand, do not re-render over it. Edit that file directly, or render under a new name with `-o`.

## Rules

- A block holds a name and at most one line saying what the part does. No tags, badges, icons, numbers, shadows, gradients or rounded cards.
- Colour means part type and nothing else. Do not recolour a block to emphasise it.
- Every line is a real electrical or RF connection and says which one. No "sends data to" arrows.
- Leave out decoupling, pull-ups, crystals, individual pins, and protocol detail such as addresses and clock rates, unless the user asks.
- Aim for 5 to 12 blocks. Above 14, split the board into an overview and one diagram per section.

## Credit

Started from the architecture type in [diagram-design](https://github.com/cathrynlavery/diagram-design) by Cathryn Lavery (commit aadb033, MIT, see [LICENSE-diagram-design](LICENSE-diagram-design)). The right-angle connector, port-spacing and line-crossing rules come from there. The visual style, spec format and renderer are new.
