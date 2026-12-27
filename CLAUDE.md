# Voron 2.4 350 — Klipper config

This repo is the Klipper config folder of a Voron 2.4 (350 mm, Siboor kit). On the printer it
lives at `~/printer_data/config` on a BTT Pi (user `biqu`). This checkout is a working copy on a Mac.

## How changes reach the printer

- `autocommit.sh` runs on the Pi every 6 h (cron), from the `BACKUP_CFG` macro and at every
  shutdown. It commits the Pi's changes (`SAVE_CONFIG`, `moonraker-sql.db`, ...), merges
  `origin/main`, and pushes to `main`. On a merge conflict it aborts and pushes nothing.
- **Anything merged to `main` is pulled onto the printer at the next autocommit.** It takes
  effect at the next Klipper restart. Only merge to `main` once a change is ready to run.
- The Pi pushes to `main` on its own, so fetch and merge `origin/main` into the feature branch
  before merging it back.
- Work goes on feature branches. The current one is `feat/happy-hare` (merged to `main` on
  2026-12-27; later EMU work continues there).
- Don't commit unless asked.

## Layout

| File | Role |
|---|---|
| `printer.cfg` | Main config: hardware, macros, and the `SAVE_CONFIG` block at the bottom |
| `leds.cfg` | Toolhead LEDs: neopixel, `led_effect` effects, state table and `LED_STATE`/`LED_WARNING`/`LED_ERROR` (included). Docs and swatches: `docs/LEDS.md`; after changing colours or states run `python3 docs/leds/make_swatches.py` |
| `cleaner.cfg` | `NOZZLE_CLEAN` brush wipe macro (included) |
| `config_backup.cfg` | `BACKUP_CFG` → runs `autocommit.sh` (included) |
| `autocommit.sh` | Commits the Pi's changes, merges `main`, pushes. Run by cron (6 h), `BACKUP_CFG` and at shutdown. Logs to `~/printer_data/logs/autocommit.log` |
| `scripts/` | Files installed on the Pi outside the config folder, e.g. `autocommit-on-shutdown.service` (systemd). Each one's header says how to install it |
| `mainsail.cfg`, `timelapse.cfg`, `print_area_bed_mesh.cfg`, `mmu/macros/*.cfg`, `mmu/optional/*.cfg` | **Symlinks to paths on the Pi** (the `mmu/` ones into `~/Happy-Hare/config`). They don't resolve on the Mac, so don't edit them here |
| `moonraker.conf` | Moonraker: Spoolman, WLED, update_manager |
| `KlipperScreen.conf`, `crowsnest.conf`, `sonar.conf` | Pi services |
| `docs/findings.md` | **Ordered list of open issues and the upgrade plan — work through it in order** |
| `firmware/` | Klipper `make menuconfig` settings for the SB2209 and the Octopus, plus how to rebuild and flash them (`firmware/README.md`). Update after every firmware rebuild |
| `docs/printer-todo.md` | Checks and calibrations that can only be done on the running printer, in order of relevance. When a finding needs one, add it here and link it from the finding |

`SAVE_CONFIG` backups (`printer-YYYYMMDD_HHMMSS.cfg`), `.moonraker.conf.bkp` and `*.zip`
archives are git-ignored. The old stale files were removed (F42) and are in the git history.

## Hardware

- **Mainboard:** BTT Octopus (`[mcu]`), also the USB-to-CAN bridge on `can0`.
  - X/Y run on TMC2240 (MOTOR0/1, software SPI).
  - Z0–Z3 run on TMC2209 (MOTOR2–5).
  - MOTOR6 and MOTOR7 are free.
- **Toolhead:** BTT SB2209 (RP2040) over CAN. In the config it's named `[mcu EBBCan]` for
  historical reasons, so use pins as `EBBCan:gpioNN`.
  - It hosts the extruder, PT100 via MAX31865, fans, the X endstop (`gpio24`) and the LEDs (`gpio16`).
- **Probe:** Cartographer V3 over CAN. It uses the old `[scanner]` plugin with
  `calibration_method: touch`, and its onboard ADXL345 is used for input shaping.
- **Extruder:** Clockwork-style, 50:10, Siboor 14sth20 motor.
- **Hotend:** Phaetus Dragon HF (blue), with V6-style nozzles. A brass 0.4 was fitted on
  2026-12-19.
- **Other:**
  - Nevermore on PA8.
  - Exhaust fan on PD13 and Pi fan on PD14, both `fan_generic`.
  - Chamber thermistor on PF4.
  - WLED strip "overhead" via Moonraker.
  - tmc autotune on all steppers.
- **Services:** Spoolman (remote), MQTT (local broker), Crowsnest, KlipperScreen, Sonar.

### Upgrades in progress (Dec 2026)

- New SD card for the firmware upgrade. **The old SD card is the rollback point.**
- **Happy Hare** for an **EMU** MMU.
- **Blobifier**: wired, but not in the config yet. Pins still to confirm.
- **Cutter**: still being assembled.
- **Two toolhead filament sensors** on the SB2209. Pins still to confirm.
- **HULA feet** replaced the rubber feet, so input shaping has to be redone.
- **Shelly Gen4** on the mains feed. Power use is monitored in Home Assistant, and HA is also
  used to power the printer back on.
  - The BTT Pi runs on the printer's PSU.
  - There are physical switches before and after the Shelly.
  - Self power-off design: see findings F31.

## Rules for editing the config

- **Never edit below `#*# <---------------------- SAVE_CONFIG ---------------------->`.**
  Klipper owns that block (PID, Cartographer model, bed mesh, input shaper).
  - To change one of those values, either use the Klipper command that saves it, or take the
    section out of the block and define it in the main config.
- A section that already exists in `SAVE_CONFIG` (e.g. `[input_shaper]`) must not also be set
  to conflicting values in the main config.
- `PAUSE`, `RESUME` and `CANCEL_PRINT` come from Happy Hare's `mmu/optional/client_macros.cfg`.
  - Don't redefine them. Customise them through `_MMU_CLIENT_VARS` (e.g. the `user_*_extension`
    hooks that call `_LED_PAUSE`/`_LED_RESUME`/`_LED_CANCEL`), set in Happy Hare's menu.
- Don't guess pins. Confirm every new one (Blobifier servo, sensors, cutter, EMU) with the user
  against the board pinout.
- Keep comments accurate. Many existing comments are copied from vendor configs and are wrong
  (units, "example pin", "max 100").
- You can't run Klipper here. Check by reading the config carefully, and flag anything that
  needs testing on the printer (restart, `PID_CALIBRATE`, `SHAPER_CALIBRATE`, etc.).
