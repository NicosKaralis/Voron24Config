# Findings & upgrade plan

Review of the config as of commit `815b72a`. At that point the printer ran Klipper
`v0.12.0-286-g81de9a86`, Moonraker `v0.9.2-6` and Mainsail `v2.12.0`.
Branch: `feat/firmware-upgrade`.

Work through the items **in order**. Each phase assumes the ones before it are done.
Status: `[ ]` open · `[~]` in progress · `[x]` done · `[-]` won't do. Next to the status,
record the decision you made and any results from the printer.

Line numbers are for `printer.cfg` at `815b72a` and will move as the file changes.

---

## Phase 0 — Before touching anything

### F00 `[x]` Confirm the rollback point
- The old SD card is kept, out of the printer. Files copied from it are in `docs/old files/`.
  That folder is **never committed** and gets deleted once the migration is done.
- **Old host (from klippy.log, 2026-12-07/08):**
  - Klipper `v0.12.0-286-g81de9a86-dirty` on `master`. "Dirty" only because of untracked
    extras: `autotune_tmc.py`, `motor_constants.py`, `gcode_shell_command.py`, and the
    Cartographer files `cartographer.py`, `scanner.py`, `idm.py`.
  - Moonraker `v0.9.2-6-gf735c04`, Mainsail `v2.12.0`.
  - Python 3.9.2, Debian 11 (bullseye) era. A new image is probably bookworm or newer.
- **Firmware on the boards:**

  | Klipper name | Board | MCU | Firmware |
  |---|---|---|---|
  | `mcu` | Octopus (USB-to-CAN bridge) | STM32F446 | Klipper `v0.12.0-114-ga77d0790`, **older than the host** |
  | `EBBCan` | SB2209 | RP2040 | Klipper `v0.12.0-286-g81de9a86` |
  | `scanner` | Cartographer V3 | STM32F042 | `CARTOGRAPHER 5.0.0` |

- **Build configs:**
  - `klipper/.config` is the **SB2209** build: RP2040, CAN on gpio4/5 at 1 Mbit, 16 KiB
    bootloader offset, so Katapult is on the SB2209.
  - **The Octopus build config wasn't kept.** Rebuild it: STM32F446, 12 MHz crystal,
    USB-to-CAN bridge (USB on PA11/PA12, CAN on PD0/PD1), 1 Mbit, bootloader offset to be
    confirmed on the board before flashing (32 KiB for BTT's stock bootloader).
  - There's no Katapult checkout on the old card.
- **CAN bus:** `/etc/network/interfaces.d/can0` = `bitrate 1000000`, `txqueuelen 1024`. This
  matches the firmware. On a bookworm-or-newer image, check whether ifupdown is still used or
  whether it needs a systemd-networkd `.network`/`.link` file instead.
- **Health baseline:** the old logs have no "Timer too close", MCU shutdowns, lost
  communication or heater errors.

**Pin notes:**
- **Probe connector:** both toolhead sensors use only signal and GND, which suits plain
  switches with the pull-up (`^EBBCan:gpio21`, `^EBBCan:gpio22`).
  - Before configuring, check against BTT's SB2209 (RP2040) schematic whether gpio21 or gpio22
    has onboard circuitry on that connector (e.g. a BLTouch servo signal path) that affects
    input use.
  - If the sensors turn out to be optical/hall types, they need power too.
- **Free pins:** gpio21, gpio22, PB6 and PB7 aren't used anywhere in the current config.

### F01 `[~]` Collect the pins for the new hardware
Nothing below can be configured without these.

| Device | Board | Pin(s) | Notes |
|---|---|---|---|
| Blobifier servo | Octopus | `PB6` | wired. BLTouch header: servo signal, with 5 V and GND from the same header |
| Blobifier bucket microswitch | Octopus | `PB7` | wired. BLTouch header probe input, GND from the same header; probably needs the pull-up `^PB7` — check against the Blobifier docs |
| Extruder entry sensor (top, closest to the entry) | SB2209 probe connector | `EBBCan:gpio21` | wired, **sensor not fitted yet**. Happy Hare `extruder` sensor. Leave the pin empty in Happy Hare until fitted |
| Toolhead sensor (closest to the nozzle) | SB2209 probe connector | `EBBCan:gpio22` | wired, **sensor not fitted yet**. Happy Hare `toolhead` sensor. Leave the pin empty until fitted |
| Cutter | — | — | Filametrix-style needs no pins, only a cut position (X/Y) |
| EMU MCUs (5 lanes) | CAN | UUIDs pending | EBB42 CAN v1.2.1 (STM32G0B1). Lanes wired (2026-12-27); boxes still being printed. CAN through the Y splitter in the electronics bay, see F04. **Katapult flashed over USB on 2026-12-27** (`firmware/README.md`). Klipper goes on over CAN, which also tests the wiring. USB DFU serials below |
| Shelly Gen4 | network | IP | see F31 |

**EMU lanes.** The USB DFU serial comes from the chip's ID, but the CAN UUID can't be worked out
from it, so each UUID has to be matched to its lane on the printer.

| Lane | USB DFU serial | CAN UUID |
|---|---|---|
| 1 | `205A31464D4D` | `2f3724a6f062` |
| 2 | `207631694D4D` | `cd76bdd329fd` |
| 3 | `2076317B4D4D` | `da968a6805b6` |
| 4 | `20513156594D` | `cc1acf242d87` |
| 5 (end of the chain, 120 Ω) | `207731704D4D` | `768a23505e1f` |

**2026-12-27:** all 5 answer on CAN in Katapult (`flashtool.py -i can0 -q`), so the chain's wiring
is good: `2f3724a6f062`, `768a23505e1f`, `cc1acf242d87`, `cd76bdd329fd`, `da968a6805b6`. Matched to
lanes the same day (table above) by double-clicking RESET on one lane at a time, which puts it
back in Katapult, so the query shows which one it is. Klipper `v0.14.0-0-gc9559fa0` on all 5.
- **Dropouts during the matching (2026-12-27), cause unknown:** afterwards some lanes stopped
  answering, first lanes 4 and 5, then lanes 2 and 3 (`No communication with MCU` from
  `console.py`). Roughly the order they'd been through double-click + single RESET; lane 1 (done
  last) never dropped. A Pi reboot doesn't help, because the boards stay powered. **A full
  printer power cycle brought all 5 back**, and `console.py` then connected to each one.
  CAN error counters stayed at 0 throughout.
  - **Stable after the power cycle (2026-12-27):** all 5 connected, and again after 15+ min
    untouched. Counters still 0, and RX `dropped` 0 (it had reached 1450 before the power cycle,
    during the dropouts). The dropouts look tied to the double-click routine; if a lane ever goes
    silent again, a full power cycle is the fix.
