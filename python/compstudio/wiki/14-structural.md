<!-- cat: Structures -->
# 14 · Structural analysis overview

The structural tools turn a laminate or sandwich **section** into component-level answers:

| Tool | Section | Answers |
|---|---|---|
| Plate | laminate or sandwich | buckling SF, deflection field, natural frequencies |
| Beam / column | laminate strip or sandwich | deflection (bending + shear), strength and local checks, column buckling, beam frequency |
| Sandwich panel | sandwich | D, S, mass, wrinkling, dimpling, crimping, core-thickness trade |
| Tube | laminate wall | ply SF around the circumference, SP-8007 buckling |

**Shared conventions.** Safety factors are coloured green (≥ 1.5), amber (1.0–1.5) and red (< 1). Resultants reported by the plate (M at the critical point) can be entered in *Laminate analysis* for a ply-by-ply check.

**Assumptions.** Linear elastic, small deflection, no imperfections (apart from the tube knock-down factors), no thermal loads in the plate solver.
