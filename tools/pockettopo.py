#!/usr/bin/env python3
"""PocketTopo .top files: their survey data and their plan sketches.

  pockettopo.py svx  out.svx a.top b.top ...        Survex: one survey per file
  pockettopo.py th   out.th  st@File,E,N,Z a.top ... Therion: the same (joined parts only), for
                                                    walls from splays
  pockettopo.py plan out.png cave.3d prefix a.top ...  the plan sketches on the OS grid,
                                                    with out.fit for cave-viewer's drawn survey

Each file becomes a survey named after it (Red Ent.top -> RedEnt), so passages can be named
per file. Stations shared between files are equated: PocketTopo files join on them. A
station keeps PocketTopo's name with _ for its dot (1.0 -> 1_0). Repeated shots of a leg
are averaged, each trip's declination is applied, and a shot of 0 m between two stations
equates them.
"""
import math
import os
import re
import struct
import sys

UNDEFINED = 0x80000000
COLOURS = {1: (0, 0, 0), 2: (128, 128, 128), 3: (150, 90, 40), 4: (0, 90, 220),
           5: (220, 30, 30), 6: (0, 150, 60), 7: (230, 130, 0)}     # PocketTopo's pens


class Reader:
    def __init__(self, data):
        self.d, self.i = data, 0

    def take(self, fmt):
        v = struct.unpack_from("<" + fmt, self.d, self.i)
        self.i += struct.calcsize("<" + fmt)
        return v[0] if len(v) == 1 else v

    def string(self):            # .NET BinaryWriter: 7-bit length, then UTF-8
        n, shift = 0, 0
        while True:
            b = self.take("B")
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        s = self.d[self.i:self.i + n].decode("utf-8", "replace")
        self.i += n
        return s

    def ident(self):
        v = self.take("I")
        if v == UNDEFINED:
            return None
        if v & UNDEFINED:        # a plain number
            return str(v - UNDEFINED - 1)
        return f"{v >> 16}_{v & 0xFFFF}"


def angle(units):                # PocketTopo's angles: a full circle is 65536
    return units * 360.0 / 65536


class Top:
    """One .top file: trips, shots, reference points and the plan sketch."""

    def __init__(self, path):
        self.path = path
        self.name = re.sub(r"[^A-Za-z0-9]", "", os.path.splitext(os.path.basename(path))[0])
        r = Reader(open(path, "rb").read())
        if r.d[:3] != b"Top":
            raise SystemExit(f"{path}: not a PocketTopo file")
        r.i = 4
        self.trips = []
        for _ in range(r.take("i")):
            r.take("q")                                  # time
            comment = r.string()
            self.trips.append((comment, angle(r.take("h"))))
        raw = []
        for _ in range(r.take("i")):
            frm, to = r.ident(), r.ident()
            dist = r.take("i") / 1000.0
            azi = angle(r.take("H"))
            inc = angle(r.take("h"))
            flags = r.take("B")
            r.take("B")                                  # roll
            trip = r.take("h")
            comment = r.string() if flags & 2 else ""
            raw.append((frm, to, dist, azi, inc, trip, comment))
        self.shots = [s for s in average(raw) if s[0] is not None]
        self.refs = []
        for _ in range(r.take("i")):
            st = r.ident()
            e, n = r.take("q"), r.take("q")
            alt = r.take("i")
            self.refs.append((st, e / 1000.0, n / 1000.0, alt / 1000.0, r.string()))
        r.take("iii")                                    # the overview's mapping
        self.plan = drawing(r)                           # [(colour, [(x, y) m])]

    def decl(self, trip):
        return self.trips[trip][1] if 0 <= trip < len(self.trips) else 0.0

    def stations(self):
        """The file's stations: not one it has only as a 0 m splay (Red16's 1.0, a
        stray reading that would join it to the entrance's file and name the entrance)."""
        out = set()
        for frm, to, dist, *_ in self.shots:
            if to is None and dist == 0:
                continue
            out.add(frm)
            if to is not None:
                out.add(to)
        return out

    def positions(self):
        """Stations where PocketTopo puts them: from the first shot's station, no loop closure.
        (Only the part joined to it: the rest of the file joins through other files.)"""
        adj = {}
        for frm, to, dist, azi, inc, trip, _ in self.shots:
            if to is None or frm == to:
                continue
            a = math.radians(azi + self.decl(trip)); c = math.radians(inc)
            d = (dist * math.cos(c) * math.sin(a), dist * math.cos(c) * math.cos(a), dist * math.sin(c))
            adj.setdefault(frm, []).append((to, d))
            adj.setdefault(to, []).append((frm, tuple(-x for x in d)))
        if not adj:
            return {}
        start = self.shots[0][0]
        pos = {start: (0.0, 0.0, 0.0)}
        todo = [start]
        while todo:
            s = todo.pop(0)
            for t, d in adj.get(s, []):
                if t not in pos:
                    pos[t] = tuple(p + q for p, q in zip(pos[s], d))
                    todo.append(t)
        return pos


