<!-- cat: Formula Student -->
# 31 · 3-point bend test & correlation

## Test

The rules require a physical 3-point bend test of a panel made exactly like the monocoque zone (same layup, core and process). FS Rules 2027:

* panel exactly 275 × 500 mm, sides not laminated so the core is visible (T 3.6.1); TSAC panels with core ≤ 5 mm may be 150 × 275 mm on a ≥ 200 mm span with a ≥ 5 mm radius loader
* support span at least 400 mm (T 3.6.7)
* metallic load applicator with a **50 mm radius** that overhangs the panel, with **no material** (rubber, felt) between applicator and panel (T 3.6.8–T 3.6.10)
* a baseline test with steel tube(s) must show at least 85 % rig compliance (T 3.6.3)
* side impact panels must match two side impact tubes in buckling modulus, yield strength and absorbed energy (T 3.6.2)
* one test may cover thinner cores down to 66 % of the tested core, but not for the front bulkhead and the side impact structure (T 3.6.4)
* non-quasi-isotropic laminates: the results belong to the 0° direction, which must be oriented the same way in the chassis (T 3.6.5)
* samples marked permanently with the structure acronym and test date and brought to technical inspection (T 3.6.6)

The *loading pad length* in the app is the contact length used for the indentation check under the 50 mm radius loader; it is not a rule value.

## Prediction

$$k = \frac{P}{\delta} = \left[\frac{L^3}{48Db} + \frac{L}{4Sb}\right]^{-1}$$

with the failure load set by the governing check (face strength, core shear, wrinkling, dimpling, crimping or indentation under the loader). The energy is $\tfrac12P_\text{fail}^2/k$, assuming a linear response to failure.

## Correlation

Enter the measured stiffness (slope of the linear region) and peak load:

$$k_{d,E} = \frac{k_\text{test}}{k_\text{pred}}, \qquad k_{d,\sigma} = \frac{P_\text{test}}{P_\text{pred}}$$

and apply them to the zone. Typical knock-downs are 0.8–1.0 for stiffness and 0.6–1.0 for strength (indentation, imperfect core bonding).

## Two-span method (ASTM D7250)

Testing at two spans separates bending and shear stiffness:

$$\frac1{k_i} = \frac{L_i^3}{48D} + \frac{L_i}{4U}\quad(i = 1, 2) \;\Rightarrow\; D,\ U$$

From these, $E_f^\text{eff} = 2D/(b\,t\,d^2)$ and $G_c^\text{eff} = U\,c/(b\,d^2)$. Comparing them with the predicted values tells you whether a stiffness shortfall comes from the faces or from the core.

## Common surprises

* **Indentation / local core crushing** under the loader is the most common early failure. Rules generally fix the loader size, so use a denser core near hard points or thicker skins.
* **Ribbon direction**: testing with W along the span instead of L can cut the shear stiffness by half.
* **Core splices and node bonds** reduce the shear modulus.
* **Resin-starved or rich skins** change the face modulus. Check Vf with the ply calculator coupon check.

## Further reading

* Formula Student Germany. *FS Rules 2027* (v1.1), chapter T (technical) — use the version of your season, together with the official SES template.
* ASTM D7249 — Standard Test Method for Facesheet Properties of Sandwich Constructions by Long Beam Flexure.
* ASTM D7250 — Standard Practice for Determining Sandwich Beam Flexural and Shear Stiffness.
* ASTM C393 — Standard Test Method for Core Shear Properties of Sandwich Constructions by Beam Flexure.
* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