- **Group queries can miss healthy lanes.** `canbus_query.py`, `flashtool.py -q` and Happy Hare's
  menu (which builds its UUID list the same way) all ask every unconfigured board at once. On
  2026-12-27 the menu's list was missing lane 5, which `console.py` then connected to straight
  away. A lane missing from a group query isn't proof it's down; check it directly.
- **To check one lane:** `~/klippy-env/bin/python -u ~/klipper/klippy/console.py -c can0 <uuid>`
  (works with Klipper running, as long as the lane isn't in its config). `-u` matters if the
  output is piped.

### F02 `[x]` GitHub access for autocommit
- **Done 2026-12-09:**
  - A fine-grained token for this repo only (Contents read/write) is in the user's password
    manager.
  - On the Pi it's in `~/.git-credentials` (mode 600, `credential.helper store` set in the
    repo), and `git push --dry-run` passes.
  - The config folder is a clone of `feat/firmware-upgrade`. The image's folder is kept as
    `~/printer_data/config.image-default`.
  - **The repo is public** (user's choice, may change later). Never commit secrets.
- The old card's `~/printer_data/config/.git/config` had a classic GitHub token (`ghp_…`)
  inside the `origin` URL. A classic token can reach every repo on the account.
- It was never committed to this repo (history checked).
- **Revoked by the user (2026-12-09).**
- **Decision:** use a **fine-grained token** limited to this repo only, with permission
  Contents: read and write. No SSH keys.
- **On the new card:**
  - Keep `origin` without the token (`https://github.com/NicosKaralis/Voron24Config.git`).
  - Store the token with `git config credential.helper store` in `~/.git-credentials` (mode 600).
    That file is outside the config folder, so it can't be pushed or copied out with it.
- **Fine-grained tokens expire.** `autocommit.sh` sends its output to `/dev/null` (crontab), so
  an expired token fails silently. Note the expiry date and set a reminder.

### F03 `[ ]` Restore onto the new card
**New card:**
- Image: BTT `BIGTREETECH-CB1 3.1.0-26.05.0-trunk`, Debian 13 (trixie).
  - Kernel `7.0.2-vendor-sunxi64`, Python 3.13.5.
  - This is an Armbian *trunk* build, i.e. a development snapshot.
- It ships Klipper, Moonraker, Mainsail, KIAUH, Katapult, KlipperScreen, Crowsnest, Sonar,
  timelapse and print_area_bed_mesh.
- CAN already works: the image's `/etc/network/interfaces.d/can0` gives 1 Mbit and qlen 1024.
  All 3 UUIDs answer.

**Packages held on purpose (2026-12-09):**
- `linux-image-vendor-sunxi64`, `linux-dtb-vendor-sunxi64`,
  `armbian-bsp-cli-bigtreetech-cb1-vendor` and `armbian-firmware`.
  `armbian-plymouth-theme` was already held by the image.
- Reason: CAN (gs_usb), USB and Wi-Fi depend on BTT's vendor kernel and the firmware that
  goes with it.
- Before un-holding (`sudo apt-mark unhold <pkg>`), have the old SD card or a fresh image at
  hand.
- `apt upgrade` (not `full-upgrade`) was run with these holds in place.

**Repo aligned with the new card (2026-12-09):**
- `mainsail.cfg` now links to `mainsail-config/mainsail.cfg` instead of `client.cfg`. Both
  exist; `mainsail.cfg` is the current name.
- `moonraker.conf`:
  - added `[update_manager crowsnest]` (from the image)
  - added `persistent_files: config.json` to Mainsail
  - Sonar now uses `system_dependencies` (from the image)
  - added `FC00::/7` to `trusted_clients`
- MQTT removed: `[mqtt]` in `moonraker.conf` and the `PUBLISH_STATUS` macro. Nothing used them
  and there's no broker. If one is added later, it goes on argus.
- Kept: `[spoolman]`, `[wled overhead]`, and the repo's KlipperScreen entry (it uses the
  current `virtualenv` option).