def drawing(r):
    r.take("iii")                                        # its mapping (origin, scale)
    els = []
    while True:
        kind = r.take("B")
        if kind == 0:
            return els
        if kind == 1:                                    # a polyline
            pts = [(r.take("i") / 1000.0, r.take("i") / 1000.0) for _ in range(r.take("i"))]
            els.append((r.take("B"), pts))
        elif kind == 3:                                  # a cross-section's place
            r.take("ii"); r.ident(); r.take("i")
        else:
            raise SystemExit(f"unknown sketch element {kind}")


def average(shots):
    """PocketTopo's repeated shots of one leg (one after another) -> their mean."""
    groups = []
    for shot in shots:
        prev = groups[-1] if groups else None
        if prev and shot[1] is not None and prev[0][:2] == shot[:2] and prev[0][5] == shot[5]:
            prev.append(shot)
        else:
            groups.append([shot])
    for group in groups:
        frm, to, _, _, _, trip, _ = group[0]
        if len(group) == 1:
            yield group[0]
            continue
        n = len(group)
        # bearings near north wrap round: average them as vectors
        sx = sum(math.sin(math.radians(g[3])) for g in group)
        cx = sum(math.cos(math.radians(g[3])) for g in group)
        yield (frm, to, sum(g[2] for g in group) / n, math.degrees(math.atan2(sx, cx)) % 360,
               sum(g[4] for g in group) / n, trip, "; ".join(g[6] for g in group if g[6]))


def shared(tops):
    """Stations in more than one file: [(station, [file names])]."""
    where = {}
    for t in tops:
        for s in t.stations():
            where.setdefault(s, []).append(t.name)
    return sorted(((s, f) for s, f in where.items() if len(f) > 1), key=lambda x: x[0])


def svx(out, tops):
    lines = ["; Made by scripts/pockettopo.py from PocketTopo files: don't edit"]
    for t in tops:
        lines += [f"\n*begin {t.name} ; {os.path.basename(t.path)}",
                  "*alias station - ..",               # a splay's far end: an anonymous station
                  "*data normal from to tape compass clino"]
        trip = object()
        for frm, to, dist, azi, inc, tr, comment in t.shots:
            if tr != trip:
                trip = tr
                lines.append(f"*declination {t.decl(tr):.2f} degrees")
            c = f" ; {comment}" if comment else ""
            if to is None:
                lines.append(f"{frm} - {dist:.3f} {azi:.2f} {inc:.2f}{c}")
            elif dist == 0 and frm != to:
                lines.append(f"*equate {frm} {to}{c}")
            else:
                lines.append(f"{frm} {to} {dist:.3f} {azi:.2f} {inc:.2f}{c}")
        lines.append(f"*end {t.name}")
    lines.append("\n; where the files join")
    for s, files in shared(tops):
        lines.append("*equate " + " ".join(f"{f}.{s}" for f in files))
    open(out, "w").write("\n".join(lines) + "\n")


def th(out, tops, fix=None):
    """Therion: a survey per file in one survey, splays as '-' (for walls from splays)."""
    keep = connected(tops, fix[0]) if fix else None      # Therion won't have loose parts
    lines = ["# Made by scripts/pockettopo.py from PocketTopo files: don't edit", "encoding utf-8",
             "survey redhouse"]
    for t in tops:
        lines += [f"  survey {t.name}", "    centreline", "      data normal from to length compass clino"]
        trip = object()
        for frm, to, dist, azi, inc, tr, _ in t.shots:
            if keep is not None and (t.name, frm) not in keep:
                continue
            if tr != trip:
                trip = tr
                lines.append(f"      declination {t.decl(tr):.2f} degrees")
            if to is None:
                lines.append(f"      {frm} - {dist:.3f} {azi:.2f} {inc:.2f}")
            elif dist == 0 and frm != to:
                lines.append(f"      equate {frm} {to}")
            else:
                lines.append(f"      {frm} {to} {dist:.3f} {azi:.2f} {inc:.2f}")
        lines += ["    endcentreline", f"  endsurvey {t.name}"]
    lines.append("  centreline")
    if fix:
        lines += ["    cs EPSG:27700", f"    fix {fix[0]} {fix[1]} {fix[2]} {fix[3]}"]
    for s, files in shared(tops):
        if keep is None or (files[0], s) in keep:
            lines.append("    equate " + " ".join(f"{s}@{f}" for f in files))
    lines += ["  endcentreline", "endsurvey redhouse"]
    open(out, "w").write("\n".join(lines) + "\n")


