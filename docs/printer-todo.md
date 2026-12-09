# To do on the printer

Things that can only be done on the running printer, once the new SD card is configured.
They're in order of relevance: do them top to bottom.
Each one links to the finding it closes in [findings.md](findings.md).

Status: `[ ]` open · `[x]` done. Note the date and the result next to each one.

---

### P1 `[ ]` PID tune the hotend
- **Why:** F10 put the hotend's thermal runaway protection back to Klipper's defaults. A good
  PID tune keeps it from tripping falsely.
- **How:** `PID_CALIBRATE HEATER=extruder TARGET=250`, then `SAVE_CONFIG`.
- **Then:** do a real print and confirm there are no "not heating at expected rate" or
  "heater extruder not heating" errors.
  - If it trips, find the cause (PT100 wiring, part fan on the block, missing sock). Don't
    loosen `verify_heater`.
- **Closes:** F10.

### P2 `[ ]` PID tune the bed
- **Why:** the old tune is from the previous install. Re-tune as part of re-running all
  calibrations.
- **How:** `PID_CALIBRATE HEATER=heater_bed TARGET=100`, then `SAVE_CONFIG`. Use the bed
  temperature you print most often at (ASA ≈ 100–110).
- **Closes:** part of F32.

### P3 `[ ]` `PRINT_END` at the edge of the build volume
- **Why:** F11 rewrote `PRINT_END` so it can't fail near the axis limits and leave the heaters on.
- **How:**
  1. `G28`, `M104 S200`, then wait.
  2. `G90`, then `G1 X345 Y345 Z338 F6000`.
  3. Run `PRINT_END`.
     - Expected: the heaters turn off straight away, there's no "Move out of range" error,
       Z stops at 340 and it parks at rear centre.
  4. Repeat from a normal position (e.g. `G1 X175 Y175 Z20`).
- **Closes:** F11.

### P4 `[ ]` Vibrations / input shaper
- **Why:**
  - The HULA feet change how the frame sits on the table.
  - The old Y result (`zv @ 42.6 Hz`) was low for a 350.
- **How:**
  1. Check belt tension first.
  2. `SHAPER_CALIBRATE` using the Cartographer's ADXL345, then `SAVE_CONFIG`.
  3. Retune `max_accel` from the recommended values.
- **When:** after the toolhead hardware is final (cutter, sensors), or it has to be done twice.
- **Closes:** F30.
