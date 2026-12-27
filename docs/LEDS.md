# Toolhead LEDs

What the Stealthburner LEDs show, and when. The config is [`leds.cfg`](../leds.cfg) and needs the
[klipper-led_effect](https://github.com/julianschill/klipper-led_effect) plugin.

**The swatches below are generated from `leds.cfg`**, so they always match the real colours.
After changing a colour or a state, run:

```bash
python3 docs/leds/make_swatches.py
```

The swatches animate the way the LEDs do. Dim LEDs are drawn a little brighter than they look
on screen, so they stay visible.

## How to read the LEDs

- **The logo shows the phase or category.**
  - Green: preparing. Purple: probing or cleaning. Blue: printing.
  - Teal: MMU. White: idle or done.
  - Blinking yellow: warning. Blinking orange: error.
  - The Stealthburner's face is red, so plain red isn't used on the logo.
- **The nozzle adds the detail, and lights the bed.**
  - Breathing means something is in progress.
  - Steady white is a work light.
  - Steady red is an error. It shows on the bed.
- **Blink speed tells errors and warnings apart,** even if orange and yellow look alike through
  the red face: errors blink fast (4× per second), warnings slowly (1× per second).
- **Priority:** error > warning > normal.
  - The **hot-nozzle overlay** is the exception: it replaces only the nozzle, and only while idle.
- **Nothing animates during a print** unless there's a problem. That keeps CAN traffic low.

## Normal operation

| State | When | Logo | Nozzle | Looks like |
|---|---|---|---|---|
| `startup` | Klipper just started, for 10 s, then `ready` | white | off | ![](leds/normal-startup.svg) |
| `ready` | idle, ready | white | white 10% | ![](leds/normal-ready.svg) |
| `heating` | waiting for bed or nozzle temperature | green | breathing red | ![](leds/normal-heating.svg) |
| `homing` | `G28` in `PRINT_START` | green | breathing orange | ![](leds/normal-homing.svg) |
| `leveling` | QGL | green | breathing yellow | ![](leds/normal-leveling.svg) |
| `probing` | touch homing, bed mesh, nozzle cleaning | purple | breathing blue | ![](leds/normal-probing.svg) |
| `printing` | purge/prime and printing | blue | white 50% | ![](leds/normal-printing.svg) |
| `mmu` | MMU loading/unloading, tool change (Phase 3) | teal | white 20% | ![](leds/normal-mmu.svg) |
| `finished` | print done, until the next print or the idle timeout | white | white 50% | ![](leds/normal-finished.svg) |
| `off` | idle timeout (30 min) | off | off | ![](leds/normal-off.svg) |

## Warnings

| State | When | Logo | Nozzle | Looks like |
|---|---|---|---|---|
| `paused` | pause, runout, Happy Hare needs help | blinking yellow (slow) | breathing warm white | ![](leds/warning-paused.svg) |
| `cooling` | cooling down before the automatic power-off (F31) | blinking yellow (slow) | breathing blue | ![](leds/warning-cooling.svg) |
| `shutting_down` | the last ~20 s before the power-off (F31) | blinking yellow (slow) | off | ![](leds/warning-shutting_down.svg) |
| `poweroff_aborted` | the power-off gave up: timeout, new print, or disarmed (F31) | steady yellow | off | ![](leds/warning-poweroff_aborted.svg) |
| *hot nozzle* (overlay) | idle (`startup`, `ready`, `finished`) with the hotend above 50 °C | unchanged | breathing orange | ![](leds/overlay-hot-finished.svg) *(shown on `finished`)* |

## Errors

| State | When | Logo | Nozzle | Looks like |
|---|---|---|---|---|
| `error` | a print ends in error; Happy Hare/MMU errors (Phase 3); the power-off failed because the Shelly didn't confirm (F31) | blinking orange (fast) | red | ![](leds/error.svg) |

**Limit:** a Klipper **shutdown** (thermal runaway, a lost board) stops all macros, so the LEDs
freeze on their last colour. On the next start they show `startup` again.

## What happens over a print

| Step | State |
|---|---|
| `PRINT_START` begins | clears any error and warning |
| `G28` | `homing` |
| bed heats (nozzle pre-warms to 150) | `heating` |
| QGL | `leveling` |
| `G28 Z` | `homing` |
| nozzle to 150 | `heating` |
| touch home, bed mesh | `probing` |
| nozzle to print temperature | `heating` |
| nozzle wipe | `probing` |
| prime line, print | `printing` |
| `PRINT_END` | `finished`, with the hot overlay on the nozzle until it's below 50 °C |
| 30 min idle | `off` |
| `PAUSE` / `RESUME` | `paused` warning on / off (`_LED_PAUSE` / `_LED_RESUME`) |
| `CANCEL_PRINT` | clears the warning, back to `ready` (hot overlay while it cools) (`_LED_CANCEL`) |

`PAUSE`, `RESUME` and `CANCEL_PRINT` are Happy Hare's (`mmu/optional/client_macros.cfg`). They call
the `_LED_*` helpers in `leds.cfg` through their hooks (`user_pause_extension`,
`user_resume_extension`, `user_cancel_extension` in `_MMU_CLIENT_VARS`, set in Happy Hare's menu).

Manual commands (`G28`, QGL, wipe) from Mainsail don't change the LEDs. Only the print macros
do.

## Using it from macros

```
LED_STATE STATE=<startup|ready|heating|homing|leveling|probing|printing|mmu|finished|off>
LED_WARNING STATE=<paused|cooling|shutting_down|poweroff_aborted|none>
LED_ERROR            ; show the error state
LED_ERROR CLEAR=1    ; clear it (a new print also clears it)
```

An unknown state is reported in the console and ignored, so a typo can never stop a print.

## Swapping to the BARF strip

The BARF has 10 LEDs: 1–8 logo and 9–10 nozzle, with 8× GRB and 2× GRBW.

1. In `[neopixel sb_leds]`: `chain_count: 10` and a per-LED `color_order` (8× `GRB`, then 2×
   `GRBW`).
2. In `leds.cfg`, replace `sb_leds (1)` with `sb_leds (1-8)` and `sb_leds (2,3)` with
   `sb_leds (9,10)`.
3. The logo LEDs are RGB only: colours that use the white channel (`logo_white`) need an RGB
   equivalent, e.g. `(0.8, 0.8, 0.8, 0.0)`.
4. Regenerate the swatches.
