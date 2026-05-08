#!/usr/bin/env python3
"""
Generate a TouchOSC .tosc layout for the Resolume Add Mode Controller.

Usage:
    python generate_layout.py              # → layout.tosc
    python generate_layout.py -o my.tosc

The .tosc file is a ZIP archive containing index.xml (TouchOSC LEXML v3).

Import into TouchOSC:
    1. AirDrop / Files app / USB → iPad
    2. TouchOSC → "+" → select layout.tosc
    3. Connections → OSC → Host = <server LAN IP>,  Port send = 9000
"""

from __future__ import annotations

import argparse
import io
import uuid
import zipfile
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, indent, tostring


# ---------------------------------------------------------------------------
# Canvas size (iPad landscape)
# ---------------------------------------------------------------------------

W    = 1366
H    = 1024
PAD  = 20


# ---------------------------------------------------------------------------
# Color palette  (R G B A  as floats 0–1)
# ---------------------------------------------------------------------------

C = {
    "bg":     (0.12, 0.12, 0.12, 1.00),
    "layer":  (0.20, 0.40, 0.80, 1.00),
    "add":    (0.10, 0.68, 0.22, 1.00),
    "normal": (0.45, 0.45, 0.45, 1.00),
    "toggle": (0.78, 0.58, 0.08, 1.00),
    "timer":  (0.18, 0.58, 0.82, 1.00),
    "bpm":    (0.65, 0.18, 0.72, 1.00),
    "audio":  (0.80, 0.28, 0.10, 1.00),
    "white":  (1.00, 1.00, 1.00, 1.00),
    "dim":    (0.65, 0.65, 0.65, 1.00),
}


def _c(key: str) -> str:
    return " ".join(f"{v:.2f}" for v in C[key])


def _r(x: float, y: float, w: float, h: float) -> str:
    return f"{x:.1f} {y:.1f} {w:.1f} {h:.1f}"


def _uid() -> str:
    return str(uuid.uuid4()).upper()


# ---------------------------------------------------------------------------
# Low-level node builders
# ---------------------------------------------------------------------------

def _props(parent: Element, pairs: dict) -> None:
    el = SubElement(parent, "properties")
    for name, (typ, val) in pairs.items():
        p = SubElement(el, "property", name=name, type=typ)
        p.text = str(val)


def _osc_msg(parent: Element, path: str) -> None:
    """Attach a single OSC message that sends CONTROL_VALUE on change."""
    msgs = SubElement(parent, "messages")
    msg  = SubElement(msgs, "message", type="OSC", enabled="1")
    pp   = SubElement(msg, "property", name="path", type="s")
    pp.text = path
    args = SubElement(msg, "property", name="arguments", type="l")
    a    = SubElement(args, "property", name="0", type="f",
                      behavior="CONTROL_VALUE")
    a.text = "0"


# ---------------------------------------------------------------------------
# Widget builders
# ---------------------------------------------------------------------------

def btn(parent: Element,
        name: str,
        x: float, y: float, w: float, h: float,
        osc_path: str,
        color: str,
        momentary: bool = False,
        text_size: float = 16.0) -> Element:
    node = SubElement(parent, "node", type="BUTTON", ID=_uid())
    _props(node, {
        "name":        ("s", name),
        "tag":         ("s", ""),
        "frame":       ("r", _r(x, y, w, h)),
        "color":       ("c", _c(color)),
        "visible":     ("b", "1"),
        "interactive": ("b", "1"),
        "background":  ("b", "1"),
        "outline":     ("b", "0"),
        "textColor":   ("c", _c("white")),
        "textSize":    ("f", str(text_size)),
        "textAlignH":  ("i", "2"),   # centre
        "buttonType":  ("i", "0" if momentary else "1"),
    })
    _osc_msg(node, osc_path)
    return node


def fader(parent: Element,
          name: str,
          x: float, y: float, w: float, h: float,
          osc_path: str,
          color: str,
          horizontal: bool = True) -> Element:
    node = SubElement(parent, "node", type="FADER", ID=_uid())
    _props(node, {
        "name":        ("s", name),
        "tag":         ("s", ""),
        "frame":       ("r", _r(x, y, w, h)),
        "color":       ("c", _c(color)),
        "visible":     ("b", "1"),
        "interactive": ("b", "1"),
        "background":  ("b", "1"),
        "outline":     ("b", "0"),
        "orientation": ("i", "0" if horizontal else "1"),
        "response":    ("i", "0"),
    })
    _osc_msg(node, osc_path)
    return node


