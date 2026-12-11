<!-- cat: FRP basics -->
# Mechanical behaviour

## The single ply: strongly anisotropic

A UD ply is **orthotropic**: it has three planes of symmetry, with the 1-axis along the fibres, the 2-axis across them in the plane, and the 3-axis through the thickness. In the fibre direction the fibres carry the load. Across the fibres and in shear the load must pass through the matrix, so the ply is much weaker and softer there. Typical carbon/epoxy UD values:

| Property | Symbol | Typical value | Governed by |
|---|---|---|---|
| Longitudinal modulus | $E_1$ | 130–160 GPa | fibres |
| Transverse modulus | $E_2$ | 8–11 GPa | matrix (and fibres) |
| In-plane shear modulus | $G_{12}$ | 4–6 GPa | matrix |
| Longitudinal tension strength | $X_t$ | 2000–2800 MPa | fibres |
| Longitudinal compression strength | $X_c$ | 1200–1600 MPa | fibres supported by the matrix (kinking) |
| Transverse tension strength | $Y_t$ | 40–80 MPa | matrix and interface |
| Transverse compression strength | $Y_c$ | 150–250 MPa | matrix (shear fracture) |
| In-plane shear strength | $S$ | 70–100 MPa | matrix and interface |
| Interlaminar shear strength | ILSS | 60–110 MPa | matrix and interface |

The ratio $X_t/Y_t$ is around 40. A ply loaded only 10–15° off its fibre axis already loses half of its stiffness (see the off-axis figure on the *Engineering constants* page). That is why fibres must point along the loads, and why a structure loaded in several directions needs plies in several directions.

## Laminates

A laminate stacks plies at different angles. Its in-plane stiffness comes from all plies together, whatever their position; its bending stiffness depends strongly on **where** each ply sits, because outer plies count with the square of their distance from the mid-plane. *Classical laminate theory* (CLT) computes both and is the core of this app.

**Notation.** Angles are listed from the top surface down, in degrees from the 0° reference direction:

* $[0/45/{-45}/90]$ — four plies;
* $[0/{\pm}45/90]_s$ — the bracket is mirrored about the mid-plane (**s**ymmetric): 0/45/−45/90/90/−45/45/0;
* $[0/{\pm}45/90]_{2s}$ — the bracket is repeated twice, then mirrored (16 plies);
* $[0_2/90]_s$ — a subscript after an angle repeats that ply: 0/0/90/90/0/0.

In the app you type these as `[0/±45/90]s`, `[0/±45/90]2s` or `[0_2/90]s`.

**Rules of thumb for the lay-up:**

* **Symmetric** about the mid-plane: no coupling between stretching and bending, so the laminate does not warp during cure or when loaded in plane.
* **Balanced** (every +θ ply has a −θ ply): no coupling between stretching and shear.
* **Quasi-isotropic** (e.g. $[0/{\pm}45/90]_s$, equal amounts at 0°, ±45° and 90°): the same in-plane stiffness in every direction, about 35–40 % of the UD $E_1$ for carbon. A sensible default when loads are unknown or vary.
* **0° plies** for tension, compression and bending along the main load path; **±45° plies** for shear and torsion, and on the surfaces for impact and buckling; **90° plies** for transverse loads and to limit Poisson effects.
* At least about 10 % of the plies in each of the four directions; no more than 3–4 identical plies stacked together (thick blocks of the same angle crack and delaminate early).

The *Design charts* page shows how stiffness and strength change with the share of 0°, ±45° and 90° plies.

## Stress–strain behaviour

![Stress–strain curves](wiki/2-06-stress-strain.svg)
<p class="cap">Typical tension stress–strain curves. FRPs are linear-elastic almost up to failure and break at 1.5–2.5 % strain without yielding. Metals yield and then deform plastically to several times these strains. A quasi-isotropic carbon laminate has about 70 % of aluminium’s stiffness at 55 % of its density, and a higher strength. Its first-ply failure (cracks in the 90° plies, here at about 0.6 % strain) barely changes the curve; fibre failure in the 0° plies ends it. The quasi-isotropic curve is computed by the app’s progressive failure analysis.</p>

Two consequences for design:

* **No plastic redistribution.** A metal yields at a hole, a bolt or a corner and spreads the load. A composite does not: stress concentrations reduce strength directly (somewhat less than the elastic $K_t$, because of local damage; see *Open-hole strength*). Notches, joints and load introductions need careful design.
* **Strain to failure is small.** A UD carbon ply fails at about 1.5–2 % strain; design strains after allowing for damage and environment are much lower (historically about 0.3–0.45 % for aerospace carbon laminates). Parts bonded or bolted to metals must be checked for strain compatibility.

