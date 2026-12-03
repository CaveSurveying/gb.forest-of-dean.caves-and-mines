# The Forest of Dean and the lower Wye

The surveys of the caves and mines of the Forest of Dean and the lower Wye
valley: Slaughter Stream Cave, Redhouse Lane Swallet and the rest of the
Slaughter catchment by Symonds Yat, Otter Hole, Miss Grace's Lane, the
Bearse and Clanna caves, the Doward caves and the mines, with the club's
original survey notes, scanned.

**See them in 3D: <https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/>**,
under the LiDAR ground and satellite imagery, with routes through the caves, and working
offline once opened.

[![The Slaughter catchment in 3D: Redhouse Lane Swallet, Big Sink and the rest under the fields by Symonds Yat, coloured by height](docs/images/symondsyat-3d.jpg)](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/3d/)

## Where the data comes from

This is a copy of the Cave Registry Data Archive's **ForestOfDean** dataset,
with its history: every Subversion revision is a commit here, with its
author, date and message, and `SVN-Revision` and `SVN-URL` at the end of the
message. **The source of truth is the SVN repository,
<http://cave-registry.org.uk/svn/ForestOfDean/>:** that's where the surveys are
worked on and where changes go, so don't make survey changes here. The
surveys' credits and licence are as [`LICENSE.txt`](LICENSE.txt) and their
own files give them (CC BY-NC-SA 4.0).

Until the switch to git, a scheduled workflow
([`.github/workflows/svn-sync.yml`](.github/workflows/svn-sync.yml)) brings in
each new revision every day, with [`tools/svn_sync.py`](tools/svn_sync.py).
To bring them in by hand:

```bash
python3 tools/svn_sync.py
```

It fetches only what each new revision changed (it needs Subversion's `svn`
client, but no checkout), commits each one, and doesn't push.

| | |
|---|---|
| `Section 1 - Slaughter Catchment Area/` | Slaughter Stream Cave (Wet Sink), Redhouse Lane Swallet, Big Sink, Symonds Yat Swallet, the South Face and C caves and the rest of the catchment, in one Compass project (`Slaughter Catchment Area.DAT`) and each cave's own files; Redhouse is in PocketTopo |
| `Section 2 - Miss Grace's Lane/` | Miss Grace's Lane |
| `Section 3 - Bearse & Clanna/` | The Bearse and Clanna caves |
| `Section 4 - Otter Hole/` | Otter Hole |
| `Section 5 - Mines/` | The mines |
| `Section 6 - Caves/`, `Section 7 - Odds/`, `Section 8 - Doward Area/`, `Odds/` | Other caves and sites, and the Doward |
| `Survey Data Notes/` | The original survey notes, scanned |
| `FSM Survey Data Spreadsheet/` | The survey stations and bench marks, with their grid references |

## The 3D views

Built from the survey data here by [cave-viewer](https://github.com/CaveSurveying/cave-viewer),
on every push ([`.github/workflows/build.yml`](.github/workflows/build.yml)), and main's
published on GitHub Pages at **<https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/>**.
Each cave below links to its page and its 3D view (Otter Hole's page is its 3D view); each
run's site is also on its page as an artifact (`site`).

| | | |
|---|---|---|
| **[Symonds Yat and the Slaughter](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/)** | [3D view](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/3d/) | The whole Slaughter catchment together, 26.8 km: every cave in the club's Compass project, joined by its surface surveys, with Redhouse Lane's resurvey. Each entrance named. |
| **[Slaughter Stream Cave](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/wetsink/)** | [3D view](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/wetsink/3d/) | 12.5 km, its part of the catchment's build, with walls from its LRUD. |
| **[Redhouse Lane Swallet](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/redhouse/)** | [3D view](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/symondsyat/redhouse/3d/) | 11.2 km, its PocketTopo resurvey, with walls from its splays, its passages and 65 places named, and the FoDCCAG survey (19 October 2026, © Mark Tringham and co-authors, CC BY 4.0) as its drawn plan. Routes keep to the usual ways, with ready-made trips, and carry the route description's notes (the ducks, the pitches, the tapes) at the places they pass. |
| **Otter Hole** | [3D view](https://cavesurveying.github.io/gb.forest-of-dean.caves-and-mines/otterhole/) | 6.6 km, the 1976–78 survey. |

What they're built from is in [`web/`](web/): cave-viewer's config (`caves.json`), the Survex
wrappers that fix each survey on the grid, Redhouse's drawn plan and its fit, the notes and the
LiDAR. To build them:

```bash
tools/build_inputs.sh                                          # survex, therion, poppler
(cd web && python -m caveviewer build caves.json --out ../site --no-fetch)
python3 -m http.server -d site                                 # then open http://localhost:8000
```

`tools/` has the converters: `compass2svx.py` (a whole Compass .DAT as one Survex file),
`pockettopo.py` (PocketTopo `.top` files to Survex and Therion), `split3d.py` (one cave's part
of an area's build), `compass.py` (walls from Compass LRUD), `loxclip.py` (walls, cut or
merged) and `fitscan.py` (a printed survey fitted to a centreline).

## Notes for building from it

What came up building the Slaughter catchment in 3D (in the trials, so far):

- **Slaughter Stream's bearings are already corrected.** Its Compass
  surveys (Wet1 to Wet19) say -4 degrees declination, but applied it turns
  the cave 4 degrees about its entrance: Flow Choke then ends up 72 m from
  Redhouse's Marble River, which the FoDCCAG survey says are a few metres
  apart. Without it they're 11 m apart. The catchment's surface surveys do
  need theirs.
- **The project's UTM fixes are about 200 m out**, and not by one shift. The
  Bicknor Street bench mark's position in the club's spreadsheet (SO 58026
  13918, 165.7 m) is good.
- **CL93 is the Symonds Yat bench mark** (SYBM): the Hollow Rock survey up the
  cliff ends on it under that name ("Symonds Yat Bench Mark" in its notes).
  Without equating them the C caves come out 50 to 80 m above the cliff.
- **Station names** differ only in punctuation in places (`1.1` on the
  surface, `1/1` in Wet16): keep them apart when converting.
