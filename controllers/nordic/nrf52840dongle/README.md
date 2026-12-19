# Nordic nRF52840 Dongle

- Zephyr board: `boards/nordic/nrf52840dongle` (led0_green P0.06, RGB led1 P0.08/P1.09/P0.12, SW1 P1.06).
- Status LEDs and the `nordic-open-dfu` route: from remappr-firmware `app/remappr/boards/` at main 22761c5 `nrf52840dongle_nrf52840_dongle.overlay`. P0.19 is tied to RESET; pulling it low enters the factory Open Bootloader (it ignores GPREGRET).
- `flashmap/default.overlay`: copied from `app/remappr/boards/flashmap/nrf52840dongle.overlay` (MCUboot behind the Nordic MBR and Open Bootloader; nothing above 0xe0000).
- `flashmap/store.overlay`: the default map with 16 KiB config slots at 0x84000, for a keyboard built on the stick (the keyboard preset keeps configs up to 8 KiB, 16 KiB on the node bus).
