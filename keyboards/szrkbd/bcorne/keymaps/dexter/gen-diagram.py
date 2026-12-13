#!/usr/bin/env python3
"""Regenerate keymap-diagram.html from keymap.c (run from anywhere).

Parses every LAYOUT block in keymap.c and renders one panel per real layer.
Any keycode without a label below is an error, so the diagram cannot silently
drift from the keymap.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

T = {"m": "▽", "cls": "trans"}
X = {"m": "", "cls": "none"}
GAP = {"m": "", "cls": "gap"}


def sm(m, s=""):
    return {"m": m, "s": s, "cls": "small"}


def lk(m, s="to layer"):
    return {"m": m, "s": s, "cls": "layerkey small"}


def td(m, s):
    return {"m": m, "s": s, "cls": "td"}


def kn(m, s="push"):
    return {"m": m, "s": s, "cls": "knob small"}


LABELS = {
    "_______": T, "KC_NO": X,
    "KC_SPC": "Space", "KC_BSPC": "Bksp", "KC_ESC": "Esc", "KC_DEL": "Del", "KC_ENT": "Enter",
    "KC_TAB": "Tab", "KC_LCTL": "Ctrl", "KC_LSFT": "⇧", "KC_LALT": "Alt",
    "OSM(MOD_LSFT)": sm("OSM ⇧"), "OSM(MOD_RSFT)": sm("OSM ⇧"),
    "KC_QUOT": "'", "KC_COMM": ",", "KC_DOT": ".", "KC_SLSH": "/", "KC_MINS": "-", "KC_SCLN": ";",
    "KC_GRV": "`", "KC_EQL": "=", "KC_PLUS": "+", "KC_EXLM": "!", "KC_AT": "@", "KC_HASH": "#",
    "KC_DLR": "$", "KC_PERC": "%", "KC_CIRC": "^", "KC_AMPR": "&", "KC_ASTR": "*", "KC_LBRC": "[",
    "KC_RBRC": "]", "KC_COLN": ":", "KC_UNDS": "_", "KC_PIPE": "|", "KC_LPRN": "(", "KC_RPRN": ")",
    "KC_DQUO": "\"", "KC_LCBR": "{", "KC_RCBR": "}", "KC_LT": "<", "KC_GT": ">", "KC_QUES": "?",
    "KC_UP": "↑", "KC_DOWN": "↓", "KC_LEFT": "←", "KC_RGHT": "→",
    "KC_PGUP": sm("PgUp"), "KC_PGDN": sm("PgDn"), "KC_HOME": sm("Home"), "KC_END": "End",
    "KC_PSCR": sm("PrtSc"), "KC_MUTE": sm("Mute"), "KC_VOLU": sm("Vol+"), "KC_VOLD": sm("Vol-"),
    "KC_MPRV": "⏮", "KC_MPLY": "⏯", "KC_MNXT": "⏭", "KC_MSTP": "⏹", "KC_MRWD": "⏪", "KC_MFFD": "⏩",
    "MS_WHLL": sm("Whl←"), "MS_WHLR": sm("Whl→"), "MS_WHLU": sm("Whl↑"), "MS_WHLD": sm("Whl↓"),
    "MS_BTN1": sm("Btn1"), "MS_BTN2": sm("Btn2"), "MS_BTN3": sm("Btn3", "middle"),
    "MS_UP": sm("Ms↑"), "MS_DOWN": sm("Ms↓"), "MS_LEFT": sm("Ms←"), "MS_RGHT": sm("Ms→"),
    "QK_BOOT": sm("BOOT"), "EE_CLR": sm("EEPROM", "clear"), "QK_LEAD": lk("Lead", "leader"),
    "RM_TOGG": sm("RGB", "toggle"), "RM_NEXT": sm("RGB", "next fx"), "RM_PREV": sm("RGB", "prev fx"),
    "RM_HUEU": sm("Hue+"), "RM_SATU": sm("Sat+"), "RM_SPDU": sm("Spd+"), "RM_SPDD": sm("Spd-"),
    "RM_VALU": sm("Bri+"), "RM_VALD": sm("Bri-"),
    "DOT_SLS": sm("./", "macro"), "DIR_UP": sm("../", "macro"), "DBL_DASH": sm("--", "macro"),
    "FN_LOCK": lk("Num", "after 1-shot:\nlock Fn"),
    "OSL(_LEADR)": lk("Lead", "oneshot"), "OSL(_FN)": lk("Fn", "oneshot\n2×:lock"),
    "TO(_QWERTY)": lk("Base"), "TO(_NUM)": lk("Num"), "TO(_FN)": lk("Fn"), "TO(_RAISE)": lk("Raise"),
    "TO(_RAISE2)": lk("Raise2"), "TO(_LEADR)": lk("Lock", "stay here"),
    "TD(TD_Q_TILD)": td("Q", "2:~"), "TD(TD_Z_GRV)": td("Z", "2:`"), "TD(TD_V_TAB)": td("V", "2:Tab"),
    "TD(TD_S_OSM)": td("S", "2:OSM⇧"), "TD(TD_J_OSM)": td("J", "2:OSM⇧"),
    "TD(TD_D_OSM)": td("D", "2:OSM Alt\n3:Alt lock"),
    "TD(TD_G_CAPS)": td("G", "2:Caps"), "TD(TD_H_CAPS)": td("H", "2:Caps"),
    "TD(LAYR_DOWN)": td("F", "2:Lower\nhold:Mouse"), "TD(LAYR_UP)": td("L", "2:Raise\n3:Raise2"),
    "TD(TD_K_NUM)": td("K", "2:Num\n3:Num lock"),
}
NAMES = {"GRV": "`", "TAB": "Tab", "ENT": "Ent", "EQL": "+", "MINS": "−", "SLSH": "/", "LEFT": "←",
         "RGHT": "→", "RIGHT": "→", "UP": "↑", "DOWN": "↓"}
MODS = {"LCTL": "C", "LSFT": "S", "LALT": "A"}


def label(kc):
    if kc in LABELS:
        return LABELS[kc]
    m = re.fullmatch(r"KC_([A-Z0-9])", kc)
    if m:
        return m.group(1)
    m = re.fullmatch(r"KC_(F\d+)", kc)
    if m:
        return m.group(1)
    mods, rest = [], kc
    while True:
        m = re.fullmatch(r"(LCTL|LSFT|LALT)\((.*)\)", rest)
        if not m:
            break
        mods.append(MODS[m.group(1)])
        rest = m.group(2)
    m = re.fullmatch(r"KC_(\w+)", rest)
    if mods and m:
        key = NAMES.get(m.group(1), m.group(1).lower() if len(m.group(1)) == 1 else m.group(1))
        return sm("-".join(mods + [key]))
    sys.exit("gen-diagram.py: no label for keycode %r -- add one to LABELS" % kc)


def split_args(body):
    out, depth, cur = [], 0, ""
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out


def inner(cell):
    """Mark an inner-column key the way the hand-drawn diagram did."""
    if isinstance(cell, str):
        return sm(cell, "inner")
    if cell.get("s") or cell.get("cls"):
        return cell
    return dict(cell, s="inner")


def knob(cell):
    """The knob push renders as a round cell; its label is the push keycode."""
    main = cell if isinstance(cell, str) else cell.get("m", "")
    sub = "" if isinstance(cell, str) else cell.get("s", "")
    return kn(main, sub or "push")


META = [
    ("_QWERTY", "Base (QWERTY)", "#8a8f9c",
     "Default layer. RGB shows the ambient matrix effect."),
    ("_NUM", "Num", "#ff3316",
     "K 2× = oneshot · K 3× = lock (coral, pulsing when locked). Digits on the letter rows, "
     "PgUp/PgDn/Home/End on the right, tab switching bottom left. G = back to base, H = Fn for one "
     "key (H 2× = lock Fn). Dashed keys keep their base behaviour, dances included."),
    ("_FN", "Fn", "#a8d8f0",
     "From Num: H = oneshot, H 2× = lock (pale blue). When locked, H = back to Num, G = back to "
     "base. F-keys, Print Screen, volume/media."),
    ("_LOWER", "Lower", "#25c05a",
     "F 2× = oneshot · F 2×,2× or 3× = lock (green, pulsing when locked). Mostly Ctrl-chords."),
    ("_RAISE", "Raise", "#3b82f6",
     "L 2× = oneshot (blue). Symbols and F-keys."),
    ("_RAISE2", "Raise2", "#14b8a6",
     "L 3× = oneshot, or Raise then H = sticky (teal). RGB controls, media, arrows. EEPROM clear "
     "on the left inner key above the knob (out of the way)."),
    ("_MOUSE", "Mouse", "#ffb300",
     "Hold F (clear yellow). Cursor on right half, buttons/wheel on left."),
    ("_LEADR", "Shortcuts (LEADR)", "#ef4444",
     "Right middle thumb, oneshot (red). Ctrl+Shift chords; Lead key re-arms the leader (magenta "
     "while recording)."),
]

src = open(os.path.join(HERE, "keymap.c"), encoding="utf-8").read()
src = re.sub(r"//[^\n]*", "", src)
blocks = dict(re.findall(r"\[(_\w+)\]\s*=\s*LAYOUT\((.*?)\n    \)", src, re.S))

layers = []
for key, name, color, how in META:
    if key not in blocks:
        sys.exit("gen-diagram.py: layer %s not found in keymap.c" % key)
    args = split_args(blocks[key])
    if len(args) != 60:
        sys.exit("layer %s has %d keys, expected 60" % (key, len(args)))
    k = [label(a) for a in args]
    # LAYOUT order: left rows 0-3 (row 0 has no col 6), left thumbs outer->big,
    # right rows 0-3 (row 0 has no col 0), right thumbs big->outer.
    left = [k[0:6] + [GAP], k[6:13], k[13:20], k[20:27]]
    right = [[GAP] + k[30:36], k[36:43], k[43:50], k[50:57]]
    for row in (1, 2):
        left[row][6] = inner(left[row][6])
        right[row][0] = inner(right[row][0])
    left[3][6] = knob(left[3][6])
    right[3][0] = knob(right[3][0])
    layers.append({
        "name": name, "color": color, "how": how,
        "left": left, "right": right,
        # The template lists thumbs inner->outer; the left half is stored the
        # other way round in keymap.c.
        "lthumbs": [k[29], k[28], k[27]],
        "rthumbs": k[57:60],
    })

tpl = open(os.path.join(HERE, "keymap-diagram.tpl.html"), encoding="utf-8").read()
out = tpl.replace("/*LAYERS*/", json.dumps(layers, ensure_ascii=False, indent=1))
open(os.path.join(HERE, "keymap-diagram.html"), "w", encoding="utf-8").write(out)
print("wrote keymap-diagram.html (%d layers)" % len(layers))
