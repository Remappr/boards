# nice!nano v2

nRF52840 Pro Micro-footprint board with the Adafruit nRF52 UF2 bootloader. Zephyr has no nice_nano board; Remappr builds it as `promicro_nrf52840/nrf52840/uf2` (same pinout, the "nice_nano_v2-class" target of the firmware's promicro overlay). ZMK calls it `nice_nano_v2` with the `&pro_micro` connector.

- Header pins: the client's `NRF_HEADER_PINS.nice_nano_v2` (from ZMK `arduino_pro_micro_pins.dtsi`); footprint: the client's `PRO_MICRO_FOOTPRINT`.
- Bootloader `adafruit-nrf52` (client `BOARD_BOOTLOADER`), MCUboot off (the UF2 bootloader stays first).
- `flashmap/default.overlay`: the config-slot carve-out from remappr-firmware `app/remappr/boards/` at main 22761c5 `promicro_nrf52840_nrf52840_uf2_keyboard.overlay`.