def connected(tops, fixed):
    """(file, station) pairs joined to the fixed station ("station@File")."""
    st, f = fixed.split("@")
    adj = {}
    def link(a, b):
        adj.setdefault(a, set()).add(b); adj.setdefault(b, set()).add(a)
    for t in tops:
        for frm, to, *_ in t.shots:
            if to is not None:
                link((t.name, frm), (t.name, to))
    for s_, files in shared(tops):
        for g in files[1:]:
            link((files[0], s_), (g, s_))
    seen, todo = {(f, st)}, [(f, st)]
    while todo:
        for v in adj.get(todo.pop(), ()):
            if v not in seen:
                seen.add(v); todo.append(v)
    return seen


def read3d(path, prefix):
    """Station -> (E, N) from a .3d (with dump3d), for stations under prefix."""
    import subprocess
    out = {}
    for line in subprocess.run(["dump3d", path], capture_output=True, text=True, check=True).stdout.splitlines():
        if line.startswith("NODE") and "[" in line:
            parts = line.split()
            name = line[line.index("[") + 1:line.index("]")]
            if name.startswith(prefix):
                out[name[len(prefix):]] = (float(parts[1]), float(parts[2]))
    return out


def fit(pairs):
    """Least squares turn and shift (no scale) taking a's onto b's: (cos, sin, dx, dy, rms)."""
    n = len(pairs)
    ax = sum(a[0] for a, b in pairs) / n; ay = sum(a[1] for a, b in pairs) / n
    bx = sum(b[0] for a, b in pairs) / n; by = sum(b[1] for a, b in pairs) / n
    sxx = sum((a[0] - ax) * (b[0] - bx) + (a[1] - ay) * (b[1] - by) for a, b in pairs)
    sxy = sum((a[0] - ax) * (b[1] - by) - (a[1] - ay) * (b[0] - bx) for a, b in pairs)
    th_ = math.atan2(sxy, sxx); c, s = math.cos(th_), math.sin(th_)
    dx = bx - (c * ax - s * ay); dy = by - (s * ax + c * ay)
    rms = math.sqrt(sum((c * a[0] - s * a[1] + dx - b[0]) ** 2 + (s * a[0] + c * a[1] + dy - b[1]) ** 2
                        for a, b in pairs) / n)
    return c, s, dx, dy, rms


