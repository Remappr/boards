# Nordic nRF52840 DK

- Zephyr board: `boards/nordic/nrf52840dk` (led0 = P0.13, uart0 VCOM on P0.06/P0.08; P0.00/P0.01 carry the 32.768 kHz crystal).
- Status LED: from remappr-firmware `app/remappr/boards/` at main 22761c5 `nrf52840dk_nrf52840_keyboard.overlay`. Flashed over J-Link; no bootloader route.
- `flashmap/default.overlay`: `app/remappr/boards/flashmap/nrf52840dk.overlay` (MCUboot map for the mouse, joystick, dongle and coproc presets).
- `flashmap/store.overlay`: `app/remappr/boards/flashmap/nrf52840dk_keyboard_store.overlay` (stock map + config slots, keyboard without MCUboot).
