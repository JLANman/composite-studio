<!-- cat: Formula Student -->
# 33 · Monocoque sandwich design guide

## Laminate

* **Symmetric about the core** to avoid warping. Each face can itself be unsymmetric, as long as the sandwich as a whole is symmetric.
* **Woven outer plies** (2×2 twill) give surface quality, damage tolerance and drape; **UD plies** add stiffness efficiently along the main load paths (along the car for side impact and floor panels).
* At least one ±45° (or fabric at 45°) ply in each face, for torsion, shear-out at hard-points and handling damage.
* Ply drops: stagger them by ≥ 10–20 mm per ply and cover them with a continuous outer ply.

## Core

* Choose the thickness for EI (it scales with $d^2$) and the density for core shear, indentation and inserts.
* Align the honeycomb ribbon (L) with the principal bending span.
* Splice cores with foaming adhesive; never leave gaps at a splice in an SES zone.
* Edge close-outs: chamfer the core at about 30–45° or fill with potting. Avoid abrupt thickness changes in primary structure.

## Global structure

* **Torsional stiffness** of the chassis is dominated by the closed section: maximise the enclosed area and keep the cockpit opening frame stiff.
* Use the **Plate** tool on floor and side panels to check buckling under chassis torsion shear flow, and their natural frequencies against engine/drivetrain excitation.
* Keep hard-points on sandwich regions with denser core or local solid laminate, and check each with the insert tool *and* a test.

## Manufacturing

* Out-of-autoclave prepreg with a vacuum-bag-only cure is common. Expect lower Vf and higher voids than autoclave, and enter properties accordingly.
* Co-cure vs secondary bond: co-cured honeycomb skins dimple into the cells (telegraphing), which lowers face compression strength and dimpling resistance. Many teams cure the outer skin first, then bond the core with film adhesive, then cure the inner skin.
* Weigh a witness panel and compute the real areal mass and Vf with the ply calculator.

## Verification ladder

Coupons (ply properties) → sandwich beam tests (3-point bend at two spans, perimeter shear) → insert tests → SES equivalency → full-chassis torsion test.

## Further reading

* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
* Hexcel (2000). *HexWeb Honeycomb Sandwich Design Technology*, publication AGU 075b. Hexcel Composites.
* Kassapoglou, C. (2013). *Design and Analysis of Composite Structures: With Applications to Aerospace Structures*, 2nd ed. Wiley.
* Formula Student Germany. *FS Rules 2027* (v1.1), chapter T (technical) — use the version of your season, together with the official SES template.
