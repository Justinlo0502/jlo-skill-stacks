# Where the drawing conventions come from

Studied in December 2026 from published figures. Nothing is copied: all shapes in `render.py` are drawn from scratch.

| Element | Choice here | Seen in | Others do it differently |
|---|---|---|---|
| Flip-flop | Upright box, D upper left, Q upper right, EN in the middle | AMD/Xilinx 7-series guides (UG474), Quartus RTL Viewer | Harris & Harris draw a narrow 1:2 box without pin names |
| Clock | Triangle at the lower left | UG474 slice figures, netlistsvg | Harris & Harris: top centre. Quartus and 74LS74: middle left. Ibex and CV32E40P: bottom edge |
| Reset | Bottom centre, bubble if active low | UG474, Harris & Harris, 74LS74 | Quartus puts synchronous clear on the left. Many core diagrams leave reset out |
| Mux | Trapezoid, wide side in, select values inside, select from below | Xilinx guides, Harris & Harris, OpenTitan, Ibex | Quartus and Harris & Harris bring the select in from the top. 74-series symbols use a rectangle |
| Adder, ALU | V notch between the operands | Harris & Harris | Quartus and netlistsvg use a circle for the adder |
| Bus | Thick line, slash and number | Xilinx guides, Harris & Harris | Quartus writes `[7..0]` in the name, Vivado `[7:0]` |
| Junction | Dot where wires join, plain crossing where they do not | Quartus, Vivado, KiCad | Some draw a hop at crossings |
| Control | Blue thin lines; grey when groups use colour | Harris & Harris processors | |
| Colour | One per relationship (interface, clock domain, data path) or per change (Justin's choice), at most four, always named in the key | Vivado can colour clock, reset and interface nets; Simulink colours by sample time | Many vendor block diagrams colour by block type |
| Clock and reset nets | Named stubs, no wires | KiCad net labels, Digital | Vivado and netlistsvg route them everywhere, which hides the data path |
| Ports | Five-sided tags | Quartus, KiCad hierarchical labels | |
| Pipeline register | Tall thin bar across all lanes | Harris & Harris, Ibex, CV32E40P | |
| Submodule | Pale frame with the name at the top left and ports on its edge | Vivado and Quartus expanded modules, KiCad sheets | |
| Feedback | Around the outside | Harris & Harris write-back, Xilinx guides | |

Not viewed directly: the Altera handbook figures (ALM, DSP, M20K), the figures in UG579 and UG901, any TI datasheet figure, and Patterson & Hennessy. Do not cite this table for those.

Ideas also taken from [netlistsvg](https://github.com/nturley/netlistsvg) (MIT): treating register feedback separately in the layout. [hdldiagZero](https://github.com/lcapossio/hdldiagZero) (MIT) was considered as a base, but it draws modules only, without muxes or registers.
