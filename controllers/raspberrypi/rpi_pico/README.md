# Raspberry Pi Pico

- Zephyr board: `boards/raspberrypi/rpi_pico`. Pins are the RP2040's own `GPn` labels (no header table needed); footprint from the client's `BOARD_FOOTPRINTS`.
- No WS2812 SPI frames for RP2040 (the client refuses RP2040 RGB), no update route or memory map yet.
