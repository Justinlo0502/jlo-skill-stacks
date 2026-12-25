#!/usr/bin/env python3
"""Render an embedded block diagram spec (JSON) to editable .drawio and .svg.

    python render.py board.json              writes board.drawio and board.svg
    python render.py board.json -o out/name  writes out/name.drawio and out/name.svg

Blocks sit on a column/row grid. The script sizes them, routes every link at
right angles, and refuses to write a drawing whose lines run through blocks or
whose labels collide. Exit codes: 0 written, 1 layout or spec problem.

Standard library only. Connector rules are adapted from diagram-design by
Cathryn Lavery (MIT, see ../LICENSE-diagram-design).
"""
import argparse
import json
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

# kind: (legend name, fill, border, text)
KINDS = {
    "controller": ("Controller", "#B9C9DE", "#56708F", "#1B1F24"),
    "radio":      ("Radio", "#D3C8E6", "#7A68A0", "#1B1F24"),
    "sensor":     ("Sensor", "#C5DCC6", "#5F8A66", "#1B1F24"),
    "analog":     ("Analog / converter", "#BCDCDC", "#4C8489", "#1B1F24"),
    "transceiver": ("Bus transceiver", "#D3D7DC", "#6E7884", "#1B1F24"),
    "display":    ("Display / UI", "#C6DDF2", "#5B87AE", "#1B1F24"),
    "memory":     ("Memory", "#E8C9D8", "#9C6480", "#1B1F24"),
    "power":      ("Power", "#EDC8C1", "#AB645A", "#1B1F24"),
    "actuator":   ("Driver / actuator", "#EFDBB5", "#97753A", "#1B1F24"),
    "external":   ("Off-board", "#FFFFFF", "#7B838D", "#1B1F24"),
}
# type: (legend name, colour, stroke width, dash)
LINKS = {
    "digital": ("Digital", "#3A414A", 2, ""),
    "analog":  ("Analog", "#3B777C", 2, "7 4"),
    "power":   ("Power", "#A5574D", 3.5, ""),
    "rf":      ("RF", "#735F9C", 2, "2 4"),
}
INK, FRAME, FONT = "#1B1F24", "#6B7480", "Arial, Helvetica, sans-serif"
MARGIN, LANE, ARROW, PORT = 40, 16, 16, 28
ROW_H, MIN_COL_GAP, MIN_ROW_GAP = 72, 96, 32
NAME_PX, DESC_PX, LABEL_PX = 16, 12, 13
GROUP_PAD, GROUP_HEAD = 20, 24


class SpecError(Exception):
    pass


def text_w(s, px, bold=False):
    """Conservative Arial width, so text still fits with a substitute font."""
    w = 0.0
    for c in s:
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


def up(v, step=8):
    return int(math.ceil(v / step) * step)


def as_list(v):
    return v if isinstance(v, list) else [v]


# ---------------------------------------------------------------- spec

def load(path):
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    if not spec.get("blocks"):
        raise SpecError("spec has no blocks")
    blocks, cells = {}, {}
    for b in spec["blocks"]:
        for key in ("id", "name", "kind", "at"):
            if key not in b:
                raise SpecError(f"block {b.get('id', b)}: missing '{key}'")
        if b["id"] in blocks:
            raise SpecError(f"block id '{b['id']}' is used twice")
        if b["kind"] not in KINDS:
            raise SpecError(f"block '{b['id']}': kind '{b['kind']}' is not one of {', '.join(KINDS)}")
        (c, r), (cs, rs) = b["at"], b.get("span", [1, 1])
        if min(c, r) < 0 or min(cs, rs) < 1:
            raise SpecError(f"block '{b['id']}': 'at' starts at 0 and 'span' at 1")
        b = dict(b, c0=c, c1=c + cs - 1, r0=r, r1=r + rs - 1)
        for cc in range(c, c + cs):
            for rr in range(r, r + rs):
                if (cc, rr) in cells:
                    raise SpecError(f"blocks '{cells[cc, rr]}' and '{b['id']}' share column {cc}, row {rr}")
                cells[cc, rr] = b["id"]
        blocks[b["id"]] = b
    links = []
    for i, l in enumerate(spec.get("links", [])):
        l = dict(l, i=i, to=as_list(l.get("to", [])))
        for x in [l.get("from")] + l["to"]:
            if x not in blocks:
                raise SpecError(f"link {i} ({l.get('label', '')}): no block with id '{x}'")
        if not l["to"] or l["from"] in l["to"] or len(set(l["to"])) != len(l["to"]):
            raise SpecError(f"link {i}: 'to' must name one or more different blocks other than 'from'")
        l.setdefault("type", "digital")
        l.setdefault("dir", "forward")
        l.setdefault("label", "")
        if l["type"] not in LINKS:
            raise SpecError(f"link {i}: type '{l['type']}' is not one of {', '.join(LINKS)}")
        if l["dir"] not in ("forward", "back", "both", "none"):
            raise SpecError(f"link {i}: dir must be forward, back, both or none")
        if l.get("bits"):
            l["label"] = f"{l['label']} {l['bits']}b".strip()
        links.append(l)
    groups = []
    owner = {}
    for g in spec.get("groups", []):
        for x in g["contains"]:
            if x not in blocks:
                raise SpecError(f"group '{g['name']}': no block with id '{x}'")
            if x in owner:
                raise SpecError(f"block '{x}' is in two groups; groups do not nest")
            owner[x] = g["name"]
        m = [blocks[x] for x in g["contains"]]
        g = dict(g, c0=min(b["c0"] for b in m), c1=max(b["c1"] for b in m),
                 r0=min(b["r0"] for b in m), r1=max(b["r1"] for b in m))
        for b in blocks.values():
            if b["id"] not in g["contains"] and overlap(b, g, "c") and overlap(b, g, "r"):
                raise SpecError(f"block '{b['id']}' sits inside group '{g['name']}' but is not in it; move it out")
        groups.append(g)
    return spec, blocks, links, groups


