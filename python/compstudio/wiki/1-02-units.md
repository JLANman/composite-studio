<!-- cat: Start here -->
# Units & conventions

| Quantity | Unit |
|---|---|
| Length, thickness | mm |
| Stress, modulus, strength | MPa (= N/mm²) |
| Force resultants N | N/mm |
| Moment resultants M | N·mm/mm |
| A matrix | N/mm |
| B matrix | N |
| D matrix | N·mm |
| Ply density | g/cm³ |
| Core density | kg/m³ |
| CTE | 1/K |
| CME (swelling) | 1/(% moisture) |

**Axes.** Right-handed x–y–z, z positive up, origin at the laminate mid-plane. Angles are measured counter-clockwise from x to the fibre (1) direction.

**Stacking.** The layup code reads **top to bottom: ply 1 is the top ply** at $z = +h/2$. Reversing the stack leaves A and D unchanged and flips the sign of B.

**Layup code syntax.** `±45` → +45/−45; `0_2` → two 0° plies; `(0/90)2` → the group repeated; `]s` symmetric; `]2s` repeat then mirror; `]3` repeat; in odd symmetric laminates mark the middle ply with `*` (so `[0/45/90*]s` = 0/45/90/45/0).

**Shear strain** is engineering shear strain $\gamma_{xy} = 2\varepsilon_{xy}$.

**Sign of in-plane loads.** Tension is positive. A plate buckling load must therefore be negative (compression) in Nx or Ny, or a shear Nxy.

**Sandwich faces** are defined from the outer surface inward, so the same face laminate on both sides gives a symmetric panel.
