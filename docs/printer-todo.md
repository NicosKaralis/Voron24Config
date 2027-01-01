# To do on the printer

Things that can only be done on the running printer, once the new SD card is configured.
They're in order of relevance: do them top to bottom.
Each one links to the finding it closes in [findings.md](findings.md).

Status: `[ ]` open · `[x]` done. Note the date and the result next to each one.

---

### P1 `[x]` Klipper starts with the new Cartographer plugin
- **Done 2026-12-09:**
  - Klipper `ready` on first start.
  - `mcu` and `EBBCan` on `v0.14.0-0-gc9559fa0`; `cartographer` on `CARTOGRAPHER V3 6.1.0`.
  - No config errors and no Moonraker warnings.
- **Why:** F21 moved to `cartographer3d-plugin` 1.11.0 and firmware 6.1.0. Nothing in their
  docs names Klipper v0.14 / Python 3.13, so this is the real compatibility test.
- **How:** after flashing (F20) and loading the repo's config, restart Klipper.
  - Mainsail must show no errors.
  - `mcu cartographer` must be connected.
  - `temperature_sensor cartographer` must show a temperature.
- **If the plugin fails to load:** check its GitHub issues for Klipper v0.14, or pin an
  older plugin version. Don't go back to the legacy plugin.
- **Closes:** part of F21.

### P2 `[x]` Cartographer scan calibration
- **Done 2026-12-09:**
  - The scan model `default` was saved with `SAVE_CONFIG`.
  - `G28` homes Z at (175, 175), and `M114` shows Z=10 after the z-hop.
  - `G28` also prints "probe at 175,175 is z=495.99". That's the Z position Klipper assumes
    before Z has homed, not a real measurement.
- **Why:** the old scan model was removed with the old plugin. Without a new one, `G28`, QGL
  and bed mesh can't work.
- **How:**
  1. `BED_MESH_CLEAR`, so the stale mesh from the old probe can't affect the calibration.
     `PRINT_START` makes a new mesh on every print.
  2. `G28 X Y`
  3. `CARTOGRAPHER_SCAN_CALIBRATE`. It moves to the mesh's zero reference (175, 175).
  4. `TESTZ Z=-0.01`, repeated until the nozzle is about 0.1 mm off the bed (paper drag).
     `ABORT` cancels.
  5. `ACCEPT`, then `SAVE_CONFIG`.
- **Then:** check that `G28` works.
- **Closes:** part of F21.

### P3 `[x]` Cartographer touch calibration and z-offset
- **2026-12-09:**
  - QGL converged from a 4.97 mm range (gantry sagged while powered off) to 0.0035 mm.
  - `CARTOGRAPHER_TOUCH_CALIBRATE` at 150 °C gave threshold 1997 and speed 2. Its check passed:
    a 0.0075 mm range and standard deviation 0.003 mm over 10 touches.
  - Saved with `SAVE_CONFIG`. `CARTOGRAPHER_TOUCH_HOME` works: at `G1 Z0.1` the paper drags
    very lightly.
  - First-layer test print: the hard-coded `SET_GCODE_OFFSET Z=0.05` in `PRINT_START` gives a
    good first layer. Kept as is; no `Z_OFFSET_APPLY_PROBE` (it would count the 0.05 twice).
- **2026-12-19, after the nozzle swap** (clogged nozzle replaced with a brass 0.4):
  - `PRINT_START` failed at `CARTOGRAPHER_TOUCH_HOME`: "Unable to find 3 samples within
    0.010mm in a window of 5 after 10 touches".
  - `CARTOGRAPHER_TOUCH_CALIBRATE` again: threshold 1997 → **2858**, speed 2.0 unchanged.
    Saved with `SAVE_CONFIG` (commit `ef7fccd`). Later prints touch-homed fine.
  - **After any nozzle change:** clean the tip, check the probe is 2.6–3 mm above it, and be
    ready to run the touch calibration again.
- **Why:** `PRINT_START` now uses `CARTOGRAPHER_TOUCH_HOME` for the real Z0.
- **Before:** the nozzle must be clean, and the probe must sit **2.6 to 3 mm above the nozzle**.
  Cartographer warns that a misconfigured touch can damage the printer.
- **How:**
  1. `G28`, then `QUAD_GANTRY_LEVEL`. Touch needs a level gantry.
  2. `M109 S150`.
  3. `CARTOGRAPHER_TOUCH_CALIBRATE`, then `SAVE_CONFIG`. If it fails, retry with `START=` or
     `MAX=` as their docs describe.
- **Then:**
  1. Do a first layer test and adjust with
     `SET_GCODE_OFFSET Z_ADJUST=±0.01 MOVE=1`.
  2. `Z_OFFSET_APPLY_PROBE`, then `SAVE_CONFIG`.
  3. Revisit the hard-coded `SET_GCODE_OFFSET Z=0.05` in `PRINT_START` (F32).
- **Closes:** F21.

### P4 `[x]` PID tune the hotend
- **2026-12-09:** at 250 °C, Kp=15.485, Ki=1.187, Kd=50.518, saved. The old values were
  25.236 / 1.790 / 88.954. First-layer test print: no heater errors.