## Failure modes

| Mode | Where | What happens |
|---|---|---|
| **Fibre tension failure** | plies along the load | fibres break; ends the laminate's life |
| **Fibre compression failure (kinking)** | plies along a compression load | fibres buckle locally in a kink band; sensitive to waviness, voids and matrix stiffness |
| **Matrix cracking (inter-fibre failure)** | plies across the load, or in shear | cracks parallel to the fibres; usually the **first-ply failure**. Reduces stiffness a little and lets in moisture, but the laminate carries more load |
| **Delamination** | between plies | plies separate; caused by interlaminar stresses at free edges, ply drops, holes, curved sections and impact. Strongly reduces compression and buckling strength |
| **Global or local buckling** | thin panels, sandwich faces, tubes | instability under compression or shear (see *Plate*, *Sandwich panel*, *Tube*) |

**First-ply failure** (FPF) is the load at which the first ply fails by any criterion, usually a matrix crack. **Last-ply** or **ultimate** failure comes when the fibres fail. The ratio between them can be large for laminates with 90° plies. The *Laminate analysis* page offers both first-ply and progressive failure, and the *Failure criteria* page explains the criteria.

## Through-thickness and interlaminar stresses

Laminates are weak through the thickness because only the matrix connects the plies. Interlaminar stresses appear at:

* **free edges** of laminates with mismatched plies (e.g. ±θ or 0/90 blocks), within about one laminate thickness of the edge;
* **ply drops** and thickness changes;
* **curved sections** under bending that tries to open or close the curve (curved-beam stresses);
* **load introductions**: bonded joints, bolts, inserts.

CLT ignores these stresses. Check them with detailed analysis or tests, and avoid them by design: blend ply drops, use ±45° outer plies at bonded joints, and keep 90° plies away from free edges.

## Impact and damage tolerance

An impact can delaminate a laminate internally while leaving only a small dent on the surface (**barely visible impact damage**, BVID). The delaminations split the laminate into thinner sub-laminates that buckle easily, so the **compression after impact** (CAI) strength of a quasi-isotropic carbon laminate is often only 40–60 % of the undamaged compression strength. Tension is much less affected. Toughened matrices, ±45° surface plies, thicker laminates and sandwich faces of adequate thickness improve damage tolerance.

## Fatigue

Carbon laminates loaded along the fibres have excellent fatigue strength: a fatigue limit of 60–80 % of the static strength after 10⁶–10⁷ cycles is common in tension–tension. Fatigue is governed by matrix damage (cracking, delamination growth), so compression and reversed loading, matrix-dominated lay-ups and stress concentrations are worse. Glass composites lose more strength per decade of cycles than carbon.

## Environment

* **Temperature.** Matrix-dominated properties fall as the temperature approaches $T_g$; low temperatures make the matrix more brittle and increase residual stresses.
* **Moisture.** Epoxies absorb water slowly (weeks to years to saturate a thick laminate). It lowers $T_g$ and matrix-dominated strengths. The usual design case is **hot/wet** (e.g. 70–80 °C at moisture saturation) for compression and shear.
* **UV light** degrades the surface resin (and aramid fibres); paint or a UV-stable coating protects it.
* **Chemicals.** Check fuels, hydraulic fluids, paint strippers and cleaning agents against the resin.
* **Galvanic corrosion.** Carbon fibres are electrically conductive and noble. Aluminium or steel in contact with carbon in the presence of moisture corrodes quickly. Isolate them with a glass-fibre ply, sealant or a coating, and use titanium, stainless steel or coated fasteners in carbon structures.
* **Thermal expansion.** A UD carbon ply has $\alpha_1 \approx -0.3 \cdot 10^{-6}$/K along and about $30 \cdot 10^{-6}$/K across the fibres; a quasi-isotropic laminate about $1$–$3 \cdot 10^{-6}$/K, compared with $23 \cdot 10^{-6}$/K for aluminium and $12 \cdot 10^{-6}$/K for steel. Bonded or bolted joints between them see large thermal stresses over large temperature ranges.

## Further reading

* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
* Jones, R. M. (1999). *Mechanics of Composite Materials*, 2nd ed. Taylor & Francis.
* Talreja, R., Singh, C. V. (2012). *Damage and Failure of Composite Materials*. Cambridge University Press.
* Abrate, S. (1998). *Impact on Composite Structures*. Cambridge University Press.
* Kassapoglou, C. (2013). *Design and Analysis of Composite Structures*, 2nd ed. Wiley.