def plan(out, cave3d, prefix, tops, px_per_m=8, margin=10):
    """The files' plan sketches on the grid, drawn as one PNG, with out's .fit beside it
    (cave-viewer's drawn survey: grid -> pixels).

    PocketTopo draws a file's sketch in its own frame: east, and north down the screen, from
    the file's first station. The stations joined to that one within the file give the
    frame's turn and shift onto the grid. The file's other stations (joined to it only
    through other files) sit in that frame where the whole survey puts them, give or take
    the loops: each such part is nudged (up to 8 m) to sit best on the sketch. A file whose
    first station joins nothing in it takes the other files' turn. Then each point of the
    sketch moves with its nearest station, so it follows the loop-closed survey."""
    import json
    import numpy as np
    from PIL import Image, ImageDraw
    grid = read3d(cave3d, prefix)
    frames, turns = [], []
    for t in tops:
        if not t.plan:
            continue
        pos = t.positions()
        pairs = [((p[0], p[1]), grid[f"{t.name}.{s}"]) for s, p in pos.items() if f"{t.name}.{s}" in grid]
        if len(pairs) >= 2:
            c, s, dx, dy, _ = fit(pairs)
            turns.append(math.atan2(s, c))
            frames.append((t, pos, (c, s, dx, dy)))
        else:
            frames.append((t, pos, None))
    turn = sorted(turns)[len(turns) // 2]
    placed = []
    for t, pos, tr in frames:
        if tr is None:
            first = f"{t.name}.{t.shots[0][0]}"
            if first not in grid:
                print(f"{t.name}: can't place its sketch", file=sys.stderr)
                continue
            c, s = math.cos(turn), math.sin(turn)
            dx, dy = grid[first]
        else:
            c, s, dx, dy = tr
        placed += place(t, pos, grid, c, s, dx, dy)
    allp = np.concatenate([p for col, p in placed])
    e0, n0 = allp.min(0) - margin
    e1, n1 = allp.max(0) + margin
    W, H = int((e1 - e0) * px_per_m), int((n1 - n0) * px_per_m)
    im = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(im)
    for col, p in placed:
        xy = [((e - e0) * px_per_m, (n1 - n) * px_per_m) for e, n in p]
        draw.line(xy, fill=COLOURS.get(col, (0, 0, 0)), width=2, joint="curve")
    im.save(out, optimize=True)
    # pixel x - i*y = A*(E + iN) + B, for a north-up drawing: A = s, B = -s*E0 - i*s*N1
    k = float(px_per_m)
    json.dump({"drawing": [W, H], "cell": 250.0, "global": [k, 0.0, -k * float(e0), -k * float(n1)], "local": {}},
              open(os.path.splitext(out)[0] + ".fit", "w"))
    print(f"{out}: {W}x{H} px, {len(placed)} lines", file=sys.stderr)


def place(t, pos, grid, c, s, dx, dy):
    """One file's sketch onto the grid, by its frame (turn c, s and shift dx, dy)."""
    import numpy as np

    def to_frame(e, n):                      # grid -> the file's frame (north up)
        x, y = e - dx, n - dy
        return c * x + s * y, -s * x + c * y
    # the sketch, turned north up like the stations
    lines = [(col, np.array(poly, float) * (1, -1)) for col, poly in t.plan if len(poly) > 1]
    ink = np.concatenate([p for col, p in lines])[::3]
    frame = {st: (p[0], p[1]) for st, p in pos.items() if f"{t.name}.{st}" in grid}
    # the file's other parts: grid positions into the frame, nudged onto the sketch
    rest = [st for st in t.stations() if st not in frame and f"{t.name}.{st}" in grid]
    for part in components(t, rest):
        xy = np.array([to_frame(*grid[f"{t.name}.{st}"]) for st in part])
        best = (-1, 0.0, 0.0)
        for ox in np.arange(-8, 8.5, 0.5):
            for oy in np.arange(-8, 8.5, 0.5):
                q = xy + (ox, oy)
                d = ((q[:, None, :] - ink[None, :, :]) ** 2).sum(-1).min(1)
                score = (d < 4).sum() - 0.001 * (ox * ox + oy * oy)
                if score > best[0]:
                    best = (score, ox, oy)
        for st, (x, y) in zip(part, xy):
            frame[st] = (x + best[1], y + best[2])
    names = list(frame)
    F = np.array([frame[st] for st in names])
    G = np.array([grid[f"{t.name}.{st}"] for st in names])
    R = np.array([[c, -s], [s, c]])          # the file's frame -> grid: turned
    out = []
    for col, p in lines:
        k = ((p[:, None, :] - F[None, :, :]) ** 2).sum(-1).argmin(1)
        out.append((col, G[k] + (p - F[k]) @ R.T))
    d = ((F[:, None, :] - ink[None, :, :]) ** 2).sum(-1).min(1)
    share = (d < 9).mean()
    if share < 0.5:                          # the sketch isn't where its stations are: leave it out
        print(f"{t.name}: only {share:.0%} of {len(names)} stations near the sketch: left out", file=sys.stderr)
        return []
    print(f"{t.name}: {len(names)} stations, {share:.0%} within 3 m of the sketch", file=sys.stderr)
    return out


def components(t, stations):
    """The given stations of a file, in parts joined by its legs."""
    want = set(stations)
    adj = {}
    for frm, to, *_ in t.shots:
        if to is not None and frm in want and to in want:
            adj.setdefault(frm, set()).add(to); adj.setdefault(to, set()).add(frm)
    seen, parts = set(), []
    for st in stations:
        if st in seen:
            continue
        part, todo = [], [st]
        seen.add(st)
        while todo:
            u = todo.pop()
            part.append(u)
            for v in adj.get(u, ()):
                if v not in seen:
                    seen.add(v); todo.append(v)
        parts.append(part)
    return parts


def main():
    cmd, out = sys.argv[1], sys.argv[2]
    if cmd == "svx":
        svx(out, [Top(p) for p in sys.argv[3:]])
    elif cmd == "th":
        fix = sys.argv[3].split(",") if sys.argv[3].count(",") == 3 else None   # station@File,E,N,Z
        th(out, [Top(p) for p in sys.argv[4 if fix else 3:]], fix)
    elif cmd == "plan":
        plan(out, sys.argv[3], sys.argv[4], [Top(p) for p in sys.argv[5:]])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
