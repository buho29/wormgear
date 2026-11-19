# Worm and wheel (Fusion 360 add-in)

[Español](README.md) · **English**

Generates a worm and its worm wheel, parametric and designed to print without supports.

It is in **SOLID > CREATE > Worm and wheel** (part and hybrid designs) and in **ASSEMBLE > CREATE** (assembly designs).
Next to it is **Gears**, for pairs of spur, helical and bevel gears: see [Gears](#gears-spur-helical-and-bevel).

It is part of [WormGear](../README.en.md), which also has a [FreeCAD version](../freecad/README.en.md) with the same math. The front page has what both share: the [parameters](../README.en.md#-parameters), the [mesh check](../README.en.md#-mesh-check) and [how the wheel is computed](../README.en.md#-how-the-wheel-is-computed), with diagrams.

![Worm and wheel turning](img/engrane.gif)

The animation is of a set generated with the add-in: module 1.5, 30 teeth and a 1-start worm (30:1 ratio), with plain ends and a hexagonal bore in the worm. One turn of the worm moves the wheel by one tooth. The images below are of another set: 60 teeth, 3-start worm (20:1 ratio) and a 30° flank.

| Assembly | Wheel teeth (smooth, from the loft) |
|---|---|
| ![Assembly](img/conjunto.jpg) | ![Wheel teeth](img/dientes.jpg) |

## Installation

### Without the repo (zip)

1. Download `WormGear-<version>.zip` from the [Releases](https://github.com/buho29/wormgear/releases) and unzip all of it.
2. Double-click `instalar.bat`. It copies the `WormGear` folder into the Fusion add-ins folder and does not ask for administrator rights.
3. In Fusion: **UTILITIES > ADD-INS** (Shift+S) > *WormGear* > **Run**, and tick *Run on Startup*.

To update, run the `instalar.bat` of the new version: the last dialog values are kept. To remove it, use `desinstalar.bat`. Do not use them on a computer with the development install from `install.ps1`: you would get the add-in twice.

On a Mac, copy the `WormGear` folder from the zip by hand to `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/`.

**To make a new version:**
1. Raise `version` in `WormGear.manifest`.
2. Run `powershell -ExecutionPolicy Bypass -File fusion\installer\make_release.ps1`. It leaves the zip in `dist/`, which is not in git.
3. Upload the zip to a GitHub Release.

### With the repo (development)

```powershell
powershell -ExecutionPolicy Bypass -File fusion\install.ps1
```

Close Fusion first. The script points the Fusion add-ins list at this folder, like the **+** button of the add-ins dialog, and ticks *Run on Startup*. Fusion loads the code straight from the repo and starts the add-in when it opens.

No link (junction) is used in `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns`: Fusion follows it to the repo and the add-in shows up twice. If one is left from an earlier install, the script removes it.

If you change the code, stop the add-in and run it again.

## The dialog

<img src="img/dialogo.png" alt="Add-in dialog (in Spanish)" width="360">

The screenshot is of the dialog in Spanish. The parameters and their defaults are on the [front page](../README.en.md#-parameters).

The summary, below the options, updates as you type. It has one line per value:
- the gear ratio;
- the center distance;
- the lead;
- the lead angle;
- the estimated efficiency, greased and dry;
- whether the worm self-locks: yes, dry only or no;
- the worm and wheel diameters;
- the worm crest and the tooth tip;
- the thread and plain ends, and the face chamfer, if there are any.

Below it come the errors and the warnings: thin worm crest, throat past 45°, overhangs, undercut, pointed teeth and thin hub.

With an error it will not generate.

The dialog, the summary, the messages and the timeline names are in Spanish if Fusion is in Spanish, and in English for any other language (**Preferences > General > Language**; Fusion asks to restart).

The last values are saved in `settings.json`, which is not in git.

## What it creates

- **In an assembly or hybrid design:** three components:
  - "Worm …" and "Wheel …";
  - "Axes …", grounded, with the lines of both axes.

  Each part has a revolute joint about its axis, and the two are tied by a *motion link* with the ratio: drag the worm and the wheel turns.
- **In a part design:** two bodies, without joints.

Everything goes into one timeline group and is undone with a single Ctrl+Z.

**How to print it:** the worm standing and the wheel lying flat.

## How it is built

The wheel calculation is the shared one, explained on the [front page](../README.en.md#-how-the-wheel-is-computed). In Fusion:
- **the worm** is a sweep of the axial profile along a helix;
- **the wheel** is made with one sketch per plane with two splines and two arcs, a loft, a circular pattern, the cut of the disc with its toroidal throat, and the chamfer;
- **the bores** are a sketch and a cut extrusion at the end of each part: they can be edited in the timeline;
- **left-handed**, the motion link is reversed.

![The sketches of one tooth gap and their loft](img/solevacion.png)

The sketches of one tooth gap, one per plane, with the points of their splines, and the loft that joins them (in blue). It is then repeated with the circular pattern and subtracted from the disc.

## Mesh check

The **Check mesh** checkbox of the dialog runs the [check](../README.en.md#-mesh-check) with temporary bodies: interference at 8 positions and backlash measured on each side. With the defaults it gives 0 mm³ and ±3.8°, which is 0.100 mm axial: exactly the requested clearance.

When it finishes, the result is shown in a message. This is the one for the set in the images (in Spanish):

![Check result](img/resultado.png)

## Gears (spur, helical and bevel)

A second button, **SOLID > CREATE > Gears** (also in **ASSEMBLE > CREATE**), makes a pair of gears with the same dialog and the same way of working:

- **Types:** spur, helical, herringbone (no axial thrust), straight bevel and spiral bevel (logarithmic spiral of constant angle; axes at 90°). For spiral bevels the summary says which direction of rotation pushes the pinion out of mesh and warns about the one that pushes it in.
- **Exact profile:** each tooth space is what the basic rack sweeps while rolling on the pitch circle, computed in `wormgear/gears.py`: involute, root trochoid with the standard tip radius (0.38·m), and undercut if there is any. About 6 faces per tooth (9 for herringbone).
- **Profile shift:** automatic (just enough for the pinion not to be undercut, with the opposite shift on the other gear so the axes do not move) or by hand for each gear. If the sum is not 0, the centre distance is recomputed.
- **Made for printing:**
  - backlash (0.1 mm by default, shared by the two gears);
  - radial clearance in mm;
  - tip shortened automatically if it would be under 0.4 mm;
  - 45° chamfer on the tips at the faces;
  - warning if the helix goes over 45° (overhang with the gear lying flat);
  - on bevel gears, a flat back and a heel face of at least 45°, to print them on their back without supports.
- **The pair in place:** gear 2 at its centre distance (or at 90° for bevels), with a tooth in the space of the other. In assemblies, revolute joints and a motion link with the ratio.
- **Mesh check:** interference at 8 phases of a tooth and backlash measured by turning gear 1. With the defaults, 0 mm³ for every type and between 0.099 and 0.102 mm of backlash.
- **Bores:** the same as the worm (round, D flat, hexagonal, square, keyway).

| Spur 12:24 | Herringbone 14:28 | Bevel 12:24 |
|---|---|---|
| ![Spur](img/engranajes_recto.png) | ![Herringbone](img/engranajes_doble.png) | ![Bevel](img/engranajes_conico.png) |

Helical gears are made with one profile per plane, turned as the helix says, and a loft, like the worm wheel. For bevel gears the heel profile is cut with the real motion: the reference crown gear (the bevel equivalent of the rack, with straight or spiral teeth) turns about its axis and the gear about its own, and the tooth space is what it sweeps in the heel plane. Both gears, cut by the same crown gear, mesh without the error of Tredgold's approximation, which in spiral bevels ate almost all the backlash. The toe is the same profile scaled towards the apex, turned as the spiral says (at least 13 sections, and more the further the spiral advances, up to 41).

## Files

- `WormGear.py`: the add-in: registers the two buttons (Worm and wheel, Gears).
- `wormgear/dialog.py`: the shared dialog: fields, live summary, progress window.
- `wormgear/gears.py`: the gear math. It does not depend on Fusion either: `python -X utf8 wormgear/gears.py` runs its self-tests (tooth thickness, involute, centre distance with profile shift).
- `wormgear/gears_ui.py`, `gears_build.py` and `gears_check.py`: the dialog, the construction and the check of the gears.
- `wormgear/geometry.py`: the math. It does not depend on Fusion: `python -X utf8 wormgear/geometry.py` prints a test summary.
- `wormgear/i18n.py`: the English texts. `python -X utf8 wormgear/i18n.py` checks that none is missing.
- `wormgear/build.py`: creates the geometry in the active design.
- `wormgear/check.py`: checks interference and backlash.
- `resources/`: the icons.
- `img/`: the images of this README. The GIFs were made from the Fusion MCP: the bodies and their edges are copied as custom graphics (meshes and lines), turned with the ratio, and one frame is saved per position. The vertices are rotated, not the graphic's transform: that way the bounding box does not grow and the ground, with its shadow, does not move. In `seccion.gif`, the cut is an intersection with a box in every frame, with temporary bodies. The diagrams of the calculation are in the root [`img/`](../img/).
- `install.ps1`: registers this folder in the Fusion add-ins list.
- `installer/`: `instalar.bat`, `desinstalar.bat`, `LEEME.txt` and `README.txt` (English), which go in the zip, and `make_release.ps1`, which builds it.
