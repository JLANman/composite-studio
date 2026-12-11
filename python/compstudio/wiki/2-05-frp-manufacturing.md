<!-- cat: FRP basics -->
# Manufacturing

In a composite part the material is made at the same time as the part. The process sets the fibre volume fraction, the void content, the fibre straightness and the degree of cure. Those decide how close the part comes to the datasheet properties. Every design value must therefore be tied to a process.

## Processes

| Process | How it works | Typical $V_f$ | Typical voids | Typical use |
|---|---|---|---|---|
| **Wet hand lay-up** | dry fabric wetted with resin by brush or roller, cured at room temperature | 0.25–0.40 | 2–5 % | boats, tooling, repairs, prototypes |
| **Wet lay-up + vacuum bag** | as above, then compacted under a vacuum bag, excess resin bled off | 0.35–0.50 | 1–3 % | prototypes, low-volume parts |
| **Vacuum infusion (VARTM)** | dry preform under a vacuum bag; resin drawn through it by vacuum | 0.45–0.55 | < 2 % | large parts: boat hulls, wind blades |
| **Resin transfer moulding (RTM)** | dry preform in a closed rigid mould; resin injected under pressure | 0.50–0.60 | < 1 % | medium series, two good surfaces, tight tolerances |
| **Prepreg, vacuum bag only (out of autoclave)** | prepreg laid up, vacuum bagged, oven cured | 0.55–0.60 | 1–2 % | motorsport, UAVs, tooling, sports goods |
| **Prepreg, autoclave** | as above, cured under 3–7 bar gas pressure in an autoclave | 0.58–0.65 | < 1 % | aerospace primary structure, top motorsport |
| **Filament winding** | resin-wetted tows wound onto a rotating mandrel | 0.55–0.70 | 1–3 % | pressure vessels, tubes, drive shafts |
| **Pultrusion** | tows pulled through a resin bath and a heated die | 0.55–0.70 | 1–2 % | constant profiles: rods, beams, strips |
| **Compression moulding (SMC, thermoplastic stamping)** | material pressed in a heated matched mould | 0.20–0.55 | < 2 % | high-volume automotive and industrial parts |
| **Automated fibre placement / tape laying (AFP / ATL)** | robots lay prepreg tape or tows, then autoclave or oven cure | 0.58–0.65 | < 1 % | large aerospace skins and spars |

Ranges are typical for well-controlled processes; values outside them are common.

## Vacuum bagging

Most prepreg and wet lay-up parts are cured under a vacuum bag. The stack from the mould up:

1. **Mould** with release agent (or release film).
2. **Laminate** (the plies).
3. **Peel ply**: a fabric that leaves a clean, rough surface ready for bonding when it is torn off.
4. **Release film** (perforated if resin should bleed out).
5. **Breather / bleeder**: a felt that lets air flow to the vacuum port and absorbs excess resin.
6. **Vacuum bag** sealed to the mould with sealant tape, and a vacuum port.

Vacuum alone gives up to about 1 bar of consolidation pressure. An autoclave adds 3–7 bar, which compresses voids and gives higher, more uniform fibre fractions. **Debulking** (applying vacuum for some minutes every few plies) removes trapped air during lay-up and is important for out-of-autoclave prepregs.

## Fibre volume fraction and void content

$V_f$ and the void content $V_v$ are measured by burning off or dissolving the matrix (ASTM D3171) or from the density and the cured ply thickness. Most properties scale with $V_f$:

* fibre-dominated properties (longitudinal stiffness and tension strength) almost linearly (rule of mixtures, see *Micromechanics*);
* matrix-dominated properties (transverse, shear, compression, interlaminar) also depend on $V_f$, but much more on voids, cure and fibre straightness.

When you take ply properties from a datasheet, check the $V_f$ or ply thickness it refers to. A laminate made at a lower $V_f$ is thicker for the same fibre amount, and its per-thickness properties are lower. In the app, the *Ply calculator* and *Micromechanics* pages convert between areal weight, $V_f$ and thickness.

## Defects and their effects

| Defect | Cause | Main effect |
|---|---|---|
| **Voids / porosity** | trapped air, moisture or volatiles; too little pressure; out-time | lower interlaminar shear (roughly 5–10 % per 1 % voids), compression and fatigue strength |
| **Dry spots** | incomplete infusion or impregnation | local loss of compression, shear and bond strength |
| **Resin-rich or resin-starved areas** | uneven pressure, bridging over corners, too much bleed | lower stiffness (rich) or poor compression and bonding (starved) |
| **Fibre waviness and wrinkles** | consolidation over curvature, poor drape, ply bridging | large loss of compression strength; a wrinkle can halve it locally |
| **Fibre misalignment** | inaccurate lay-up | lower stiffness and strength; unintended coupling (see *Engineering constants*) |
| **Ply drop errors, gaps, overlaps** | lay-up or AFP errors | stress concentrations, local thickness change |
| **Incomplete cure** | wrong cycle, cold mould, old material | low $T_g$, low hot/wet properties, creep |
| **Delaminations, inclusions** | impact during handling, backing paper left in | through-thickness weakness; compression strength loss |
| **Spring-in and warpage** | residual stresses, unsymmetric lay-ups, tool expansion | geometric deviation, assembly stresses |

Inspection: visual and tap testing find gross defects; ultrasonic C-scan finds voids, delaminations and inclusions; cross-section micrographs show $V_f$, voids and waviness; thermography is used on large areas. For prototypes, **test coupons cut from the same lay-up and cure** are the most direct evidence of what the process achieves.

## Tooling and design for manufacture

* Mould material: aluminium and steel are cheap to machine but expand far more than carbon; carbon-fibre or Invar tools match the part's expansion for high-temperature cures.
* Draft angles and corner radii (at least 3–5 times the laminate thickness inside) help release and avoid resin-rich or bridged corners.
* Thickness changes need **ply drops**: stagger them (about 10–20 times the dropped thickness apart in the load direction) and cover them with continuous plies.
* Plan for machining and drilling: carbon is abrasive, needs carbide or diamond tools, and delaminates at the exit side of holes unless backed up.

## Further reading

* Campbell, F. C. (2004). *Manufacturing Processes for Advanced Composites*. Elsevier.
* Åström, B. T. (1997). *Manufacturing of Polymer Composites*. Chapman & Hall.
* CMH-17 (Composite Materials Handbook), Vol. 3: Materials Usage, Design and Analysis. SAE International.
* ASTM D3171 — Standard Test Methods for Constituent Content of Composite Materials.
