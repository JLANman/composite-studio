<!-- cat: Ply design -->
# 04 · Ply calculator

**Cured ply thickness** from fibre areal weight (FAW, g/m²):

$$t = \frac{\text{FAW}}{1000\,\rho_f\,V_f}\quad[\text{mm}]$$

Enter any two of FAW, Vf and t, and the third is computed. The laminate density $\rho_c = V_f\rho_f + (1-V_f)\rho_m$ (no voids) and the ply areal mass $\rho_c\,t$ follow.

## Coupon check

Weigh and measure a cured coupon (mass $m$, size $L\times W\times t$) with $n$ plies:

$$\rho_c = \frac{m}{LWt}, \quad W_f = \frac{n\,\text{FAW}\,LW}{m}, \quad V_f = \frac{\rho_c W_f}{\rho_f}, \quad V_m = \frac{\rho_c (1-W_f)}{\rho_m}, \quad V_v = 1 - V_f - V_m$$

Void content above about 2–3 % (autoclave) or 5 % (out-of-autoclave or infusion) noticeably reduces ILSS and compression strength. A negative void content means the inputs are inconsistent: check the densities, FAW and ply count.

For more accurate results use ASTM D3171 (matrix digestion or burn-off) and D2734 (voids).
