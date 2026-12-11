<!-- cat: Start here -->
# Getting started

Composite Studio is a desktop design suite for composite laminates and sandwich structures, with a dedicated **Formula Student monocoque** toolkit.

New to fibre composites? The **FRP basics** section of this wiki explains fibres, matrices, material forms, manufacturing, mechanical behaviour, sandwich construction and design values before the theory pages.

## Workflow

1. **Library**: define plies (lamina), cores, fibres and resins. Built-ins are typical handbook values; duplicate them and replace with datasheet or coupon data.
2. **Ply calculator / Micromechanics**: cured ply thickness, Vf, void content, and UD lamina properties from fibre + resin.
3. **Laminate builder**: type a layup code (`[0/±45/90]s`) or edit the ply table. Drag a ply by its number (⠿) on the left to move it in the stack. ABD, engineering constants and classification update live.
4. **Laminate analysis**: apply N, M, ΔT, ΔM; read ply stresses, first-ply failure (8 criteria), progressive failure, envelopes and design charts.
5. **3D failure bodies**: ply failure surfaces in (σ1, σ2, τ12) and laminate first-ply failure bodies in any three force/moment resultants.
6. **Structures**: plate (buckling / deflection / vibration, with 3D mode shapes), beam & column, sandwich panel, tube, and the **shell** page (finite elements) for curved surfaces and imported meshes.
7. **Joints**: open hole, bolted joint, bonded joint.
8. **Formula Student**: zone-by-zone SES equivalency against baseline steel tubes, several sandwich panels and panel heights per SES zone with a pass / fail for the theory and for every tested panel, **test correlation** of measured 3-point bend and perimeter shear stiffness, failure load and energy against theory, fitted through the skin thickness, with knock-downs, inserts and a minimum-mass optimiser.

## Projects

*File → Save* writes everything (materials, laminates, sandwiches, FS zones, test data) into one **`.pfoerd`** file. The app also autosaves the working project between sessions (`%APPDATA%\CompositeStudio\autosave.pfoerd`).

**The .pfoerd format.** The file starts with the text line `PFOERD/1`, which names the format and its version. The rest is the project as gzip-compressed JSON, so files are about a quarter of the old size, and the gzip checksum catches a damaged or incomplete file. A file is written to a temporary name first and then renamed, so a crash during saving cannot leave a half-written project.

**Sharing a project with its media: *File → Export project with media (.zip)…***
* The zip contains the project as `<name>.pfoerd` and a `<name>_media/` folder with a copy of every linked picture, video and raw data file, sorted by panel and test.
* A `README.txt` also lists any linked file that could not be found.
* Unzip it anywhere and open the `.pfoerd`: the media are found automatically.
* The project you are working on is not changed.

Pictures, videos and raw files are otherwise only linked from the project, not stored in it (see *Test data*), so the `.pfoerd` alone carries the curves and results but not the media.

**Older files.** `.csproj.json` projects, including those of the earlier Electron version, still open. Saving one asks for a new `.pfoerd` name and never overwrites the old file. To convert many files at once, run `python -m compstudio.convert <folder or files>`: it writes a `.pfoerd` next to each one, checks it, and moves the original into an `_old_csproj_json` folder beside it.

Every plot is interactive (Plotly): drag to rotate 3D views, scroll to zoom, double-click to reset, and use the camera icon to save a PNG.

## Units and sign conventions

See *Units & conventions*. Everything is consistent N–mm–MPa; masses are in kg/m² or g/m².

> **Engineering responsibility.** These are analytical methods for design and sizing. Allowables must come from tests, and competition structural equivalency must follow the current rulebook and official templates.
