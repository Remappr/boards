# nrf52840_test

Wolffyx 14-key macropad ([Wolffyx/nrf52840_test](https://github.com/Wolffyx/nrf52840_test))
on a nice!nano-class Pro Micro nRF52840 (`promicro_nrf52840/nrf52840/uf2`).
Ported from the firmware's `boards/shields/nrf52840_test`.

| Function | Pin(s) |
|---|---|
| Matrix rows (in, pull-down, active-high) | P1.15, P1.13, P0.09, P0.10 |
| Matrix cols (out, active-high strobe) | P0.31, P0.29, P0.02, P1.11 |
| WS2812 data (SPIM3 MOSI) | P0.06, 14 LEDs, GRB |
| Status LED | P0.15 (`led0`, from the controller) |

Rows 2/3 sit on the board's `uart0` pins (P0.09/P0.10), and `pwm0` drives
P0.15 with `led0`. Board-gen has no field to turn a board peripheral off, so
the shield does not do it: the firmware's
`app/remappr/boards/promicro_nrf52840_nrf52840_uf2_keyboard.overlay` disables
`uart0` and `pwm0` for every keyboard image on this board. That overlay must
keep doing so (or board-gen learn to) before boards plan step 8 drops it.