- **Why:** F10 put the hotend's thermal runaway protection back to Klipper's defaults. A good
  PID tune keeps it from tripping falsely.
- **How:** `PID_CALIBRATE HEATER=extruder TARGET=250`, then `SAVE_CONFIG`.
- **Then:** do a real print and confirm there are no "not heating at expected rate" or
  "heater extruder not heating" errors.
  - If it trips, find the cause (PT100 wiring, part fan on the block, missing sock). Don't
    loosen `verify_heater`.
- **Closes:** F10.

### P5 `[x]` PID tune the bed
- **Done 2026-12-09:** at 100 °C, Kp=43.014, Ki=1.874, Kd=246.793, saved. The old values were
  56.735 / 1.793 / 448.912. The Shelly showed the heater cycling between about 715 W and 15 W
  while tuning.
- **Why:** the old tune is from the previous install. Re-tune as part of re-running all
  calibrations.
- **How:** `PID_CALIBRATE HEATER=heater_bed TARGET=100`, then `SAVE_CONFIG`. Use the bed
  temperature you print most often at (ASA ≈ 100–110).
- **Closes:** part of F32.

### P6 `[x]` `PRINT_END` at the edge of the build volume
- **Done 2026-12-09:** at the edge (X345 Y345 Z338), `PRINT_END` doesn't lift because Z is
  already near the top. From Z20 it does lift. No errors, so it behaves as intended.
- **Why:** F11 rewrote `PRINT_END` so it can't fail near the axis limits and leave the heaters on.
- **How:**
  1. `G28`, `M104 S200`, then wait.
  2. `G90`, then `G1 X345 Y345 Z338 F6000`.
  3. Run `PRINT_END`.
     - Expected: the heaters turn off straight away, there's no "Move out of range" error,
       Z stops at 340 and it parks at rear centre.
  4. Repeat from a normal position (e.g. `G1 X175 Y175 Z20`).
- **Closes:** F11.

### P7 `[~]` BTT Pi fan runs
- **2026-12-09:** `btt_pi_fan` shows in Mainsail with a temperature. It spins with TARGET=30,
  and at 45 it switches on and off by itself (watermark control). During the first-layer test
  print the Pi peaked at 46.8 °C. **Left:** the Noctua pin count (step 5).
- **Why:** F12 changed the Pi fan from a fan nobody switched on to one that follows the Pi's
  temperature.
- **How:**
  1. After the restart, check that Mainsail shows `btt_pi_fan` with a temperature.
  2. `SET_TEMPERATURE_FAN_TARGET TEMPERATURE_FAN=btt_pi_fan TARGET=30`. The fan must spin.
     If it doesn't, check it's really on FAN4 (PD14) and the FAN4 voltage jumper.
  3. `SET_TEMPERATURE_FAN_TARGET TEMPERATURE_FAN=btt_pi_fan TARGET=45` to go back to normal.
     A restart also resets it.
  4. During a print, check the Pi stays at roughly 48 °C or below.
  5. Next time the case is open: is the Noctua a 4-pin (PWM) fan? Only 2 wires are used
     today. If it is, real speed control is possible later; no config change until then.
- **Closes:** F12.

### P8 `[~]` Vibrations / input shaper
- **2026-12-09, first run (hardware not final yet):**
  - Belts were about 200 Hz, loosened to about 120 Hz with A and B equal (phone app).
  - `MEASURE_AXES_NOISE`: 63 (x), 113 (y), 100 (z).
  - X: `mzv` at 56.8 Hz, max_accel up to 9500. Before: `mzv` at 61.6.
  - Y: `mzv` at 41.6 Hz, max_accel up to 5100. Before: `zv` at 42.6.
  - `max_accel: 5000` stays: Y allows 5100.
  - Y stays around 41–42 Hz even with the new feet and belt tension. That's typical for a
    350 2.4 (the Y axis moves the whole gantry).
  - Graphs, drawn on the Mac with Klipper's scripts (the Pi's klippy-env has no matplotlib):
    - X: one clean peak at about 55 Hz.
    - Y: one clean peak at about 40 Hz.
    - Neither has a second strong peak.
  - Belt check (`TEST_RESONANCES AXIS=1,1` and `AXIS=1,-1`, `OUTPUT=raw_data`, compared with
    `graph_accelerometer.py`):
    - The A and B curves have their peaks at the same frequencies (about 41, 56 and 90 Hz).
    - Only the heights differ a little.
    - So the belts are matched.
  - **Left:** redo it once the cutter and sensors are fitted.
- **Why:**
  - The HULA feet change how the frame sits on the table.
  - The old Y result (`zv @ 42.6 Hz`) was low for a 350.
- **How:**
  1. Check belt tension first.
  2. `SHAPER_CALIBRATE` using the Cartographer's ADXL345, then `SAVE_CONFIG`.
  3. Retune `max_accel` from the recommended values.
- **When:** after the toolhead hardware is final (cutter, sensors), or it has to be done twice.
- **Closes:** F30.