Things from the old card that this repo doesn't hold:
- [x] CAN interface config: the image already ships the same one (1 Mbit, qlen 1024).
- [x] Crontab for `biqu`: `0 */6 * * * /usr/bin/bash /home/biqu/printer_data/config/autocommit.sh >/dev/null 2>&1`.
  **Decision 2026-12-09: stays off until `feat/firmware-upgrade` is merged to `main`.** Merged
  on 2026-12-27. It pushes to `main`, which is why it had to wait.
  - **Enabled 2026-12-27**, after a `BACKUP_CFG` run and a shell run (`no local changes`).
    A second run from the Mainsail console does commit the database: Mainsail stores its
    console history there (`mainsail` / `gcodehistory`).
  - **Also at shutdown (2026-12-27):** `scripts/autocommit-on-shutdown.service` runs it from
    `ExecStop` on every shutdown or reboot, whatever asked for it (HA's safe off, Mainsail, F31).
    Capped at 40 s (`TimeoutStopSec`) to stay inside the Shelly's 90 s (F31). The script takes
    a lock (`.git/autocommit.lock`), since cron, `BACKUP_CFG` and shutdown can overlap. Test on
    the printer: [P12](printer-todo.md).
  - **Klipper-Backup instead: not taken (2026-12-27).** This repo is two-way (`main` is also how
    changes reach the printer), so the script was fixed instead.
  - **`autocommit.sh` rewritten (2026-12-27):**
    - It commits local changes first, then merges `origin/main`. On a conflict it aborts the
      merge and pushes nothing, so `printer.cfg` can't get conflict markers. The old script ran
      `git add .` after the pull, which would have committed them.
    - It refuses to run if the folder isn't on `main`, or a merge is in progress.
    - It commits only when something changed. The database snapshot is compared with the
      committed copy, so an idle printer makes no commits.
    - It takes a consistent snapshot of the database (SQLite backup) instead of `cp`, and leaves
      the copy in place. The old script deleted it after every run, so the Pi's clone always
      showed `moonraker-sql.db` as deleted.
    - It logs to `~/printer_data/logs/autocommit.log` (last 5000 lines), visible in Mainsail.
      Cron's `/dev/null` no longer hides failures, such as an expired token.
  - **What gets committed (reviewed 2026-12-27):** everything not in `.gitignore`.
    - `.gitignore`: `saved_variables.cfg`, `SAVE_CONFIG` backups, `.moonraker.conf.bkp`, `*.zip`.
    - `moonraker-sql.db`: **kept as is** (user). It's in every autocommit: 138 of them by
      2026-12-27, about 720 KB each.
    - Happy Hare's `mmu/` folder, **including `mmu_vars.cfg`** (runtime state): committed for now.
    - Shaper / Shake&Tune results (`adxl_results/`, PNGs): committed for now. The old ignores for
      `adxl_results/` CSVs and `tar.gz` were removed.
    - **Review later:** how much noise `moonraker-sql.db`, `mmu_vars.cfg` and the shaper results
      make in the history (commit count, repo size), and ignore or thin out what isn't worth it.
- [x] `gcode_shell_command.py` into `~/klipper/klippy/extras/`: installed via KIAUH on
  2026-12-09, together with TMC autotune (its own installer). Install it via KIAUH rather
  than copying the old file.
- [x] Moonraker database: `moonraker-sql.db` restored from the old card on 2026-12-09.
  Moonraker reports 244 jobs and 337.6 print hours.
  - The old copy is healthy: integrity ok, 243 jobs from Dec 2025 to Dec 2026, Mainsail
    settings, webcams, maintenance, 1 Moonraker user.
  - Only the SQLite file is restored. `data.mdb`/`lock.mdb` are leftovers from Moonraker's
    old database format.
  - The new card's database is kept as `~/printer_data/database.image-default/`.
- [-] `moonraker.asvc`: **closed, not needed.** The image's file works and Moonraker shows no
  warnings. If Happy Hare's installer needs an entry, it adds it.

### F04 `[ ]` CAN topology: Y splitter = a branch on the bus
- **Wired 2026-12-27 (user):**
  ```
  Octopus --- Y (user's own, no resistor) --- SB2209 (120 Ω) --- Cartographer
                                          \-- EMU: lane 1 (PSF sensor) - lane 2 - ... - lane 5 (120 Ω)
  ```
  There's no separate EMU main board. Lane 1 carries the PSF sensor.
- **Measured 2026-12-27, power off:** whole bus **40 Ω** (3 terminators). Lanes alone 120 Ω.
  Printer side alone (no EMU) 60 Ω. Octopus alone 120 Ω. So **the Octopus's 120 Ω jumper is
  fitted**. That was right while the bus ran from the Octopus to the toolhead, but with the EMU
  leg the Octopus sits in the middle, at the Y.
  - **Fix: remove the Octopus's jumper.** Expect about 60 Ω for the whole bus, and 120 Ω for the
    printer side alone.
  - **Deferred (user, 2026-12-27)** to the Blobifier install, when the printer gets opened
    anyway: [P13](printer-todo.md). Until then it runs at 40 Ω, with the error counters checked.
  - The toolhead leg has one terminator, on the SB2209. Strictly the leg ends at the
    Cartographer. If its cable from the SB2209 is short (under about 30 cm, to confirm), it's a
    short branch and the SB2209 keeps the terminator. Otherwise move it to the Cartographer.
- **A daisy chain isn't possible here (user, 2026-12-09)**, so the Y stays.
- **Why it matters:** CAN is meant to be one line with a 120 Ω terminator at each of its two
  ends.
  - A Y gives the bus a third end.
  - At 1 Mbit, a branch longer than about 0.3 m can reflect the signal and cause errors.
- **Until the EMU is connected:**
  - If the Y's EMU port is empty, it's fine.
  - If a cable is plugged into it and runs to the EMU with its far end unconnected, that's an
    open branch. **Unplug it at the Y** until the EMU is ready.
- **Check after the install (new card, Klipper running):**
  - `ip -details -statistics link show can0`: the error counters, bus-off and restarts should
    stay at or near 0.
  - klippy.log stats: `bytes_retransmit` and `bytes_invalid` for `EBBCan`, `cartographer` and the lanes.
- **When the EMU is connected (Y topology):**
  - Terminate the far ends of the **two long legs**: the SB2209 and the last EMU board.
  - The Octopus sits at the Y, so its leg is short. **Remove its 120 Ω jumper.**
  - Every other EMU board's terminator stays off.
  - Keep the Octopus → Y cable as short as possible.
  - With the power off, measure CAN-H to CAN-L:
    - **about 60 Ω** = correct (2 terminators)
    - 120 Ω = only 1 fitted
    - about 40 Ω = 3 fitted
  - Repeat the error-counter check above with all 5 lanes connected, and check bus load with
    the extra MCUs on 1 Mbit.

---

## Phase 1 — Safety fixes (can go in now, independent of Happy Hare)

### F10 `[~]` Thermal runaway protection is loosened
- **Done in config:** the section was removed, so Klipper's defaults apply; a comment explains
  why. **Still to do on the printer:** P4 in [printer-todo.md](printer-todo.md).
- **Where:** `[verify_heater extruder]` (L368–372)
- **Problem:** `hysteresis: 50`, `check_gain_time: 120`. The defaults are 5 and 20. With these
  values the hotend can drift up to 50 °C from target for a long time before Klipper notices.
- **Fix:** delete the section, or set it back to the defaults. Then run
  `PID_CALIBRATE HEATER=extruder TARGET=250` and `SAVE_CONFIG`.
- If that causes false trips, find the cause instead of widening the limits again. Likely
  causes: 2-wire PT100 noise, or the part fan blowing on the block (needs a silicone sock).

### F11 `[~]` `PRINT_END` can leave the heaters on
- **Done in config:**
  - Heaters and part fan go off first.
  - The retract only happens if the extruder can extrude.
  - The bed mesh is cleared before any move.
  - All moves are absolute and clamped to the axis limits, after removing the G-code offset.
  - Park position: rear centre, from `axis_maximum`.
- Happy Hare (F25) will add `MMU_END` and drop the retract. Keep the heaters-first order.
- **Still to do on the printer:** P6 in [printer-todo.md](printer-todo.md).
- **Where:** `[gcode_macro PRINT_END]` (L687–699)
- **Problem:** it makes a relative `X+20 Y+20` move before `TURN_OFF_HEATERS`. If the print
  ends past X330 or Y330, the move is out of range and the macro aborts there. The heaters
  stay on until `idle_timeout` turns them off after 30 min.
- **Fix:** turn off the heaters first. Then make the escape move clamped/absolute, and clamp
  the Z lift to `axis_maximum.z`.
- This macro gets rewritten for Happy Hare anyway (F25), so fix it there and keep the
  heaters-first order.

### F12 `[~]` BTT Pi fan is never switched on
- **Done in config:** changed to `[temperature_fan btt_pi_fan]` on the Pi's own temperature
  (`temperature_host`).
  - Control: watermark, target 45 ± 3 °C, so full speed above 48 and off below 42.
  - `shutdown_speed: 1.0`.
  - The `[temperature_sensor BTT-PI]` stays, because MQTT and KlipperScreen use it.
  - The fan is a Noctua that doesn't start below about 97 % on the Octopus's switched output.
    That's expected: its electronics reset during each "off" pulse. Watermark control uses
    only 0 % or 100 %, so `max_speed` stays 1.0.
- **Old logs (fan never on):** typical 47 °C, p95 52.7 °C, peak 57.6 °C. Not dangerous, but
  the fan should do its job.
- **Still to do on the printer:** P7 in [printer-todo.md](printer-todo.md).
- **Where:** `[fan_generic btt_pi_fan]` (L502)
- **Problem:** no macro calls `SET_FAN_SPEED FAN=btt_pi_fan`, so the Pi has no cooling.
- **Fix:** change it to a `[temperature_fan btt_pi_fan]` driven by the host temperature, or a
  `[controller_fan]`. Check that the fan is really wired to PD14.

### F13 `[x]` Hotend fan on 33 kHz software PWM on the SB2209
- **Where:** `[heater_fan hotend_fan]` (L432–436), `cycle_time: 0.00003`
- **Correction (2026-12-09):** the first review overstated this.
  - The fan runs at the default `fan_speed` 1.0. At 0 % or 100 % Klipper holds the pin steady
    and doesn't switch it, so there was no timer load in practice. The old logs show no timer
    errors either.
  - The risk was only latent: it would appear if someone set a partial `fan_speed`.
  - So this is a cleanup, not a safety fix.
- **Done in config:** `cycle_time` removed, with a comment saying not to add it back.
- No test on the printer needed: the fan behaves exactly the same.

---

## Phase 2 — Firmware upgrade

### F20 `[x]` Flash order on the CAN bus
- The Octopus is the USB-to-CAN bridge.
- Flash the CAN nodes first (SB2209 `7556092734cd`, Cartographer `370298fe694f`) using Katapult,
  then flash the **Octopus last**. Flashing the bridge takes down the whole bus.
- Check that the UUIDs are unchanged afterwards with `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0`.

**Done 2026-12-09.** Klipper was stopped during flashing. Build settings are kept in this repo
in [`firmware/`](../firmware/README.md) (`sb2209.config`, `octopus.config`), together with the
rebuild and flash commands. The originals are on the Pi in `~/firmware-configs/`.

| Board | Firmware | Method | Notes |
|---|---|---|---|
| SB2209 (RP2040) | Klipper `v0.14.0-0-gc9559fa0` | Katapult over CAN: `flashtool.py -i can0 -u 7556092734cd -f out/klipper.bin` | 16 KiB offset (`0x10004000`), CAN gpio4/5, 1 Mbit, **startup pin `gpio26`** (copied from the old build) |
| Cartographer V3 (STM32F042) | `CartographerV3_6.1.0_CAN_1M_full_8kib_offset.bin` | Katapult over CAN with the file from `~/cartographer_firmware/firmware/v2-v3/survey/6.1.0/` | 8 KiB offset (`0x8002000`). Use **full**, not lite |
| Octopus (STM32F446) | Klipper `v0.14.0-0-gc9559fa0` | **No Katapult**: `flashtool.py -i can0 -u baa23c61db8e -r` sends it to the chip's DFU (`0483:df11`), then `make flash FLASH_DEVICE=0483:df11` | 32 KiB offset (`0x8008000`, BTT's bootloader kept), 12 MHz, USB-to-CAN bridge PA11/PA12, CAN PD0/PD1, 1 Mbit |