def lbl(parent: Element,
        text: str,
        x: float, y: float, w: float, h: float,
        text_size: float = 18.0,
        color: str = "dim",
        align: str = "0") -> Element:
    node = SubElement(parent, "node", type="LABEL", ID=_uid())
    _props(node, {
        "name":        ("s", text),
        "tag":         ("s", ""),
        "frame":       ("r", _r(x, y, w, h)),
        "color":       ("c", _c(color)),
        "visible":     ("b", "1"),
        "interactive": ("b", "0"),
        "background":  ("b", "0"),
        "textColor":   ("c", _c("white")),
        "textSize":    ("f", str(text_size)),
        "textAlignH":  ("i", align),   # 0=left 2=centre
    })
    return node


def page(root_children: Element, name: str) -> Element:
    """Add a page (GROUP) and return its <children> element."""
    node = SubElement(root_children, "node", type="GROUP", ID=_uid())
    _props(node, {
        "name":        ("s", name),
        "tag":         ("s", ""),
        "frame":       ("r", _r(0, 0, W, H)),
        "color":       ("c", _c("bg")),
        "visible":     ("b", "1"),
        "interactive": ("b", "0"),
        "background":  ("b", "1"),
    })
    return SubElement(node, "children")


# ---------------------------------------------------------------------------
# Page 1 – Manual control
# ---------------------------------------------------------------------------

def build_manual(root_children: Element) -> None:
    ch = page(root_children, "Manual")

    lbl(ch, "Resolume  Add Mode  Controller",
        PAD, PAD, W - PAD * 2, 52, text_size=30.0, color="white")

    # Layer selection row
    lbl(ch, "Layers  (tap to select / deselect)",
        PAD, 80, 600, 34, text_size=16.0)

    n      = 8
    gap    = 4
    btn_w  = (W - PAD * 2 - gap * (n - 1)) // n
    btn_h  = 80
    y_row  = 120
    for i in range(1, n + 1):
        x = PAD + (i - 1) * (btn_w + gap)
        btn(ch, f"Layer {i}", x, y_row, btn_w, btn_h,
            f"/layer/{i}", "layer", text_size=15.0)

    # Mode buttons
    lbl(ch, "Blend Mode", PAD, 220, 300, 34, text_size=16.0)

    bw, bh = 300, 130
    margin = PAD
    btn(ch, "ADD MODE",  PAD,               260, bw, bh,
        "/mode/add",    "add",    momentary=True, text_size=24.0)
    btn(ch, "NORMAL",    PAD + bw + margin, 260, bw, bh,
        "/mode/normal", "normal", momentary=True, text_size=24.0)
    btn(ch, "TOGGLE",    PAD + (bw + margin) * 2, 260, bw, bh,
        "/mode/toggle", "toggle", momentary=True, text_size=24.0)

    lbl(ch, "ADD MODE and NORMAL are momentary — press to apply to all selected layers.",
        PAD, 408, W - PAD * 2, 30, text_size=13.0, color="dim")
    lbl(ch, "TOGGLE flips the current state each press.",
        PAD, 438, W - PAD * 2, 30, text_size=13.0, color="dim")

    lbl(ch, "→  Switch to the Automation tab for timer / BPM / audio reactive control.",
        PAD, H - 60, W - PAD * 2, 40, text_size=15.0, color="dim")


# ---------------------------------------------------------------------------
# Page 2 – Automation
# ---------------------------------------------------------------------------

