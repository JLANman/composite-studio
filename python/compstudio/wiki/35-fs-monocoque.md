<!-- cat: Formula Student -->
# 35 · Simplified monocoque model

The *Simplified monocoque* page models the tub as a **thin-walled sandwich beam** made of cross-section stations. It is for early layout decisions: how much the tub weighs, where the torsional compliance comes from, what each SES zone's panel area is, and whether the walls can carry the design torque. It is not a substitute for FE or a physical torsion test.

## Geometry

* $x$ runs rearwards from the front bulkhead, $y$ to the left, $z$ up.
* Each **station** is a trapezoid: floor width $w_b$, top width $w_t$, height $h$ and floor height $z_0$.
* Between station $i$ and $i+1$ is **segment** $i$, with a sandwich panel assigned to the floor, the side walls and (optionally) the top. A segment without a top is an **open** (cockpit) section. It can have inward lips (*rim*) along the top of each side wall.
* **Bulkheads** sit on stations. Each has a panel and an opening fraction, and contributes mass $A(1-\phi)\,m''$.
* **2D views.** The *top view* (x–y) and the *side view* (x–z) edit the geometry directly:
  * Both views: ● moves a station, ◆ the torque points and ▼ the bending load. Double-click adds a station, interpolated from its neighbours. Right-click adds or removes a bulkhead, opens or closes a segment's top, deletes a station, or places a load point.
  * Top view: □ and ■ change the top width and the floor width. Both sides change together.
  * Side view: ■ changes the floor height (the top stays where it is) and □ the top height.
  * Edits snap to 5 mm; hold Shift for 1 mm steps. The tables and the 3D model follow the views.
* Every wall can carry an SES **zone tag**. The page then reports the area and mass per zone, and *Push zone areas* copies them into the zones table.

## Wall properties (per unit width, from the sandwich)

| Symbol | Meaning | From |
|---|---|---|
| $Gt$ | in-plane shear stiffness | $A_{66}^{\text{top}} + A_{66}^{\text{bot}}$ of the face laminates |
| $Et$ | axial membrane stiffness along $x$ | $1/a_{11}$ of both faces |
| $D_{66}$ | twisting stiffness | full sandwich stack CLT |
| $q_\text{cap}$ | shear-flow capacity | first-ply failure of the faces under $N_{xy}$, shared in proportion to $A_{66}$ |

## Torsion

**Closed cells** (Bredt-Batho):

$$GJ = \frac{4A_e^2}{\oint \frac{ds}{Gt}}, \qquad q = \frac{T}{2A_e}.$$

The compliance of a closed segment is integrated along its length with Simpson's rule, because the section tapers.

**Open runs.** Consecutive open segments form a run of length $l$. Its St Venant stiffness is tiny, $GJ = \sum 4D_{66}\,b$. The real stiffness comes from **warping restraint** by the bulkheads and the closed neighbours: the side walls bend in their own planes like deep beams. The app computes the sectorial (warping) constant of the open polyline (lip → side → floor → side → lip) about its shear centre, weighted by $Et$:

$$E\Gamma = \int \omega_S^2\, Et\, ds,$$

and uses Vlasov's solution for a member with both ends restrained:

$$\frac{\phi}{T} = \frac{l}{GJ}\left[1 - \frac{2}{\mu l}\tanh\frac{\mu l}{2}\right], \qquad \mu = \sqrt{GJ/E\Gamma}$$

(one end restrained: $1 - \tanh(\mu l)/\mu l$). The warping mechanism also shears the side walls, which adds the series spring

$$k_s = \frac{Gt\,H\,B^2}{2l}$$

($H$ wall height, $B$ mean width). The run stiffness is $k = GJ/l + \big(1/k_w + 1/k_s\big)^{-1}$, where $k_w$ is the Vlasov warping part.

**Torque points.** The torque is put in at $x_f$ (for example the front suspension pick-ups) and reacted at $x_r$ (the rear interface). Both are free x positions, which you can enter or drag (◆) in the top view. A segment that lies only partly between them counts with the fraction $f_i$ of its length that does, so its compliance is $f_i c_i$. This assumes the segment's compliance is spread evenly along it, which is exact for a closed segment of constant section and approximate for an open run, whose warping restraint depends on where the torque enters.

**Tub stiffness** between the torque points:

$$K_\text{tub} = \Big(\sum_\text{segments} f_i\,c_i\Big)^{-1} \quad [\text{N·m/deg}], \qquad K = \Big(\frac{1}{\kappa K_\text{tub}} + \frac{1}{K_\text{rear frame}}\Big)^{-1}$$

Here $\kappa$ is the **correlation factor** from a physical torsion test. The *share of twist* column shows which segment to stiffen first, which is usually the cockpit.

## Bending

$EI_y(x)$ comes from the face membrane stiffness of all walls about the section's neutral axis. The tub is treated as simply supported at the two torque points with a point load at $x_P$ (▼ in the top view), and the deflection is found by the unit-load method, $\delta = \int M m / EI\,dx$.

## What the idealisation misses (why measured values are lower)

* rigid bulkheads at every station, so no cross-section distortion (often the biggest effect in long, open tubs)
* perfect joints: no compliance from bonded inserts, suspension pick-ups, hoop attachments or the engine/rear-frame interface
* cut-outs (footwell access, harness and shoulder openings) except for the cockpit and bulkhead openings
* shear lag in wide floors and non-linear behaviour

Measured FS tubs are typically several times softer than this idealised value. Do one torsion test of your tub (or of last year's), enter the result and set the correlation factor. Then use the model for *relative* decisions: core thickness, ply count, rim width, bulkhead openings.