**Gotchas for next time:**
- **RP2040 menu:** there's no "Flash chip" option when a bootloader offset is set; that's
  expected. The CAN settings are now named `CONFIG_RPXXXX_*`.
- **Cartographer's `fw_update.sh`** refuses to run unless `[mcu cartographer]` is in the
  Klipper config or log. Flash manually with the file instead, as above.
- **Octopus DFU:**
  - `dfu-util` ends with `Error during download get_status` and `make` says "Failed to
    flash", **after** `File downloaded successfully`. The write is fine.
  - The board then doesn't re-enumerate. **Power-cycle the printer**, shutting the Pi down
    cleanly first because it shares the PSU, and the new firmware starts.
- After the power cycle the bridge moved from USB bus 6 to bus 8. That's harmless, because
  `can0` comes up through `allow-hotplug`.

### F21 `[~]` Cartographer plugin migration
- **Decision (user, 2026-12-09):** the new plugin `cartographer3d-plugin` with **firmware 6.1.0**
  (V3, CAN).
  - The old `cartographer-klipper` / `[scanner]` plugin is labelled "Legacy (superseded)" in
    Cartographer's docs, and it broke once already on a newer Klipper.
  - Klipper v0.14 / Python 3.13 support isn't stated in their docs, so P1 is the test.
