# Composite Studio

A desktop app for designing composite laminates and sandwich structures, with a dedicated **Formula Student monocoque suite** (SES equivalency with theory and tested-panel pass / fail, test correlation) and a built-in theory wiki.

The app is written in **Python** (PySide6 / Qt, NumPy, SciPy, Plotly) and lives in [`python/`](python/).

| | |
|---|---|
| ![Laminate builder](docs/screenshots/laminate.png) | ![SES zones](docs/screenshots/fs_zones.png) |
| ![Test data](docs/screenshots/testdata.png) | |

## Getting started

Requires Python 3.10 or newer (Windows is the tested platform). Double-click `python\run.bat`: on the first run it creates a virtual environment and installs the requirements, then starts the app. Or, from PowerShell:

```powershell
cd python
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m compstudio
```

Tests:

```powershell
cd python
.venv\Scripts\python -m pytest tests          # solver tests (closed-form checks)
.venv\Scripts\python tests\smoke_ui.py        # opens every page and exercises it
```

Stand-alone Windows app (no Python needed on the target PC): run `python\build_exe.bat`. It builds `python\dist\CompositeStudio\CompositeStudio.exe`; zip the whole `CompositeStudio` folder to share it. The package can also be installed with `pip install .` from `python/` (command `composite-studio`).

New to the app? Open **Wiki → Getting started**, or press the **Theory** button on any page.

## Features

| Area | Tools |
|---|---|
| Ply design | Material library (plies, cores, fibres, resins; built-ins + your own) · Ply calculator (FAW / Vf / thickness, coupon void check) · Micromechanics (ROM, Halpin-Tsai, Chamis, CCA, mixed; Vf sweeps; save as ply) |
| Laminate | Builder (layup codes, ply table, reorder / reverse / mirror / rotate, ABD, compliance, As, engineering constants, CTE, classification, **3D exploded stack**) · Analysis (mech/thermal/moisture response, ply stresses & strains with CSV export, first-ply failure with 8 criteria and thermal pre-stress, progressive failure, failure envelopes, polar & carpet charts) |
| **3D failure bodies** | Ply failure surfaces in (σ1, σ2, τ12) for any criterion, coloured by failure mode or overlaid for comparison · Laminate first-ply failure bodies in any three of Nx…Mxy, coloured by mode or governing ply · load point with ray to failure |
| Structures | Plate (Rayleigh-Ritz FSDT: buckling, deflection, vibration; S/C/F edges; laminate or sandwich; 3D mode shapes) · Beam / column · Sandwich panels (D, S, mass, wrinkling, dimpling, crimping, 3D section, core sweep) · Tube & pressure vessel (3D SF map, SP-8007 buckling) · Shell (WIP; finite elements for curved surfaces and imported STL / OBJ / .inp / .msh meshes: stiffness, deflection, ply SF, core shear) |
| Joints | Open hole (Lekhnitskii, Whitney-Nuismer) · Bolted (Huth flexibility load share, margins) · Bonded (Goland-Reissner, Volkersen) · with solid laminates or sandwich panels, as is (bolted: bearing on the loaded skin) or with the core removed and the skins bonded together (the only sandwich option for bonded laps) |
| **Formula Student** | SES zone equivalency vs baseline steel tubes (EI, strength, energy, perimeter shear): pick **one or more sandwich panels per zone**, with or without test data, enter **one or more panel heights**, and get a **pass / fail for the theory** (with knock-downs) **and for every tested panel** (measured 3PB scaled by height / specimen width to the SES span, measured perimeter-shear peak), with CSV export · **Test data & correlation** (one page; correlation with theory at the bottom): import 3-point bend and perimeter shear curves (CSV/TXT, any delimiter, units), stiffness from the max. two-point gradient of 300 picked points ≥ 1 mm apart (3PB default) or a window fit, with an exportable gradient chart per panel (PNG / SVG / PDF), toe compensation; measured vs theoretical stiffness, failure load and energy absorption of all panels, test/theory ratios fitted through the total skin thickness (mean, linear or power law), knock-downs per sandwich layup read from the fits (written to the SES zones on request); pictures and videos per panel with the load curve overlaid on the video (synchronised by hand, exportable as MP4); picked points exportable as CSV / TXT · Layup optimiser · Inserts · Rules & assumptions |
| Wiki | 35 theory pages with equations (KaTeX), searchable, opened from each tool's **Theory** button |

Projects save to one `.pfoerd` file (File menu; format described in the wiki, *Getting started*). The working project autosaves to `%APPDATA%\CompositeStudio\autosave.pfoerd`. Convert old `.csproj.json` files with `python -m compstudio.convert <folder>`.

## Layout

```
python/compstudio/core/   pure solvers: clt, failure (vectorised, failure bodies), micromechanics, plate, sandwich,
                          structures, fs, testdata
python/compstudio/ui/     Qt main window, shared widgets / Plotly views, charts, media viewer, import dialog
python/compstudio/ui/pages/  one module per page group
python/compstudio/wiki/   wiki pages (Markdown + LaTeX)
python/compstudio/testpanels.py   test panels, curves, media and the correlation data model
python/tests/             pytest solver tests + UI smoke test
docs/screenshots/         README pictures
```

## Caveats

* Built-in material values are typical handbook numbers. Replace them with supplier or test data.
* FS rule values (tube sizes, steel properties, perimeter-shear loads, specimen and fixture geometry) are editable **defaults**. Verify them against the current season's rulebook and submit through the official SES template.
* Perimeter-shear stiffness theory is indicative only; correlate strength first.
* Analytical methods only: no FE, no geometric non-linearity.

## License

MIT, see [LICENSE](LICENSE). The bundled KaTeX (`python/compstudio/assets/katex`) is MIT-licensed by its own authors. The app and its results come without warranty: verify safety-relevant results (e.g. SES equivalency) independently.
