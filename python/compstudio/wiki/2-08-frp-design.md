<!-- cat: FRP basics -->
# Design and testing

## Design values (allowables)

Composite properties scatter more than metal properties and depend on the process, so design values are derived statistically from tests on the actual material and process:

* **Mean value**: average of the tests. Used for stiffness (moduli) in most analyses.
* **B-basis**: a value that at least 90 % of the population exceeds, with 95 % confidence. Used for strength where the structure is redundant (load can take another path).
* **A-basis**: 99 % of the population, with 95 % confidence. Used for single load-path structure.

With few tests the basis values fall far below the mean, because the confidence interval is wide. For a normal distribution and only a handful of specimens, the B-basis value can be 15–25 % below the mean even with a modest coefficient of variation. CMH-17 Vol. 1 gives the statistics.

The built-in materials in this app are **typical handbook values (means)**. Replace them with datasheet or, better, coupon test values before relying on a result (see *Material properties*).

## Knock-downs

Allowables measured on small, perfect coupons at room temperature must be reduced for the conditions of the real part:

| Effect | How it is covered | Typical size |
|---|---|---|
| **Environment** (hot/wet, cold/dry) | tests at the extreme conditions, or factors | compression and shear: 10–30 % lower hot/wet than at room temperature |
| **Damage** (impact, BVID) | compression after impact tests; strain limits | CAI strength 40–60 % of undamaged |
| **Notches and holes** | open-hole tension/compression tests; *Open-hole strength* | 40–60 % of unnotched strength for typical bolt holes |
| **Process and scale** | element tests on real lay-ups; process control | depends on the process; voids and waviness are the main drivers |
| **Fatigue and creep** | fatigue tests; strain limits | often covered by the damage and environment knock-downs for carbon |

These factors stack. That is why aerospace design strains for carbon laminates were historically only about 0.3–0.45 %, a quarter of the fibre's strain to failure.

## Factors of safety and load cases

* **Limit load**: the largest load expected in service. The structure must carry it without permanent damage or detrimental deformation.
* **Ultimate load**: limit load times a factor of safety, typically 1.5 in aerospace. The structure must carry it without failure (it may be damaged).
* Many non-aerospace rules use different factors; check the applicable code or rulebook.

In the app, safety factors (SF) are load multipliers: SF = 1 means failure at the applied load. A margin of safety is MS = SF − 1 (or allowable/applied − 1).

## Design rules of thumb

**Lay-up**

* Symmetric and balanced unless coupling is wanted on purpose.
* At least about 10 % of the plies in each of 0°, ±45° and 90°.
* No more than 3–4 plies of the same angle stacked together.
* ±45° plies on the outer surfaces for impact, buckling and bonded joints.
* Change the angle between neighbouring plies by no more than 45° where possible (less interlaminar stress).

**Geometry**

* Avoid sharp corners: inside radii at least 3–5 times the laminate thickness.
* Taper thickness changes with staggered ply drops; keep continuous plies on the outside.
* Keep holes at least 3 diameters from edges and from each other (bolted joints: see *Bolted joints*).
* Prefer double-shear joints, scarfed or stepped bonded joints for primary loads; single-lap joints cause peel.

**Load paths**

* Put 0° plies along the main tension and compression paths, ±45° where shear and torsion act.
* Introduce point loads over a large area (doublers, inserts, potting) and into both faces of a sandwich.
* Avoid through-thickness tension (curved sections opening under load, pull-off of bonded brackets) or check it explicitly.

## Testing: the building-block approach

Composite structures are validated in levels: many small, cheap **coupon** tests give material allowables; fewer **element** tests (joints, notched specimens, sandwich beams) check the details; a few **sub-component** and **component** tests confirm the analysis of the real structure. Each level checks that the analysis predicts the next one.

### Common coupon test standards

| Property | Standard |
|---|---|
| Tension (modulus, strength, Poisson's ratio) | ASTM D3039, ISO 527-4/-5 |
| Compression | ASTM D6641 (combined loading), ASTM D3410, ISO 14126 |
| In-plane shear | ASTM D3518 (±45° tension), ASTM D7078 (V-notched rail), ASTM D5379 (Iosipescu) |
| Interlaminar shear (short beam) | ASTM D2344, ISO 14130 |
| Flexure | ASTM D7264, ISO 14125 |
| Open-hole tension / compression | ASTM D5766, ASTM D6484 |
| Bearing | ASTM D5961 |
| Impact and compression after impact | ASTM D7136, ASTM D7137 |
| Mode I / mode II fracture toughness | ASTM D5528, ASTM D7905 |
| Fibre, resin and void content | ASTM D3171, ASTM D2734 |
| Glass transition | ASTM D7028 (DMA), ASTM E1356 (DSC) |
| Moisture absorption and conditioning | ASTM D5229 |
| Sandwich: core shear, flexure | ASTM C393, ASTM D7249, ASTM D7250 |
| Sandwich: flatwise tension and compression | ASTM C297, ASTM C365 |

The *Test data* and *Test correlation* pages store your own test curves and compare them with the theory.

## How the basics map to the app

| Topic | App pages |
|---|---|
| Fibre, matrix and ply properties | *Material library*, *Micromechanics*, *Fibre volume fraction*, *Ply calculator*, *Fabric lamina* |
| Laminate stiffness and lay-up | *Laminate builder* (*CLT*, *Engineering constants*, *Design charts*) |
| Stresses and strength | *Laminate analysis* (*Ply stresses*, *Failure criteria*, *Progressive failure*, *Hygrothermal effects*) |
| Structures | *Beam*, *Sandwich beam*, *Sandwich panel*, *Plate*, *Tube*, *Shell* |
| Joints and holes | *Open-hole strength*, *Bolted joints*, *Bonded joints* |

## Further reading

* CMH-17 (Composite Materials Handbook), Vol. 1 (guidelines for property testing and statistics), Vol. 3 (design and analysis). SAE International.
* Kassapoglou, C. (2013). *Design and Analysis of Composite Structures*, 2nd ed. Wiley.
* Niu, M. C. Y. (1992). *Composite Airframe Structures*. Conmilit Press.
* Baker, A., Dutton, S., Kelly, D. (2004). *Composite Materials for Aircraft Structures*, 2nd ed. AIAA.
