# Pro Micro nRF52840

The generic nice!nano clone ("SuperMini" class). Zephyr board `boards/others/promicro_nrf52840`: only variant `uf2` (Adafruit nRF52 bootloader, led0 = P0.15).

- Header pins and footprint: same as nice!nano v2 (identical pinout).
- Status LED, `adafruit-nrf52` route: from remappr-firmware `app/remappr/boards/` at main 22761c5 `promicro_nrf52840_nrf52840_uf2_keyboard.overlay`. MCUboot off.
- `flashmap/default.overlay`: the config-slot carve-out from that overlay (its `uart0`/`pwm0` disables belong to the nrf52840_test shield wiring, not here).
- Variant `swd`: the plain `promicro_nrf52840/nrf52840` target, flashed over SWD, no bootloader route and no memory map yet.
