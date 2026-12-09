# Firmware build settings

Klipper `make menuconfig` settings for the boards that run Klipper firmware.
Last used for Klipper `v0.14.0` on 2026-12-09. The full flashing history and gotchas are in F20
in [../docs/findings.md](../docs/findings.md).

| File | Board | Key settings |
|---|---|---|
| `sb2209.config` | SB2209 toolhead (RP2040), CAN `7556092734cd` | 16 KiB bootloader (Katapult), CAN gpio4/gpio5, 1 Mbit, startup pin `gpio26` |
| `octopus.config` | Octopus (STM32F446), USB-to-CAN bridge, CAN `baa23c61db8e` | 32 KiB bootloader (BTT's, **no Katapult**), 12 MHz crystal, USB-to-CAN bridge on PA11/PA12, CAN on PD0/PD1, 1 Mbit |

There's no file for the **Cartographer**: it uses Cartographer's ready-made firmware from
`~/cartographer_firmware` (V3, `CAN_1M`, **full**).

## Rebuilding

On the Pi, with the board's file. Use these paths after the repo is cloned to
`~/printer_data/config`:

```bash
cd ~/klipper
make menuconfig KCONFIG_CONFIG=~/printer_data/config/firmware/<board>.config   # review, save
make clean      KCONFIG_CONFIG=~/printer_data/config/firmware/<board>.config
make -j4        KCONFIG_CONFIG=~/printer_data/config/firmware/<board>.config
```

`menuconfig` updates the file for a newer Klipper. Commit the change.

## Flashing

Stop Klipper first (`sudo systemctl stop klipper`). Flash the **Octopus last**: it's the CAN
bridge, so flashing it takes the whole bus down.

- **SB2209:**
  `python3 ~/katapult/scripts/flashtool.py -i can0 -u 7556092734cd -f ~/klipper/out/klipper.bin`
- **Cartographer:**
  `python3 ~/katapult/scripts/flashtool.py -i can0 -u 370298fe694f -f <CartographerV3_..._CAN_1M_full_8kib_offset.bin>`
- **Octopus:**
  1. `python3 ~/katapult/scripts/flashtool.py -i can0 -u baa23c61db8e -r`. The board goes into
     DFU (`0483:df11`).
  2. `make flash FLASH_DEVICE=0483:df11 KCONFIG_CONFIG=...`.
     - It ends with `Error during download get_status` after `File downloaded successfully`.
       That's harmless.
  3. Then **power-cycle the printer**, after `sudo shutdown -h now`, because the Pi shares the
     PSU.

Check afterwards: `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` must list all
3 UUIDs.
