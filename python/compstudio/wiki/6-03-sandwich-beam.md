<!-- cat: Structures -->
# Sandwich beam

Faces of thickness $t_1, t_2$ and membrane modulus $E_1, E_2$, with a core of thickness $c$ and shear modulus $G_c$. The distance between face centroids is $d = c + (t_1+t_2)/2$.

## Stiffness (per unit width)

$$D = \frac{E_1t_1E_2t_2d^2}{E_1t_1 + E_2t_2} + \frac{E_1t_1^3 + E_2t_2^3}{12} \;\xrightarrow{\text{equal faces}}\; \frac{E_ftd^2}{2}$$

$$S = \frac{G_c d^2}{c} \quad\text{(shear stiffness)}$$

The core's own bending stiffness is neglected (weak core).

## 3-point bend (span L, width b)

$$\delta = \frac{PL^3}{48Db} + \frac{PL}{4Sb}$$

For short spans and thin, soft cores the shear term dominates. Thicker cores help bending quadratically ($d^2$) but shear only linearly.

![Share of the mid-span deflection that comes from core shear](wiki/6-03-shear-share.svg)
<p class="cap">Share of the mid-span deflection that comes from core shear. With a soft foam core, shear dominates up to long spans; with honeycomb it matters mainly for short spans and thick cores. If a 3-point bend test is used to measure face stiffness, choose the span so the shear share is small, or separate the two terms with two spans (ASTM D7250).</p>

## Stresses

$$\sigma_f = \frac{M}{d\,t_f\,b}, \qquad \tau_c = \frac{V}{d\,b}$$

## Failure modes checked

| Mode | Capacity |
|---|---|
| Face tension/compression | face laminate FPF strength under uniaxial membrane load |
| Core shear | $F_s$ of the core in the span direction (ribbon L or W) |
| Face wrinkling | $\sigma_{wr} = Q\,(E_fE_cG_c)^{1/3}$, Q = 0.5 (design), Hoff–Mautner 0.91 |
| Intracell dimpling (honeycomb) | $\sigma_{dim} = \frac{2E_f}{1-\nu_f^2}\left(\frac{t_f}{s}\right)^2$, s = cell size |
| Shear crimping | $\sigma_{cr} = \frac{G_cd^2}{c(t_1+t_2)}$ |
| Local indentation (core crush) | $P = F_{cu}\,b\,(\ell_{pad} + 2t_1)$, a simple bearing model |

The failure load is the smallest capacity divided by the stress per unit load, and the governing mode is reported.

**Indentation** is often what really governs FS 3-point bend tests with soft cores and thin skins. The simple bearing model is optimistic for thin faces; correlate it with your tests.

## Further reading

* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
* Allen, H. G. (1969). *Analysis and Design of Structural Sandwich Panels*. Pergamon Press.
* Hoff, N. J., Mautner, S. E. (1945). The buckling of sandwich-type panels. *Journal of the Aeronautical Sciences*, 12(3), 285–297.
* Hexcel (2000). *HexWeb Honeycomb Sandwich Design Technology*, publication AGU 075b. Hexcel Composites.
* ASTM D7249 — Standard Test Method for Facesheet Properties of Sandwich Constructions by Long Beam Flexure.
* ASTM D7250 — Standard Practice for Determining Sandwich Beam Flexural and Shear Stiffness.
* ASTM C393 — Standard Test Method for Core Shear Properties of Sandwich Constructions by Beam Flexure.