def overlap(a, b, ax):
    return a[ax + "0"] <= b[ax + "1"] and b[ax + "0"] <= a[ax + "1"]


# ---------------------------------------------------------------- layout

def classify(links, blocks):
    """Choose an axis for each link: 'c' runs across columns, 'r' across rows."""
    for l in links:
        a, ts = blocks[l["from"]], [blocks[t] for t in l["to"]]

        def side(ax):
            if all(t[ax + "0"] > a[ax + "1"] for t in ts) and len({t[ax + "0"] for t in ts}) == 1:
                return 1
            if all(t[ax + "1"] < a[ax + "0"] for t in ts) and len({t[ax + "1"] for t in ts}) == 1:
                return -1
            return 0
        sc, sr = side("c"), side("r")
        if len(ts) == 1 and overlap(a, ts[0], "c"):
            sc = 0
        if not sc and not sr:
            raise SpecError(f"link {l['from']} -> {', '.join(l['to'])}: put all blocks on a shared bus in one "
                            "column beside the source, or one row above or below it, or split the link")
        l["ax"], l["s"] = ("c", sc) if sc else ("r", sr)
        o = "r" if l["ax"] == "c" else "c"
        l["straight"] = [t["id"] for t in ts if overlap(a, t, o)]
        l["elbow"] = len(ts) == 1 and not l["straight"]
        t = ts[0]
        # the gap next to the target column/row carries the bend and the label
        l["gap"] = t[l["ax"] + "0"] - 1 if l["s"] > 0 else t[l["ax"] + "1"]
        l["lw"] = text_w(l["label"], LABEL_PX, True)
        # the bus-width slash sits on the line just before the label
        l["tick"] = l["lw"] / 2 + 10 if l["ax"] == "c" else 0


