<!-- cat: Formula Student -->
# 32 · Perimeter shear & inserts

## Perimeter (punch) shear

The perimeter shear test pushes a flat punch (typically Ø25 mm) through the panel while it is supported around the punch. It represents a tube or object punching through the side of the monocoque. Prediction per skin:

$$P_\text{skin} = \pi D_p\,t_\text{skin}\,\tau_\text{punch}$$

where $\tau_\text{punch}$ is the through-thickness punch shear strength of the laminate (library field *τ punch*; typically 90–130 MPa for carbon/epoxy, but **use test data**). The app compares either the weaker single skin (conservative) or both skins combined with the zone requirement. Check how your rulebook defines the measured value (for example the first peak load).

FS Rules 2027: 25 mm flat punch, sample at least 100 × 100 mm, supported everywhere except a 32 mm hole, not clamped, and the thinner skin faces the punch (T 3.6.11–T 3.6.12). Requirements: side impact structure ≥ 7.5 kN (T 3.15.4), front bulkhead support ≥ 4 kN (T 3.14.4), front bulkhead equal to a 1.5 mm steel plate (T 3.13.1; the rule gives no shear strength, so take the value from the SES template). Enter the requirement per zone on the SES zones page. The perimeter shear data must also prove the shear area of bolted primary-structure attachments (T 3.16.2).

## Inserts and hard-points

> **Work in progress.** The *Inserts & hard-points* page is still being developed; its inputs, formulas and 3D view may change, and the screening model is not yet verified against tests.

Suspension pick-ups, harness mounts, roll-hoop attachments and engine mounts introduce concentrated loads. Common solutions: potted inserts (core removed and filled with potting compound), aluminium inserts bonded through the panel, local solid laminate, or high-density foam/core blocks.

Screening model used in the app:

$$P_\text{pull-out} \approx \pi D_\text{pot}\left(t_f\tau_\text{punch} + c\,F_{s,\text{core}}\,\eta\right), \qquad P_\text{in-plane} \approx F_{br}\,d_\text{insert}\,(t_1 + t_2)$$

η (≈ 0.5) accounts for the non-uniform core shear around the pot. $d_	ext{insert}$ is the metal insert (bush) diameter that the face skins bear on in-plane; without an insert, enter the bolt Ø (the app uses the larger of the two).

* FS Rules 2027 loads: each bolted primary-structure attachment point 30 kN in any direction, with at least two M8 8.8 bolts and 2 mm steel backing plates (T 3.16.1, T 3.16.3); panel joints and the AIP one M8 per 200 mm of perimeter (T 3.16.5); blind inserts or other backing plates only if tested to 15 kN pull-out and radial per bolt (T 3.16.6, the app's default loads); harness attachments 13 kN (shoulder, lap) and 6.5 kN (anti-submarine), 19.5 kN if lap and anti-sub are within 100 mm, tested physically on laminate (T 4.5). The core must not crush under critical fasteners (T 3.5.5), and backing plates must be fully supported and near-round (T 3.5.6, T 3.5.7).
* Use backing plates or doubler plies to spread load, and keep fastener holes away from core edges.
* For the ESA/ECSS insert design approach see the *Insert Design Handbook* (ESA PSS-03-1202).

## Further reading

* Formula Student Germany. *FS Rules 2027* (v1.1), chapter T (technical) — use the version of your season, together with the official SES template.
* ECSS-E-HB-32-22A (2011). *Space engineering — Insert design handbook*. European Cooperation for Space Standardization.
* Hexcel (2000). *HexWeb Honeycomb Sandwich Design Technology*, publication AGU 075b. Hexcel Composites.
