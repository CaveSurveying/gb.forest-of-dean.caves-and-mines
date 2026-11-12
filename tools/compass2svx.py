#!/usr/bin/env python3
"""A whole Compass .DAT (a catchment of caves and the surface traverses between them) as one
Survex file, so the caves sit together as the surveys join them.

  compass2svx.py all.DAT out.svx --surface S1,S2,... --skip S3,... [--stations out.json]
                 [--declination D] [--declination-for PREFIX=D,...]

Each Compass survey becomes a block with its own declination, its legs in metres (a .DAT's
lengths are feet). Station names stay global, as Compass has them (a survey joins another
by sharing a station name), made safe for Survex. The --surface surveys, and any leg Compass
flags P (not plotted: a surface traverse inside a cave's survey), are flagged surface;
--skip surveys are left out. --stations writes {survey: [its stations]}, for picking a
cave's legs out of the compiled .3d later (split3d.py --stations).
"""
import argparse
import json
import re
import sys

sys.path.insert(0, __file__.rsplit('/', 1)[0])
from compass import FT  # noqa: E402


def safe(n):
    """A Compass name in Survex's characters, keeping different names different: each other
    character becomes _ and its code (1.1 and 1/1 were both 1_1, tying a surface survey to a
    station 60 m below it)."""
    return re.sub(r'[^A-Za-z0-9-]', lambda m: f'_{ord(m.group()):02x}', n)


def blocks(path):
    """(survey name, declination, corrections, [(from, to, feet, bearing, clino, flags)])."""
    text = open(path, encoding='latin-1').read().replace('\x1a', '')
    for block in text.split('\f'):
        lines = [l.rstrip('\r') for l in block.splitlines()]
        name = next((l.split(':', 1)[1].strip() for l in lines if l.startswith('SURVEY NAME:')), None)
        if not name:
            continue
        decl, corr, shots, data = 0.0, (0.0, 0.0, 0.0), [], False
        for line in lines:
            m = re.search(r'DECLINATION:\s*(-?[\d.]+)', line)
            if m:
                decl = float(m.group(1))
                c = re.search(r'CORRECTIONS:\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)', line)
                if c:
                    corr = tuple(float(x) for x in c.groups())
                continue
            f = line.split()
            if f[:2] == ['FROM', 'TO']:
                data = True
                continue
            if not data or len(f) < 5:
                continue
            try:
                length, bearing, clino = (float(x) for x in f[2:5])
            except ValueError:
                continue
            m = re.search(r'#\|([A-Z]*)#', line)
            shots.append((f[0], f[1], length + corr[2], (bearing + corr[0]) % 360,
                          clino + corr[1] if abs(clino) != 90 else clino, m.group(1) if m else ''))
        yield name, decl, shots


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dat'); ap.add_argument('out')
    ap.add_argument('--surface', default=''); ap.add_argument('--skip', default='')
    ap.add_argument('--stations')
    ap.add_argument('--declination', type=float,
                    help="degrees, for every survey in place of its own (where the file's bearings don't need its declinations)")
    ap.add_argument('--declination-for', default='',
                    help="PREFIX=D,...: the declination for the surveys whose names start with PREFIX, in place of their own")
    a = ap.parse_args()
    surface, skip = set(filter(None, a.surface.split(','))), set(filter(None, a.skip.split(',')))
    out = [f'; {a.out}: made by compass2svx.py from {a.dat}: don\'t edit',
           '*data normal from to tape compass clino', '*units tape metres']
    stations, n = {}, 0
    over = [(k, float(v)) for k, v in (x.split('=') for x in filter(None, a.declination_for.split(',')))]
    for name, decl, shots in blocks(a.dat):
        if name in skip:
            continue
        decl = next((v for k, v in over if name.startswith(k)), decl)
        out += [f'; {name}', f'*declination {decl if a.declination is None else a.declination} degrees']
        surf = name in surface
        out.append('*flags surface' if surf else '*flags not surface')
        st = stations.setdefault(name, [])
        for frm, to, feet, bearing, clino, flags in shots:
            if 'X' in flags or frm == to:
                continue
            p = 'P' in flags and not surf
            if p:
                out.append('*flags surface')
            # (Compass's -90/90 for a plumbed leg; its 0-length legs are station equates)
            out.append(f'{safe(frm)} {safe(to)} {feet * FT:.3f} {bearing:.2f} {clino:.2f}')
            if p:
                out.append('*flags not surface')
            if not (surf or p):
                st += [safe(frm), safe(to)]
            n += 1
        stations[name] = sorted(set(st))
    open(a.out, 'w').write('\n'.join(out) + '\n')
    if a.stations:
        json.dump(stations, open(a.stations, 'w'), indent=0)
    print(f'{a.out}: {n} legs from {len(stations)} surveys', file=sys.stderr)


if __name__ == '__main__':
    main()
