<!-- cat: Formula Student -->
# 30 · FS monocoque & structural equivalency

A Formula Student / FSAE car may replace the baseline steel space-frame with a composite monocoque, provided the team proves **structural equivalency** for each primary-structure zone. This is done through the competition's SES (Structural Equivalency Spreadsheet) and required physical tests.

> The zone values are your inputs; the defaults are only starting values. Rules change between seasons and competitions, and the official SES template is what counts.

## What is compared

For each zone (front bulkhead, front bulkhead support, side impact structure, main hoop bracing support, floor …) the sandwich panel that replaces the tubes is compared with **N baseline tubes** in 3-point bending over the same span:

| Property | Panel | Tubes |
|---|---|---|
| Flexural rigidity | $EI = D\cdot h_\text{zone}$ | $N E_sI_\text{tube}$ |
| Ultimate load | governing panel failure load | $P_u = 4N\sigma_{UTS}I/(cL)$ |
| Energy absorbed | $\tfrac12P_\text{fail}\delta_\text{fail}$ | $\tfrac12P_u^2/k$ |
| Perimeter shear | $\pi D_p t\tau$ per skin | rule requirement (N) |

$h_\text{zone}$ is the height of panel that replaces the tubes (for example the vertical extent of the side impact zone). Steel values (T 3.2.4) are E = 200 GPa, σy = 305 MPa and UTS = 365 MPa non-welded, σy = 180 MPa and UTS = 300 MPa welded.

## Inputs only

The SES zones page compares each layup with the baseline **only from your inputs**: tube OD × wall, tube count and the panel height (beam width) of the zone, plus the span and the perimeter-shear requirement you enter. Nothing from the rulebook is added on top: no minimum sections, no laminate rules and no absolute energy minimum. A layup passes when the EI, strength and energy ratios are ≥ 1 and the perimeter shear meets your requirement.

The default zones are only starting values. For reference, FS Rules 2027 give the baseline as a minimum section (T 3.2.1 Table 2: I = 8509 mm⁴ and A = 119 mm² for impact structures and the front bulkhead, I = 6695 mm⁴ and A = 91 mm² for the front bulkhead support and main hoop bracing supports), the side impact vertical wall up to 320 mm as two tubes, and perimeter shear of 4 kN (front bulkhead support), 7.5 kN (side impact) and a 1.5 mm steel plate (front bulkhead). The *Assumptions & rules* page lists these values; check them yourself, for example the laminate rules T 3.5.3, T 3.5.4 and T 3.5.8 and the 65 J energy of T 3.15.4.

**Energy.** Optional per zone (*Energy check*): compared with a fixed value when *Energy req.* is set, otherwise with the tubes, whose energy is elastic up to the UTS load, $\tfrac12P_u^2/k$. The official SES counts more energy for the tubes, so the energy ratio here is not the SES ratio.

The comparison is made at equal span, so the result is independent of the span for EI, and nearly so for strength.

## Workflow in the app

1. **Zones table.** Set the tube OD × wall, tube count and perimeter shear requirement of each zone (the baseline). **Energy check** switches the energy-absorption criterion on or off for the zone; **Energy req. [J]** is the energy the panel must absorb up to failure (e.g. 65 J for the side impact structure, T 3.15.4). Leave it at 0 to compare with the energy of the baseline tubes, ½·Pu²/k.
2. **Sandwich panels of the zone.** Add one or more panels. For each one:
   1. pick the **sandwich panel**. The list shows how many tested panels (with a 3PB or PS curve on the *Test data* page) each sandwich has; a sandwich without test data is checked by theory only;
   2. enter one or more **panel heights** (e.g. `275; 320`). Every height gets its own result rows;
   3. tick the **tested panels** to check. By default all tested panels of that sandwich are ticked, except those excluded from the correlation. *Theory only* unticks all of them.
   Area and knock-downs kd are per panel; the area only sets the mass.
3. Read the **pass / fail** table. There is one row per zone × panel × height for the **theory** (laminate and core data with the panel's kd) and one row per **ticked tested panel** (measured, no kd). EI, strength, energy and perimeter ratios must all be ≥ 1. A tested row is *not decided* when a required test is missing (e.g. no perimeter shear curve), unless another ratio already fails.
4. A zone passes the theory only if **every** enabled panel and height passes, and passes the tests only if every tested row passes.
   The **Panels by zone** chart shows one plot per criterion (EI, failure load, energy, perimeter shear) with its requirement as a dashed line.
5. Use the **optimiser** to minimise areal mass for a zone, panel and height.
6. **Export CSV** of the summary for your SES and design report.

**Spans.** Theory rows are compared at the SES span $L$ (*Settings*). Each tested panel is compared at **its own test span** $L_t$: the span of its 3-point bend test on the *Test data* page (by default the *Test set-up* span, or the panel's own value). The baseline tubes are evaluated over the same span $L_t$, so the test is compared like for like and no span scaling is needed. The results table shows the span of every row, and in the chart the requirement lines become one short line per bar when the spans differ.

**Tested panels at another height.** The 3-point bend specimen (width $b_t$) is scaled from its width to the panel height $h$:

$$EI = \frac{k\,L_t^3}{48}\cdot\frac{h}{b_t},\qquad P = P_t\cdot\frac{h}{b_t},\qquad E = E_t\cdot\frac{h}{b_t}$$

with $k$ the measured stiffness, $P_t$ the maximum load and $E_t$ the energy to the maximum load, compared with the tubes' $EI$, $P_u(L_t)$ and energy $\tfrac12 P_u^2/k_{tubes}(L_t)$ (or the zone's fixed energy). Perimeter shear uses the measured first peak of the PS test directly.

## Typical monocoque layups (starting points, not recommendations)

* Side impact: 2×2 twill ±45° outer + UD 0° plies (along the car) + twill, Al honeycomb 20–30 mm. Keep the 0° share ≤ 50 % (T 3.5.3) and no UD on the surface (T 3.5.8).
* Floor: twill + UD, Al or aramid honeycomb 10–20 mm.
* Front bulkhead: thick twill/UD skins, high-density Al honeycomb or solid laminate, plus anti-intrusion plate rules.
* Hard-point areas: core replaced by potting, solid laminate or high-density foam inserts.

Keep the layup symmetric about the core where possible, cover aluminium honeycomb with a glass ply or film to avoid galvanic corrosion, and close out the core at all edges and cut-outs.

## Further reading

* Formula Student Germany. *FS Rules 2027* (v1.1), chapter T (technical) — use the version of your season, together with the official SES template.
* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
* ASTM D7250 — Standard Practice for Determining Sandwich Beam Flexural and Shear Stiffness.