def layout(blocks, links, groups):
    ncol = max(b["c1"] for b in blocks.values()) + 1
    nrow = max(b["r1"] for b in blocks.values()) + 1
    n = {"c": ncol, "r": nrow}

    size = {"c": [136] * ncol, "r": [ROW_H] * nrow}
    for b in blocks.values():
        need = max(text_w(b["name"], NAME_PX, True), text_w(b.get("desc", ""), DESC_PX)) + 32
        for c in range(b["c0"], b["c1"] + 1):
            size["c"][c] = max(size["c"][c], up(need / (b["c1"] - b["c0"] + 1)))
    # room for several ports on one side of a block
    for ax, o in (("c", "r"), ("r", "c")):
        for b in blocks.values():
            for s in (1, -1):
                k = [l for l in links if l["ax"] == ax and
                     ((b["id"] in l["to"] and l["s"] == -s) or (b["id"] == l["from"] and l["s"] == s))]
                if ax == "c":
                    need = PORT * (len(k) + 1)
                else:
                    need = sum(l["lw"] + 24 for l in k)
                span = b[o + "1"] - b[o + "0"] + 1
                for i in range(b[o + "0"], b[o + "1"] + 1):
                    size[o][i] = max(size[o][i], up(need / span))

    pad = {}
    for ax in "cr":
        for g in range(-1, n[ax]):
            lo = GROUP_PAD if any(x[ax + "1"] == g for x in groups) else 0
            hi = (GROUP_PAD + (GROUP_HEAD if ax == "r" else 0)) if any(x[ax + "0"] == g + 1 for x in groups) else 0
            pad[ax, g] = (lo, hi)
    gap = {}
    for ax in "cr":
        for g in range(n[ax] - 1):
            here = [l for l in links if l["ax"] == ax and l["gap"] == g]
            lanes = {1: 0, -1: 0, "e1": 0, "e-1": 0}
            for l in here:
                if l["elbow"]:
                    l["lane"] = lanes[f"e{l['s']}"]
                    lanes[f"e{l['s']}"] += 1
                elif len(l["to"]) > 1:
                    l["lane"] = lanes[l["s"]]
                    lanes[l["s"]] += 1
            # lanes that sit at the low end and the high end of the gap
            lo_n = lanes["e1"] + lanes[-1]
            hi_n = lanes["e-1"] + lanes[1]
            lo, hi = pad[ax, g]
            lo_z = lo + ARROW + (12 + LANE * lo_n if lo_n else 0)
            hi_z = hi + ARROW + (12 + LANE * hi_n if hi_n else 0)
            mid = max([l["lw"] + (28 if l.get("bits") else 0) for l in here] or [0]) + 12 if ax == "c" else (22 if here else 0)
            w = lo_z + mid + hi_z if here else lo + hi + 24
            w = up(max(w, MIN_COL_GAP if ax == "c" and here else MIN_ROW_GAP))
            gap[ax, g] = (w, lo_z, hi_z)

    start = {"c": [], "r": []}
    for ax in "cr":
        p = MARGIN + pad[ax, -1][1]
        for i in range(n[ax]):
            start[ax].append(p)
            p += size[ax][i] + (gap[ax, i][0] if i < n[ax] - 1 else 0)
        start[ax + "end"] = p + pad[ax, n[ax] - 1][0]
    for b in blocks.values():
        b["x0"], b["x1"] = start["c"][b["c0"]], start["c"][b["c1"]] + size["c"][b["c1"]]
        b["y0"], b["y1"] = start["r"][b["r0"]], start["r"][b["r1"]] + size["r"][b["r1"]]
    for g in groups:
        g["x0"] = start["c"][g["c0"]] - GROUP_PAD
        g["x1"] = start["c"][g["c1"]] + size["c"][g["c1"]] + GROUP_PAD
        g["y0"] = start["r"][g["r0"]] - GROUP_PAD - GROUP_HEAD
        g["y1"] = start["r"][g["r1"]] + size["r"][g["r1"]] + GROUP_PAD
    gpos = {}
    for (ax, g), (w, lo_z, hi_z) in gap.items():
        g0 = start[ax][g] + size[ax][g]
        gpos[ax, g] = (g0, g0 + w, g0 + lo_z, g0 + w - hi_z, *pad[ax, g])
    return gpos, start["cend"], start["rend"]


