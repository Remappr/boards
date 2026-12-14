# ST Nucleo-U5A5ZJ-Q

STM32U5A5ZJ (USB OTG HS, forced to full speed). The Remappr bench's main board.

- Zephyr board: `boards/st/nucleo_u5a5zj_q` (blue_led_1 = PB7, user_button = PC13, USB on PA11/PA12, watchdog0 = iwdg).
- Safe-boot button, status LED, fw-update route (ST ROM via `fwu_retained`, confirm-checks usb), watchdog and USB full speed: from remappr-firmware `app/remappr/boards/` at main 22761c5 `nucleo_u5a5zj_q_keyboard.overlay` (why full speed: systemd-boot reads only full-speed keyboards).
- `flashmap/default.overlay`: copied from `app/remappr/boards/flashmap/nucleo_u5a5zj_q.overlay` (MCUboot slots, config A/B, storage, retained-SRAM block).