- **Installed on the Pi:** `cartographer3d-plugin` 1.11.0 (pip, in `~/klippy-env`).
  Firmware 6.1.0 is flashed in F20 with `~/cartographer_firmware/fw_update.sh`.
- **Done in config:**
  - `[scanner]` → `[mcu cartographer]` (`canbus_uuid`) + `[cartographer]` (`mcu`, `x_offset: 0`,
    `y_offset: 21`, `verbose: no`).
  - Dropped `backlash_comp`, `calibration_method`, `sensor`, `sensor_alt` and `mesh_runs`:
    the new plugin doesn't have them.
  - Added `[temperature_sensor cartographer]`.
  - `[adxl345] cs_pin: cartographer:PA3`.
  - `[bed_mesh]`: Cartographer's recommended values (`speed: 300`, `horizontal_move_z: 3`,
    `mesh_pps: 0, 0`, `adaptive_margin: 10`). `probe_count` stays 30×30. `algorithm` removed
    (no interpolation).
  - `PRINT_START`: the nozzle pre-warms to 150 during bed heat. After QGL + `G28 Z`:
    `M109 S150`, then `CARTOGRAPHER_TOUCH_HOME`, then `BED_MESH_CALIBRATE`. That replaces the
    old `CARTOGRAPHER_TOUCH` after the mesh.
  - `SAVE_CONFIG`: removed `[scanner model default]` and `[scanner]`, as Cartographer's
    migration requires. This is the one deliberate exception to "don't edit that block".
    The old `[bed_mesh default]` profile is stale but harmless, because `PRINT_START` makes
    a new mesh.
  - `moonraker.conf`: `[update_manager cartographer]` (old repo) replaced with
    `cartographer_plugin` (type python, stable), `Cartographer Firmware` and `katapult`.
- **Still to do on the printer:** P1–P3 in [printer-todo.md](printer-todo.md) (plugin loads,
  scan calibration, touch calibration and z-offset).
- **Where:** `[scanner]` (L96–118), the `SAVE_CONFIG` blocks `[scanner model default]` and
  `[scanner]`, and `moonraker.conf` `[update_manager cartographer]` (`channel: dev`).
- **Problem:** the config uses the old `[scanner]` plugin. Newer Cartographer firmware goes with
  a new plugin that has a different config section and commands.
- **Fix:** follow the current Cartographer docs for the firmware version you flash. Expect to
  redo the scan model, the touch threshold and the z-offset.
- `PRINT_START` calls `CARTOGRAPHER_TOUCH`. Check that the command still exists, and update the
  `[adxl345] cs_pin: scanner:PA3` reference.

### F22 `[x]` Update channels
- **Where:** `moonraker.conf`. `[update_manager] channel: dev` put Klipper and Moonraker on
  the dev branch. Cartographer and tmc_autotune are also on `dev`.
- **Decision (user, 2026-12-09): `stable`.** It's done before the new card is set up, so the
  install starts on it.
- **Done in config:** the global `[update_manager]` channel is now `stable` (Klipper and
  Moonraker).
- **Not changed, on purpose:**
  - `[update_manager cartographer]` gets replaced when moving to the new plugin (F21); set
    its channel there.
  - `[update_manager klipper_tmc_autotune]` stays `dev`. It's meant to follow its `main`
    branch. Check at install time whether it publishes release tags; `stable` only works
    if it does.
- **If Happy Hare or Cartographer turns out to need a newer Klipper than `stable`**, revisit
  this for Klipper only.

---

## Phase 3 — Happy Hare + EMU + Blobifier + cutter + sensors

### F23 `[~]` Extruder settings for the MMU
- **Where:** `[tmc2209 extruder]` L379 and `[extruder]`
- `stealthchop_threshold: 999999` puts the extruder in stealthChop. Set it to `0`
  (spreadCycle) for torque during loads, gear sync and tip handling.
  - **Done early, 2026-12-20:** set to `0`. Brought forward because a 9 h PETG print stopped
    extruding at 8:30 h. A new nozzle didn't fix it (it had failed the same way before the
    swap). The extruder motor was very hot, the spool was nearly empty (more drag), and the
    filament had a small V-shaped groove at the gears: the motor skipped and the gears
    slipped. The gears themselves are fine. Test on the printer: [P10](printer-todo.md).
  - `run_current` stays at 0.55. Don't raise it: the motor is already very hot.
- Add `max_extrude_only_distance` (about 200) and `max_extrude_cross_section` (about 5). The
  default of 50 mm makes Happy Hare's long extruder-only moves fail.
  - **Happy Hare v4 sets these itself** (2026-12-27 dry run): `mmu/base/mmu_macro_vars.cfg` has an
    `[extruder]` override with `max_extrude_only_distance: 200` and
    `max_extrude_cross_section: 50`. Don't set them in `printer.cfg` too.
- `microsteps: 16` is acceptable. Recheck `rotation_distance` after the gear changes, if any.

