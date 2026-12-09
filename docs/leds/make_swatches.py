#!/usr/bin/env python3
"""Generate the animated LED swatches in docs/leds/ from leds.cfg.

Run from the repo root after changing colours or states in leds.cfg:

    python3 docs/leds/make_swatches.py

Needs only the Python standard library. Writes one SVG per state;
GitHub plays the SVG animations in Markdown.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "leds.cfg"
OUT = Path(__file__).resolve().parent


def read_sections(text):
    """Return {section name: [lines]} for a Klipper config file."""
    sections, name = {}, None
    for line in text.splitlines():
        m = re.match(r"^\[(.+)\]\s*$", line)
        if m:
            name = m.group(1)
            sections[name] = []
        elif name is not None:
            sections[name].append(line)
    return sections


def option_values(lines):
    """Collect 'key: value' options, joining indented continuation lines."""
    opts, key = {}, None
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            opts[key] = m.group(2)
        elif key is not None:
            opts[key] += "\n" + line.strip()
    return opts


def parse_effects(sections):
    """{effect name: (kind, rate, cutoff, (r, g, b, w))} from [led_effect ...]."""
    effects = {}
    for name, lines in sections.items():
        if not name.startswith("led_effect "):
            continue
        layer = option_values(lines)["layers"].strip().splitlines()[0]
        m = re.match(r"(\w+)\s+([\d.]+)\s+([\d.]+)\s+\w+\s+\(([^)]*)\)", layer)
        kind, rate, cutoff, colour = m.groups()
        rgbw = [float(x) for x in colour.split(",")] + [0.0]
        effects[name.split(" ", 1)[1]] = (kind, float(rate), float(cutoff), tuple(rgbw[:4]))
    return effects


def display_colour(rgbw):
    """LED RGBW to a screen colour; gamma makes dim LEDs visible like on the printer."""
    r, g, b, w = rgbw
    chans = [min(1.0, c + w) for c in (r, g, b)]
    if max(chans) == 0:
        return None
    return "#" + "".join(f"{round(255 * c ** (1 / 2.2)):02x}" for c in chans)


def animation(kind, rate, cutoff):
    if kind == "breathing":
        return (f'<animate attributeName="opacity" values="0.08;1;0.08" dur="{rate}s" '
                'repeatCount="indefinite" calcMode="spline" '
                'keySplines=".45 0 .55 1;.45 0 .55 1"/>')
    if kind == "blink":
        return (f'<animate attributeName="opacity" values="1;0" keyTimes="0;{cutoff}" '
                f'dur="{rate}s" repeatCount="indefinite" calcMode="discrete"/>')
    return ""


def led(cx, cy, r, effect):
    kind, rate, cutoff, rgbw = effect
    colour = display_colour(rgbw)
    if colour is None:
        return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#2a2a2a" '
                'stroke="#4a4a4a" stroke-width="1.5"/>')
    return (f'<g>{animation(kind, rate, cutoff)}'
            f'<circle cx="{cx}" cy="{cy}" r="{r * 1.6:g}" fill="{colour}" opacity="0.35" filter="url(#glow)"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{colour}"/></g>')


def swatch(logo, nozzle):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="168" height="64" viewBox="0 0 168 64">
<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"/></filter></defs>
<rect width="168" height="64" rx="10" fill="#141414"/>
{led(38, 26, 14, logo)}
{led(100, 26, 9, nozzle)}
{led(128, 26, 9, nozzle)}
<text x="38" y="56" fill="#9a9a9a" font-family="sans-serif" font-size="10" text-anchor="middle">logo</text>
<text x="114" y="56" fill="#9a9a9a" font-family="sans-serif" font-size="10" text-anchor="middle">nozzle</text>
</svg>
'''


def main():
    sections = read_sections(CFG.read_text())
    effects = parse_effects(sections)
    raw = option_values(sections["gcode_macro _LED_VARS"])
    get = lambda k: ast.literal_eval(raw["variable_" + k])

    states = {}
    for name, (lg, nz) in get("normal_states").items():
        states[f"normal-{name}"] = (lg, nz)
    for name, (lg, nz) in get("warning_states").items():
        states[f"warning-{name}"] = (lg, nz)
    lg, nz = get("error_state")
    states["error"] = (lg, nz)
    # Example of the hot-nozzle overlay: "finished" with a hot nozzle.
    states["overlay-hot-finished"] = (get("normal_states")["finished"][0], get("hot_nozzle"))

    for old in OUT.glob("*.svg"):
        old.unlink()
    for name, (lg, nz) in states.items():
        (OUT / f"{name}.svg").write_text(swatch(effects[lg], effects[nz]))
        print(f"{name}.svg  logo={lg}  nozzle={nz}")


if __name__ == "__main__":
    main()
