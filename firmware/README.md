# Firmware build settings

Klipper `make menuconfig` settings for the boards that run Klipper firmware.
Last used for Klipper `v0.14.0` on 2026-12-09. The full flashing history and gotchas are in F20
in [../docs/findings.md](../docs/findings.md).

| File | Board | Key settings |
|---|---|---|
| `sb2209.config` | SB2209 toolhead (RP2040), CAN `7556092734cd` | 16 KiB bootloader (Katapult), CAN gpio4/gpio5, 1 Mbit, startup pin `gpio26` |
| `octopus.config` | Octopus (STM32F446), USB-to-CAN bridge, CAN `baa23c61db8e` | 32 KiB bootloader (BTT's, **no Katapult**), 12 MHz crystal, USB-to-CAN bridge on PA11/PA12, CAN on PD0/PD1, 1 Mbit |
| `ebb42.config` | 5 EMU lanes (EBB42 CAN v1.2.1, STM32G0B1), CAN UUIDs in F01 | 8 KiB bootloader (Katapult), 8 MHz crystal, CAN PB0/PB1, 1 Mbit. The menu hides the clock and CAN speed unless low-level options are on; the defaults are right |
| `ebb42-katapult.config` | **Katapult** for the 5 EMU lanes (EBB42 CAN v1.2.1, STM32G0B1) | Katapult `v0.0.1-115-g3b973a4`, 8 MHz crystal, CAN PB0/PB1, 1 Mbit, application at 8 KiB (`0x8002000`), double-click reset enters the bootloader. Built in `~/katapult` |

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
- **EMU lanes (EBB42),** the same binary for all 5, one UUID at a time (UUIDs in F01):
  `python3 ~/katapult/scripts/flashtool.py -i can0 -u <uuid> -f ~/klipper/out/klipper.bin`.
  It ends with `Verification Complete` and `Programming Complete`.
- **Octopus:**
  1. `python3 ~/katapult/scripts/flashtool.py -i can0 -u baa23c61db8e -r`. The board goes into
     DFU (`0483:df11`).
  2. `make flash FLASH_DEVICE=0483:df11 KCONFIG_CONFIG=...`.
     - It ends with `Error during download get_status` after `File downloaded successfully`.
       That's harmless.
  3. Then **power-cycle the printer**, after `sudo shutdown -h now`, because the Pi shares the
     PSU.

Check afterwards: `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` must list every
UUID. With Klipper running it only lists the boards that Klipper isn't connected to yet.

## EMU lanes (EBB42): Katapult over USB, once per board

Flashed 2026-12-27 from the Mac, with the printer off. Each board was unplugged from the
24 V/CAN chain and powered from USB through its USB power jumper. Klipper then goes on over
CAN (F01).

1. On the Pi: build Katapult with `ebb42-katapult.config` in `~/katapult` (`make clean`, then
   `make`). `out/katapult.bin` is about 4.3 KB. Copy it to the Mac
   (`scp talos.olympus.home.arpa:katapult/out/katapult.bin .`).
2. On the Mac: `brew install dfu-util`. Put the board in DFU: hold BOOT, press and release
   RESET, then release BOOT. `dfu-util -l` shows `0483:df11`, `@Internal Flash /0x08000000/64*02Kg`.
3. Flash:
   `dfu-util -a 0 -d 0483:df11 --dfuse-address 0x08000000:force:mass-erase:leave -D katapult.bin`
   - The warning `Invalid DFU suffix signature` is harmless (a raw `.bin`).
   - After `File downloaded successfully` it hangs at `Transitioning to dfuMANIFEST state`: the
     chip has already reset into Katapult. Ctrl-C.
   - Without `:leave` it exits by itself. Then you can read the flash back
     (`--dfuse-address 0x08000000:<size> -U readback.bin`, `cmp`) and press RESET.
4. Unplug USB, **remove the USB power jumper**, then refit the 24 V/CAN connector.

First Klipper flash over CAN: 2026-12-27, Klipper `v0.14.0-0-gc9559fa0`, all 5 verified with the
same SHA.
