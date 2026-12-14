# ST Nucleo-U575ZI-Q

STM32U575ZI (USB OTG FS: 6 bidirectional endpoints = EP0 + 5 usable). Bench follower board.

- Zephyr board: `boards/st/nucleo_u575zi_q` (blue_led_1 = PB7, user_button = PC13, USB on PA11/PA12, watchdog0 = iwdg).
- Safe-boot, status LED, fw-update route and watchdog: from remappr-firmware `app/remappr/boards/` at main 22761c5 `nucleo_u575zi_q_keyboard.overlay`. The keyboard preset's pointer interface does not fit the 5 IN endpoints; `tools/check lint` reports it dropped (was `CONFIG_REMAPPR_HID_MOUSE=n` + `&hid_mouse` disabled in the firmware).
- `flashmap/default.overlay`: copied from `app/remappr/boards/flashmap/nucleo_u575zi_q.overlay`.
- Bench rig wiring (node-bus USART2 on PD5/PD6, the onboard-key keymap) is not a controller fact and stays in the firmware tests.
