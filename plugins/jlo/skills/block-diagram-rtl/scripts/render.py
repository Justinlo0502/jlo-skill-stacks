#!/usr/bin/env python3
"""Render an RTL block diagram spec (JSON) to editable .drawio and .svg.

    python render.py uart_tx.json              writes uart_tx.drawio and uart_tx.svg
    python render.py uart_tx.json -o out/name  writes out/name.drawio and out/name.svg

You place symbols on a coarse column/row grid. The script draws the symbols,
lines pins up so that wires run straight, routes every wire at right angles and
lays out nested modules from the inside out. Exit codes: 0 written, 1 problem.

Standard library only.
"""
import argparse
import base64
import heapq
import json
import math
import re
import sys
import zlib
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

U = 20                      # every pin, wire and symbol sits on this grid
INK, CTL, FONT = "#2B3138", "#3E6FA3", "Arial, Helvetica, sans-serif"
FRAME = "#6B7480"
BIT, BUS = 1.5, 3.2         # stroke widths of a single bit and of a bus
PIN_PX, NAME_PX, WIRE_PX = 14, 16, 14
HEAD_PX = 18
HEAD = 40                   # title strip of an expanded module
DASH = "6 4"
# A colour always says how parts relate, and the key names it.
# Relationship groups, in the order the spec lists them: (line, block fill). Checked for contrast
# on white and for red-green colour blindness; more than these four cannot be told apart.
PALETTE = [("#2E75B6", "#E6EEF6"), ("#6C366C", "#EDE7ED"), ("#3F9090", "#E8F2F2"), ("#A8842C", "#F5F0E6")]
GROUP_MIN = 2.0             # a coloured single-bit wire is drawn this thick, so its hue shows
# mark: (legend name, fill, line)
MARKS = {
    "added":   ("Added", "#D3ECD7", "#2F7D3F"),
    "removed": ("Removed", "#F8D7D3", "#B3392F"),
    "focus":   ("", "#F8E7BC", "#9A6C10"),
}
E, S, W, N = 0, 1, 2, 3
STEP = ((1, 0), (0, 1), (-1, 0), (0, -1))
SIDE_DIR = {"right": E, "bottom": S, "left": W, "top": N}


class SpecError(Exception):
    pass


def text_w(s, px, bold=False):
    """Conservative Arial width, so text still fits with a substitute font."""
    w = 0.0
    for c in str(s):
        if ord(c) > 0x2E7F:
            w += 1.0
        elif c in "iljI.,:;'|!()[]/ -ftr":
            w += 0.34
        elif c in "mwMW@%":
            w += 0.92
        elif c.isupper():
            w += 0.72
        else:
            w += 0.57
    return w * px * (1.06 if bold else 1.0)


def up(v, step=U):
    return int(math.ceil(v / step - 1e-9) * step)


def as_list(v):
    return v if isinstance(v, list) else [v]


def num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def split_range(s):
    """'data[7:0]' -> ('data', 8); '[W-1:0]' -> ('', 'W'); '[D-1:0][W-1:0]' -> ('', 'DxW'); 'clk' -> ('clk', None)"""
    m = re.fullmatch(r"([^\[]*)((?:\[[^\[\]]+\])+)", s)
    if not m:
        return s, None
    name, dims = m.groups()
    sizes = [width_of(d) for d in re.findall(r"\[([^\[\]]+)\]", dims)]
    return name, sizes[0] if len(sizes) == 1 else "\u00d7".join(str(x) for x in sizes)


def width_of(r):
    hi, sep, lo = r.partition(":")
    hi, lo = hi.strip(), lo.strip()
    if not sep:
        return 1
    try:
        return abs(int(hi) - int(lo)) + 1
    except ValueError:
        pass
    m = re.fullmatch(re.escape(lo) + r"\s*\+\s*(\d+)", hi)        # [j+3:j]
    if m:
        return int(m.group(1)) + 1
    if lo == "0":
        m = re.fullmatch(r"(.+?)\s*-\s*1", hi)
        return m.group(1) if m else f"{hi}+1"
    return f"{hi}:{lo}"


# ---------------------------------------------------------------- symbols

class Node:
    """A placed symbol. Coordinates are local to the symbol until placed."""

    def __init__(self, nid, typ, w, h):
        self.id, self.type, self.w, self.h = nid, typ, w, h
        self.mark, self.spec, self.group = None, {}, None
        self.x = self.y = 0
        self.col = self.row = 0
        self.pins, self.prims, self.texts, self.halo = [], [], [], []
        self.child = None

    def pin(self, name, side, x, y, role, ax=None, ay=None, bits=None, text=""):
        """text is what the drawing already says at this pin."""
        p = dict(name=name, side=side, x=x, y=y, role=role, bits=bits, text=text, node=self,
                 ax=x if ax is None else ax, ay=y if ay is None else ay, stub=None, used=False)
        self.pins.append(p)
        return p

    def text(self, s, x, y, anchor="middle", px=PIN_PX, bold=False, col=INK):
        self.texts.append((str(s), x, y, anchor, px, bold, col))

    def title(self, s, y=-11):
        """Instance name outside the body."""
        if s:
            tw = text_w(s, NAME_PX, True)
            self.text(s, self.w / 2, y, px=NAME_PX, bold=True)
            self.halo.append((self.w / 2 - tw / 2, y - 8, self.w / 2 + tw / 2, y + 8))

    def clock(self, y, name):
        """Clock pin: the triangle inside the lower left edge."""
        self.prims.append(("line", [("M", 0, y - 7), ("L", 12, y), ("L", 0, y + 7)]))
        self.pin("clk", "left", 0, y, "in")["stub"] = name

    def reset(self, name, x=None, value=None):
        """Reset pin at the bottom, with a bubble when it is active low."""
        x = up(self.w / 2) if x is None else x
        p = self.pin("rst", "bottom", x, self.h, "in")
        p["stub"] = name
        if re.search(r"(_n|_ni|_b|_l|n)$", name) and name not in ("in",):
            self.prims.append(("dot", x, self.h + 4, 4))
            p["ay"] = self.h + 8
        self.text("R" if value is None else f"R={value}", x, self.h - 10)

    def extent(self):
        r = [(0, 0, self.w, self.h)] + self.halo
        return min(a[0] for a in r), min(a[1] for a in r), max(a[2] for a in r), max(a[3] for a in r)


