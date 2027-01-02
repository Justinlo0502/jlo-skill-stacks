# Translating RTL into symbols

## Before drawing

1. List every register: its name, next value, enable condition, reset value, and clock. The diagram is drawn from this list.
2. Parameters and generics: draw one configuration, the defaults unless the user names others. Put the values in the title. Evaluate `W+2` to a number; keep a parameter as a width (`"bits": "Width"`) only when the parameter is the point.
3. `generate` / `if generate`: draw only the branch the chosen parameters select, and say which you left out.
4. Ignore assertions, verification-only `ifdef` code and lint tie-offs.
5. More than about 15 symbols and no submodules: make several diagrams (for example control, datapath, output), each a complete module spec with the same signal names. Do not invent submodules the code does not have. If you box up a group of logic anyway, say so in its `desc`.
6. Decide the colour groups (SKILL.md, "Colour"). Port name prefixes such as `s_axis_` or `wb_` show the interfaces, and the clocks of the `always` blocks show the clock domains.

## Registers

| RTL | Draw |
|---|---|
| `if (c) q <= d;` with no else | `reg` with `en: true`, EN = `c` |
| `q <= 0; if (c) q <= 1;` | a `reg` with D = `c` |
| Set and clear in separate `if`s | D = set, EN = set OR clear. When both fire, the last assignment in source order wins |
| `if / else if` chain choosing values | one N-input `mux` per register, inputs labelled by branch, highest priority decided by the select logic |
| `case` choosing data | `mux` with the case values as labels; `default` / `when others` is its own input |
| `case` returning constants | `memory` with `"clk": null`, described as a ROM |
| Reset to a value other than 0 | `rst_value` |
| Reset declared but never used by a register | `"rst": null`. Check the code, not the port list |
| Register left out of a synchronous reset branch | it holds during reset: its enable includes `!rst` |
| Shift register | `split` the kept bits, `concat` with the new bit (MSB first), into D. Or one `block` with a `desc` when the shifting is not the point |

State in your reply whether reset is synchronous or asynchronous. The symbol does not show it. Declaration initialisers (`reg x = 0`) are not drawn.

## Combinational logic

- `always @*` or a VHDL combinational process with blocking assignments: follow the statements in order. A signal assigned twice is a new net. Defaults followed by `if`s become a priority mux where the last assignment sits nearest the register.
- A big condition that drives many muxes: one `block` named for what it decides, with its equations in a `desc` list, and its outputs tagged. A black box with no equations tells the reader nothing.
- A decode that uses reset or valid must show those as inputs.
- Constant arithmetic such as `(x << 3) - 1` is one `op` with that symbol.
- Sign or zero extension chosen by a flag: one `block` named for it.
- `v[i]` with a variable index: a `block` named `bit select` with the index on `bottom`.
- `for` loops with a fixed bound: independent copies are drawn once, as an open module titled with the count (`slice j (x16)`), with the collect and scatter at its edges. Chained copies (each uses the last) are drawn once with the number in series. Its widths must still add up at the edges.

## State machines and control

- A two or three process FSM is one `fsm` node, state register included. Its inputs are the signals the conditions read, its outputs the signals it assigns. List the states and what moves between them in `desc`.
- Use `fsm` only for a block that holds state. A counter used as state is a counter with an unclocked decode `block`.
- A one-bit mode flag is a `reg` with its next-state gates.

## Modules and memories

- An instance whose source you have: open it (`nodes`, `wires`) or close it. Without source: a closed `module` with pin names from the instantiation and directions from who drives each net. Never invent its insides.
- An array written at one index and read at another is one `memory`. A slice label such as `w[1]` reads as one bit, so for a word out of an array use a `block` or give `bits` on the wire. Say in `desc` whether the read is combinational.

## VHDL

- `process(clk)` with `rising_edge`: one `reg` per signal it assigns. A condition with no `else` is the enable.
- Write `(7 downto 0)` as `[7:0]`. `a & b` is a `concat` with `a` first. `(others => '0')` is a `const`.
- Generics are not wires. Put the ones that matter in the title or a `desc`.

## Names

Use the RTL's names, on the wire where the RTL uses them. When one wire stands for several signals, label it with their names (`a_reg..h_reg`), not a new one such as `a_h`. An output of a block is the signal that block drives (`ready_flag`), not the port it is later assigned to. If the code drives a mux with `t_ctr_inc`, do not draw it from `state_update` because they happen to be equal. A wire label such as `!start` does not invert anything: draw the inverter or `neg`.
