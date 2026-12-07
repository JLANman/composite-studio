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

**Energy.** The tube energy is elastic up to the UTS load, $\tfrac12P_u^2/k$. The official SES counts more energy for the tubes, so the energy ratio here is not the SES ratio.

The comparison is made at equal span, so the result is independent of the span for EI, and nearly so for strength.

## Workflow in the app

1. **Zones table.** Set the tube OD × wall, tube count, panel height and perimeter shear requirement of each zone, then list the **layups** used in it (one or more sandwich panels, each with its area and knock-downs). Areas per zone and layup can come from the simplified monocoque (wiki 35).
2. Read the **EI, strength, energy and perimeter ratios** for every layup. All must be ≥ 1. A zone passes only if **every** layup in it passes: each layup is checked on its own against the full baseline, which is the conservative reading of the SES.
3. **Test** the panels and import the curves on the *Test data* page and compare them in its *Correlation with theory* section (wiki 36, 37); apply the stiffness/strength knock-downs to the layups that use that panel so the SES values are test-backed.
4. Use the **optimiser** to minimise areal mass per zone.
5. **Export CSV** of the summary for your SES and design report.

## Typical monocoque layups (starting points, not recommendations)

* Side impact: 2×2 twill ±45° outer + UD 0° plies (along the car) + twill, Al honeycomb 20–30 mm. Keep the 0° share ≤ 50 % (T 3.5.3) and no UD on the surface (T 3.5.8).
* Floor: twill + UD, Al or aramid honeycomb 10–20 mm.
* Front bulkhead: thick twill/UD skins, high-density Al honeycomb or solid laminate, plus anti-intrusion plate rules.
* Hard-point areas: core replaced by potting, solid laminate or high-density foam inserts.

Keep the layup symmetric about the core where possible, cover aluminium honeycomb with a glass ply or film to avoid galvanic corrosion, and close out the core at all edges and cut-outs.