def route(blocks, links, gpos):
    """Give every link tree edges, junctions and a label. Points are (u, v):
    u runs along the link axis, v across it."""
    used = {}

    def lohi(b, ax):
        return (b["x0"], b["x1"]) if ax == "c" else (b["y0"], b["y1"])

    def take(bid, ax, s, v, lo, hi, step):
        """Free port on one side of a block, as close to v as possible."""
        taken = used.setdefault((bid, ax, s), [])
        for k in range(400):
            for cand in (v + k, v - k):
                if lo + 10 <= cand <= hi - 10 and all(abs(cand - t) >= step for t in taken):
                    return cand
        raise SpecError(f"block '{bid}' has too many links on one side; give it a larger span")

    def claim(bid, ax, s, v):
        used.setdefault((bid, ax, s), []).append(v)

    # Straight links first: spread the ports of every block pair around the shared centre.
    pairs = {}
    for l in links:
        for t in l["straight"]:
            pairs.setdefault((l["ax"], *sorted((l["from"], t))), []).append((l, t))
    ports = {}
    for (ax, a, b), ls in pairs.items():
        o = "r" if ax == "c" else "c"
        (a0, a1), (b0, b1) = lohi(blocks[a], o), lohi(blocks[b], o)
        lo, hi = max(a0, b0), min(a1, b1)
        step = PORT if ax == "c" else max(l["lw"] for l, _ in ls) + 24
        for k, (l, t) in enumerate(ls):
            v = (lo + hi) / 2 + (k - (len(ls) - 1) / 2) * step
            ports[l["i"], t] = v
            claim(t, ax, -l["s"], v)
            if t == l["straight"][0]:
                claim(l["from"], ax, l["s"], v)

    for l in links:
        ax, s = l["ax"], l["s"]
        o = "r" if ax == "c" else "c"
        a = blocks[l["from"]]
        a0, a1 = lohi(a, o)
        ua = lohi(a, ax)[1 if s > 0 else 0]
        g0, g1, z0, z1, plo, phi = gpos[ax, l["gap"]]
        step = PORT if ax == "c" else 40
        ends = []
        for t in l["to"]:
            b0, b1 = lohi(blocks[t], o)
            if (l["i"], t) not in ports:
                v = take(t, ax, -s, (b0 + b1) / 2, b0, b1, step)
                claim(t, ax, -s, v)
                ports[l["i"], t] = v
            ends.append((lohi(blocks[t], ax)[0 if s > 0 else 1], ports[l["i"], t], t))
        if l["straight"]:
            va = ports[l["i"], l["straight"][0]]
        else:
            tv = sum(e[1] for e in ends) / len(ends)
            va = take(l["from"], ax, s, a1 - 20 if tv > a1 else a0 + 20 if tv < a0 else tv, a0, a1, step)
            claim(l["from"], ax, s, va)

        l["junctions"], l["edges"] = [], []
        zone = (z0 + z1) / 2
        if len(ends) == 1:
            ub, vb, t = ends[0]
            if abs(vb - va) < 0.5:
                l["edges"].append((("b", l["from"]), ("b", t), [(ua, va), (ub, vb)]))
            else:
                near = 12 + LANE * l["lane"] + ARROW
                m = g0 + plo + near if s > 0 else g1 - phi - near
                l["edges"].append((("b", l["from"]), ("b", t), [(ua, va), (m, va), (m, vb), (ub, vb)]))
            l["label_at"] = (zone, vb)
        else:
            near = 12 + LANE * l["lane"] + ARROW
            m = g1 - phi - near if s > 0 else g0 + plo + near
            vs = {round(v, 2) for _, v, _ in ends} | {round(va, 2)}
            order = sorted(vs)
            here = {round(v, 2): (u, t) for u, v, t in ends}
            nodes = {}
            for k, v in enumerate(order):
                arms = (k > 0) + (k < len(order) - 1) + (v in here) + (v == round(va, 2))
                if arms > 2:
                    nodes[v] = len(l["junctions"])
                    l["junctions"].append((m, v))
            vroot = round(va, 2)

            def walk(v, d, prev, pts):
                """Follow the trunk from v in direction d, emitting one edge per hop."""
                k = order.index(v) + d
                if not 0 <= k < len(order):
                    return
                w = order[k]
                pts = pts + [(m, w)]
                if w in nodes:
                    l["edges"].append((prev, ("j", nodes[w]), pts))
                    prev, pts = ("j", nodes[w]), [(m, w)]
                if w in here:
                    u, t = here[w]
                    l["edges"].append((prev, ("b", t), pts + [(u, w)]))
                if w in nodes:
                    walk(w, d, prev, pts)

            head = [(ua, va), (m, vroot)]
            prev = ("b", l["from"])
            if vroot in nodes:
                l["edges"].append((prev, ("j", nodes[vroot]), head))
                prev, head = ("j", nodes[vroot]), [(m, vroot)]
            if vroot in here:
                u, t = here[vroot]
                l["edges"].append((prev, ("b", t), [(m, vroot), (u, vroot)]))
            walk(vroot, 1, prev, head)
            walk(vroot, -1, prev, head)
            l["label_at"] = (zone, va)

        flip = (lambda p: p) if ax == "c" else (lambda p: (p[1], p[0]))
        l["edges"] = [(p, q, [flip(x) for x in pts]) for p, q, pts in l["edges"]]
        l["junctions"] = [flip(j) for j in l["junctions"]]
        x, y = l["label_at"] = flip(l["label_at"])
        h = LABEL_PX
        if ax == "c":
            l["box"] = (x - l["lw"] / 2, y - 6 - h, x + l["lw"] / 2, y - 6)
        else:
            l["box"] = (x + 9, y - h / 2, x + 9 + l["lw"], y + h / 2)


# ---------------------------------------------------------------- checks

def segs(l):
    for _, _, pts in l["edges"]:
        yield from zip(pts, pts[1:])


