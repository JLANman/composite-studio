<!-- cat: Structures -->
# 15 · Beam & column

## Bending stiffness of a laminate strip

* **Narrow beam** (free anticlastic curvature): $EI = b/d_{11}$, with $d_{11}$ from the inverse ABD.
* **Wide beam / plate strip** (curvature in y suppressed): $EI = b\,D_{11}$.

Shear stiffness $GA = b\,A^s_{55}$.

## Deflection: bending + shear (Timoshenko)

$$\delta = k_b\frac{PL^3}{EI} + k_s\frac{PL}{GA}$$

| Case (P = total load) | $k_b$ | $k_s$ | $M_\max$ |
|---|---|---|---|
| SS, central point (3-point bend) | 1/48 | 1/4 | PL/4 |
| SS, uniform | 5/384 | 1/8 | PL/8 |
| Cantilever, tip | 1/3 | 1 | PL |
| Cantilever, uniform | 1/8 | 1/2 | PL/2 |
| Fixed–fixed, central | 1/192 | 1/4 | PL/8 |
| Fixed–fixed, uniform | 1/384 | 1/8 | PL/12 |
| 4-point, quarter points | 11/768 | 1/8 | PL/8 |

## Column buckling with shear (Engesser)

$$P_e = \frac{\pi^2 EI}{(KL)^2}, \qquad P_{cr} = \frac{P_e}{1 + P_e/GA}$$

K = 1 for pinned–pinned, 2 for fixed–free, 0.5 for fixed–fixed and 0.699 for fixed–pinned.

## Vibration

$f_1 = \frac{\lambda_1^2}{2\pi L^2}\sqrt{EI/m}$ with $\lambda_1 = \pi$ (SS), 1.875 (cantilever), 4.730 (clamped–clamped and free–free) and 3.927 (clamped–pinned). Here $m$ is the mass per length.

## Further reading

* Timoshenko, S. P. (1921). On the correction for shear of the differential equation for transverse vibrations of prismatic bars. *Philosophical Magazine*, 41(245), 744–746.
* Timoshenko, S. P., Gere, J. M. (1961). *Theory of Elastic Stability*, 2nd ed. McGraw-Hill.
* Kollár, L. P., Springer, G. S. (2003). *Mechanics of Composite Structures*. Cambridge University Press.
