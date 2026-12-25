# Embedded block diagrams

One block per IC or module. One line per bus.

## Spec

```json
{
  "title": "Wireless sensor node",
  "blocks": [
    {"id": "mcu",  "name": "ESP32-S3", "desc": "Main controller", "kind": "controller", "at": [0, 0], "span": [1, 2]},
    {"id": "oled", "name": "SSD1306",  "desc": "OLED display",    "kind": "display",    "at": [1, 0]},
    {"id": "nrf",  "name": "nRF24L01+","desc": "2.4 GHz radio",   "kind": "radio",      "at": [1, 1]}
  ],
  "links": [
    {"from": "mcu", "to": "oled", "label": "I2C", "dir": "both"},
    {"from": "mcu", "to": "nrf",  "label": "SPI", "dir": "both"}
  ]
}
```

### Blocks

| Field | Meaning |
|---|---|
| `id` | Short unique key used by links and groups |
| `name` | Part number as printed on the IC, or a plain name for off-board items |
| `desc` | Optional. What the part does, in two to four words |
| `kind` | Sets the colour, see below |
| `at` | `[column, row]`, both from 0 |
| `span` | Optional `[columns, rows]`, default `[1, 1]` |

| `kind` | Use for |
|---|---|
| `controller` | MCU, SoC, FPGA, processor module |
| `radio` | nRF, LoRa, Wi-Fi or Bluetooth chip that is separate from the controller |
| `sensor` | IMU, temperature, GPS, camera |
| `analog` | ADC, DAC, op-amp, audio codec |
| `transceiver` | CAN, RS-485, Ethernet PHY, USB bridge, level shifter |
| `display` | OLED, TFT, buttons, LEDs |
| `memory` | Flash, EEPROM, SRAM, SD card |
| `power` | Regulator, charger, PMIC, fuel gauge |
| `actuator` | Motor driver, gate driver, relay, audio amplifier |
| `external` | Anything not on the board: battery, motor, antenna, probe, host PC |

### Links

| Field | Meaning |
|---|---|
| `from`, `to` | Block ids. `to` can be a list for a shared bus |
| `label` | The bus or signal: `I2C`, `SPI`, `UART`, `I2S`, `PWM`, `CAN`, `USB`, `3V3` |
| `dir` | `forward` (default), `back`, `both`, `none` |
| `type` | `digital` (default), `analog`, `power`, `rf` |
| `bits` | Optional bus width. Draws the slash across the line and adds `16b` to the label |

Direction follows the data, not who is bus master. I2C, SPI and UART are normally `both`. A write-only display on SPI, PWM, and a voltage going into an ADC pin are `forward`, starting from the block that drives the signal.

**Shared bus or separate lines?** Parts on the same I2C bus go in one link with a list: `"to": ["adc", "imu", "oled"]`. This draws one trunk with a dot at each tap, like a net in a schematic. Do the same for SPI devices that share one bus. Two separate SPI peripherals are two links.

**An ADC inside the controller** is not a block. Draw the analog source with an `analog` link into the controller, labelled `ADC`. Only an external ADC chip is a block.

### Groups

Optional. `{"name": "Motor drive", "contains": ["drv1", "drv2"]}` draws a frame around those blocks. Use groups for separate boards or real sections of a board, with at least two blocks each. Groups do not nest, and other blocks cannot sit inside the frame.

## Placement

1. Put the controller in the middle column and span it over as many rows as its busiest side has blocks. Most lines are then straight.
2. Put parts in the columns directly left and right of it. Inputs and power usually read best on the left, outputs and radios on the right.
3. Put parts that share a bus in neighbouring rows of one column. A bus can only reach blocks in one column, or in one row above or below its source.
4. Put off-board items on the outer edge, next to the part they connect to.
5. Give each link two neighbouring cells. A line cannot pass through a block.
6. Leave a row empty rather than squeezing in a line that has to bend.

## Power

Show the supply chain once: source, charger or regulator, controller. Do not draw a rail to every IC, because each one needs power and the lines hide the buses. Draw more rails only when the power design is the subject, or when a part runs from an unusual rail.

## Messages from the renderer

| Message | Fix |
|---|---|
| runs through block | Put the two ends in neighbouring cells |
| put all blocks on a shared bus in one column | Move the bus members together, or split into two links with the same label |
| labels collide, or touch | Give one of the blocks a larger `span`, or another row |
| cross (warning) | Reorder rows so that each bus's parts are together. If the crossing has to stay, it is drawn with a hop |