def build_auto(root_children: Element) -> None:
    ch = page(root_children, "Automation")

    lbl(ch, "Automation Control",
        PAD, PAD, W - PAD * 2, 52, text_size=30.0, color="white")

    col_w = (W - PAD * 4) // 3
    col_h = H - 160

    # helper: vertical position accumulator per column
    def col_x(idx: int) -> float:
        return PAD + idx * (col_w + PAD)

    # ── Timer ──────────────────────────────────────────────────────────────
    x = col_x(0)
    y = 80
    lbl(ch, "Timer",   x, y, col_w, 36, text_size=20.0, color="timer")
    y += 44
    btn(ch, "Enable Timer", x, y, col_w, 64,
        "/auto/timer/enable", "timer", text_size=16.0)
    y += 76
    lbl(ch, "Interval  (0.1 s – 16 s)", x, y, col_w, 28, text_size=13.0)
    y += 32
    fader(ch, "timer-interval", x, y, col_w, 56,
          "/auto/timer/interval", "timer")
    y += 68
    lbl(ch, "Slide left = faster,  right = slower",
        x, y, col_w, 28, text_size=12.0, color="dim")

    # ── BPM Sync ───────────────────────────────────────────────────────────
    x = col_x(1)
    y = 80
    lbl(ch, "BPM Sync", x, y, col_w, 36, text_size=20.0, color="bpm")
    y += 44
    btn(ch, "Enable BPM Sync", x, y, col_w, 64,
        "/auto/bpm/enable", "bpm", text_size=16.0)
    y += 76
    lbl(ch, "BPM  (60 – 240)", x, y, col_w, 28, text_size=13.0)
    y += 32
    fader(ch, "bpm-value", x, y, col_w, 56,
          "/auto/bpm/value", "bpm")
    y += 68
    lbl(ch, "Beats per toggle  (1/4  1/2  1  2  4)",
        x, y, col_w, 28, text_size=13.0)
    y += 32
    fader(ch, "bpm-beats", x, y, col_w, 56,
          "/auto/bpm/beats", "bpm")
    y += 68
    lbl(ch, "Left = 1/4 beat,  right = 4 beats",
        x, y, col_w, 28, text_size=12.0, color="dim")

    # ── Audio Reactive ─────────────────────────────────────────────────────
    x = col_x(2)
    y = 80
    lbl(ch, "Audio Reactive", x, y, col_w, 36, text_size=20.0, color="audio")
    y += 44
    btn(ch, "Enable Audio", x, y, col_w, 64,
        "/auto/audio/enable", "audio", text_size=16.0)
    y += 76
    lbl(ch, "Threshold  (soft → loud)", x, y, col_w, 28, text_size=13.0)
    y += 32
    fader(ch, "audio-threshold", x, y, col_w, 56,
          "/auto/audio/threshold", "audio")
    y += 68
    lbl(ch, "Add mode activates when input level >= threshold.",
        x, y, col_w, 28, text_size=12.0, color="dim")
    y += 32
    lbl(ch, "On Mac: use BlackHole for loopback audio.",
        x, y, col_w, 28, text_size=12.0, color="dim")

    # Footer warning
    lbl(ch,
        "Note: Timer, BPM, and Audio are independent threads."
        "  Activate only one at a time to avoid conflicts.",
        PAD, H - 60, W - PAD * 2, 40, text_size=13.0, color="dim")


# ---------------------------------------------------------------------------
# Assemble and write
# ---------------------------------------------------------------------------

def generate_xml() -> str:
    root = Element("lexml", version="3")
    doc  = SubElement(root, "node", type="DOCUMENT", ID=_uid())
    _props(doc, {
        "version": ("s", "17"),
        "name":    ("s", "Resolume Add Mode"),
    })
    pages = SubElement(doc, "children")
    build_manual(pages)
    build_auto(pages)

    indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(root, encoding="unicode")


def write_tosc(xml: str, out_path: Path) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("index.xml", xml.encode("utf-8"))
    out_path.write_bytes(buf.getvalue())


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Generate TouchOSC layout for Resolume Add Mode Controller"
    )
    ap.add_argument("-o", "--output", default="layout.tosc",
                    help="Output file (default: layout.tosc)")
    args = ap.parse_args()

    out = Path(args.output)
    xml = generate_xml()
    write_tosc(xml, out)

    print(f"Generated: {out.resolve()}")
    print()
    print("Pages:")
    print("  Manual      — Layer 1-8 selection  +  ADD / NORMAL / TOGGLE buttons")
    print("  Automation  — Timer, BPM sync, Audio reactive")
    print()
    print("TouchOSC import:")
    print("  1. Copy layout.tosc to iPad (AirDrop / Files / USB)")
    print("  2. TouchOSC → '+' → select layout.tosc")
    print("  3. Connections → OSC → Host = <server LAN IP>,  Port (send) = 9000")
    print()
    print("Server:")
    print("  python server.py [--resolume-host 192.168.x.x] [--blend-add 0.05]")


if __name__ == "__main__":
    main()
