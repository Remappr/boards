# Seeed XIAO nRF52840 (BLE)

- Zephyr board: `boards/seeed/xiao_ble` (`&xiao_d` connector D0-D10). ZMK calls it `seeeduino_xiao_ble`.
- Header pins: the client's `NRF_HEADER_PINS.seeeduino_xiao_ble` (from Zephyr `seeed_xiao_connector.dtsi`); footprint: the client's `BOARD_FOOTPRINTS`.
- No update route or memory map yet (not proven on hardware): lint warns that the config store stays off.
