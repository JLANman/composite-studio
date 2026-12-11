<!-- cat: FRP basics -->
# What a fibre-reinforced polymer is

A **fibre-reinforced polymer (FRP)** is made of two materials that do different jobs:

* **Fibres**, which are very stiff and strong but only along their own axis, and only when they are held in place. Carbon, glass and aramid are the usual ones.
* **Matrix**, a polymer (usually a thermoset such as epoxy) that holds the fibres in position, transfers load between them by shear, protects them, and carries all load across the fibres.

The boundary between them, the **interface**, matters as much as either material. Load passes from one fibre to the next only through the matrix and the interface. A poor bond gives low shear, transverse and compression strength even with excellent fibres.

The result is a material whose properties are **set during manufacture**. The designer chooses the fibre, the matrix, the fibre fraction and the direction of every layer. That is the main advantage of composites, and also the reason they need more care than metals.

This section covers the background needed to use the rest of the wiki:

| Page | Content |
|---|---|
| [What an FRP is](2-01-frp-introduction.md) | terms, why FRPs are used, how they differ from metals |
| [Fibres](2-02-frp-fibres.md) | carbon, glass, aramid and others; grades; tows; sizing |
| [Matrices](2-03-frp-matrices.md) | thermosets and thermoplastics, cure, glass transition, service temperature |
| [Material forms](2-04-frp-forms.md) | UD tape, woven and non-crimp fabrics, prepreg and dry fibre |
| [Manufacturing](2-05-frp-manufacturing.md) | processes, fibre volume fraction, cure, defects |
| [Mechanical behaviour](2-06-frp-behaviour.md) | anisotropy, laminates, failure modes, damage, fatigue, environment |
| [Sandwich construction](2-07-frp-sandwich.md) | faces, cores, why sandwich panels are so stiff, failure modes |
| [Design and testing](2-08-frp-design.md) | allowables, knock-downs, design rules, test standards |
| [Glossary](2-09-frp-glossary.md) | short definitions of the terms used in the app |

## Terms

| Term | Meaning |
|---|---|
| **Ply / lamina** | One layer of fibres in matrix. In this app "ply" and "lamina" mean the same thing. |
| **Laminate** | A stack of plies bonded together, usually with different fibre angles. |
| **Lay-up / stacking sequence** | The list of ply angles from one surface to the other, e.g. $[0/{\pm}45/90]_s$ (see *Mechanical behaviour*). |
| **UD** | Unidirectional: all fibres of the ply point in one direction. |
| **Fabric** | Fibres in two (or more) directions in one ply, woven or stitched. |
| **Prepreg** | Fibres already impregnated with partly reacted resin, stored frozen, laid up and then cured. |
| **Fibre volume fraction $V_f$** | Volume of fibre divided by the total volume. Typically 0.50–0.62 for good aerospace-type laminates. |
| **Areal weight (FAW, gsm)** | Mass of fibre per area of one ply, in g/m². It sets the cured ply thickness together with $V_f$. |
| **Cure** | The chemical reaction that turns liquid resin into a solid network, usually under heat and pressure. |
| **Sandwich** | Two thin, stiff faces (skins) bonded to a light, thick core. |

## Why FRPs are used

**High specific stiffness and strength.** Stiffness and strength per unit mass are what matter in light structures. A UD carbon/epoxy ply has about 3–4 times the specific stiffness and 5–10 times the specific strength of steel or aluminium along the fibres. All common structural metals have almost the same specific stiffness, $E/\rho \approx 25$ GPa/(g/cm³), so changing metal never saves weight in a stiffness-driven part. Composites are the main way past that limit.

![Specific stiffness against specific strength](wiki/2-01-specific-properties.svg)
<p class="cap">Typical room-temperature values. The metals cluster around the same specific stiffness. UD composites lie far to the upper right, but only along the fibres. Quasi-isotropic laminates, which have fibres in four directions so that they can take load in any direction, keep about a third of the UD stiffness and strength; that is the real comparison for a part loaded in several directions.</p>

**Tailoring.** Fibres can be placed where and in the direction the loads need them: more 0° plies along a tension path, ±45° plies for shear and torsion, and thicker regions around holes and joints.

**Fatigue and corrosion.** Carbon fibre laminates loaded along the fibres have very good fatigue resistance and do not corrode. (Aluminium in contact with carbon fibre does corrode: see *Mechanical behaviour*.)

**Low thermal expansion.** Carbon fibres contract slightly when heated. Laminates can be made with almost zero expansion, which is useful for precise structures.

**Part integration.** Large, complex parts can be moulded in one piece, saving fasteners and joints.

## How FRPs differ from metals

| Metals | Fibre composites |
|---|---|
| Isotropic: the same in every direction | Anisotropic: properties depend strongly on direction; across the fibres a ply is 10–40 times less stiff and strong |
| Yield before failure; local overloads redistribute | Linear-elastic to failure, no yield; stress concentrations are not relieved |
| Properties come from the material supplier | Properties are created during manufacture and depend on the process |
| Tension and compression strength similar | Compression strength often 40–70 % of tension strength (carbon) |
| Through-thickness strength similar to in-plane | Through-thickness and interlaminar strength set by the matrix: low |
| Impact damage visible (dent) | Impact damage can be internal and hard to see, but reduces compression strength strongly |
| Temperature limit set by the alloy | Temperature limit set by the matrix (glass transition), which drops with absorbed moisture |
| Moderate scatter, well established design values | Larger scatter; design values need statistics and knock-downs for environment and damage |

The rest of the wiki assumes this background. Where to go next: *Fibres* and *Matrices* for the constituents, or *Mechanical behaviour* for how a laminate carries load.

## Further reading

* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
* Hull, D., Clyne, T. W. (1996). *An Introduction to Composite Materials*, 2nd ed. Cambridge University Press.
* Kassapoglou, C. (2013). *Design and Analysis of Composite Structures*, 2nd ed. Wiley.
* CMH-17 (Composite Materials Handbook), Vol. 1–3. SAE International.