def check(blocks, links, groups):
    errs, warns, hops = [], [], {}
    name = lambda l: f"'{l['label'] or l['type']}' ({l['from']} -> {', '.join(l['to'])})"

    def hit(box, seg, m=0):
        (x0, y0), (x1, y1) = seg
        return (min(x0, x1) < box[2] + m and max(x0, x1) > box[0] - m and
                min(y0, y1) < box[3] + m and max(y0, y1) > box[1] - m)

    for l in links:
        ends = {l["from"], *l["to"]}
        for b in blocks.values():
            box = (b["x0"], b["y0"], b["x1"], b["y1"])
            if b["id"] not in ends and any(hit(box, s) for s in segs(l)):
                errs.append(f"link {name(l)} runs through block '{b['id']}'; put the two ends in neighbouring cells")
            if l["label"] and hit(box, ((l["box"][0], l["box"][1]), (l["box"][2], l["box"][3]))):
                errs.append(f"label of link {name(l)} lands on block '{b['id']}'; shorten it or move the block")
    for i, l in enumerate(links):
        for k in links[i + 1:]:
            lb, kb = l["box"], k["box"]
            if l["label"] and k["label"] and hit(lb, ((kb[0], kb[1]), (kb[2], kb[3])), 2):
                errs.append(f"labels of {name(l)} and {name(k)} collide; give their blocks more rows")
        for k in links:
            if k is l:
                continue
            if l["label"] and any(hit(l["box"], s, 1) for s in segs(k)):
                errs.append(f"link {name(k)} runs through the label of {name(l)}; swap block rows or columns")
            for (a, b) in segs(l):
                for (c, d) in segs(k):
                    if a[1] == b[1] and c[0] == d[0]:  # horizontal l, vertical k
                        if (min(a[0], b[0]) < c[0] < max(a[0], b[0]) and min(c[1], d[1]) < a[1] < max(c[1], d[1])):
                            hops.setdefault(l["i"], []).append((c[0], a[1]))
                            warns.append(f"links {name(l)} and {name(k)} cross; reordering rows or columns may avoid it")
                        elif (min(a[0], b[0]) - 1 <= c[0] <= max(a[0], b[0]) + 1 and
                              min(c[1], d[1]) - 1 <= a[1] <= max(c[1], d[1]) + 1):
                            errs.append(f"links {name(l)} and {name(k)} touch; move one of their blocks")
                    for p in (0, 1):  # parallel, sharing a stretch
                        q = 1 - p
                        if l["i"] < k["i"] and a[p] == b[p] and c[p] == d[p] and abs(a[p] - c[p]) < 6 and \
                                min(max(a[q], b[q]), max(c[q], d[q])) > max(min(a[q], b[q]), min(c[q], d[q])):
                            errs.append(f"links {name(l)} and {name(k)} run on top of each other; move one of their blocks")
    if len(blocks) > 14:
        warns.append(f"{len(blocks)} blocks is a lot for one high-level diagram; consider splitting it")
    return list(dict.fromkeys(errs)), list(dict.fromkeys(warns)), hops


# ---------------------------------------------------------------- output

def legend(blocks, links, x, y, right):
    """Key entries, wrapped to the drawing width: (kind or None, link or None, name, x, y)."""
    used = [k for k in KINDS if any(b["kind"] == k for b in blocks.values())]
    lines = [t for t in LINKS if any(l["type"] == t for l in links)]
    items = [(k, None, KINDS[k][0], 16) for k in used]
    if len(lines) > 1:
        items += [(None, t, LINKS[t][0], 32) for t in lines]
    out, cx, was_line = [], x, False
    for k, t, label, icon in items:
        w = icon + 8 + text_w(label, 12) + 20
        if cx > x and (cx + w - 20 > right or (t and not was_line)):
            cx, y = x, y + 24
        out.append((k, t, label, cx, y))
        cx += w
        was_line = bool(t)
    return out, y


