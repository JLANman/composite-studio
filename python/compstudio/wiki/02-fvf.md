<!-- cat: Ply design -->
# 02 · Fibre volume fraction

$V_f$ controls almost every fibre-dominated property: $E_1$, $X_t$ and $X_c$ scale nearly linearly with it, while matrix-dominated properties rise more slowly.

| Process | Typical Vf |
|---|---|
| Wet hand lay-up | 0.30 – 0.45 |
| Vacuum-bagged wet lay-up | 0.40 – 0.50 |
| Resin infusion | 0.50 – 0.58 |
| Out-of-autoclave prepreg | 0.52 – 0.58 |
| Autoclave prepreg | 0.55 – 0.65 |

**Relations.** With fibre mass fraction $W_f$ and densities $\rho_f,\rho_m$:

$$V_f = \frac{W_f/\rho_f}{W_f/\rho_f + (1-W_f)/\rho_m}, \qquad \rho_c = V_f\rho_f + V_m\rho_m$$

The geometric packing limit is 0.785 for a square array and 0.907 for a hexagonal one; real laminates top out around 0.70. Above about 0.65, dry spots and poor shear strength appear.

**FS tip.** Prepreg datasheet properties are normalised to a nominal Vf (often 0.55–0.60). If your cured ply is thicker than nominal, your Vf is lower. Normalise the moduli with $E_{1,\text{actual}} \approx E_{1,\text{nominal}}\, t_\text{nominal}/t_\text{actual}$.

## Further reading

* ASTM D3171 — Standard Test Methods for Constituent Content of Composite Materials.
* ASTM D2734 — Standard Test Methods for Void Content of Reinforced Plastics.
* ASTM D792 — Standard Test Methods for Density and Specific Gravity (Relative Density) of Plastics by Displacement.
* CMH-17 (2012). *Composite Materials Handbook*, Vol. 3: Polymer Matrix Composites — Materials Usage, Design and Analysis (CMH-17-3G). SAE International.
