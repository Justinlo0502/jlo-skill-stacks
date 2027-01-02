# Spec reference

```json
{
  "title": "Loadable up counter",
  "name": "counter",
  "rst": "rst_n",
  "in": ["d[7:0]", "load", "clk", "rst_n"],
  "out": ["count[7:0]"],
  "nodes": [
    {"id": "m",   "type": "mux", "bits": 8, "at": [1, 0]},
    {"id": "cnt", "type": "reg", "name": "count_q", "bits": 8, "at": [2, 0]}
  ],
  "wires": [
    {"from": "d",   "to": "m.1"},
    {"from": "m",   "to": "cnt.d", "label": "count_d"},
    {"from": "cnt", "to": ["count", "m.0"]},
    {"from": "load", "to": "m.sel", "kind": "control"}
  ]
}
```

## Module

| Field | Meaning |
|---|---|
| `title` | Heading above the diagram |
| `name` | Module name, shown in the frame |
| `in`, `out` | Ports, written as in RTL: `clk`, `data[7:0]`, `data[W-1:0]` |
| `clk`, `rst` | Net names that registers use by default. `clk` is `"clk"` and `rst` is none unless set |
| `nodes`, `wires` | The contents |
| `groups` | Up to four relationship groups and their names in the key, for example `{"s": "Input stream"}`. Their order picks the colours: blue, plum, teal, ochre |
| `focus` | What the `focus` colour means, for example `"Critical path"`. Only with `mark: "focus"` |

## Nodes

Every node has `id`, `type` and `at: [column, row]`. `name` is the text shown and `bits` the width of its data pins.

| `type` | Pins (inputs; outputs) | Extra fields |
|---|---|---|
| `reg` | `d`, `en`; `q` | `en: true` adds the enable pin; `rst_value: "1"` shows a reset value other than zero |
| `pipe` | one lane per name, same name on both sides | `lanes: ["pc[31:0]", "valid"]` |
| `mux` | `0`, `1`, ... and `sel`; `y` | `inputs` (default 2), `cases: ["ADD", "SUB"]` for other labels, `sel: "top"` |
| `add` | `a`, `b`; `y` | `symbol`, for example `"-"` |
| `alu` | `a`, `b`, `op`; `y` | `flags: ["zero"]` (one), `op: "top"` or `op: false` |
| `op` | `a`, `b`; `y` | `symbol`: `"=="`, `"<"`, `"×"`, `"<<2"`; `inputs: 1` for a unary one |
| `and` `or` `xor` `nand` `nor` `xnor` | `a` to `d`; `y` | `inputs` 2 to 4, `neg: ["a"]` puts a bubble on that input |
| `not` `buf` | `a`; `y` | |
| `const` | ; `y` | `value`: `"32'd4"` |
| `split` | `in`; one per slice | `out: ["[31:26]", "[25:21]"]` |
| `concat` | one per slice; `y` | `in: ["[31:8]", "[7:0]"]` |
| `block` | `in`; `out` | `in`, `out`, `top`, `bottom` pin lists, `desc`, `pin_names: false` |
| `fsm` | as `block`, clocked | `desc` can list the states |
| `memory` | as `block`, clocked | RAM, ROM, register file, FIFO. `"clk": null` for a combinational read-only one |
| `module` | as `block` | Closed box, or open when it has its own `nodes` |

**Colour.** Nodes are white unless all their data wires are in one `group` (see Wires). `mark` on a node or a wire colours it instead, and switches all group colours off: `added` (green), `removed` (red, dashed) or `focus` (amber, needs the top-level `focus` text). For a before-and-after diagram, do not set marks by hand; use `--before`.

**Clock and reset.** `reg`, `pipe`, `fsm` and `memory` get a clock stub, and a reset stub when `rst` is set. Override per node with `"clk": "clk_rx"` or `"rst": null`. A `block` is clocked only if it has its own `"clk"`. Set `"rst": null` on registers without a reset, because the difference matters. A reset name ending in `n` or `_n` gets the active-low bubble.

**Descriptions.** `desc` may be a list of lines, for example the equations of a decode block. A closed `module` shows its `module` name.

**Open submodule.** Give a `module` node its own `in`, `out`, `nodes` and `wires`. `module` is the module name and `name` the instance name. List `clk` and `rst_n` in its `in`; they connect by name.

```json
{"id": "u_baud", "type": "module", "module": "baud_gen", "name": "u_baud", "at": [0, 0],
 "in": ["run", "clk", "rst_n"], "out": ["tick"], "nodes": [...], "wires": [...]}
```

## Wires

| Field | Meaning |
|---|---|
| `from` | One source: `"alu.y"`, `"alu"` if it has one output, or a port name |
| `to` | One sink, or a list for fan-out. Use one wire per source |
| `label` | Signal name. Label nets that have a name in the RTL and leave out the obvious ones |
| `bits` | Only needed when neither end has a width |
| `kind` | `data` (default) or `control`. It colours the whole wire, every sink |
| `group` | A key of the top-level `groups`. Colours the whole wire, every sink. Submodule wires use the same keys |
| `tag` | `true` draws a named stub at each end instead of a line. A list of sinks, as in `["mux.sel"]`, tags only those. Output ports are always wired |

Use `tag` for control signals that cross the whole diagram, such as decoder outputs in a processor. Keep local control, such as an enable from the gate beside it, as a real wire.

An unused input needs `"nc": ["pin"]` on its node.

## Placement

1. Columns follow the data: one column per step, left to right. Ports are placed for you.
2. Row 0 is the main data path. Put address or immediate paths below it and control above it.
3. A register's feedback may point left. It is routed around the outside.
4. Only the order of rows matters. The script slides symbols up and down to straighten wires.
5. Put a constant half a column before its sink: `"at": [2.5, 1]`.
6. Order rows the way the pins are ordered. The block that drives `m.0` sits above the one that drives `m.1`.
7. Never leave a column empty. Gaps start as narrow as possible and widen only when wires or labels need it.
8. Prefer rows to columns. Two submodules above each other read better than two side by side, as in [uart_tx.json](../examples/uart_tx.json).
9. Keep labels short: a long wire name pushes its two symbols apart.

## Messages

| Message | Fix |
|---|---|
| input is not driven | Add the wire, or list the pin in `nc` |
| has two drivers | A pin takes one source. Add the missing mux |
| could not route | Too many wires between two columns. Tag control nets, or split the module |
| wire is 8 bits, but x is 16 | Add a `split`, `concat` or extension block, or correct the width |
| the drawing is ... px wide | Fold it into rows, close a submodule, or tag control wires |
| group 'x' is not listed | Add it to the top-level `groups`, or fix the key |
| at most 4 groups | Merge related groups, or leave the least important wires dark |
| mark 'focus' needs a top-level 'focus' text | Say what the colour means, or remove the mark |
| no room for the label | Shorten the label, or move the sink one column on |