def arrows(l, p, q):
    """Which ends of a tree edge carry an arrowhead."""
    return (p[0] == "b" and l["dir"] in ("back", "both"),
            q[0] == "b" and l["dir"] in ("forward", "both"))


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def to_svg(spec, blocks, links, groups, hops, key, w, h, top):
    title = spec.get("title", "Block diagram")
    names = ", ".join(b["name"] for b in blocks.values())
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(w)} {n(h)}" width="{n(w)}" height="{n(h)}" '
         f'role="img" aria-labelledby="t d" font-family="{FONT}">',
         f'<title id="t">{escape(title)}</title>', f'<desc id="d">Block diagram of {escape(names)}.</desc>', '<defs>']
    for t, (_, col, sw, _) in LINKS.items():
        o.append(f'<marker id="a-{t}" viewBox="0 0 12 10" refX="12" refY="5" markerWidth="12" markerHeight="10" '
                 f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 0L12 5L0 10z" fill="{col}"/></marker>')
    o += ['</defs>', f'<rect width="{n(w)}" height="{n(h)}" fill="#FFFFFF"/>',
          f'<text x="{MARGIN}" y="46" font-size="20" font-weight="700" fill="{INK}">{escape(title)}</text>',
          f'<g transform="translate(0 {top})">']
    for g in groups:
        o.append(f'<rect x="{n(g["x0"])}" y="{n(g["y0"])}" width="{n(g["x1"] - g["x0"])}" height="{n(g["y1"] - g["y0"])}" '
                 f'fill="#F8F9FA" stroke="{FRAME}" stroke-width="1.5"/>'
                 f'<text x="{n(g["x0"] + 12)}" y="{n(g["y0"] + 21)}" font-size="13" font-weight="700" fill="{INK}">{escape(g["name"])}</text>')
    for l in links:
        _, col, sw, dash = LINKS[l["type"]]
        for p, q, pts in l["edges"]:
            sa, ea = arrows(l, p, q)
            # stop the stroke inside the arrowhead so thick lines keep a sharp tip
            d = f"M{n(pts[0][0])} {n(pts[0][1])}"
            for a, b in zip(pts, pts[1:]):
                if a[1] == b[1]:
                    sg = 1 if b[0] > a[0] else -1
                    for hx, hy in sorted((x for x in set(hops.get(l["i"], [])) if x[1] == a[1] and
                                          min(a[0], b[0]) < x[0] < max(a[0], b[0])), key=lambda x: sg * x[0]):
                        d += f"H{n(hx - sg * 6)}a6 6 0 0 {1 if sg > 0 else 0} {sg * 12} 0"
                    d += f"H{n(b[0])}"
                else:
                    d += f"V{n(b[1])}"
            o.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}"'
                     + (f' stroke-dasharray="{dash}"' if dash else "")
                     + (f' marker-start="url(#a-{l["type"]})"' if sa else "")
                     + (f' marker-end="url(#a-{l["type"]})"' if ea else "") + "/>")
        for x, y in l["junctions"]:
            o.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="4.5" fill="{col}"/>')
        x, y = l["label_at"]
        if l.get("bits"):
            o.append(f'<path d="M{n(x - l["tick"] - 4)} {n(y + 7)}L{n(x - l["tick"] + 4)} {n(y - 7)}" stroke="{col}" stroke-width="2"/>')
        if l["label"]:
            tx, ty, anc = (x, y - 8, "middle") if l["ax"] == "c" else (x + 10, y + 4.5, "start")
            o.append(f'<text x="{n(tx)}" y="{n(ty)}" font-size="{LABEL_PX}" font-weight="700" fill="{col}" '
                     f'text-anchor="{anc}">{escape(l["label"])}</text>')
    for b in blocks.values():
        _, fill, edge, ink = KINDS[b["kind"]]
        cx, cy = (b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2
        desc = b.get("desc")
        o.append(f'<rect x="{n(b["x0"])}" y="{n(b["y0"])}" width="{n(b["x1"] - b["x0"])}" height="{n(b["y1"] - b["y0"])}" '
                 f'fill="{fill}" stroke="{edge}" stroke-width="2"/>'
                 f'<text x="{n(cx)}" y="{n(cy - 2 if desc else cy + 5.5)}" font-size="{NAME_PX}" font-weight="700" '
                 f'fill="{ink}" text-anchor="middle">{escape(b["name"])}</text>')
        if desc:
            o.append(f'<text x="{n(cx)}" y="{n(cy + 16)}" font-size="{DESC_PX}" fill="{ink}" '
                     f'text-anchor="middle">{escape(desc)}</text>')
    for k, t, label, x, y in key:
        if k:
            o.append(f'<rect x="{n(x)}" y="{n(y)}" width="16" height="16" fill="{KINDS[k][1]}" stroke="{KINDS[k][2]}" stroke-width="1.5"/>')
            tx = x + 24
        else:
            _, col, sw, dash = LINKS[t]
            o.append(f'<path d="M{n(x)} {n(y + 8)}h32" stroke="{col}" stroke-width="{sw}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
            tx = x + 40
        o.append(f'<text x="{n(tx)}" y="{n(y + 12.5)}" font-size="12" fill="{INK}">{escape(label)}</text>')
    return "\n".join(o + ["</g>", "</svg>", ""])


def to_drawio(spec, blocks, links, groups, key, w, h, top):
    o = []
    font = "fontFamily=Arial;"

    def vertex(i, value, style, x, y, vw, vh, parent="1"):
        o.append(f'<mxCell id={quoteattr(i)} value={quoteattr(escape(value) if "html=1" in style else value)} '
                 f'style={quoteattr(style)} vertex="1" parent={quoteattr(parent)}>'
                 f'<mxGeometry x="{n(x)}" y="{n(y)}" width="{n(vw)}" height="{n(vh)}" as="geometry"/></mxCell>')

    def text(i, value, x, y, vw, px, bold=False, col=INK):
        vertex(i, value, f"text;html=1;align=left;verticalAlign=middle;spacing=0;{font}fontSize={px};"
               f"fontStyle={int(bold)};fontColor={col};", x, y, vw, 20)

    text("title", spec.get("title", "Block diagram"), MARGIN, 29, max(200, w - 2 * MARGIN), 20, True)
    parent, origin = {}, {"1": (0, 0)}
    for i, g in enumerate(groups):
        gid = f"group-{i}"
        origin[gid] = (g["x0"], g["y0"] + top)
        vertex(gid, g["name"], f"html=1;container=1;collapsible=0;rounded=0;fillColor=#F8F9FA;strokeColor={FRAME};"
               f"strokeWidth=1.5;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;{font}fontSize=13;fontStyle=1;fontColor={INK};",
               g["x0"], g["y0"] + top, g["x1"] - g["x0"], g["y1"] - g["y0"])
        parent.update({x: gid for x in g["contains"]})
    for b in blocks.values():
        _, fill, edge, ink = KINDS[b["kind"]]
        p = parent.get(b["id"], "1")
        px, py = origin[p]
        # rich text: bold name, then a plain function line
        val = f'<b style="font-size:{NAME_PX}px">{escape(b["name"])}</b>' + (f'<br>{escape(b["desc"])}' if b.get("desc") else "")
        o.append(f'<mxCell id={quoteattr("block-" + b["id"])} value={quoteattr(val)} '
                 f'style="html=1;rounded=0;whiteSpace=wrap;fillColor={fill};strokeColor={edge};strokeWidth=2;{font}fontSize={DESC_PX};fontColor={ink};" '
                 f'vertex="1" parent="{p}"><mxGeometry x="{n(b["x0"] - px)}" y="{n(b["y0"] + top - py)}" '
                 f'width="{n(b["x1"] - b["x0"])}" height="{n(b["y1"] - b["y0"])}" as="geometry"/></mxCell>')
    for l in links:
        _, col, sw, dash = LINKS[l["type"]]
        lid = f"link-{l['i']}"
        for j, (x, y) in enumerate(l["junctions"]):
            vertex(f"{lid}-dot-{j}", "", f"ellipse;html=1;fillColor={col};strokeColor=none;", x - 4.5, y + top - 4.5, 9, 9)
        for e, (p, q, pts) in enumerate(l["edges"]):
            sa, ea = arrows(l, p, q)
            st = (f"html=1;edgeStyle=orthogonalEdgeStyle;rounded=0;jumpStyle=arc;jumpSize=12;strokeColor={col};strokeWidth={sw};"
                  f"startArrow={'block' if sa else 'none'};endArrow={'block' if ea else 'none'};startFill=1;endFill=1;"
                  f"startSize={7 if sw < 3 else 5};endSize={7 if sw < 3 else 5};{font}fontSize={LABEL_PX};fontStyle=1;fontColor={col};labelBackgroundColor=none;")
            if dash:
                st += f"dashed=1;dashPattern={dash};fixDash=1;"
            ids = []
            for (kind, ref), pt, side in ((p, pts[0], "exit"), (q, pts[-1], "entry")):
                if kind == "b":
                    b = blocks[ref]
                    fx = (pt[0] - b["x0"]) / (b["x1"] - b["x0"])
                    fy = (pt[1] - b["y0"]) / (b["y1"] - b["y0"])
                    st += f"{side}X={fx:.4f};{side}Y={fy:.4f};{side}Dx=0;{side}Dy=0;"
                    ids.append("block-" + ref)
                else:
                    st += f"{side}X=0.5;{side}Y=0.5;{side}Dx=0;{side}Dy=0;{side}Perimeter=0;"
                    ids.append(f"{lid}-dot-{ref}")
            way = "".join(f'<mxPoint x="{n(x)}" y="{n(y + top)}"/>' for x, y in pts[1:-1])
            way = f'<Array as="points">{way}</Array>' if way else ""
            eid = f"{lid}-{e}"
            o.append(f'<mxCell id="{eid}" style={quoteattr(st)} edge="1" parent="1" source={quoteattr(ids[0])} '
                     f'target={quoteattr(ids[1])}><mxGeometry relative="1" as="geometry">{way}</mxGeometry></mxCell>')
            # the label belongs to whichever edge it was placed on, so it moves with the line
            lx, ly = l["label_at"]
            total = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:]))
            run = 0
            for a, b in zip(pts, pts[1:]):
                on = (a[1] == b[1] == ly and min(a[0], b[0]) <= lx <= max(a[0], b[0])) or \
                     (a[0] == b[0] == lx and min(a[1], b[1]) <= ly <= max(a[1], b[1]))
                if on and l["label"] and not l.get("_done"):
                    l["_done"] = True
                    rel = (run + abs(a[0] - lx) + abs(a[1] - ly)) / total * 2 - 1
                    horiz = l["ax"] == "c"
                    ls = (f"edgeLabel;html=1;resizable=0;align={'center' if horiz else 'left'};verticalAlign={'bottom' if horiz else 'middle'};"
                          f"{font}fontSize={LABEL_PX};fontStyle=1;fontColor={col};labelBackgroundColor=none;")
                    off = 'x="0" y="-3"' if horiz else 'x="8" y="0"'
                    o.append(f'<mxCell id="{eid}-label" value={quoteattr(escape(l["label"]))} style={quoteattr(ls)} vertex="1" '
                             f'connectable="0" parent="{eid}"><mxGeometry x="{rel:.4f}" relative="1" as="geometry">'
                             f'<mxPoint {off} as="offset"/></mxGeometry></mxCell>')
                    if l.get("bits"):
                        o.append(f'<mxCell id="{eid}-width" value="/" style="edgeLabel;html=1;resizable=0;align=center;verticalAlign=middle;'
                                 f'{font}fontSize=18;fontStyle=1;fontColor={col};labelBackgroundColor=none;" vertex="1" connectable="0" '
                                 f'parent="{eid}"><mxGeometry x="{rel:.4f}" relative="1" as="geometry"><mxPoint x="{n(-l["tick"])}" y="0" as="offset"/></mxGeometry></mxCell>')
                run += abs(a[0] - b[0]) + abs(a[1] - b[1])
    for i, (k, t, label, x, y) in enumerate(key):
        if k:
            vertex(f"key-{i}", "", f"html=1;rounded=0;fillColor={KINDS[k][1]};strokeColor={KINDS[k][2]};strokeWidth=1.5;", x, y + top, 16, 16)
            tx = x + 24
        else:
            _, col, sw, dash = LINKS[t]
            o.append(f'<mxCell id="key-{i}" style="html=1;endArrow=none;strokeColor={col};strokeWidth={sw};'
                     + (f"dashed=1;dashPattern={dash};fixDash=1;" if dash else "") +
                     f'" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="{n(x)}" y="{n(y + top + 8)}" as="sourcePoint"/>'
                     f'<mxPoint x="{n(x + 32)}" y="{n(y + top + 8)}" as="targetPoint"/></mxGeometry></mxCell>')
            tx = x + 40
        text(f"key-{i}-text", label, tx, y + top - 2, text_w(label, 12) + 8, 12)
    return (f'<mxfile host="app.diagrams.net"><diagram id="block-diagram" name={quoteattr(spec.get("title", "Block diagram"))}>'
            f'<mxGraphModel dx="{n(w)}" dy="{n(h)}" grid="1" gridSize="8" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
            f'page="1" pageScale="1" pageWidth="{n(w)}" pageHeight="{n(h)}" background="#FFFFFF" math="0" shadow="0"><root>'
            '<mxCell id="0"/><mxCell id="1" parent="0"/>\n' + "\n".join(o) + "\n</root></mxGraphModel></diagram></mxfile>\n")