### P9 `[~]` Toolhead LEDs (`feat/leds`)
- **2026-12-09:**
  - `led_effect` installed. Klipper starts with `leds.cfg`, so the single-LED syntax
    `sb_leds (1)` works.
  - All states tested by hand from the console: "looks good".
  - Hot-nozzle overlay works: it starts breathing orange above 50 °C and stays until the
    hotend is back below 50 °C.
  - First-layer test print: the sequence looked right; the logo was probably blue while printing
    (not watched closely).
  - **Left:** confirm the blue `printing` logo shows through the red face on the next print, and
    check the CAN counters with the animations running.
- **Why:** F43 replaced the unused Stealthburner macros with `leds.cfg` (led_effect states).
- **Install first** (the README's commands):
  ```bash
  cd ~ && git clone https://github.com/julianschill/klipper-led_effect.git
  cd klipper-led_effect && ./install-led_effect.sh
  ```
- **How:**
  1. After a restart: the logo is white with the nozzle off for 10 s, then the nozzle goes to
     white 10% (`ready`).
  2. Try each state from the console and compare with [LEDS.md](LEDS.md):
     - `LED_STATE STATE=heating`, `homing`, `leveling`, `probing`, `printing`, `mmu`,
       `finished`, `off`, `ready`
     - `LED_WARNING STATE=paused`, `cooling`, `shutting_down`, `poweroff_aborted`, then `none`
     - `LED_ERROR`, then `LED_ERROR CLEAR=1`
  3. **Check the error and warning blinks can be told apart** through the red logo face. If
     not, adjust the colours.
  4. Hot overlay: `M104 S100`. Within ~5 s the nozzle breathes orange. `M104 S0`, and once
     below 50 °C it goes back to white 10%.
  5. During a real print, watch the sequence in LEDS.md. Check the CAN error counters stay at 0
     with the animations running (F04).
- **Closes:** F43.


### P10 `[~]` Extruder in spreadCycle: long print without skipping
- **2026-12-20:** after the restart, `DUMP_TMC STEPPER=extruder` shows `GCONF` with
  `en_spreadcycle=1`. `GSTAT` is 0, and `DRV_STATUS` shows no over-temperature flags.
  `irun=17` (0.55 A).
- **2026-12-20, extrusion test by hand** (new full spool, 250 °C, 50 mm each): 12, 15 and
  18 mm³/s (`F300`, `F375`, `F450`), no clicking on any. **Left:** steps 2–4, the long print.
- **2026-12-20, 3 h PETG print** (`back-plate_PETG_2h56m`, doors open, full spool):
  - 1 h: motor warm, touchable, no clicking.
  - 3 h is shorter than the 8:30 h failure and doesn't recreate the end-of-spool drag. Still to
    do: a print of 6 h or more.
- **2026-12-21/22:** `front-plate` (4 h 43 min) and `shelf` again (9 h 53 min, the print that
  failed at 8:30 h) both finished.
- **2026-12-22, new failure:** `psu-holder_PETG_7h12m` stopped extruding after 2–3 layers
  (cancelled at 2 h 13 min). Small dent in the filament at the gears, then grinding. No Klipper
  error. **Not a heat failure** (klippy.log, average while printing):

  | Print | Chamber | SB2209 board |
  |---|---|---|
  | 12-20, shelf failed at 8:30 h | 42.5 °C (max 46.9) | 71.9 °C (max 81.5) |
  | 12-21, shelf + front plate OK | 37.4 °C | 63.0 °C |
  | 12-22, psu-holder failed | 37.1 °C | 62.4 °C |

  - Cause still open. Also seen: plastic building up inside the silicone sock.
  - **2026-12-23:** cleaned the nozzle and block with the brass brush. Hand test at 250 °C
    (`G1 E50 F300`, 12 mm³/s): flowed normally, straight down, so the hotend wasn't blocked
    afterwards. Filament not unloaded, so the tip wasn't inspected. A small print worked; the
    psu-holder is being reprinted.
- **2026-12-23, psu-holder reprint failed at 6 h 35 min** (of 7 h 12 min):
  - The big solid first layers were fine. It failed later, on thin rib-like layers: lots of
    short moves and retractions.
  - No clicking and no odd noises, so the motor didn't skip. The gears made a very small nick
    and stopped pulling.
  - The user pushed the filament by hand from the spool side, and it fed again without an
    unload/load. So the hotend was clear, and the resistance was **upstream** (spool to
    extruder), with the gears' grip not enough to overcome it.
- **2026-12-28:** the old red PTFE tube (spool/EMU to toolhead) was visibly kinked in several
  places and was replaced by a new 4 × 2.5 mm tube (the EMU BOM spec). **It wasn't the cause:**
  the next prints (idler axles, PETG, through the bypass) still under-extruded, with the full path
  and with a single tube straight to the toolhead (PSF out). They printed fine while the user spun
  the spool by hand ahead of the extruder, so the resistance was still upstream.
  - No heat build-up in klippy.log (chamber about 37 °C, board about 61 °C, hotend 250 ± 2 °C).
- **2026-12-28, cause found:** the push-fit fitting at the extruder's filament entry was a
  different one, **without teeth**, so it didn't hold the tube. Replaced; the next axle printed
  correctly. **Left:** one more axle through the full bypass path (external → combiner → PSF →
  toolhead), then a long print to close this.
  - If it comes back: fewer retractions in Orca (`retraction_minimum_travel` is 1 mm,
    `reduce_crossing_wall` off), and check the Clockwork 2's tension.
- **Why:** F23 switched the extruder from stealthChop to spreadCycle early, after a 9 h PETG
  print stopped extruding at 8:30 h (very hot motor, nearly empty spool, V-shaped groove in
  the filament at the gears).
- **How:**
  1. Restart Klipper. `DUMP_TMC STEPPER=extruder`: `en_spreadcycle` must be 1 in `GCONF`.
  2. Print something long in PETG, doors open, from a spool with plenty left.
  3. Partway through, and at the end, touch the extruder motor. Note whether it's still too hot
     to keep a finger on.
  4. Listen for clicking from the extruder, and check the filament at the gears afterwards for
     grooves.
- **If it still skips:** look at the heatbreak (heat creep), how far the hotend fan pulls, and
  motor cooling. Don't raise `run_current` before measuring how hot the motor gets.
- **Closes:** part of F23.

### P11 `[ ]` `PRINT_START` wipes the nozzle before touch
- **Why:** after the 2026-12-19 nozzle swap, touch failed with "Unable to find 3 samples within
  0.010mm" (see P3). PETG residue on the tip is a likely cause. `PRINT_START` only wiped after
  touch, so it now also wipes before it.
- **What it does now**, after QGL and `G28 Z`:
  1. Heats to 200 °C (or the print temperature, if lower) and wipes on the brush.
  2. Sets 150 °C with the part fan at full speed, waits until the nozzle is ≤ 152 °C, then
     turns the fan off and settles at 150.
  3. Wipes again, then `CARTOGRAPHER_TOUCH_HOME`.
- **How:** start a normal PETG print right after another one, so there's residue on the tip.
  - Watch for: "Cleaning nozzle" on the display, two wipe runs at the brush, and the cool-down
    to 150 before touch.
  - Touch must pass first time, with no "Unable to find 3 samples" error.
  - Note how much time it adds to the print start (expected about 1–2 min).
- **If touch still fails:** check the tip by eye after the second wipe. If it's still dirty,
  raise the wipe temperature (`clean_temp` in `PRINT_START`).
- **2026-12-20, first run:** `NOZZLE_CLEAN` ran 3 times, as expected (2 before touch, 1 after
  the mesh). Touch passed first time ("adjusted z by 0.174 mm").
- **To do later, `NOZZLE_CLEAN`:**
  - The wipe moves too far along X (X80–X140). Shorten it to the brush's real width, measured
    on the printer.
  - **2026-12-23, from watching it:** it should travel to the brush without lowering first. As
    it is, it smears the residue on the nozzle. Watch the moves on the printer before changing
    it.

### P12 `[~]` Autocommit at shutdown
- **2026-12-27:** unit installed and enabled on the Pi (`f5e9ed7`). Dry run (`systemctl stop`)
  logged `--- autocommit start (shutdown)` and `--- autocommit done`, then re-armed with
  `start`. **Left:** steps 3–4, a real shutdown from HA, timed.
- **Why:** F03 added `scripts/autocommit-on-shutdown.service`, so the Pi commits and pushes the
  config before every shutdown. It must finish (or give up) well before the Shelly cuts power,
  90 s after HA arms it (F31).
- **How:**
  1. `git pull origin main`, then install the unit as its header says (`cp`, `daemon-reload`,
     `enable --now`).
  2. Dry run without shutting down: `sudo systemctl stop autocommit-on-shutdown`. The log
     (`~/printer_data/logs/autocommit.log`) must show `--- autocommit start (shutdown)` and
     `--- autocommit done`. Then `sudo systemctl start autocommit-on-shutdown` to re-arm it.
  3. Real run from HA's safe off, with the printer idle. Time from the shutdown call to the Pi
     going silent (e.g. `ping` from the Mac). Expect well under 45 s.
  4. After the next power-on: the log shows the shutdown run, and GitHub has its commit if
     anything had changed.
- **If it takes too long or fails:** the cap stops it at 40 s and the halt goes on. Check the log
  (network already down? lock held by a cron run?).
- **Closes:** F03's shutdown hook; re-measures F31's halt time.

### P13 `[ ]` Remove the Octopus's CAN terminator (with the Blobifier install)
- **Why:** F04. The whole bus measures 40 Ω (3 terminators) because the Octopus's 120 Ω jumper is
  fitted, and with the EMU leg the Octopus sits in the middle at the Y. Reaching it means moving
  the printer and turning it over, so it's done when the printer is opened for the Blobifier.
- **Until then (decision, user, 2026-12-27):** run at 40 Ω. Flashing the lanes and matching their
  UUIDs is fine on an idle bus. Before and after long prints, check
  `ip -details -statistics link show can0` (bus errors, error-passive, bus-off, restarts near 0)
  and `bytes_retransmit` for `EBBCan` in klippy.log. If they rise, look at this before the next
  long print.
- **Baseline 2026-12-27, 40 Ω, Klipper stopped, lanes in Katapult:** `ERROR-ACTIVE`, all error
  counters 0, RX 6989 / TX 2038 packets with no errors or drops. An idle bus, not a print.
- **How:**
  1. Printer off. Remove the jumper next to the Octopus's CAN connector (usually labelled `120R`;
     check BTT's Octopus manual first).
  2. Measure CAN-H to CAN-L with the power off: whole bus about **60 Ω**, printer side alone
     (EMU unplugged at the Y) **120 Ω**.
  3. Keep the Octopus → Y cable short (under about 30 cm).
  4. Power on and repeat the error-counter check.
- **Closes:** F04.

### P14 `[ ]` EMU boxes: sensor and gear direction for each box as it goes in
- **Why:** each lane's BME280 is in its box (LED cover). A configured sensor with no box connected
  shuts Klipper down: `MCU 'unit0_gateN' I2C request to addr 118 reports error START_NACK`.
  On 2026-12-27 boxes are still missing parts on lanes 3–5, so their sensors stay off in the
  config until the boxes go in.
- **How:** `cd ~/Happy-Hare && ./install.sh -i -s`, then MMU Features / Additions > Environment
  sensor h/w config: turn on **Gate N sensor** (lane N+1). Save with Merge (1), commit, then
  `FIRMWARE_RESTART`. A gate that's off gets no `[temperature_sensor]` section and a blank entry
  in `environment_sensors`.
  - **Turning a gate back on resets its sensor to the menu defaults** (`AHT2X`, address 56): the
    menu deletes a gate's settings when it's switched off. Set **Sensor type → BME280** again;
    the address then becomes 118, on `i2c3_PB3_PB4`.
  - If a lane reports `START_NACK` on 118, set that gate's I2C address to 119 (0x77).
- **Gear direction, for each box** (its motor is in the box): `MMU_SELECT GATE=<gate>`, then
  `MMU_TEST_MOVE MOVE=50`. **+50 must load** (filament into the lane, towards the printer). If it
  unloads, add `!` to that gate's dir pin in the menu (Pins / TMC > Gear stepper pins), Merge,
  commit, `FIRMWARE_RESTART`, test again. The direction depends on the motor wiring, so test
  every gate.
  - 2026-12-27: every motor runs the other way, so **all gates** get `!unit0_gateN:PD1` (the same
    motor model and wiring in every box). Still to confirm per box as it goes in.
- **Entry and exit sensors are swapped** against Happy Hare's EMU defaults (found 2026-12-27):
  **entry is `^PB5`, exit is `^PB7`** on every gate. Set in the menu (Pins / TMC > filament sensor
  pins) for all 5 gates.
- **LEDs (2026-12-27, lane 1):** colour order `GRBW` and the chain order (button board LEDs 1–4,
  box LED 5) confirmed with `SET_LED` (with `MMU_LED ENABLE=0`).
- **Lane tests, 2026-12-27** (all lanes on the bus, no PTFE to the PSF yet):
  - Gates 1–4 (lanes 2–5): load, move in and out, and eject correctly. Entry/exit sensors OK.
  - **BME280s on lanes 3–5 (gates 2–4) checked:** a temporary hand edit of
    `mmu_hardware_unit0.cfg` (removed afterwards, never committed) added `unit0_Env2..4` at 118
    on `i2c3_PB3_PB4`. All three answered with sensible temperature, pressure and humidity, as
    did lane 2's `unit0_Env1`. Turn them on in the menu when each box goes in.
  - LEDs (`EMU_LED_TEST`, in `leds.cfg`): buttons and box LED work on lanes 2, 3 and 5. **Lane 4's
    box LED (LED 5) stays dark in every colour**, while its LEDs 1–4 work: the box LED or its 3
    wires (5 V, GND, data from the button board) are faulty. Check with a multimeter.
  - **The box LEDs are RGB only** (no white channel). Colours and order are correct. The chain is
    set `GRBW` and LED 5 is the last one, so the extra white byte is ignored: no change needed.
    Happy Hare's white effects also set R, G and B, so the box still shows white.
  - Fans: `MMU_FAN GATE=1 FAN_FORCED=1` (100%) is nearly silent. Partial speeds
    (`SET_FAN_SPEED`, with `MMU_FAN ENABLE=0`) click/buzz from the 100 Hz PWM, but Happy Hare's
    automatic mode only switches 0/100% (on at MCU ≥ 49 °C, off at ≤ 47 °C), so that never
    happens in normal use. A shorter `cycle_time` would fix it if partial speeds are ever needed.
- **PTFE, 2026-12-28:** new 4 × 2.5 mm tubes (EMU BOM). Combiner (8 ports) to each lane, measured
  from the combiner to the tube end (not counting the inside of the box, connector to gear):
  lane 1 36 cm · lane 2 44 cm · lane 3 56 cm · lane 4 65 cm · lane 5 73 cm · bypass 105 cm.
  Combiner to toolhead: new tube too. All 6 used ports move filament freely by hand; 2 unused.
  Use these to sanity-check `MMU_CALIBRATE_BOWDEN`: the differences between the gates' calibrated
  lengths should match the differences here (lane 2 − lane 1 ≈ 80 mm, and so on).
- **2026-12-28: the front idler axles (`Idler_Roller_Axle`) are broken on lanes 2–5.** Only lane 1's
  is intact, and lane 1 has its own problems (gear rubbing, BME280). The EMU assembly guide says
  to print the `Idler_Roller_Axle` and the `[a]_Stepper_Tension_Arm` with **999 walls** (solid),
  or they break. Reprint 4 axles solid (and check the tension arms), using the bypass or lane 1.
- **2026-12-28, all box sensors disconnected** for the rebuild. Gate 1's sensor is still configured,
  so Klipper will shut down with `START_NACK` on `unit0_gate1` at the next power-on: turn it off in
  the menu (`./install.sh -i -s`, Environment sensor h/w config), Merge, `FIRMWARE_RESTART`.
- **Plan (2026-12-28):**
  1. Print the 4 (or 5) idler axles through the bypass, one at a time, testing each by hand:
     every `mmu_exit_N` Open (lane filament behind the combiner), `MMU_RECOVER LOADED=0`,
     `MMU_SELECT BYPASS=1` (Happy Hare 4 allows the bypass on any design; `show_bypass` only
     affects the UIs), feed by hand, load with `Load_FILAMENT`. Slice with no `T0`–`T4`.
  2. Rebuild box 2 and fit it on lane 1. In the menu, gate 0's sensor on (BME280), the others
     off. If gate 0 then answers, lane 1's sensor fault was in box 1; if not, in lane 1's wiring.
  3. Lane 1 only: gear direction and sensors, PSF check and `MMU_CALIBRATE_PSENSOR`,
     `MMU_CALIBRATE_GEAR`, `MMU_CALIBRATE_BOWDEN` (check against the 36 cm tube), toolhead
     distances (EMU `docs/software_setup/07-manual-toolhead-calibration.md`), `MMU_LOAD` /
     `MMU_UNLOAD` a few times. Then single-filament prints from lane 1 (no `T` commands).
     Multi-colour waits for F25, F26 and F27.
- **LED brightness: revisit after the first MMU print.** The LEDs are too bright. A 70% cap
  (redefining Happy Hare's effects in a file included after `mmu/base/`; Klipper merges repeated
  sections, later wins) worked but looked the same: the values are LED power, and the eye sees
  70% power as ~85–90% brightness. It was removed on 2026-12-27; it's in the git history
  (`mmu_overrides.cfg`, commit 2dc02ce). `(0.1, 0.1, 0.1)` looked good. The selected-gate white
  uses all four channels (RGB + W), about double a plain white.
- **Box 1 (lane 1) problems, 2026-12-27** (found 2026-12-28/29, see below):
  - The gear rubs the sides of the box: open it and check.
  - Its BME280 gives `START_NACK` on 118 again (it answered earlier). A loose or faulty connector
    is suspected.
- **2026-12-28/29, lanes 1 and 2 debugged** (boxes moved between lanes to isolate faults; "box on
  lane N" below means the box now fitted there):
  - **Lane 1's motor shook instead of turning:** the black motor wire wasn't making contact (a bad
    crimp, plastic under the clip). Re-crimped; it then ran. The "gear rubbing" on lane 1 was most
    likely this, not the box.
  - **Lane 1's motor and LED cables were then swapped by mistake.** The gear driver shut itself
    down (`GSTAT drv_err=1`, `reset=1`) the moment a filament insert started the automatic preload.
    It pushed 24 V into the box's hatch PCB, whose single LED is now **stuck on blue** (its data out
    is unconnected, so nothing else was hit). Swapped back.
  - **After that, lane 1's motor shook again.** Measured: one coil pair 4.3 Ω (good), the other
    open. Still to find: the cable (probably the black crimp again) or the motor. Measure the open
    pair at the motor itself, then end to end on the cable. If the cable and motor are fine and it
    still shakes, lane 1's TMC2209 is damaged, and the EBB42 is replaced (Katapult, Klipper, new
    `canbus_uuid` for `unit0_gate0` in the menu).
  - **BME280:** not the address (lane 1 NACKed at 118 and at 119) and not lane 1's board. Swapping
    the boxes made both sensors answer. Wiggling the cable on the box now on lane 2 gave
    `START_NACK` on `unit0_gate1` 2 times out of 3: **a loose contact in that box's sensor wiring
    or module.** Not acceptable for prints (a BME read error shuts Klipper down).
  - Gates 0 and 1 sensors are on in the menu (`unit0_Env0`, `unit0_Env1`, BME280 at 118).
