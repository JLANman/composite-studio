<!-- cat: Ply design -->
# 03 · Fabric lamina

Woven fabrics (plain, twill, satin) are modelled as an **equivalent orthotropic lamina** with warp as direction 1 and weft as direction 2.

**Quick estimate.** A balanced fabric behaves roughly like a $[0/90]$ cross-ply of UD at the same Vf, with a crimp knock-down:

$$E_1 \approx E_2 \approx k_\text{crimp}\,\frac{E_{1,UD} + E_{2,UD}}{2}, \qquad k_\text{crimp}\approx 0.90\text{–}0.95$$

$G_{12}$ is close to the UD value and $\nu_{12}$ is small (0.03–0.08).

**Weave effects.** Plain weave has the most crimp: the lowest stiffness but the most stable fabric to handle. 2×2 twill and 4–8 harness satins have less crimp and drape better, which is why 2×2 twill is common for FS monocoques.

**Strength.** Crimp (fibre waviness) reduces compression more than tension. Use fabric coupon data for $X_t$ and $X_c$. In the library, fabric plies have $Y_t \approx X_t$ and $Y_c \approx X_c$.

In this app a fabric is entered in the library as type *Woven fabric* with its own E1, E2, G12 and strengths, and is then used like any other ply. In failure analysis, read the "fibre" modes as warp or weft failure.

## Further reading

* Ishikawa, T., Chou, T.-W. (1982). Stiffness and strength behaviour of woven fabric composites. *Journal of Materials Science*, 17, 3211–3220.
* Kollár, L. P., Springer, G. S. (2003). *Mechanics of Composite Structures*. Cambridge University Press.
