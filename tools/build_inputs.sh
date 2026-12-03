#!/usr/bin/env bash
# What cave-viewer builds the 3D views from (web/caves.json), made from the survey data here:
#   the Slaughter catchment by Symonds Yat, every cave in the club's Compass project joined by its
#   surface surveys (web/slaughter.3d), with Redhouse Lane's PocketTopo resurvey (web/redhouse.3d)
#   for the area page (web/symondsyat.3d); Slaughter Stream's own part of that (web/wetsink.3d) and
#   its walls from its LRUD; Redhouse's walls from its splays (Therion) and its drawn plan (the
#   FoDCCAG survey, as a picture); and Otter Hole.
# Needs survex (cavern), therion (THERION to run it another way, e.g. from a container), pdftoppm
# (poppler) and Python with cave-viewer (for tools/loxclip.py).
#   tools/build_inputs.sh
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
W="$ROOT/web"
S1="$ROOT/Section 1 - Slaughter Catchment Area"
RED="$S1/Redhouse Lane Swallet Cave"
PY=${PYTHON:-python3}
THERION=${THERION:-therion}

cave() {         # <name>: web/<name>.3d from web/<name>.svx
  echo "cavern: $1"
  (cd "$W" && cavern -o "$1.3d" "$1.svx" > "$1.log" 2>&1) || { tail -20 "$W/$1.log"; exit 1; }
  grep -o 'Total length of survey legs[^(]*' "$W/$1.log"
}

# Redhouse Lane: its PocketTopo files, made into Survex
"$PY" "$ROOT/tools/pockettopo.py" svx "$W/redhouse-top.svx" "$RED"/*.top
cave redhouse

# The catchment: Slaughter Stream's own surveys (Wet1-19) take no declination (their bearings
# are already corrected: with the file's -4 degrees Flow Choke is 72 m from Redhouse's Marble
# River, which are a few metres apart); the old Redhouse surveys (RED1-3) are left out for the
# resurvey; the surface surveys are flagged surface. slaughter.svx fixes it on the Bicknor Street
# bench mark and equates CL93 with the Symonds Yat one.
"$PY" "$ROOT/tools/compass2svx.py" "$S1/Slaughter Catchment Area.DAT" "$W/slaughter-all.svx" --skip RED1,RED2,RED3 \
  --declination-for Wet=0 --stations "$W/slaughter-stations.json" \
  --surface SCASS1,SCASS2,SCASS3,SCASS4,SCASS5,SCASS6,SCASS7,SCASS8,SCASS10,SCASS12,SCASS13,SCASS14,SCASS18,SCASS19,ColdwR-S,SouthF-C,C8-HollRock,CTight-C8,KHtoHH,KPHSurface,SYBMUpdate,HollRock-SYB
cave slaughter
# Slaughter Stream's page: its part of that, so the cave's page and the area's agree
"$PY" "$ROOT/tools/split3d.py" "$W/slaughter.3d" "$W/wetsink-split.svx" --list "$W/slaughter-stations.json" Wet slaughter.
cave wetsink
# and its walls, from the LRUD in its own Compass file (Survex leaves LRUD out)
WS="$S1/Wet Sink (Slaughter Stream Cave)/Wet Sink Cave.DAT"
awk '!/#\|P#/ && !/^\032/ { sub(/ +#\|L#/, ""); print }' "$WS" > "$W/wetsink-cave.DAT"
"$PY" "$ROOT/tools/compass.py" "$W/wetsink-walls.lox" "$W/wetsink.3d" wetsink. "$W/wetsink-cave.DAT"
# the area page: the catchment with Redhouse's resurvey
cave symondsyat

# Otter Hole: its L-flagged legs (not in the length; Survex reads them as duplicates) made ordinary
mkdir -p "$W/otterhole"
for f in "$ROOT/Section 4 - Otter Hole/Otter Hole"/OtterHU*.DAT; do
  awk '!/^\032/ { sub(/ +#\|L#/, ""); print }' "$f" > "$W/otterhole/$(basename "$f")"
done
cave otterhole

# Redhouse's drawn plan: the FoDCCAG survey (19 October 2026, CC BY 4.0, web/drawn/), at 1:500
# and true north, fitted to the data in web/drawn/redhouse-fodccag.fit (tools/fitscan.py, on the
# survey at 60 dpi). Drawn out at 200 dpi (0.06 m a pixel) so its smallest writing reads close
# up: cave-viewer scales the fit to it.
echo "pdftoppm: redhouse survey"
pdftoppm -r 200 -png -singlefile "$W/drawn/redhouse-fodccag-2026-10-19.pdf" "$W/drawn/redhouse-fodccag"
# and its walls (Therion, from the splays), with the same fix as redhouse.svx
echo "therion: redhouse walls"
"$PY" "$ROOT/tools/pockettopo.py" th "$W/redhouse-top.th" 1_0@RedEnt,357391,215015,125.3 "$RED"/*.top
(cd "$W" && $THERION thconfig.redhouse > redhouse-walls.log 2>&1) || { tail -20 "$W/redhouse-walls.log"; exit 1; }
# the area page has both caves' walls
"$PY" "$ROOT/tools/loxclip.py" --merge "$W/symondsyat-walls.lox" "$W/wetsink-walls.lox" "$W/redhouse-walls.lox"
echo "Inputs built in web/"