### F24 `[~]` Remove macros that Happy Hare replaces or wraps
- **Done on `feat/happy-hare` (2026-12-27):** removed the local `PAUSE`, `RESUME`, `CANCEL_PRINT`
  and `_TOOLHEAD_PARK_PAUSE_CANCEL` from `printer.cfg`. Happy Hare's
  `mmu/optional/client_macros.cfg` provides all three. Their LED calls moved to `_LED_PAUSE`,
  `_LED_RESUME` and `_LED_CANCEL` in `leds.cfg`, called through Happy Hare's hooks
  (`user_pause_extension`, `user_resume_extension`, `user_cancel_extension` in `_MMU_CLIENT_VARS`,
  set in its menu under Macro variables > Client macros).
  - The old `PAUSE` parked at X/Y max − 5 with a 2 mm lift and a 1 mm retract. Happy Hare's park
    comes from `_MMU_SEQUENCE_VARS`: check it after the install.
  - **Still open:** `Load_FILAMENT`/`Unload_FILAMENT` (kept until the MMU loads reliably) and the
    Spoolman macros (Happy Hare's `push` mode sets the active spool itself).
- Local `PAUSE`, `RESUME`, `CANCEL_PRINT` and `_TOOLHEAD_PARK_PAUSE_CANCEL` (L585–748) are old
  copies that override `mainsail.cfg`. Delete them and customise through `_CLIENT_VARIABLE`.
- Remove `Load_FILAMENT` / `Unload_FILAMENT` (L750–796). `MMU_LOAD`, `MMU_UNLOAD` and
  `MMU_EJECT` take their place.
- `SET_ACTIVE_SPOOL` / `CLEAR_ACTIVE_SPOOL` (L29–46): Happy Hare manages the Spoolman spool per
  gate. Decide whether to keep these.

### F25 `[ ]` `PRINT_START` / `PRINT_END` integration
- **Start:** add `MMU_START_SETUP`, `MMU_START_CHECK` and `MMU_START_LOAD_INITIAL_TOOL`, and pass
  `INITIAL_TOOL` and `REFERENCED_TOOLS` from the slicer (OrcaSlicer start gcode).
- **End:** add `MMU_END`, and drop the fixed `E-10` retract. Keep the F11 fix.
- Decide where the purge goes: the Blobifier, or the current prime line at Y4.

### F26 `[ ]` Physical layout at the back of the bed
- `NOZZLE_CLEAN` (`cleaner.cfg`) wipes X80→140 at Y350, Z3.
- Map out where the Blobifier, its brush, the cutter's cut position and the existing brush sit.
  Check none of them collide.
- The Blobifier brush may replace `NOZZLE_CLEAN`.
- **Happy Hare's Blobifier values (defaults in the first install, 2026-12-27), to measure:**
  everything is measured from the back, at `Y = 350 − offset`.
  - Tray: `purge_x` 10, `y_offset` 0, `tray_top` 0.7 (Z).
  - Brush: `brush_start` 67 + `brush_width` 35, so X67–102, `brush_y_offset` 0, `brush_top` 6.
  - `toolhead_x`/`toolhead_y` 70/50: the toolhead's size next to the nozzle. If the print lies
    inside that area, the macro won't drop down to the tray or brush.
  - **Physical layout (user, 2026-12-27):** the Blobifier is at the back left. The brush
    `NOZZLE_CLEAN` uses isn't the Blobifier's, and the parts don't collide. The defaults overlap
    on paper (Blobifier brush X67–102 vs `NOZZLE_CLEAN` X80–140, both at Y350) only because
    they're defaults. Measure both brushes on the printer and correct the numbers.
  - Servo angles (out 0 / in 180) and the shaker position (Z 2): check in the servo test.

### F27 `[ ]` Toolhead sensors, cutter, Blobifier config
- These go in Happy Hare's `mmu_hardware.cfg` and `mmu_parameters.cfg`, plus the Blobifier
  macros. Needs the pins from F01.
- Also check how much load is left on the SB2209 (see F13).
- **Cutter (when fitted):** the first install (2026-12-27) has no toolhead cutter and uses tip
  forming (`_MMU_FORM_TIP`). Then:
  1. Run `./install.sh -i` on the real install. Turn on **Have toolhead cutter**, and set the
     method to **cut tip** (`_MMU_CUT_TIP`).
  2. Fill in the cut position (the X/Y where the lever meets its pin) and the blade and retract
     lengths, all measured on the printer (F26).
  3. Until then, tip forming may need tuning with `MMU_TEST_FORM_TIP`, especially for PETG.
     OrcaSlicer's multi-material ramming and cooling moves stay off, because Happy Hare forms the
     tip (F25).
- **Blobifier: enabled in the first install (2026-12-27).** It's installed and wired, but not tested
  yet. Servo `PB6`, bucket switch `^PB7` (Octopus BLTouch header, F01). Purge method Blobifier,
  with Happy Hare controlling the in-print purge. Configuring it moves nothing: "servo initial angle
  at startup" is off, so not even the servo moves at startup. The toolhead goes to the Blobifier
  only on a tool change.
  **Before the first tool change:**
  1. Jog the nozzle to the purge point and the brush, and note X/Y/Z. Check the path clears
     `NOZZLE_CLEAN`'s brush (X80–140, Y350) and, later, the cutter's pin (F26). Put the values in
     Happy Hare's Blobifier variables.
  2. Test the servo (tray up and down) and the bucket switch (`open`/`triggered`) without moving
     the toolhead.
  3. First purge by hand, slowly, Z raised, with a hand on the emergency stop.

---

## Phase 4 — Calibration after hardware changes

### F30 `[ ]` Input shaper
- Redo it. The HULA feet change how the frame couples to the table, and the cutter and
  sensors change toolhead mass.
- The current Y result, `zv @ 42.6 Hz`, is low for a 350 V2.4, so check belt tension first.
- Run `SHAPER_CALIBRATE` with the Cartographer ADXL, then `SAVE_CONFIG`. Do it **after** the
  toolhead hardware is final.
- Then retune `max_accel` (currently 5000).

### F31 `[ ]` Shelly 1PM Gen4 `medea`: power off after the current print — design decided
**Context (from the user):**
- The Shelly is `medea.olympus.home.arpa`. Today it's at `.46`; plan 26 moves it to
  `192.168.1.6` (static), and DNS follows. **The printer uses only the name**, so if DNS and the
  device disagree, the call fails and the run aborts safely. The printer resolves local DNS. The
  Shelly has no password (plan 26 A9), LAN only.
- No MQTT broker. HA polls Moonraker every 10 s, so nothing goes in `moonraker.conf` `[mqtt]`.
  If a broker is added later, it runs on argus, with Moonraker as a client.
- Power use is already monitored in Home Assistant.
- The BTT Pi runs on the printer's PSU. Powering back on is done from Home Assistant.
- There are physical switches before and after the Shelly.
- **No manual power-off macro is wanted.** The user wants an opt-in "power off when the current
  print is done", which moves from an HA automation to the printer itself.
- The HA side is in homelab plan 26 (`olympus/docs/plans/olympus-plan-26.md`, read-only from
  here). These user decisions from that plan apply here:
  - **A3:** after a power cut the printer stays off.
  - **A5:** no power-off after a cancelled print or an error.
  - **A7:** if the Pi doesn't go down, cut anyway.

**Design (printer side):**
1. **Arm/disarm:** macro `POWER_OFF_AFTER_PRINT ENABLE=1|0`. Not persisted, on purpose: a Klipper
   restart resets everything to `idle`/`false`, so it's never left armed by accident.
   - ENABLE=1 with no print running is allowed. It applies to the next print that completes.
   - ENABLE=0 before the print ends → `idle`. ENABLE=0 during cooling → `aborted`/`disarmed`.

   **Interface contract with HA (plan 26). Don't change it without updating the plan.**
   The variables live on `gcode_macro _POWER_OFF_AFTER_PRINT`. Moonraker returns their names in
   lowercase.

   | Variable | Values |
   |---|---|
   | `armed` | bool. True from ENABLE=1 until the run ends (aborted or powered off) or ENABLE=0. Stays true during `cooling` and `shutting_down` |
   | `state` | `idle` (default, after a restart, or disarmed before the end) · `armed` · `cooling` · `shutting_down` · `aborted`. Each state persists until the next change |
   | `reason` | Only set with `aborted`, otherwise empty: `disarmed` · `new_print` · `timeout` · `shelly_failed` |
   | `message` | Human-readable detail, e.g. "Extruder 62 °C, bed 45 °C after 60 min" |

   There's no timestamp, because Klipper macros have no wall clock; HA uses `last_changed`.
   HA doesn't notify on a jump to `idle`.
2. **Trigger:** the last line of `PRINT_END` calls `_POWER_OFF_AFTER_PRINT_START`. It does
   nothing unless armed.
   - `CANCEL_PRINT` and errors never run `PRINT_END`, so A5 holds with no extra logic.
   - A Klipper error/shutdown stops all macros. The `FIRMWARE_RESTART` afterwards disarms.
   - It schedules a `delayed_gcode` rather than blocking. This lets the job reach `complete`,
     and keeps the console usable.
3. **Cooldown:** a `delayed_gcode` that checks every 30 s and re-schedules itself. It never
   uses `TEMPERATURE_WAIT`, so it can be stopped.
   - On the first run: `TURN_OFF_HEATERS`, `M106 S255`, `SET_FAN_SPEED FAN=exhaust_fan SPEED=1`.
     `hotend_fan` runs by itself above 50 °C.
   - Each run: if disarmed, abort with `reason=disarmed`. If a new print is
     `printing`/`paused`, abort with `reason=new_print`. Either way, leave the fans as they are.
   - Go on when extruder ≤ 50 °C **and** bed ≤ 40 °C.
   - Give up after 60 min: `aborted`/`timeout`, power stays on.
4. **Power off:**
   - Set `state=shutting_down`, then **wait 20 s** (`delayed_gcode`) before doing anything else.
     HA polls every 10 s, and Moonraker stops answering a few seconds after the shutdown call,
     so without the pause HA could miss this state. A disarm during these 20 s still aborts
     (`disarmed`).
   - `RUN_SHELL_COMMAND CMD=power_off` → `scripts/power_off.sh`, which first calls
     `http://medea.olympus.home.arpa/rpc/Switch.Set?id=0&on=true&toggle_after=90`.
   - **The response must contain `"was_on":true`.** Otherwise exit non-zero, set
     `aborted`/`shelly_failed`, and do NOT shut down.
   - Then, detached, `POST http://127.0.0.1:7125/machine/shutdown`.
   - The Shelly cuts power 90 s after being armed, whatever the Pi does (A7). That's about
     110 s after `shutting_down` appears; HA's "still on after 3 min" check relies on this.
   - Measure the Pi's halt time once and adjust `toggle_after` if needed. If you do, tell plan 26,
     because its 3 min check depends on it.
   - Plan 26 note (a): HA must send no command to the Shelly between `shutting_down` and the
     power cut. A new `Switch.Set` would probably replace the 90 s timer.
5. **Happy Hare:** the hook goes after `MMU_END` in `PRINT_END` (F25).

**Do not** add a Moonraker `[power]` device for the Shelly. Its "off" is immediate and would
hard-cut the Pi.

**Before implementing:**
- [x] From the Pi (2026-12-09):
  - `getent hosts medea.olympus.home.arpa` gives `192.168.1.6`.
  - `Switch.GetStatus?id=0` answers with `"output":true`, about 8.5 W and 236 V.
  - Read-only checks only. Do **not** test `toggle_after` while the printer is in use.
  - A first run of the same `curl` from the Mac, a few minutes earlier, showed `"output":false`
    and 0 W, presumably while the printer was switched off (to confirm). The relay's `switch_on` counter went from 2 to 3
    between the two runs.
- [x] Password question settled: the Shelly has **no** password (plan 26 A9, `auth_en: false`),
  so the script needs no credentials.
- [x] Measure the Pi's halt time (2026-12-09): about **5 s**. **Since 2026-12-27** the
  shutdown autocommit (F03) runs first, capped at 40 s, so the halt can take up to about 45 s.
  Still inside `toggle_after: 90`, so plan 26's timings hold; re-measure in P12. `toggle_after` stays at **90 s**
  on purpose, as a safety margin (user's decision), so plan 26's 3 min check is unchanged.
- [x] `gcode_shell_command` installed on the new card (via KIAUH).
- [x] Check that Mainsail's host "Shutdown" works, which proves Moonraker has shutdown
  permission (polkit). Done 2026-12-09: the 5 s halt test used Mainsail's Shutdown button.

**2026-12-09, hard power cut:** HA's guarded switch (`switch.office_voron_power_guarded`) cut the
Shelly with the Pi still running. The card came through clean: no ext4 errors or orphan
recovery in `dmesg`; root mounted read-only, then read-write; initramfs ran the fsck. The
Moonraker job history (244 jobs) hasn't been rechecked.

**Safe manual off from HA (plan 26, approved by the user):** HA first POSTs
`/machine/shutdown` to Moonraker, and only if that succeeds arms the Shelly with
`Switch.Set on=true toggle_after=90`. Nothing changes on the printer. It needs:
- the polkit permission above;
- Moonraker accepting the call from argus (192.168.1.39). This is covered by `192.168.0.0/16` in
  `[authorization] trusted_clients`, so don't narrow that range without updating plan 26.
- Live since homelab PR 532. First real run (2026-12-09): the Pi shut down, and the Shelly cut
  power about 90 s later.
- `Shelly.Reboot` doesn't drop the relay, so a Shelly software reboot never cuts the printer.

The F31 build itself is not approved yet.

### F32 `[ ]` Re-tune after the upgrade
- PID for the extruder and the bed, Cartographer model and touch, pressure advance, extruder
  `rotation_distance`, QGL, and the z-offset (`PRINT_START` hard-codes `SET_GCODE_OFFSET Z=0.05`).
- **2026-12-09:** PIDs, the scan model and the touch model are done (P2–P5). The first layer is
  good with the hard-coded `Z=0.05`, so it stays for now.
  - The plugin saved its touch model with `z_offset = -0.05`, so the two roughly cancel out.
  - If the offset is ever retuned, do it in one place: the touch model's `z_offset` via
    `Z_OFFSET_APPLY_PROBE`, and drop the `PRINT_START` line. Changing both would double-count.
  - Pressure advance, `rotation_distance` and the rest are still open.

---

## Phase 5 — Housekeeping

### F40 `[ ]` Chamber sensor pin
- `[temperature_sensor chamber]` L48–53 still has the vendor comment "Example pin; use your
  actual pin". PF4 is T0 on the Octopus. Confirm it reads sensibly and fix the comment.

### F41 `[ ]` Timelapse half-enabled
- `[include timelapse.cfg]` is active while `[timelapse]` is commented out in `moonraker.conf`.
  If the slicer sends `TIMELAPSE_TAKE_FRAME`, it will error. Enable both or disable both.

### F42 `[~]` Stale files in the repo
- **Done 2026-12-27:** removed from the repo; they're still in the git history (last in
  `6192f85`) if anything is ever needed from them:
  - `[Cartographer]350 Model VORON 2.4 AUG.cfg`: the vendor config with old UUIDs.
  - `input_shaper.cfg`: a USB ADXL with `cs_pin: btt_adxl345:None`. Input shaping uses the
    Cartographer's ADXL (F30).
  - `printer-20251227_161355.cfg`, `printer-20260101_184947.cfg`: `SAVE_CONFIG` backups.
  - `gcodes-20261016-115616.zip` (12.7 MB), `logs-20251229-180509.zip`,
    `config-20260102-005948.zip`, `config-20261124-122347.zip`.
  - `.moonraker.conf.bkp`: untracked. Moonraker rewrites it on every start, so the Pi's clone
    always showed it as modified and `git pull` refused until it was restored (seen 2026-12-09).
- `.gitignore` now covers `printer-YYYYMMDD_HHMMSS.cfg` (Klipper's `SAVE_CONFIG` backups),
  `.moonraker.conf.bkp` and `*.zip`, so `autocommit.sh`'s `git add .` can't add them back.
- **Moonraker API key (decision, user, 2026-12-27): not rotated.** `moonraker-sql.db` holds it
  (`authorized_users`, `_API_KEY_USER_`), so it's in this public repo's history. The printer
  isn't reachable from untrusted networks or the internet, and `trusted_clients` already lets
  the LAN in without a key. Revisit if remote access is ever added.
- **Still open:**
  - `moonraker-sql.db` (about 720 KB): **kept in git as is (user, 2026-12-27).** The rewritten
    `autocommit.sh` only commits it when its contents change. Noise review: F03, crontab item.
  - **Installers edit `moonraker.conf` on the Pi:** e.g. `led_effect` appended its update entry.
    Add update entries in the repo, and on the Pi `git restore` the installer's edit before
    pulling.

### F43 `[~]` LED status macros unused
- **Was:** the `STATUS_*` macros from `stealthburner_leds.cfg` were never called, so the LEDs
  stayed magenta.
- **Done in config (branch `feat/leds`, 2026-12-09):**
  - Replaced `stealthburner_leds.cfg` with `leds.cfg`, based on `klipper-led_effect`.
  - Three categories, with the colours decided by the user:
    - **Error:** blinking orange logo (fast), red nozzle.
    - **Warning:** blinking yellow logo (slow), or steady yellow when the power-off gives up.
      Plus a hot-nozzle overlay while idle.
    - **Normal:** logo by phase, nozzle as a work light or breathing while busy.
  - Hooked into `PRINT_START`, `PRINT_END`, `PAUSE`/`RESUME`, `CANCEL_PRINT`, the idle timeout
    and Klipper startup. Happy Hare (`mmu`, errors) and F31 (`cooling`, `shutting_down`,
    `poweroff_aborted`, error) call the same macros later.
  - Written for today's 3 RGBW LEDs. The BARF swap (10 LEDs) is a search-and-replace,
    described in `docs/LEDS.md`.
- **Docs:** [LEDS.md](LEDS.md), with animated swatches generated from `leds.cfg`.
- **Still to do on the printer:** install `led_effect` and test, P9 in
  [printer-todo.md](printer-todo.md).

### F44 `[ ]` Misleading comments / leftovers
- `[quad_gantry_level] speed: 500` says "mm/min", but the unit is mm/s, and it's capped at
  `max_velocity` 300.
- Homing speed comments say "maximum 100" while the values are 200.
- `[temperature_sensor EBB_NTC]` is commented "(commented out)" but it's active.
- `KlipperScreen.conf` still has `power_devices: example1, example2，example3`. Its
  `titlebar_items` `MCU`/`Pi` don't match the sensor names `BTT-MCU`/`BTT-PI`. Revisit this
  if F31 adds a power device.

### F45 `[ ]` Bed mesh every print, full bed
- `PRINT_START` runs a full 30×30 `BED_MESH_CALIBRATE`. Consider `ADAPTIVE=1`.
- `print_area_bed_mesh.cfg` is symlinked but not included. Pick one approach.