def box(w, h):
    return ("body", [("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)])


def clocked(d, ctx, default):
    clk = d.get("clk", ctx["clk"] if default else None)
    rst = d.get("rst", ctx["rst"] if default else None)
    return clk, rst


def make_reg(d, ctx):
    en = d.get("en", False)
    n = Node(d["id"], "reg", 80, 120 if en else 80)
    bits = d.get("bits")
    n.prims.append(box(n.w, n.h))
    n.pin("d", "left", 0, 20, "in", bits=bits)
    n.pin("q", "right", n.w, 20, "out", bits=bits)
    n.text("D", 11, 20)
    n.text("Q", n.w - 12, 20)
    if en:
        n.pin("en", "left", 0, 60, "in")
        n.text("EN", 16, 60)
    clk, rst = clocked(d, ctx, True)
    n.clock(n.h - 20, clk or "clk")
    if rst:
        n.reset(rst, value=d.get("rst_value"))
    n.title(d.get("name", d["id"]))
    return n


def make_pipe(d, ctx):
    lanes = d.get("lanes") or []
    if not lanes:
        raise SpecError(f"'{d['id']}': a pipe needs 'lanes', one name per signal it registers")
    n = Node(d["id"], "pipe", 40, 40 * len(lanes) + 40)
    n.prims.append(box(n.w, n.h))
    for i, l in enumerate(lanes):
        name, bits = split_range(l)
        n.pin(name, "left", 0, 20 + 40 * i, "in", bits=bits)
        n.pin(name, "right", n.w, 20 + 40 * i, "out", bits=bits)
    clk, rst = clocked(d, ctx, True)
    n.clock(n.h - 20, clk or "clk")
    if rst:
        n.reset(rst, 20, value=d.get("rst_value"))
    n.title(d.get("name", d["id"]))
    return n


def make_mux(d, ctx):
    k = d.get("inputs", 2)
    cases = [str(c) for c in d.get("cases", range(k))]
    if len(cases) != k:
        k = len(cases)
    tw = max(text_w(c, PIN_PX) for c in cases)
    w, h, top = (40 if tw < 24 else 80), 40 * k, d.get("sel", "bottom") == "top"
    n = Node(d["id"], "mux", w, h)
    s = 16 if k == 2 else 20
    n.prims.append(("body", [("M", 0, 0), ("L", w, s), ("L", w, h - s), ("L", 0, h), ("Z",)]))
    bits = d.get("bits")
    for i, c in enumerate(cases):
        n.pin(str(i), "left", 0, 20 + 40 * i, "in", bits=bits)
        n.text(c, 6, 20 + 40 * i, "start")
    n.pin("y", "right", w, 20 * k, "out", bits=bits)
    if top:
        n.pin("sel", "top", w // 2, 0, "in", ay=s / 2)
        n.title(d.get("name"), h + 12)
    else:
        n.pin("sel", "bottom", w // 2, h, "in", ay=h - s / 2)
        n.title(d.get("name"))
    return n


def make_alu(d, ctx):
    n = Node(d["id"], "alu", 80, 120)
    n.prims.append(("body", [("M", 0, 0), ("L", 80, 30), ("L", 80, 90), ("L", 0, 120), ("L", 0, 74),
                             ("L", 16, 60), ("L", 0, 46), ("Z",)]))
    bits = d.get("bits")
    n.pin("a", "left", 0, 20, "in", bits=bits)
    n.pin("b", "left", 0, 100, "in", bits=bits)
    n.text("A", 11, 24)
    n.text("B", 11, 96)
    n.pin("y", "right", 80, 60, "out", bits=bits)
    n.text(d.get("name", "ALU"), 47, 60, px=NAME_PX, bold=True)
    if d.get("flags"):
        if len(d["flags"]) > 1:
            raise SpecError(f"'{d['id']}': an ALU takes one flag output; use a block for more")
        n.pin(d["flags"][0], "right", 80, 80, "out", bits=1)
    if d.get("op", True):
        if d.get("op") == "top":
            n.pin("op", "top", 40, 0, "in", ay=15)
        else:
            n.pin("op", "bottom", 40, 120, "in", ay=105)
    return n


def make_add(d, ctx):
    n = Node(d["id"], "add", 40, 80)
    n.prims.append(("body", [("M", 0, 0), ("L", 40, 20), ("L", 40, 60), ("L", 0, 80), ("L", 0, 50),
                             ("L", 10, 40), ("L", 0, 30), ("Z",)]))
    bits = d.get("bits")
    n.pin("a", "left", 0, 20, "in", bits=bits)
    n.pin("b", "left", 0, 60, "in", bits=bits)
    n.pin("y", "right", 40, 40, "out", bits=bits)
    n.text(d.get("symbol", "+"), 25, 40, px=22, bold=True)
    n.title(d.get("name"))
    return n


def circle(cx, cy, r):
    k = r * 0.5523
    return ("body", [("M", cx + r, cy), ("C", cx + r, cy + k, cx + k, cy + r, cx, cy + r),
                     ("C", cx - k, cy + r, cx - r, cy + k, cx - r, cy),
                     ("C", cx - r, cy - k, cx - k, cy - r, cx, cy - r),
                     ("C", cx + k, cy - r, cx + r, cy - k, cx + r, cy), ("Z",)])


def make_op(d, ctx):
    sym = d.get("symbol")
    if not sym:
        raise SpecError(f"'{d['id']}': an op needs a 'symbol' such as ==, <<2 or \u00d7")
    one = d.get("inputs", 2) == 1
    w = max(40, up(text_w(sym, PIN_PX, True) + 20)) if one else 60
    n = Node(d["id"], "op", w, 40 if one else 80)
    if one:
        k = 20 * 0.4477
        n.prims.append(("body", [("M", 20, 0), ("L", w - 20, 0), ("C", w - k, 0, w, k, w, 20), ("C", w, 40 - k, w - k, 40, w - 20, 40),
                                 ("L", 20, 40), ("C", k, 40, 0, 40 - k, 0, 20), ("C", 0, k, k, 0, 20, 0), ("Z",)]))
        n.pin("a", "left", 0, 20, "in")
        n.pin("y", "right", w, 20, "out")
    else:
        n.prims.append(circle(30, 40, 28))
        dx = 30 - math.sqrt(28 ** 2 - 20 ** 2)
        n.pin("a", "left", 0, 20, "in", ax=dx)
        n.pin("b", "left", 0, 60, "in", ax=dx)
        n.pin("y", "right", 60, 40, "out", ax=58)
    n.text(sym, n.w / 2, n.h / 2, px=PIN_PX if one or text_w(sym, 20, True) > 40 else 20, bold=True)
    n.title(d.get("name"))
    return n


def make_gate(d, ctx):
    g = d.get("gate", d["type"])
    neg_out = g in ("nand", "nor", "xnor", "not")
    base = {"nand": "and", "nor": "or", "xnor": "xor", "not": "buf"}.get(g, g)
    k = 1 if base == "buf" else d.get("inputs", 2)
    if not 1 <= k <= 4 or (k == 1 and base != "buf"):
        raise SpecError(f"'{d['id']}': a gate takes 2 to 4 inputs; use a block for more")
    h = {1: 40, 2: 80, 3: 80, 4: 120}[k]
    ys = {1: [20], 2: [20, 60], 3: [20, 40, 60], 4: [20, 40, 80, 100]}[k]
    n = Node(d["id"], "gate", 60 if k > 1 else 40, h)
    r, t, b, m = n.w - (8 if neg_out else 0), 8, h - 8, h / 2
    x0 = 7 if base == "xor" else 0
    if base == "buf":
        t, b = 4, 36
        n.prims.append(("body", [("M", 0, t), ("L", r, m), ("L", 0, b), ("Z",)]))
    elif base == "and":
        c = r - 28
        n.prims.append(("body", [("M", 0, t), ("L", c, t), ("C", r + 9, t, r + 9, b, c, b), ("L", 0, b), ("Z",)]))
    else:
        n.prims.append(("body", [("M", x0, t), ("C", 34, t, r - 12, m - 14, r, m), ("C", r - 12, m + 14, 34, b, x0, b),
                                 ("Q", x0 + 16, m, x0, t), ("Z",)]))
        if base == "xor":
            n.prims.append(("line", [("M", 0, b), ("Q", 16, m, 0, t)]))
    if base == "and":   # the curve bulges to 3/4 of its control distance
        r = c + 0.75 * (r + 9 - c)
    if neg_out:
        n.prims.append(("dot", r + 4, m, 4))
    neg = as_list(d.get("neg", []))
    for i, y in enumerate(ys):
        ax = 0
        if base in ("or", "xor"):
            q = (y - t) / (b - t)
            ax = 2 * q * (1 - q) * 16
        name = "abcd"[i]
        if name in neg:
            n.prims.append(("dot", ax - 4, y, 4))
            ax -= 8
        n.pin(name, "left", 0, y, "in", ax=ax, bits=d.get("bits"))
    n.pin("y", "right", n.w, h // 2, "out", ax=r + (8 if neg_out else 0), bits=d.get("bits"))
    n.title(d.get("name"))
    return n


def make_const(d, ctx):
    v = str(d.get("value", d.get("name", "0")))
    n = Node(d["id"], "const", up(text_w(v, WIRE_PX) + 8), 40)
    n.text(v, n.w - 5, 20, "end", px=WIRE_PX)
    n.pin("y", "right", n.w, 20, "out", bits=d.get("bits"), text="[" if "'" in v or '"' in v else "")   # 8'd1 and "000" show their width
    return n


def make_split(d, ctx):
    many = d.get("out") if d["type"] == "split" else d.get("in")
    if not many:
        raise SpecError(f"'{d['id']}': {d['type']} needs a list of slices in '{'out' if d['type'] == 'split' else 'in'}'")
    k, out = len(many), d["type"] == "split"
    n = Node(d["id"], d["type"], 20, 40 * k)
    n.prims.append(("bar", [("M", 7, 6), ("L", 13, 6), ("L", 13, n.h - 6), ("L", 7, n.h - 6), ("Z",)]))
    for i, s in enumerate(many):
        y = 20 + 40 * i
        bits = split_range(s)[1]
        tw = text_w(s, PIN_PX)
        if out:
            n.pin(s, "right", 20, y, "out", ax=12, bits=bits, text=s)
            n.text(s, 17, y - 9, "start")
            n.halo.append((17, y - 17, 17 + tw, y - 2))
        else:
            n.pin(s, "left", 0, y, "in", ax=8, bits=bits)
            n.text(s, 3, y - 9, "end")
            n.halo.append((3 - tw, y - 17, 3, y - 2))
    if out:
        n.pin("in", "left", 0, 20 * k, "in", ax=8, bits=d.get("bits"))
    else:
        n.pin("y", "right", 20, 20 * k, "out", ax=12, bits=d.get("bits"))
    return n


def make_block(d, ctx):
    typ = d["type"]
    ins, outs, tops, bots = ([split_range(p) for p in d.get(k, [])] for k in ("in", "out", "top", "bottom"))
    clk, rst = clocked(d, ctx, typ in ("fsm", "memory"))
    name = d.get("name", d["id"])
    desc = d.get("desc") or (d.get("module", "") if typ == "module" else "")
    lines = [str(x) for x in (desc if isinstance(desc, list) else desc.split("\n")) if x != ""]
    extra = 20 * max(0, len(lines) - 1)
    hide = not d.get("pin_names", True)
    lab = lambda ps: max([text_w(p[0], PIN_PX) for p in ps] or [0])
    # pins of a child module that carry the default clock or reset use the usual positions
    if typ == "module":
        for p in list(ins):
            if p[0] == ctx["clk"]:
                clk = p[0]
                ins.remove(p)
            elif p[0] == ctx["rst"]:
                rst = p[0]
                ins.remove(p)
    plain = hide and not (tops or bots or clk or rst)      # just a name between two sides
    head = 0 if plain else 40 + (20 if tops else 0) + up(extra)
    rows = max(len(ins), len(outs), 1)
    h = head + 40 * rows + (40 if clk else 0) + (20 if bots or (rst and not clk) else 0)
    if plain and len(lines) > 1:
        h = max(h, up(24 + 18 * len(lines), 40))
    if h % 40 and not (ins or outs) and not plain:
        h += 20
    w = max(text_w(name, NAME_PX, True) + 24, max([text_w(x, PIN_PX) for x in lines] or [0]) + 20,
            0 if hide else lab(ins) + lab(outs) + 40, 100,
            *[len(ps) * (max(40, lab(ps) + 14)) for ps in (tops, bots)])
    w = max(up(w, 40), d.get("width", 0) * U)
    n = Node(d["id"], typ, w, h)
    n.prims.append(box(w, h))
    if typ == "memory":
        n.prims.append(("line", [("M", 0, 5), ("L", w, 5)]))
    yn = h / 2 - 8 * len(lines) if plain else 17 + (18 if tops else 0)
    n.text(name, w / 2, yn, px=NAME_PX, bold=True)
    for i, x in enumerate(lines):
        n.text(x, w / 2, yn + 17 + 18 * i)
    for ps, side, role in ((ins, "left", "in"), (outs, "right", "out")):
        off = up((rows - len(ps)) * 20)
        for i, (p, bits) in enumerate(ps):
            y = head + 20 + off + 40 * i
            n.pin(p, side, 0 if role == "in" else w, y, role, bits=bits)
            if not hide:
                n.text(p, 7 if role == "in" else w - 7, y, "start" if role == "in" else "end")
    for ps, side in ((tops, "top"), (bots, "bottom")):
        for i, (p, bits) in enumerate(ps):
            x = round(w * (i + 1) / (len(ps) + 1) / U) * U
            if side == "bottom" and rst and x == up(w / 2):
                x += 2 * U
            n.pin(p, side, x, 0 if side == "top" else h, "any", bits=bits)
            if not hide:
                n.text(p, x, 11 if side == "top" else h - 10)
    if clk:
        n.clock(h - 20, clk)
    if rst:
        n.reset(rst)
    return n


def make_port(name, bits, role, label):
    w = up(text_w(label, WIRE_PX, True) + 24)
    n = Node(name, "port", w, 20)
    n.prims.append(("port", [("M", 0, 1), ("L", w - 9, 1), ("L", w, 10), ("L", w - 9, 19), ("L", 0, 19), ("Z",)]))
    n.text(label, (w - 7) / 2, 10, px=WIRE_PX, bold=True)
    if role == "in":
        n.pin(name, "right", w, 10, "out", bits=bits, text=label)
    else:
        n.pin(name, "left", 0, 10, "in", bits=bits)
    return n


MAKERS = {"reg": make_reg, "pipe": make_pipe, "mux": make_mux, "alu": make_alu, "add": make_add, "op": make_op,
          "const": make_const, "split": make_split, "concat": make_split,
          "block": make_block, "fsm": make_block, "memory": make_block, "module": make_block,
          **{g: make_gate for g in ("and", "or", "xor", "nand", "nor", "xnor", "not", "buf")}}


# ---------------------------------------------------------------- one module

NODE_KEYS = {"id", "type", "at", "name", "bits", "mark", "nc", "en", "clk", "rst", "rst_value", "lanes", "inputs", "cases", "sel",
             "symbol", "flags", "op", "gate", "neg", "value", "out", "in", "top", "bottom", "desc", "pin_names", "width",
             "module", "nodes", "wires", "class"}


class Module:
    """An expanded module: ports on its frame, symbols and wires inside."""

    def __init__(self, d, ctx, path=""):
        self.name = d.get("module") or d.get("name") or d.get("id", "top")
        self.inst = d.get("name") if d.get("module") else None
        self.path = path or self.name
        self.warn = []
        self.nodes, self.ports = {}, {}
        self.mark = None
        self.ctx = ctx = {"focus": ctx.get("focus"), "groups": ctx["groups"], "clk": d.get("clk", ctx["clk"]), "rst": d.get("rst", ctx["rst"])}
        for role in ("in", "out"):
            for s in d.get(role, []):
                name, bits = split_range(s)
                if name in self.ports:
                    self.fail(f"port '{name}' is listed twice")
                p = make_port(name, bits, role, s)
                p.role = role
                self.ports[name] = p
        for s in d.get("nodes", []):
            for key in ("id", "type", "at"):
                if key not in s:
                    self.fail(f"node {s.get('id', s)}: missing '{key}'")
            nid = s["id"]
            odd = sorted(set(s) - NODE_KEYS)
            if odd:
                self.warn.append(f"{self.path}: node '{nid}' has unknown fields {', '.join(odd)}; they are ignored")
            if nid in self.nodes or nid in self.ports or "." in nid:
                self.fail(f"id '{nid}' is used twice, equals a port name, or contains a dot")
            if s["type"] not in MAKERS:
                self.fail(f"'{nid}': type '{s['type']}' is not one of {', '.join(MAKERS)}")
            if s["type"] == "module" and s.get("nodes"):
                n = self.expand(s, ctx)
            else:
                try:
                    n = MAKERS[s["type"]](s, ctx)
                except SpecError as e:
                    self.fail(str(e))
            n.col, n.row = s["at"]
            n.spec, n.mark = s, self.check_mark(s, nid)
            if n.child:
                n.child.mark = n.mark
            n.nc = as_list(s.get("nc", []))
            self.nodes[nid] = n
        self.connect(d.get("wires", []))

    def fail(self, msg):
        raise SpecError(f"module '{self.path}': {msg}")

    def check_mark(self, d, what):
        m = d.get("mark")
        if m is not None and m not in MARKS:
            self.fail(f"{what}: mark '{m}' is not one of {', '.join(MARKS)}")
        if m == "focus" and not self.ctx["focus"]:
            self.fail(f"{what}: mark 'focus' needs a top-level 'focus' text that says what the colour means")
        return m

    def expand(self, s, ctx):
        m = Module(s, ctx, f"{self.path}.{s['id']}")
        m.solve()
        self.warn += m.warn
        n = Node(s["id"], "expanded", m.w, m.h)
        n.child = m
        for p in m.ports.values():
            left = p.role == "in"
            q = n.pin(p.id, "left" if left else "right", 0 if left else m.w, p.y + 10, p.role,
                      bits=p.pins[0]["bits"])
            if left and p.id in (ctx["clk"], ctx["rst"]):
                q["stub"] = p.id
        return n

    # ---- netlist

    def find(self, ref, role):
        """Resolve 'node.pin', 'node' or 'port' to a pin that can act as role."""
        nid, _, pin = ref.partition(".")
        if not pin and nid in self.ports:
            p = self.ports[nid].pins[0]
            if p["role"] != role:
                self.fail(f"port '{nid}' is used as {'a source' if role == 'out' else 'a sink'}, but it is an "
                          f"{self.ports[nid].role}put")
            return p
        if nid not in self.nodes:
            self.fail(f"wire end '{ref}': no node or port '{nid}'")
        ps = [p for p in self.nodes[nid].pins if p["role"] in (role, "any") and
              (p["name"] == pin if pin else p["name"] not in ("clk", "rst"))]
        if not pin and len(ps) > 1:      # a top or bottom pin has to be asked for by name
            ps = [p for p in ps if p["role"] == role]
        if len(ps) != 1:
            have = ", ".join(p["name"] for p in self.nodes[nid].pins if p["role"] in (role, "any"))
            self.fail(f"wire end '{ref}': {'no such pin' if not ps else 'name the pin'}; "
                      f"{'outputs' if role == 'out' else 'inputs'} of '{nid}': {have or 'none'}")
        return ps[0]

    def connect(self, wires):
        self.nets, by_src = [], {}
        for wr in wires:
            if "from" not in wr or "to" not in wr:
                self.fail(f"wire {wr}: needs 'from' and 'to'")
            src = self.find(wr["from"], "out")
            sinks = [self.find(t, "in") for t in as_list(wr["to"])]
            name = f"{wr['from']} -> {', '.join(as_list(wr['to']))}"
            for p in sinks:
                if p.get("drv"):
                    self.fail(f"'{p['node'].id}.{p['name']}' has two drivers: {p['drv']} and {wr['from']}")
                p["drv"], p["stub"] = wr["from"], None
            if id(src) in by_src:
                self.fail(f"two wires start at '{wr['from']}'; use one wire with a list in 'to'")
            by_src[id(src)] = 1
            src["used"] = True
            bits = wr.get("bits", src["bits"])
            if bits is None:
                bits = next((p["bits"] for p in sinks if p["bits"] is not None), 1)
            for p in sinks + [src]:
                if p["bits"] is not None and str(p["bits"]) != str(bits):
                    self.warn.append(f"{self.path}: wire {name} is {bits} bits, but {p['node'].id if p['node'].type == 'port' else p['node'].id + '.' + p['name']} is {p['bits']}")
            label = wr.get("label", "")
            kind = wr.get("kind", "data")
            if kind not in ("data", "control"):
                self.fail(f"wire {name}: kind must be data or control")
            group = wr.get("group")
            if group is not None:
                if group not in self.ctx["groups"]:
                    self.fail(f"wire {name}: group '{group}' is not listed in the top-level 'groups'")
                group = self.ctx["groups"][group]
            # blue means control only in a drawing without groups; with them it would read as a group
            base = group[1] if group else INK if kind == "data" else FRAME if self.ctx["groups"] else CTL
            width = BIT if str(bits) == "1" else BUS
            if group:
                width = max(width, GROUP_MIN)
            for p in sinks + [src]:
                p["wired"] = (kind, group)
            tag = wr.get("tag")
            if tag:
                label = label or wr["from"].split(".")[0]
                named = as_list(wr["to"])
                if isinstance(tag, list) and set(tag) - set(named):
                    self.fail(f"wire {name}: 'tag' lists {sorted(set(tag) - set(named))}, which are not in 'to'")
                # an output port is always wired: a stub on a port at the far edge helps nobody
                tagged = [p for t, p in zip(named, sinks) if (tag is True or t in tag) and p["node"].type != "port"]
                mark = self.check_mark(wr, f"wire {name}")
                look = (MARKS[mark][2] if mark else base, width)
                for p in tagged:
                    p["look"], p["stub"] = look, label
                sinks = [p for p in sinks if p not in tagged]
                src["look"], src["tag"] = look, label
                if not sinks:
                    src["stub"] = label
                    continue
                src["used"] = True
                if not tagged:
                    src["tag"] = None
            if not wr.get("bits") and all(p["bits"] is None for p in sinks + [src]) \
                    and src["node"].type in ("add", "alu"):
                self.warn.append(f"{self.path}: wire {name} has no width, so it is drawn as 1 bit; set 'bits'")
            self.nets.append(dict(i=len(self.nets), name=name, src=src, sinks=sinks, bits=bits, label=label,
                                  kind=kind, sw=width, base=base, group=group,
                                  mark=self.check_mark(wr, f"wire {name}"), marked={}, show=str(bits) != "1" and "[" not in src["text"]))
        for n in self.nodes.values():
            for p in n.pins:
                if p["name"] in n.nc:
                    continue
                if p["role"] == "in" and not p.get("drv") and not p["stub"]:
                    self.fail(f"input '{n.id}.{p['name']}' is not driven; wire it, or list it in 'nc'")
                if p["role"] == "out" and not p["used"]:
                    self.warn.append(f"{self.path}: output '{n.id}.{p['name']}' goes nowhere")
        stubs = {p["stub"] for n in self.nodes.values() for p in n.pins if p["stub"]}
        for name, p in self.ports.items():
            q = p.pins[0]
            if not q["used"] and not q.get("drv") and name not in stubs:
                self.warn.append(f"{self.path}: port '{name}' is not connected")
            p.loose = not any(q is e["src"] or any(q is s for s in e["sinks"]) for e in self.nets)
        for s in sorted(stubs):
            if s in (self.ctx["clk"], self.ctx["rst"]) and s not in self.ports:
                self.warn.append(f"{self.path}: '{s}' is used inside but is not an input port")
        for n in self.nodes.values():
            for p in n.pins:
                if p["stub"]:
                    self.add_stub(n, p)
        # a port that only feeds named stubs shows the same stub, so it does not look unconnected
        for name, p in self.ports.items():
            q = p.pins[0]
            if p.loose and not q["stub"] and (q.get("drv") or name in stubs or q["used"]):
                q["stub"] = q.get("tag") or name
                p.halo = []
                self.add_stub(p, q)

    def tint(self):
        """A symbol whose data wires all belong to one group takes that group's colour."""
        for n in [*self.nodes.values(), *self.ports.values()]:
            if n.child:
                n.child.tint()
                continue
            seen = {g for kind, g in (p.get("wired", ("control", None)) for p in n.pins) if g or kind == "data"}
            n.group = seen.pop() if len(seen) == 1 else None

    def marked(self):
        return bool(self.mark or any(e["mark"] for e in self.nets)
                    or any(n.mark or (n.child and n.child.marked()) for n in [*self.nodes.values(), *self.ports.values()]))

    def ungroup(self):
        """Drop relationship colours, so that a drawing with marks shows only those."""
        for n in [*self.nodes.values(), *self.ports.values()]:
            n.group = None
            for p in n.pins:
                if p["stub"] and "look" in p:
                    wired = p.get("wired")
                    p["look"] = (CTL if wired and wired[0] == "control" else INK, p["look"][1])
            if n.child:
                n.child.ungroup()
        for e in self.nets:
            if e["group"]:
                e["sw"] = BIT if str(e["bits"]) == "1" else BUS
            e["group"], e["base"] = None, CTL if e["kind"] == "control" else INK

    @staticmethod
    def add_stub(n, p):
        """A short wire ending in a net name, used for clocks, resets and tags."""
        tw = text_w(p["stub"], PIN_PX) + 3
        x, y = p["x"], p["y"]
        n.halo.append({"left": (x - 19 - tw, y - 8, x, y + 8), "right": (x, y - 8, x + 19 + tw, y + 8),
                       "bottom": (x - tw / 2, y, x + tw / 2, y + 31), "top": (x - tw / 2, y - 31, x + tw / 2, y)}[p["side"]])

    # ---- placement

    def solve(self):
        """Start as tight as possible; widen only the gap that is in the way."""
        wide, extra, fails = {}, 0, 0
        for _ in range(60):
            self.place(wide, extra)
            err, spots = self.route(16 + 3 * min(fails, 6))
            if err:
                gaps = {g for x, _ in spots for g, (a, b) in self.gaps.items() if a <= x * U <= b}
                for g in gaps:
                    wide[g] = wide.get(g, 0) + 1
                fails += 1
                extra += not gaps or fails % 3 == 0     # tight columns may also need free rows
                if extra > 6 or max(wide.values(), default=0) > 12:
                    break
                continue
            missed = {e["src"]["node"].col for e in self.finish()} & set(self.gaps)
            grow = {c for c in missed if wide.get(c, 0) < 12}
            if not grow:
                break
            for c in grow:
                wide[c] = wide.get(c, 0) + 1
        if err:
            self.fail(f"could not route {err}; put connected symbols in neighbouring columns or split the module")
        for e in self.nets:
            if self.label_w(e) and not e["tag"]:
                self.warn.append(f"{self.path}: no room for the label of wire {e['name']}; add a column or shorten it")
            elif e["tag"] and e["tag"]["short"]:
                self.warn.append(f"{self.path}: only the width of wire {e['name']} fits, not its name '{e['label']}'")

    def place(self, wide, extra):
        nodes = list(self.nodes.values())
        if not nodes:
            self.fail("has no nodes")
        ports = list(self.ports.values())
        last = max(n.col for n in nodes) + 1
        for p in ports:
            p.col = -1 if p.role == "in" else last
        ext = {id(n): n.extent() for n in nodes + ports}
        gap = U + U * extra

        # rows: centre every symbol on its row, then slide symbols so wires run straight
        rows = sorted({math.floor(n.row) for n in nodes})
        tall = {r: max(ext[id(n)][3] - ext[id(n)][1] for n in nodes if math.floor(n.row) == r) for r in rows}
        mid, y = {}, 0
        for r in rows:
            mid[r] = y + tall[r] / 2
            y += tall[r] + gap
        for n in nodes:
            r = math.floor(n.row)
            nxt = mid.get(r + 1, mid[r] + tall[r])
            n.y = n.home = round((mid[r] + (n.row - r) * (nxt - mid[r]) - n.h / 2) / U) * U

        links = []
        for e in self.nets:
            for t in e["sinks"]:
                a, b = e["src"], t
                if a["side"] in ("left", "right") and b["side"] in ("left", "right"):
                    d = b["node"].col - a["node"].col
                    k = (1.0 if d == 1 else 0.6) if d > 0 else 0.03
                    links.append((a, b, k * (0.6 if e["kind"] == "control" else 1)))

        def cost(n, y):
            c = abs(y - n.home) / U * 0.04
            for a, b, k in links:
                if (a["node"] is n) != (b["node"] is n):
                    mine, other = (a, b) if a["node"] is n else (b, a)
                    if other["node"].type == "port":
                        continue
                    dy = abs(y + mine["y"] - other["node"].y - other["y"]) / U
                    c += k * (min(dy, 12) * 0.35 + (2 if dy else 0))
            for e in self.nets:
                s = e["src"]["node"]
                if s.type == "port" or not any(t["node"].type == "port" for t in e["sinks"]):
                    continue
                if s is n:
                    c += 8 * any(m.col > n.col and m.y <= y + e["src"]["y"] <= m.y + m.h for m in nodes)
                elif s.col < n.col and y <= s.y + e["src"]["y"] <= y + n.h:
                    c += 8
            return c

        def clear(n, y):
            a = ext[id(n)]
            for m in nodes:
                if m is n or m.col != n.col:
                    continue
                b = ext[id(m)]
                if (m.row, m.id) < (n.row, n.id):
                    if y + a[1] < m.y + b[3] + gap:
                        return False
                elif y + a[3] + gap > m.y + b[1]:
                    return False
            return True

        # push overlapping neighbours apart first
        for c in {n.col for n in nodes}:
            prev = None
            for n in sorted((n for n in nodes if n.col == c), key=lambda n: (n.row, n.id)):
                if prev is not None:
                    n.y = max(n.y, up(prev.y + ext[id(prev)][3] + gap - ext[id(n)][1]))
                prev = n
        for sweep in range(12):
            moved = False
            for n in sorted(nodes, key=lambda n: n.col, reverse=sweep % 2 == 1):
                cand = {n.y + U, n.y - U, n.home}
                for a, b, _ in links:
                    if a["node"] is n and b["node"] is not n:
                        cand.add(b["node"].y + b["y"] - a["y"])
                    if b["node"] is n and a["node"] is not n:
                        cand.add(a["node"].y + a["y"] - b["y"])
                for e in self.nets:      # just clear of a wire on its way to an output port
                    if any(t["node"].type == "port" for t in e["sinks"]) and e["src"]["node"] is not n:
                        lane = e["src"]["node"].y + e["src"]["y"]
                        cand |= {lane + U, lane - n.h - U}
                for m in nodes:
                    if m is not n and m.col == n.col:
                        cand.add(up(m.y + ext[id(m)][3] + gap - ext[id(n)][1]))
                        cand.add(-up(-(m.y + ext[id(m)][1] - gap - ext[id(n)][3])))
                best = min((y for y in cand if y % U == 0 and clear(n, y)), key=lambda y: (cost(n, y), abs(y - n.y)),
                           default=n.y)
                if cost(n, best) < cost(n, n.y) - 1e-6 and best != n.y:
                    n.y, moved = best, True
            if not moved:
                break

        # ports: level with the pin they serve, clocks and resets last
        lo = min(n.y + ext[id(n)][1] for n in nodes)
        hi = max(n.y + ext[id(n)][3] for n in nodes)
        for role in ("in", "out"):
            ps = [p for p in ports if p.role == role]
            for p in ps:
                p.want = None
                for e in self.nets:
                    ends = e["sinks"] if e["src"]["node"] is p else [e["src"]] if any(s["node"] is p for s in e["sinks"]) else []
                    ys = sorted((abs(q["node"].col - p.col), q["node"].y + q["y"] + {"top": -U, "bottom": U}.get(q["side"], 0))
                                for q in ends if q["node"].type != "port")
                    if ys:
                        p.want = ys[0][1]
                if p.want is None and p.pins[0]["stub"] not in (None, self.ctx["clk"], self.ctx["rst"]):
                    peers = [(abs(n.col - p.col), n.y + q["y"]) for n in nodes for q in n.pins
                             if p.pins[0]["stub"] in (q["stub"], q.get("tag"))]
                    if peers:
                        p.want = min(peers)[1]
            live = sorted((p for p in ps if p.want is not None), key=lambda p: p.want)
            # keep 2 grid steps between ports, moving each as little as possible
            for p in live:
                p.y = p.want - 10
            for _ in range(60):
                bad = False
                for a, b in zip(live, live[1:]):
                    if b.y - a.y < 2 * U:
                        bad = True
                        if (b.y - a.y) and a.y - U >= lo - 10 and (a is live[0] or live[live.index(a) - 1].y <= a.y - 3 * U):
                            a.y -= U
                        else:
                            b.y += U
                if not bad:
                    break
            y = max([hi - 2 * U * len([p for p in ps if p.want is None]) + 10] + [p.y + 2 * U for p in live])
            for p in ps:
                if p.want is None:
                    p.y = up(y - 10) + 10
                    y = p.y + 2 * U
        every = nodes + ports
        lo = min(n.y + ext[id(n)][1] for n in every)
        back = sum(1 for e in self.nets if any(t["node"].col <= e["src"]["node"].col for t in e["sinks"]))
        shift = up(HEAD + U * extra - lo)
        for n in every:
            n.y += shift
        self.h = up(max(n.y + ext[id(n)][3] for n in every)) + U * (2 + back + extra)

        # columns: room for the nets that turn between them, and for stubs and names that stick out
        cols = sorted({n.col for n in every})
        half = {c: max(n.w for n in every if n.col == c) / 2 for c in cols}
        out = lambda c, k: max(abs(ext[id(n)][k] - (0 if k == 0 else n.w)) + n.w / 2 - half[c] for n in every if n.col == c)
        x, prev, self.gaps = 0, None, {}
        for c in cols:
            ns = [n for n in every if n.col == c]
            if prev is not None:
                lanes = 0
                for e in self.nets:
                    s = e["src"]
                    sy = s["node"].y + s["y"]
                    lanes += any((t["node"].col == c and t["side"] == "left" and (t["node"].y + t["y"] != sy or s["node"].col >= c))
                                 or (s["node"].col == prev and (t["node"].col <= prev or t["side"] in ("top", "bottom")))
                                 for t in e["sinks"])
                room = max(2 * U, U * (lanes + 1), out(prev, 2) + out(c, 0) + 8) + U * wide.get(prev, 0)
                self.gaps[prev] = (x, x + up(room))
                x += up(room)
            elif c != -1:
                x = up(max(2 * U, out(c, 0) + U))
            w = up(2 * half[c])
            for n in ns:
                port = n.type == "port"
                n.x = x if port and c == -1 else x + w - n.w if port else x + up((w - n.w) / 2)
            x += w
            prev = c
        if cols[-1] != last or ns[0].type != "port":
            x += up(out(prev, 2))
        self.w = up(max(x + (0 if ports and cols[-1] == last else 2 * U),
                        text_w(self.name, HEAD_PX, True) + text_w(self.inst or "", PIN_PX) + 48))
        for p in ports:
            if p.role == "out":
                p.x = self.w - p.w

    @staticmethod
    def label_w(e):
        w = text_w(e["label"], WIRE_PX, True) if e["label"] else 0
        if e["show"]:
            w += (6 if w else 0) + 12 + text_w(e["bits"], PIN_PX)
        return w

    # ---- routing: a maze router that renegotiates shared tracks

    def route(self, rounds):
        gw, gh = self.w // U, self.h // U
        every = list(self.nodes.values()) + list(self.ports.values())
        blocked, soft = set(), {}
        for n in every:
            for k, (x0, y0, x1, y1) in enumerate([(0, 0, n.w, n.h)] + n.halo):
                for gx in range(math.ceil((n.x + x0) / U), math.floor((n.x + x1) / U) + 1):
                    for gy in range(math.ceil((n.y + y0) / U), math.floor((n.y + y1) / U) + 1):
                        blocked.add((gx, gy))
                    if k and y1 - y0 < U:      # text just above a wire: keep verticals out of it
                        soft[gx, math.ceil((n.y + y1) / U)] = 8
        point = lambda p: (int((p["node"].x + p["x"]) // U), int((p["node"].y + p["y"]) // U))
        for e in self.nets:
            x, y = point(e["src"])
            if e["src"]["side"] == "right":
                for i in range(1, int(self.label_w(e) // U) + 2):
                    soft[x + i, y] = max(soft.get((x + i, y), 0), 3)
        occ, hist = {}, {}

        def search(e, tree, goal, gdir, press):
            """Cheapest way from any point of the net's tree to a pin."""
            i, best, prev, heap = e["i"], {}, {}, []
            h = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1])

            def push(c, st, frm):
                if c < best.get(st, 1e18):
                    best[st], prev[st] = c, frm
                    heapq.heappush(heap, (c + h(st[0]), c, st))

            def through(p, din, dout):
                others = [m for k, m in occ.get(p, {}).items() if k != i]
                if not others:
                    return 0
                line = 10 if dout in (E, W) else 5       # mask of a wire crossing this one
                if din == dout and all(m == line for m in others):
                    return 5
                return press * (1 + hist.get(p, 0))

            def enter(p, d, c, frm):
                q = (p[0] + STEP[d][0], p[1] + STEP[d][1])
                if q != goal and (q in blocked or not (0 < q[0] < gw and 1 < q[1] < gh)):
                    return
                if q == goal and d != gdir:
                    return
                c += 1 + (soft.get(q, 0) + soft.get(p, 0)) * 0.5 * (d in (S, N))
                push(c, (q, d), frm)

            for p, m in tree.items():
                if m == 0:
                    enter(p, SIDE_DIR[e["src"]["side"]], 0, (p, None))
                elif p != e["srcpt"] and p not in e["goals"] and bin(m).count("1") < 3:
                    for d in range(4):
                        if not m >> d & 1:
                            enter(p, d, 1 + (through(p, d, (d + 1) % 4) if occ.get(p) else 0), (p, None))
            while heap:
                _, c, st = heapq.heappop(heap)
                if c > best[st]:
                    continue
                p, d = st
                if p == goal:
                    path = [p]
                    while st[1] is not None:
                        st = prev[st]
                        path.append(st[0])
                    return path[::-1]
                for nd in range(4):
                    if nd != (d + 2) % 4 and p not in tree:
                        enter(p, nd, c + (3 if nd != d else 0) + through(p, d, nd), st)
            return None

        for e in self.nets:
            e["srcpt"] = point(e["src"])
            e["goals"] = {point(t): (SIDE_DIR[t["side"]] + 2) % 4 for t in e["sinks"]}
        order = sorted(self.nets, key=lambda e: max(abs(g[0] - e["srcpt"][0]) + abs(g[1] - e["srcpt"][1]) for g in e["goals"]))
        press = 6
        for it in range(rounds):
            for e in order:
                for p in list(e.get("tree", {})):
                    occ.get(p, {}).pop(e["i"], None)
                tree = {e["srcpt"]: 0}
                near = lambda g: abs(g[0] - e["srcpt"][0]) + abs(g[1] - e["srcpt"][1])
                for g in sorted(e["goals"], key=near):
                    path = search(e, tree, g, e["goals"][g], press)
                    if not path:
                        return f"wire {e['name']}", [e["srcpt"], g]
                    for a, b in zip(path, path[1:]):
                        d = STEP.index((b[0] - a[0], b[1] - a[1]))
                        tree[a] = tree.get(a, 0) | 1 << d
                        tree[b] = tree.get(b, 0) | 1 << (d + 2) % 4
                e["tree"] = tree
                for p, m in tree.items():
                    occ.setdefault(p, {})[e["i"]] = m
            bad = [p for p, o in occ.items() if len(o) > 1 and sorted(o.values()) != [5, 10]]
            if not bad and it >= 2:
                return None, []
            for p in bad:
                hist[p] = hist.get(p, 0) + 1
            press *= 1.35
        names = {self.nets[i]["name"] for p in bad for i in occ[p]}
        return "without overlap: " + "; ".join(sorted(names)[:4]), bad

    # ---- geometry of the finished wires

    def finish(self):
        low = max(p[1] for e in self.nets for p in e["tree"]) * U if self.nets else 0
        body = max(n.y + n.extent()[3] for n in [*self.nodes.values(), *self.ports.values()])
        self.h = up(max(low + U, body + U / 2 + 4))
        for e in self.nets:
            tree, src = e["tree"], e["srcpt"]
            at = {e["srcpt"]: e["src"], **{g: t for g, t in zip([(int((t["node"].x + t["x"]) // U), int((t["node"].y + t["y"]) // U)) for t in e["sinks"]], e["sinks"])}}
            dots = [p for p, m in tree.items() if bin(m).count("1") > 2]
            e["dots"] = [(x * U, y * U) for x, y in dots]
            stops = {**{p: ("pin", t) for p, t in at.items()}, **{p: ("dot", i) for i, p in enumerate(dots)}}

            def real(p):
                if p in at:
                    q = at[p]
                    return q["node"].x + q["ax"], q["node"].y + q["ay"]
                return p[0] * U, p[1] * U

            e["edges"], todo, seen = [], [(src, d) for d in range(4) if tree[src] >> d & 1], set()
            while todo:
                p, d = todo.pop()
                if (p, d) in seen:
                    continue
                pts, q = [real(p)], p
                while True:
                    q = (q[0] + STEP[d][0], q[1] + STEP[d][1])
                    back = (d + 2) % 4
                    if q in stops:
                        break
                    nd = next(k for k in range(4) if tree[q] >> k & 1 and k != back)
                    if nd != d:
                        pts.append(real(q))
                    d = nd
                pts.append(real(q))
                seen.add((q, back))
                e["edges"].append((stops[p], stops[q], pts))
                todo += [(q, k) for k in range(4) if tree[q] >> k & 1 and k != back] if stops[q][0] == "dot" else []
        return self.labels()

    def labels(self):
        """Put each wire's name and width on a free horizontal stretch, near its source."""
        segs = [(e["i"], a, b) for e in self.nets for _, _, pts in e["edges"] for a, b in zip(pts, pts[1:])]
        boxes = []
        for n in [*self.nodes.values(), *self.ports.values()]:
            boxes += [(n.x + a, n.y + b, n.x + c, n.y + d) for a, b, c, d in [(0, 0, n.w, n.h)] + n.halo]
        hit = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

        def free(b):
            return not any(hit(b, o) for o in boxes) and not any(
                hit(b, (min(p[0], q[0]) - 3, min(p[1], q[1]) - 2, max(p[0], q[0]) + 3, max(p[1], q[1]) + 2))
                for _, p, q in segs)

        # least room to choose from goes first
        room = lambda e: max([abs(a[0] - b[0]) for _, _, pts in e["edges"] for a, b in zip(pts, pts[1:]) if a[1] == b[1]] or [0]) - self.label_w(e)
        missed = []
        for e in sorted(self.nets, key=room):
            e["tag"] = None
            full = self.label_w(e)
            if not full:
                continue
            for short in ([False, True] if e["label"] and e["show"] else [False]):
                w = full - (text_w(e["label"], WIRE_PX, True) + 6 if short else 0)
                spots = []
                for k, (_, _, pts) in enumerate(e["edges"]):
                    run = 0
                    for j, (a, b) in enumerate(zip(pts, pts[1:])):
                        if a[1] == b[1] and abs(a[0] - b[0]) >= w + 6:
                            x0, x1 = min(a[0], b[0]) + 4, max(a[0], b[0]) - w - 2
                            for s in range(int((x1 - x0) // 5) + 1):
                                x = x0 + 5 * s
                                spots.append((0 if k == j == 0 else 40 + 10 * k, abs(x - a[0]) if a[0] < b[0] else abs(a[0] - x - w), x, a[1], k, run + abs(x - a[0])))
                        run += abs(a[0] - b[0]) + abs(a[1] - b[1])
                for _, _, x, y, k, run in sorted(spots):
                    b = (x, y - 17, x + w, y - 3)
                    if free(b):
                        e["tag"] = dict(x=x, y=y, edge=k, text="" if short else e["label"], w=w, short=short)
                        boxes.append(b)
                        break
                if e["tag"]:
                    break
            if not e["tag"] or e["tag"]["short"]:
                missed.append(e)
        return missed


# ---------------------------------------------------------------- output

def wire_style(e, mark=None):
    return MARKS[mark][2] if mark else e["base"], e["sw"]


def edge_marks(e):
    """The mark of each stretch of a net: that of the sinks behind it, if they all agree."""
    def sinks(end):
        if end[0] == "pin":
            return [end[1]]
        return [t for a, b, _ in e["edges"] if a == end for t in sinks(b)]
    out = []
    for _, b, _ in e["edges"]:
        ms = {e["mark"] or e["marked"].get(id(t)) for t in sinks(b)}
        out.append(ms.pop() if len(ms) == 1 else None)
    return out


def stub_line(n, p):
    """(x0, y0, x1, y1, text x, text y, anchor) of a named stub, relative to the symbol."""
    x, y, ax, ay = p["x"], p["y"], p["ax"], p["ay"]
    return {"left": (ax, y, x - 16, y, x - 19, y, "end"), "right": (ax, y, x + 16, y, x + 19, y, "start"),
            "bottom": (x, ay, x, y + 16, x, y + 24, "middle"), "top": (x, ay, x, y - 16, x, y - 24, "middle")}[p["side"]]


def label_colour(col):
    """Names stay dark on group colours: the lighter hues are too faint for small text."""
    return INK if any(col == line for line, _ in PALETTE) else col


def style_of(n, kind):
    """(fill, stroke, width)"""
    fill, line = MARKS[n.mark][1:] if n.mark else (n.group[2], n.group[1]) if n.group else ("#FFFFFF", INK)
    if kind == "bar":
        return line, line, 1
    if kind == "port":
        return fill, line if n.mark or n.group else FRAME, 1.5
    return {"body": (fill, line, 2), "line": ("none", line, 1.6), "dot": ("#FFFFFF", line, 1.6)}[kind]


def text_colour(n, col):
    """A constant has no body to fill, so a mark colours its text."""
    return MARKS[n.mark][2] if n.mark and n.type == "const" else col


def frame_style(m, depth):
    """(fill, stroke, width)"""
    if m.mark:
        return MARKS[m.mark][1], MARKS[m.mark][2], 2
    return "#FFFFFF" if depth == 0 else "#F3F5F7" if depth % 2 else "#FFFFFF", FRAME, 2 if depth == 0 else 1.6


def compare(old, new):
    """Mark what differs between two modules: red in the old one, green in the new one."""
    def pair(a, b, set_a, set_b):
        for k in [*a, *(k for k in b if k not in a)]:
            if k not in a or k not in b or a[k][0] != b[k][0]:
                if k in a:
                    set_a(a[k][1], "removed")
                if k in b:
                    set_b(b[k][1], "added")

    def set_node(n, m):
        n.mark = m
        if n.child:
            n.child.mark = m
    pair({k: ((p.role, str(p.pins[0]["bits"])), p) for k, p in old.ports.items()},
         {k: ((p.role, str(p.pins[0]["bits"])), p) for k, p in new.ports.items()}, set_node, set_node)
    skip = ("at", "mark", "nodes", "wires")

    def key(n):      # an open module is compared by its contents
        d = {k: v for k, v in n.spec.items() if k not in skip + (("in", "out") if n.child else ())}
        return json.dumps([d, bool(n.child)], sort_keys=True)
    pair({k: (key(n), n) for k, n in old.nodes.items()}, {k: (key(n), n) for k, n in new.nodes.items()}, set_node, set_node)
    for k, n in new.nodes.items():
        if n.child and k in old.nodes and old.nodes[k].child:
            compare(old.nodes[k].child, n.child)
    ref = lambda p: (p["node"].id, p["name"])
    wires = lambda m: {(ref(e["src"]), ref(t)): (str(e["bits"]), (e, t)) for e in m.nets for t in e["sinks"]}

    def set_wire(w, m):
        w[0]["marked"][id(w[1])] = m
    pair(wires(old), wires(new), set_wire, set_wire)
    stubs = lambda m: {ref(p): (p["stub"], p) for n in m.nodes.values() for p in n.pins if p["stub"]}

    def set_stub(p, m):
        p["look"] = (MARKS[m][2], p.get("look", (INK, BIT))[1])
    pair(stubs(old), stubs(new), set_stub, set_stub)


def key_line(k, groups):
    """(colour, width) of the key sample for a group or a line type."""
    if k in groups:
        return groups[k][1], BUS
    return (FRAME if groups else CTL) if k == "ctl" else INK, BUS if k == "bus" else BIT


def legend(tops, right, focus, groups):
    """Marks and line types in use: (mark or line, name, x, y) and the total height."""
    marks, lines, used = set(), set(), set()

    def walk(m):
        marks.add(m.mark)
        for n in [*m.nodes.values(), *m.ports.values()]:
            marks.add(n.mark)
            lines.update("ctl" for p in n.pins if p.get("look", (INK,))[0] in (CTL, FRAME))
            if n.child:
                walk(n.child)
        for e in m.nets:
            ms = edge_marks(e)
            marks.update(ms)
            if e["group"]:
                used.add(e["group"][1])
            if None in ms and not e["group"]:      # a group has its own key entry
                lines.add("ctl" if e["kind"] == "control" else "bit" if e["sw"] == BIT else "bus")
    for m in tops:
        walk(m)
    names = {"bus": "Bus", "bit": "Single bit", "ctl": "Control signal"}
    items = [(k, MARKS[k][0] or focus, 16) for k in MARKS if k in marks]
    items += [(k, g[0], 28) for k, g in groups.items() if g[1] in used]
    items += [(k, names[k], 28) for k in names if k in lines]
    out, x, y = [], 0, 0
    for k, name, icon in items:
        w = icon + 8 + text_w(name, PIN_PX) + 22
        if x and x + w - 22 > right:
            x, y = 0, y + 24
        out.append((k, name, x, y, icon))
        x += w
    return out, y + 16


def svg_path(cmds, ox=0, oy=0):
    o = []
    for c in cmds:
        o.append(c[0] + " ".join(num(v + (oy if i % 2 else ox)) for i, v in enumerate(c[1:])))
    return "".join(o)


def to_svg(title, panels, key, w, h, x0, ky, groups):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {num(w)} {num(h)}" width="{num(w)}" height="{num(h)}" '
         f'role="img" aria-labelledby="t" font-family="{FONT}">', f'<title id="t">{escape(title)}</title>',
         f'<rect width="{num(w)}" height="{num(h)}" fill="#FFFFFF"/>']

    def text(s, x, y, anchor="middle", px=PIN_PX, bold=False, col=INK):
        o.append(f'<text x="{num(x)}" y="{num(y + px * 0.35)}" font-size="{px}" text-anchor="{anchor}"'
                 + (' font-weight="700"' if bold else "") + f' fill="{col}">{escape(str(s))}</text>')

    def dash(mark):
        return f' stroke-dasharray="{DASH}"' if mark == "removed" else ""

    def module(m, ox, oy, depth):
        fill, line, sw = frame_style(m, depth)
        o.append(f'<rect x="{num(ox)}" y="{num(oy)}" width="{m.w}" height="{m.h}" fill="{fill}" '
                 f'stroke="{line}" stroke-width="{sw}"{dash(m.mark)}/>')
        text(m.name, ox + 12, oy + 20, "start", HEAD_PX, True)
        if m.inst:
            text(m.inst, ox + 12 + text_w(m.name, HEAD_PX, True) + 8, oy + 20, "start", PIN_PX, col=FRAME)
        for e in sorted(m.nets, key=lambda e: -e["sw"]):
            for (_, end, pts), mark in sorted(zip(e["edges"], edge_marks(e)), key=lambda z: bool(z[1])):
                col, sw = wire_style(e, mark)
                o.append(f'<path d="{svg_path([("M" if i == 0 else "L", *p) for i, p in enumerate(pts)], ox, oy)}" '
                         f'fill="none" stroke="{col}" stroke-width="{sw}"{dash(mark)}/>')
            for (x, y), col in zip(e["dots"], dot_colours(e)):
                o.append(f'<circle cx="{num(ox + x)}" cy="{num(oy + y)}" r="{4.5 if e["sw"] == BUS else 3.5}" fill="{col}"/>')
        for n in [*m.nodes.values(), *m.ports.values()]:
            nx, ny = ox + n.x, oy + n.y
            for p in n.pins:
                if p["stub"]:
                    a, b, c, d, tx, ty, anchor = stub_line(n, p)
                    col, sw = p.get("look", (INK, BIT))
                    o.append(f'<path d="M{num(nx + a)} {num(ny + b)}L{num(nx + c)} {num(ny + d)}" stroke="{col}" stroke-width="{sw}"/>')
                    text(p["stub"], nx + tx, ny + ty, anchor, col=label_colour(col))
            if n.child:
                module(n.child, nx, ny, depth + 1)
            for pr in n.prims:
                fill, edge, sw = style_of(n, pr[0])
                if pr[0] == "dot":
                    o.append(f'<circle cx="{num(nx + pr[1])}" cy="{num(ny + pr[2])}" r="{pr[3]}" fill="{fill}" stroke="{edge}" stroke-width="{sw}"/>')
                else:
                    o.append(f'<path d="{svg_path(pr[1], nx, ny)}" fill="{fill}" stroke="{edge}" stroke-width="{sw}"{dash(n.mark)}/>')
            for s, x, y, anchor, px, bold, col in n.texts:
                col = text_colour(n, col)
                text(s, nx + x, ny + y, anchor, px, bold, col)
        for e in m.nets:
            t = e["tag"]
            if t:
                col, _ = wire_style(e, edge_marks(e)[t["edge"]])
                x, y = ox + t["x"], oy + t["y"]
                if t["text"]:
                    text(t["text"], x, y - 9, "start", WIRE_PX, True, label_colour(col))
                    x += text_w(t["text"], WIRE_PX, True) + 6
                if e["show"]:
                    o.append(f'<path d="M{num(x)} {num(y + 6)}L{num(x + 8)} {num(y - 6)}" stroke="{col}" stroke-width="1.5"/>')
                    text(e["bits"], x + 10, y - 9, "start", PIN_PX, False, label_colour(col))

    if title != panels[0][2].name:
        text(title, x0, 28, "start", 22, True)
    for _, head, m, y in panels:
        if head:
            text(head, x0, y - 13, "start", HEAD_PX, True)
        module(m, x0, y, 0)
    for k, name, x, y, icon in key:
        x, y = x + x0, y + ky
        if k in MARKS:
            o.append(f'<rect x="{num(x)}" y="{num(y)}" width="16" height="16" fill="{MARKS[k][1]}" stroke="{MARKS[k][2]}" stroke-width="1.5"{dash(k)}/>')
        else:
            col, sw = key_line(k, groups)
            o.append(f'<path d="M{num(x)} {num(y + 8)}h28" stroke="{col}" stroke-width="{sw}"/>')
        text(name, x + icon + 8, y + 8, "start", PIN_PX)
    return "\n".join(o + ["</svg>", ""])


def stencil(n, w, h):
    """The symbol as a draw.io stencil, so it stays one recolourable, resizable cell."""
    def path(cmds):
        r = ["<path>"]
        for c in cmds:
            v = [num(x) for x in c[1:]]
            r.append({"M": '<move x="{}" y="{}"/>', "L": '<line x="{}" y="{}"/>', "Z": "<close/>",
                      "Q": '<quad x1="{}" y1="{}" x2="{}" y2="{}"/>',
                      "C": '<curve x1="{}" y1="{}" x2="{}" y2="{}" x3="{}" y3="{}"/>'}[c[0]].format(*v))
        return "".join(r) + "</path>"
    bg, fg = "", ""
    for pr in n.prims:
        if pr[0] in ("body", "bar", "port"):
            bg = path(pr[1])
        elif pr[0] == "line":
            fg += path(pr[1]) + "<stroke/>"
        else:
            _, x, y, r = pr
            fg += f'<fillcolor color="#FFFFFF"/><ellipse x="{num(x - r)}" y="{num(y - r)}" w="{2 * r}" h="{2 * r}"/><fillstroke/>'
    xml = (f'<shape name="{n.type}" w="{w}" h="{h}" aspect="variable" strokewidth="inherit"><background>{bg}</background>'
           f'<foreground><fillstroke/>{fg}</foreground></shape>')
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.b64encode(c.compress(quote(xml, safe="~()*!.'").encode()) + c.flush()).decode()


def dot_colours(e):
    """A junction takes the colour of the wire that arrives at it."""
    ms = edge_marks(e)
    return [wire_style(e, next(m for (_, b, _), m in zip(e["edges"], ms) if b == ("dot", i)))[0] for i in range(len(e["dots"]))]


def to_drawio(title, panels, key, w, h, x0, ky, groups):
    o = []
    dash = lambda mark: f"dashed=1;dashPattern={DASH};fixDash=1;" if mark == "removed" else ""
    font = "fontFamily=Arial;"

    def vertex(i, value, style, x, y, vw, vh, parent="1", extra=""):
        o.append(f'<mxCell id={quoteattr(i)} value={quoteattr(escape(str(value)))} style={quoteattr(style)} vertex="1" {extra}'
                 f'parent={quoteattr(parent)}><mxGeometry x="{num(x)}" y="{num(y)}" width="{num(vw)}" height="{num(vh)}" as="geometry"/></mxCell>')

    def text(i, s, x, y, anchor, px, bold, col, parent, part=True, pad=0):
        """pad keeps a gap between the text and a wire that ends on its box."""
        tw = text_w(s, px, bold) + 4
        left = {"start": x, "middle": x - tw / 2, "end": x - tw}[anchor]
        left -= pad if anchor == "start" else 0
        tw += pad if anchor != "middle" else 0
        al = {"start": "left", "middle": "center", "end": "right"}[anchor]
        vertex(i, s, f"text;html=1;align={al};verticalAlign=middle;spacing=0;spacingLeft={pad};spacingRight={pad};{font}fontSize={px};fontStyle={int(bold)};fontColor={col};"
               + ("part=1;connectable=0;movable=0;" if part else ""), left, y - 9, tw, 18, parent)

    def edge(i, parent, a, b, pts, col, sw, extra=""):
        """a and b are (cell id, x fraction, y fraction)."""
        st = f"html=1;edgeStyle=orthogonalEdgeStyle;rounded=0;endArrow=none;startArrow=none;strokeColor={col};strokeWidth={sw};{extra}"
        for side, (_, fx, fy) in (("exit", a), ("entry", b)):
            st += f"{side}X={fx:.5g};{side}Y={fy:.5g};{side}Dx=0;{side}Dy=0;{side}Perimeter=0;"
        way = "".join(f'<mxPoint x="{num(x)}" y="{num(y)}"/>' for x, y in pts[1:-1])
        o.append(f'<mxCell id={quoteattr(i)} style={quoteattr(st)} edge="1" parent={quoteattr(parent)} source={quoteattr(a[0])} target={quoteattr(b[0])}>'
                 f'<mxGeometry relative="1" as="geometry">' + (f'<Array as="points">{way}</Array>' if way else "") + '</mxGeometry></mxCell>')

    def module(m, mid, ox, oy, parent, depth):
        fill, line, sw = frame_style(m, depth)
        name = f"<b>{escape(m.name)}</b>" + (f'&nbsp;&nbsp;<font style="font-size:{PIN_PX}px" color="{FRAME}">{escape(m.inst)}</font>' if m.inst else "")
        o.append(f'<mxCell id={quoteattr(mid)} value={quoteattr(name)} style="html=1;container=1;collapsible=0;recursiveResize=0;rounded=0;'
                 f'fillColor={fill};strokeColor={line};strokeWidth={sw};{dash(m.mark)}verticalAlign=top;align=left;'
                 f'spacingLeft=10;spacingTop=5;{font}fontSize={HEAD_PX};fontColor={INK};" vertex="1" parent={quoteattr(parent)}>'
                 f'<mxGeometry x="{num(ox)}" y="{num(oy)}" width="{m.w}" height="{m.h}" as="geometry"/></mxCell>')
        sid = lambda n: f"{mid}/{n.id}"

        def end(kind, ref, e):
            if kind == "dot":
                return f"{mid}/net{e['i']}-dot{ref}", 0.5, 0.5
            n = ref["node"]
            if n.child:   # attach to the child's own port, which moves with it
                return f"{sid(n)}/{ref['name']}", 0 if ref["side"] == "left" else 1, 0.5
            return sid(n), ref["ax"] / n.w, ref["ay"] / n.h

        for n in [*m.nodes.values(), *m.ports.values()]:
            if n.child:
                module(n.child, sid(n), n.x, n.y, mid, depth + 1)
            elif n.prims:
                fill, col, sw = style_of(n, n.prims[0][0])
                pts = ",".join(f"[{p['ax'] / n.w:.4g},{p['ay'] / n.h:.4g},0]" for p in n.pins)
                vertex(sid(n), "", f"shape=stencil({stencil(n, n.w, n.h)});html=1;fillColor={fill};strokeColor={col};strokeWidth={sw};{dash(n.mark)}"
                       f"points=[{pts}];", n.x, n.y, n.w, n.h, mid)
            else:
                vertex(sid(n), "", "html=1;fillColor=none;strokeColor=none;", n.x, n.y, n.w, n.h, mid)
            for i, (s, x, y, anchor, px, bold, col) in enumerate(n.texts):
                col = text_colour(n, col)
                text(f"{sid(n)}-t{i}", s, x, y, anchor, px, bold, col, sid(n))
            for i, p in enumerate(n.pins):
                if p["stub"]:
                    a, b, c, d, tx, ty, anchor = stub_line(n, p)
                    col, sw = p.get("look", (INK, BIT))
                    tid = f"{sid(n)}-s{i}"
                    at = end("pin", p, None)
                    tw = text_w(p["stub"], PIN_PX) + 4
                    host, hx, hy = (at[0], 0, 10 - p["y"]) if n.child else (sid(n), 0, 0)
                    text(tid, p["stub"], hx + tx, hy + ty, anchor, PIN_PX, False, label_colour(col), host,
                         pad=0 if anchor == "middle" else 3)
                    edge(tid + "-w", mid, at, (tid, *{"left": (1, .5), "right": (0, .5), "bottom": (.5, 0), "top": (.5, 1)}[p["side"]]),
                         [], col, sw)
        for e in m.nets:
            marks = edge_marks(e)
            for i, ((x, y), col) in enumerate(zip(e["dots"], dot_colours(e))):
                r = 4.5 if e["sw"] == BUS else 3.5
                vertex(f"{mid}/net{e['i']}-dot{i}", "", f"ellipse;html=1;fillColor={col};strokeColor=none;resizable=0;", x - r, y - r, 2 * r, 2 * r, mid)
            for k, (a, b, pts) in enumerate(e["edges"]):
                eid = f"{mid}/net{e['i']}-{k}"
                col, sw = wire_style(e, marks[k])
                edge(eid, mid, end(*a, e), end(*b, e), pts, col, sw, dash(marks[k]))
                t = e["tag"]
                if not t or t["edge"] != k:
                    continue
                # labels are children of the wire, so they move with it
                total = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(pts, pts[1:]))

                def on_wire(i, value, style, x, dy, ww, hh):
                    run = 0
                    for p, q in zip(pts, pts[1:]):
                        if p[1] == q[1] == t["y"] and min(p[0], q[0]) <= x <= max(p[0], q[0]):
                            break
                        run += abs(p[0] - q[0]) + abs(p[1] - q[1])
                    rel = (run + abs(x - p[0])) / total * 2 - 1
                    size = f'width="{ww}" height="{hh}" ' if ww else ""
                    o.append(f'<mxCell id={quoteattr(i)} value={quoteattr(escape(str(value)))} style={quoteattr(style)} vertex="1" connectable="0" '
                             f'parent={quoteattr(eid)}><mxGeometry x="{rel:.5f}" {size}relative="1" as="geometry"><mxPoint x="{-ww / 2 if ww else 0:g}" y="{dy}" as="offset"/></mxGeometry></mxCell>')
                x = t["x"]
                ls = "edgeLabel;html=1;resizable=0;align=center;verticalAlign=middle;labelBackgroundColor=none;" + font + f"fontColor={label_colour(col)};"
                if t["text"]:
                    tw = text_w(t["text"], WIRE_PX, True)
                    on_wire(eid + "-name", t["text"], ls + f"fontSize={WIRE_PX};fontStyle=1;", x + tw / 2, -9, 0, 0)
                    x += tw + 6
                if e["show"]:
                    on_wire(eid + "-tick", "", f"shape=stencil({SLASH});strokeColor={col};strokeWidth=1.5;fillColor=none;", x + 4, -6, 8, 12)
                    bw = text_w(e["bits"], PIN_PX)
                    on_wire(eid + "-bits", e["bits"], ls + f"fontSize={PIN_PX};", x + 10 + bw / 2, -9, 0, 0)

    if title != panels[0][2].name:
        text("title", title, x0, 28, "start", 22, True, INK, "1", part=False)
    for i, head, m, y in panels:
        if head:
            text(f"{i}-head", head, x0, y - 13, "start", HEAD_PX, True, INK, "1", part=False)
        module(m, i, x0, y, "1", 0)
    for i, (k, name, x, y, icon) in enumerate(key):
        x, y = x + x0, y + ky
        if k in MARKS:
            vertex(f"key-{i}", "", f"html=1;fillColor={MARKS[k][1]};strokeColor={MARKS[k][2]};strokeWidth=1.5;{dash(k)}", x, y, 16, 16)
        else:
            col, sw = key_line(k, groups)
            o.append(f'<mxCell id="key-{i}" style="html=1;endArrow=none;strokeColor={col};strokeWidth={sw};" '
                     f'edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="{num(x)}" y="{num(y + 8)}" as="sourcePoint"/>'
                     f'<mxPoint x="{num(x + 28)}" y="{num(y + 8)}" as="targetPoint"/></mxGeometry></mxCell>')
        text(f"key-{i}-text", name, x + icon + 8, y + 8, "start", PIN_PX, False, INK, "1", part=False)
    return (f'<mxfile host="app.diagrams.net"><diagram id="rtl" name={quoteattr(title)}><mxGraphModel dx="{num(w)}" dy="{num(h)}" '
            f'grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{num(w)}" '
            f'pageHeight="{num(h)}" background="#FFFFFF" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>\n'
            + "\n".join(o) + "\n</root></mxGraphModel></diagram></mxfile>\n")


def _slash():
    n = Node("s", "slash", 8, 12)
    n.prims = [("line", [("M", 0, 12), ("L", 8, 0)])]
    return stencil(n, 8, 12)


SLASH = _slash()


def read(path):
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    spec.setdefault("name", spec.get("module") or Path(path).stem)
    spec.pop("module", None)
    names = spec.get("groups", {})
    if not isinstance(names, dict) or len(names) > len(PALETTE):
        raise SpecError(f"'groups' maps a wire group to its name in the key, with at most {len(PALETTE)} groups; "
                        "merge related groups, or leave the least important wires dark")
    groups = {k: (v, *PALETTE[i]) for i, (k, v) in enumerate(names.items())}
    top = Module(spec, {"clk": "clk", "rst": None, "focus": spec.get("focus"), "groups": groups})
    top.solve()
    top.tint()
    return spec, top


def main():
    ap = argparse.ArgumentParser(description="Render an RTL block diagram spec to .drawio and .svg")
    ap.add_argument("spec")
    ap.add_argument("--before", metavar="OLD", help="older version of the spec: draws both, removed parts red and added parts green")
    ap.add_argument("-o", "--out", help="output path without extension (default: next to the spec)")
    args = ap.parse_args()
    try:
        spec, top = read(args.spec)
        old = read(args.before)[1] if args.before else None
    except (SpecError, json.JSONDecodeError) as e:
        print(f"error: {e}\nNothing written.", file=sys.stderr)
        return 1
    tops = [old, top] if old else [top]
    for w in dict.fromkeys(w for m in tops for w in m.warn):
        print(f"warning: {w}", file=sys.stderr)
    title = spec.get("title", top.name)
    wide = max(400, *(m.w for m in tops))
    if wide > 1600:
        print(f"warning: the drawing is {wide} px wide, so its text gets small on a page; stack parts in rows, "
              "group them into submodules, or tag control wires", file=sys.stderr)
    x0, y, panels = 24, 24 if title == tops[0].name else 52, []
    if old:
        compare(old, top)
        for i, head, m in (("before", "Before", old), ("after", "After", top)):
            panels.append((i, head, m, y + 26))
            y += 26 + m.h + 22
    else:
        panels.append(("top", "", top, y))
        y += top.h + 18
    if old or top.marked():
        for m in tops:
            m.ungroup()
    groups = top.ctx["groups"]
    for k, g in groups.items():
        if not (old or top.marked()) and f'"group": "{k}"' not in json.dumps(spec):
            print(f"warning: group '{k}' has no wires", file=sys.stderr)
    key, kh = legend(tops, wide, spec.get("focus"), groups)
    w, h = wide + 48, y + kh + 24
    base = Path(args.out) if args.out else Path(args.spec).with_suffix("")
    if old and not args.out:
        base = base.with_name(base.name + "_diff")
    base.parent.mkdir(parents=True, exist_ok=True)
    for ext, fn in ((".drawio", to_drawio), (".svg", to_svg)):
        f = base.with_name(base.name + ext)
        f.write_text(fn(title, panels, key, w, h, x0, y, groups), encoding="utf-8")
        print(f"wrote {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