def main():
    ap = argparse.ArgumentParser(description="Render a block diagram spec to .drawio and .svg")
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", help="output path without extension (default: next to the spec)")
    args = ap.parse_args()
    try:
        spec, blocks, links, groups = load(args.spec)
        classify(links, blocks)
        gpos, right, bottom = layout(blocks, links, groups)
        route(blocks, links, gpos)
    except (SpecError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    errs, warns, hops = check(blocks, links, groups)
    for w in warns:
        print(f"warning: {w}", file=sys.stderr)
    if errs:
        for e in errs:
            print(f"error: {e}", file=sys.stderr)
        print("Nothing written. Change 'at' or 'span' in the spec and run again.", file=sys.stderr)
        return 1
    top = 32
    width = max(right + MARGIN, 2 * MARGIN + text_w(spec.get("title", ""), 20, True), 480)
    key, ky = legend(blocks, links, MARGIN, bottom + 32, width - MARGIN)
    height = ky + 16 + MARGIN + top
    base = Path(args.out) if args.out else Path(args.spec).with_suffix("")
    base.parent.mkdir(parents=True, exist_ok=True)
    for ext, body in ((".drawio", to_drawio(spec, blocks, links, groups, key, width, height, top)),
                      (".svg", to_svg(spec, blocks, links, groups, hops, key, width, height, top))):
        f = base.with_name(base.name + ext)
        f.write_text(body, encoding="utf-8")
        print(f"wrote {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
