# Remappr boards

The board catalog for [Remappr](https://github.com/Wolffyx/remappr-firmware):
what each chip, controller board, off-the-shelf part and finished device **is**,
as JSON. Board-gen (in the Remappr client) turns a device JSON into a Zephyr
shield and `build.json`; the firmware itself names no board.

**Pre-release v0.1.** Nothing here is stable until the firmware's first `v0.1.0`
release; tags start at `v0.1.0` then. Every JSON carries `"schema": 1`.

## Layout

| Folder | Holds | One file per |
|---|---|---|
| `socs/<vendor>/<family>/` | `family.json` (pin-label form, WS2812 SPI frames, ROM bootloader, radio) + `<soc>.json` (flash, RAM, USB endpoints) | chip |
| `controllers/<vendor>/<id>/` | `controller.json` (Zephyr target, header pins, footprint, reserved pins, status LEDs, update route), `flashmap/*.overlay`, optional `controller.dtsi` | reusable dev board or plug-in module |
| `parts/<category>/` | `<part>.json` (pins it needs, defaults, datasheet facts) | component |
| `devices/<maker>/<device>/` | `device.json` (+ optional `board/`, `images/`, `README.md`) | product |
| `devices/remappr/` | Remappr's own bench and reference devices (board-gen configs) | product |
| `devices/_examples/` | reference devices that `tools/check` keeps valid | example |
| `schema/` | JSON Schemas for all four kinds | kind |
| `generated/` | board-gen output of every config device: `boards/shields/<shield>/`, `flashmap/<controller>.overlay`, `<shield>.build.json`, `VERSION` (client commit) | — |
| `index.json` | generated catalog with `updatedAt` from git | — |

A **controller id** is the Zephyr board name without qualifiers; the full target
(`promicro_nrf52840/nrf52840/uf2`) is its `target`. A custom PCB is not a
controller: its `device.json` names `soc` + `target` and carries its own board
under `board/`.

## Rules for every JSON

- `$schema` (relative path to `schema/`) and `"schema": 1`.
- Canonical: sorted keys, 2-space indent, no empty `{}` / `[]` / `null`.
- Only author intent. A device does not repeat a schema default, a part's
  defaults or a fact its controller or SoC already gives; `tools/explain` shows
  them hydrated.
- No `$ref` or other JSON-in-JSON imports: a `device.json` stands alone.
- Paths are relative and never contain `..`.
- Devices never name their peers (dongles, followers, the other cluster): that
  is decided at run time.

## Two forms of device.json

- **Board-gen config** (`"kind": "remappr.keymap"`): the client's canonical
  config, which `remappr-board-gen` reads as it is. It carries the layout,
  the default keymap and the peripheral wiring a shield needs, so every
  product that is built (`devices/remappr/*`) is one. Its schema and hardware
  checks are the client's (zod parse + linter) and run in `tools/check
  generate`; `keyboard.id` is the shield name (snake_case, unique).
- **Flat form** (`schema/device.schema.json`, §4.2 of the boards plan): the
  minimal hand-written intent the `_examples` show, checked by `tools/check
  schema canonical lint`. Board-gen does not read it yet.

## Add a device

```sh
tools/new-device                       # asks maker, device, name, personality, controller, pins
tools/explain devices/<maker>/<device>/device.json
tools/check all
```

or by hand: copy one of `devices/_examples/*/device.json` to
`devices/<maker>/<device>/device.json` (kebab-case folders, file always named
`device.json`, never a date in the name).

Pins are written as the SoC writes them (`PA3`, `P0.13`, `GP4`) or as the
controller's header labels (`D4` on a nice!nano). `tools/check lint` reports
pins used twice, reserved pins, a USB endpoint budget that does not fit, links
the hardware cannot carry and missing memory maps.

## Add a controller

```sh
tools/new-controller --vendor <vendor> --id <zephyr board> --soc <soc> --target <target>
```

Then fill `controller.json` from the board's own files (Zephyr board DTS,
vendor pinout) and say where each fact comes from in its `README.md`:
`pins` (header number → SoC pin, label prefixes, DT connector), `footprint`,
`reservedPins`, `safeBoot`, `statusLeds`, `watchdog`, `usb.maximumSpeed`, and
`update` (bootloader route, entry, `flashmaps`). The SoC's ROM bootloader is the
default route; do not repeat it. Memory maps go in `flashmap/<name>.overlay`;
`default` is used unless a device picks another. Use `controller.dtsi` only for
what JSON cannot say.

Add the SoC first if `socs/` lacks it (copy a sibling `<soc>.json`; USB
endpoint counts **exclude EP0**).

## Add a part

Copy a sibling `parts/<category>/<part>.json`. `pins.required` / `optional` are
the roles a device assigns (`a`, `b`, `switch`); `defaults` are what a device
gets unless it sets its own; `facts` are datasheet numbers; `source` says where
they come from. A part without `compatible` has no Remappr driver yet, and lint
rejects devices that use it.

## Checks (local CI)

GitHub Actions is off, so the gate runs locally before a push:

```sh
tools/check all                    # schema canonical lint index generate dtc selftest
tools/check canonical --write      # fix formatting, strip defaults
tools/check index --write          # after committing: refresh index.json, commit it
```

`index.json` takes `updatedAt` from `git log`, so commit your change first,
then regenerate and commit the index. Needs Python 3 with `jsonschema`.

`generate` and `dtc` run the client: point `--client` or `REMAPPR_CLIENT` at a
`remapprClientFirmware` checkout at the commit in `generated/VERSION`, with
`dist/` built (`pnpm build`).

```sh
export REMAPPR_CLIENT=~/src/remapprClientFirmware
tools/check generate               # regenerate in a temp dir, fail on any diff
tools/check generate --write       # rewrite generated/ (and VERSION, if the client moved)
tools/check dtc                    # the client's dtc harness on every generated shield
```

`generate` refuses a client at another commit than `VERSION` unless given
`--write`. `dtc` runs the client's `dtcHarness.ts` (cpp, a stub board, dtc,
edtlib bindings, firmware node labels) against Zephyr and remappr-firmware
(`ZEPHYR_BASE`, `REMAPPR_FIRMWARE`, else `~/Projects/remappr-ws/*`); it skips
only when `dtc` or `cpp` is not installed.

## Use from the firmware and the client

- Firmware: a west project (`modules/remappr-boards`); `zephyr/module.yml`
  makes `generated/` a board root, so `-DSHIELD=remappr_bench14` finds the
  shield. `tools/recipe/build_from_json.py generated/<shield>.build.json`
  prints the west build (memory map from `generated/flashmap/`).
- Client: `"@remappr/boards": "github:Remappr/boards#<tag>"`, bundled as the
  built-in catalog; private sources use the same layout.

## License

JSON data: MIT. Devicetree, overlays, generated sources and tools: Apache-2.0.
See `LICENSE`.
