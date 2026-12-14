# Example custom PCB board root

A bare-MCU PCB is not a catalog controller: its Zephyr board lives here, next to
its `device.json`, and the device points at it with `"boardRoot": "board"` and
`"target"`.

What goes here for a real PCB (Zephyr board porting guide):

- `boards/<vendor>/<board>/board.yml`, `<board>.dts`, `Kconfig.<board>`,
  `<board>_defconfig` — the target named by `device.json` `target`.
- `flashmap.overlay` — the memory map (`device.json` `flashmap`), with
  `config_a_partition` / `config_b_partition` so the config store is on.

This example ships only the memory map; `tools/check dtc` (step 7) will build it.
