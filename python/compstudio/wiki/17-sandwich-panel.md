<!-- cat: Structures -->
# 17 · Sandwich panel

A sandwich definition is a top face laminate, a core and a bottom face laminate. Both faces are defined from the outer surface inward.

## Core selection guide

| Core | Pros | Cons | Typical FS use |
|---|---|---|---|
| Aluminium honeycomb | highest shear stiffness & strength per mass, cheap | galvanic corrosion with carbon (needs a glass/film barrier), dents | side impact, floor, front bulkhead |
| Aramid (Nomex) honeycomb | tough, no corrosion, good fatigue | lower shear modulus, moisture uptake | non-SES panels, bodywork |
| PMI foam (Rohacell class) | isotropic, machinable, high temperature cure, closed cell | lower shear stiffness than Al honeycomb at the same density | complex curvature, inserts |
| PVC foam | cheap, easy | lower temperature limit | low-load panels |

**Honeycomb directions.** Shear properties in the ribbon (L) direction are about 1.5–2× those in the W direction. Align L with the primary bending span. Set the *Ribbon direction* in the definition.

**Density matters.** Core shear strength rises roughly with $\rho^{1.5}$ and crush strength with $\rho^{1.5\text{–}2}$. Higher density cores fix indentation and core-shear failures at a mass cost of $\rho\,c$.

## Local stability

Wrinkling, dimpling and crimping are computed in both directions. Keep the face stress below all three, with margin, at your design load.

## Mass

$m = \rho_{f1}t_1 + \rho_{f2}t_2 + \rho_c c$ (kg/m²). Add 0.1–0.3 kg/m² of film adhesive or excess resin for honeycomb panels, as a separate thin layer or as a correction.

## Further reading

* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
* Vinson, J. R. (1999). *The Behavior of Sandwich Structures of Isotropic and Composite Materials*. Technomic.
* Hexcel (2000). *HexWeb Honeycomb Sandwich Design Technology*, publication AGU 075b. Hexcel Composites.
* Allen, H. G. (1969). *Analysis and Design of Structural Sandwich Panels*. Pergamon Press.