- **To do next (user, 2026-12-29):**
  - Box on lane 1: replace the hatch PCB's LED (stuck blue).
  - Box on lane 2: replace the BME280 with one from another box, and fit a new idler axle.
  - Print one more axle through the full bypass path (see P10).
  - **Calibrate everything.** Uncalibrated so far: HH logged a move as 874 mm, but
    `MMU_TEST_MOVE MOVE=874` after ejecting pushed clearly more filament than that. Start with
    `MMU_CALIBRATE_GEAR` on each lane (its rotation distance is still the default 22.73), then
    the bowden lengths (compare with the tube lengths above).
- **2026-12-29, lane 1 calibration and Blobifier setup (in progress):**
  - Lane 1's motor works again. Gear: `MMU_CALIBRATE_GEAR MEASURED=101.1` → rotation distance
    **22.9817** (saved in `mmu_vars.cfg`).
  - Bowden: the first `T0` failed at HH's limit (`bowden_homing_max` 2000 + `extruder_homing_max`
    300). `bowden_homing_max` raised to **3000** in the menu. Lane 1's bowden auto-calibrated to
    **2475.4 mm** (very long; shorten the tubes later and recalibrate every lane).
  - PSF (`MMU_CALIBRATE_PSENSOR`): compression **0.9654**, tension **0.0783**, neutral **0.5219**,
    set in the menu (Sync Feedback Buffer > Buffer config > Tuning params). `analog_gamma` stays 1.0.
  - **Blobifier measured** (pins `PB6` servo / `^PB7` bucket, from F01). Servo arm re-indexed so the
    tray retracts; no buzzing at 0/180. Values set live with `SET_GCODE_VARIABLE`, then written
    into `_BLOBIFIER_VARS` in `mmu/base/mmu_macro_vars.cfg` on the Pi (2026-12-29):
    `purge_x` 5, `y_offset` 0, `tray_top` −0.5, `brush_start` 85, `brush_width` 42,
    `brush_y_offset` 0, `brush_top` 4, `toolhead_x` 38 (33 measured + 5), `toolhead_y` 47 (41.5 + 5).
    `brush_clearance_x` 20 (parks at X65, clear air above the bucket). `BLOBIFIER PURGE_LENGTH=50`
    worked. Open: the bucket switch only registers when hit (print a spacer); travel and wipe at
    10000 mm/min feel abrupt (maybe lower). The Blobifier's brush is the same one `NOZZLE_CLEAN` uses
    (`BLOBIFIER_CLEAN` wipes exactly X85–127 at Z4; `NOZZLE_CLEAN` X80–140 at Z3).
  - **Unload/load problems:** the first `MMU_UNLOAD` pulled 110.3 mm with the extruder
    (`toolhead_extruder_to_nozzle` 70.3 + 40 margin) but the filament was still held at the toolhead,
    so the gear slipped 680 mm and chewed it. The tip was thin, not stuck. The toolhead's PTFE tube
    popped out under the PSF's push. Then `T0` loaded short: the Blobifier purge produced nothing, and
    the old colour oozed after the wipe. The toolhead values are HH's preset for a Stealthburner CW2
    Dragon HF (70.3 / 12.4 / residual 30.6), never measured. A second `MMU_UNLOAD` worked with help.
  - **Next:** measure the toolhead with the EMU doc
    [`07-manual-toolhead-calibration.md`](https://github.com/DW-Tas/EMU/blob/main/docs/software_setup/07-manual-toolhead-calibration.md):
    step 0 cold pull (`MMU_COLD_PULL MATERIAL=petg`, filament fed by hand to the gears, tube off),
    then A (clean, tension off, to the nozzle shoulder), B (to the gears), C (after a dirty unload).
    `extruder_to_nozzle` = A − B, `entry_to_extruder` = B, `residual` = A − C. Mark at the same face
    of the toolhead fitting every time. Enter all three in the menu (Toolhead sensors/settings >
    Toolhead dimensions) in one go. Menu currently unchanged (residual 30.6).
  - **FilamATrix cutter + 2 toolhead sensors (2027-01-01):** extruder (entry) sensor
    `^EBBCan:gpio21`, toolhead sensor `^EBBCan:gpio22`, both NC D2F switches (filament opens the
    switch). Depressor pin fixed on the left frame: touch X16, fully pressed X0.5, Y248 (cut
    along X). Hotend PTFE is 2.5 mm ID cut by hand to 12.8 mm; replace with 2 mm ID. Cold pull
    (PETG) clean at `PULL_TEMP=85` (100 stretched too much). `MMU_CALIBRATE_TOOLHEAD CLEAN=1`
    measured `toolhead_extruder_to_nozzle` 41.7 (preset 70.3), `toolhead_sensor_to_nozzle` 33.9
    (62.2), `toolhead_entry_to_extruder` 13.8 (12.4). The cold probe stops about 21 mm above the
    nozzle (something in the Dragon HF's heated zone that only passes hot filament), so its
    nozzle numbers are wrong on this hotend; `DIRTY=1` stopped at the same place (22.3 =
    meaningless). Hot measurements instead: plastic after 56 mm on a clean-nozzle load, toolhead
    sensor released after 60.3 mm retracting from the nozzle.
    **Saved (menu):** `toolhead_sensor_to_nozzle` 56.0, `toolhead_extruder_to_nozzle` 63.8
    (56 + 7.8 gears→sensor), `toolhead_entry_to_extruder` 13.8, `toolhead_residual_filament` 5
    (hot load counts show an almost empty nozzle after a hot unload; ±10 mm noise, so tune from
    real tool changes: purge should flow at once, no drip before it). `CUT=1` (arm held):
    `blade_pos` 40.4, `retract_length` 35.4, pushback 15. First real cut on 2027-01-01 worked.
    Lessons: release the arm when "Calibration Results (cut tip)" appears (the unload's DEBUG
    line isn't shown in the console); holding it made the box chew a notch ~2.5 m back from the
    tip, which later stopped loads at the toolhead until cut off.
  - **Open, later:** the box slips while pulling filament back on unload (mid-bowden, no clicks,
    it just stops moving the filament): +520 mm on lane 1 earlier, +597 mm on lane 2 after the
    first cut. Tune the EMU side (gear/idler grip, bowden friction, spool side). Orca excluded bed
    area around the pin (about `0x232, 21x232, 21x264, 0x264`). Blobifier `shake_accel` 10000 >
    printer limit 5000.
    From the first 2-colour print (2027-01-01, "short" test, T0→T1 at layer 8):
    - `NOZZLE_CLEAN` parks the head next to the brush. The Blobifier then lowers the head where it
      is, and the nozzle hits the brush a little. Park away from the brush (or raise Z) before the
      Blobifier's first move.
    - The Blobifier bucket has a ledge the side of the Stealthburner rests on while the macros aim
      and shake the bucket. The bottom-left gantry screw hit it, because of the colour change
      (prime) tower.
    - During the Blobifier purge after a swap (`sync_purge: 1`), sync feedback keeps raising gate
      1's rotation distance: 22.96 → 25.97 on the "short" test, 22.98 → 27.84 (+21%) on the "tall"
      test. It stays about 23 while printing and is reset after the swap; FlowGuard never
      tripped. The box feeds more than the extruder takes during the purge. Look at the purge
      with sync on against the sync feedback settings (`sync_feedback_*`, `flowguard_max_relief`).
    - Lane 1 (gate 0) with a light spool (spool 11, about 22% left): it feeds fine, but on unload the
      one-way bearing doesn't drive the spool, so the filament isn't re-spooled and had to be
      wound back by hand. Check the respool drive with a light spool (friction, spool contact).
      On the 6-piece test it also caused a tangle-prevention "high tension" on gate 0 mid-print.
    - 6-piece test (T1 start, swaps at layers 1, 2 and 3): about 4 mm X and Y layer shift (towards
      front-right) at 0.8 mm. Cause: the Blobifier bucket shaker head, moved to clear the gantry's
      bottom-left screw, was put back wrong and hit the toolhead when the bucket was aimed at swap
      3. After the shift the final cut missed the depressor and hit its side (emergency stop; arm
      and depressor checked OK). The shaker head is removed for now; it needs a better head that
      clears the gantry screw.
    - Swap 3 of that print: the first cut didn't go through (filament didn't clear the extruder
      entry sensor after 110.6 mm). HH's retry cut again and unloaded fine. First incomplete cut in
      about 9; watch whether it repeats.
    - Blobs: the first-load blob stuck to the nozzle and was dragged along the prime line; a blob
      also landed on the prime tower (lump, back-left). Needs a cleaner separation after the purge.
    - Prime tower interior: layers with no swap are only a wall plus 3 lines about 5.75 mm apart,
      and the swap layer bridges over them at up to 90 mm/s (`wipe_tower_max_purge_speed`). Test 50
      first; then internal ribs (`prime_tower_enable_framework`) or `prime_tower_infill_gap`.
  - **Orca set up for the EMU (2026-12-29)** per EMU doc `05-slicer-setup.md`: printer profile
    "Voron 2.4 350 0.4 nozzle - EMU", print profile "0.20mm@Voron EMU - Voron Parts". The start
    G-code calls `PRINT_START … PRIME=0`, then `MMU_START_LOAD_INITIAL_TOOL`, then `PRIME_LINE`
    (new macro in `printer.cfg`; **the Pi needs it before an EMU-profile print**). A 2-tool slice
    checked OK. Flush multiplier 1.0 is a project setting (saved in the .3mf, not a preset). Nozzle
    volume has no effect without a cutter (identical G-code at 0 and 5); leave 0. Still to set:
    prime volume (45 now; meltzone × 2.4, estimate from the residual A − C), and the swap times
    from `MMU_STATS` after a few prints.
- [~] Lane 1 (gate 0: gear, bowden and PSF calibrated; toolhead values to measure; hatch LED stuck
  blue)
- [~] Lane 2 (gate 1: motor OK; BME280 contact loose, replace the sensor; new axle needed)
- [~] Lane 3 (gate 2, 2026-12-27: moves, sensors, LEDs, BME280 checked; box and sensor to turn on)
- [~] Lane 4 (gate 3, 2026-12-27: moves, sensors, BME280 checked; box LED dark; box and sensor
  to turn on)
- [~] Lane 5 (gate 4, 2026-12-27: moves, sensors, LEDs, BME280 checked; box and sensor to turn on)

### P15 `[ ]` Hotend fan noise
- **2026-12-28:** the Stealthburner's hotend fan (the bottom one, always on while the hotend is
  above 50 °C: `[heater_fan hotend_fan]`, `EBBCan:gpio14`) makes odd noises during the first
  print after the Happy Hare install. Possibly worn bearings; it may need replacing.
- **Check:** with the printer cold, spin it by hand (gritty, wobbly or slow to stop = bearing),
  and look for a cable or debris touching the blades. Run `SET_HEATER_TEMPERATURE` above 50 °C
  to hear it alone.
- **Why it matters:** it cools the heat break. If it slows or stops, heat creep can jam the
  filament, which looks like an extrusion problem (compare P10).
