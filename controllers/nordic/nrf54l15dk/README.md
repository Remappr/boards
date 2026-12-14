# Nordic nRF54L15 DK

- Zephyr board: `boards/nordic/nrf54l15dk`. No USB device port: used as the radio coprocessor (`communication.wireless.coproc`), as in remappr-firmware `app/remappr/boards/` at main 22761c5 `nrf54l15dk_nrf54l15_cpuapp_coproc.overlay` (that SPIS wiring is bench rig, not a controller fact). Not on the bench.
