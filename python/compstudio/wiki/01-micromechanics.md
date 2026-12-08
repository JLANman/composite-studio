<!-- cat: Ply design -->
# 01 · Micromechanics

Micromechanics predicts the properties of a unidirectional (UD) ply from its constituents and the fibre volume fraction $V_f$ (with $V_m = 1 - V_f$).

## Longitudinal properties: rule of mixtures

$$E_1 = E_{f1} V_f + E_m V_m \qquad \nu_{12} = \nu_{f12} V_f + \nu_m V_m$$

These are accurate to a few percent because fibre and matrix are strained equally along the fibres.

## Transverse and shear properties

The series (Reuss) model $1/E_2 = V_f/E_{f2} + V_m/E_m$ is a **lower bound** and underestimates. Better models:

**Halpin–Tsai**

$$\frac{P}{P_m} = \frac{1 + \xi\eta V_f}{1 - \eta V_f}, \qquad \eta = \frac{P_f/P_m - 1}{P_f/P_m + \xi}$$

with $\xi = 2$ for $E_2$ and $\xi = 1$ for $G_{12}$ (circular fibres, square array).

**Chamis (NASA ICAN)**

$$E_2 = \frac{E_m}{1 - \sqrt{V_f}\,(1 - E_m/E_{f2})}, \qquad G_{12} = \frac{G_m}{1 - \sqrt{V_f}\,(1 - G_m/G_{f12})}$$

**Composite Cylinder Assemblage (Hashin–Rosen)**, exact for $G_{12}$:

$$G_{12} = G_m\,\frac{G_{f12}(1+V_f) + G_m V_m}{G_{f12} V_m + G_m(1+V_f)}$$

It also gives $E_1$ and $\nu_{12}$ with a small Poisson-mismatch correction. $E_2$ is built from the plane-strain bulk modulus $K_{23}$ and $G_{23}$: $E_2 = 4K_{23}G_{23}/(K_{23} + mG_{23})$, $m = 1 + 4K_{23}\nu_{12}^2/E_1$.

The **Recommended mix** uses ROM for $E_1,\nu_{12}$, Halpin–Tsai for $E_2$ and CCA for $G_{12}$.

## Thermal expansion (Schapery)

$$\alpha_1 = \frac{E_{f1}\alpha_{f1}V_f + E_m\alpha_m V_m}{E_{f1}V_f + E_m V_m}$$

$$\alpha_2 = (1+\nu_{f12})\alpha_{f2}V_f + (1+\nu_m)\alpha_m V_m - \alpha_1\nu_{12}$$

Carbon fibres have a negative $\alpha_{f1}$, so carbon UD plies have $\alpha_1 \approx 0$ and a large $\alpha_2$. That mismatch is what makes unsymmetric laminates warp after cure.

## Strength

Micromechanics predicts stiffness well and strength poorly. The tool's $X_t$ (fibre-dominated ROM) and $X_c$ (shear microbuckling, about $G_m/V_m$ with an empirical factor) are **indicative only**, and the matrix strengths saved with the lamina are rough guesses. Use test allowables.

## The models diverge as Vf rises

The *E2 vs Vf* and *G12 vs Vf* plots show the models agreeing at low Vf and spreading above about 0.6. Calibrate one model to a measured lamina, then use it for Vf trade studies.

## Further reading

* Halpin, J. C., Kardos, J. L. (1976). The Halpin–Tsai equations: a review. *Polymer Engineering & Science*, 16(5), 344–352.
* Hashin, Z., Rosen, B. W. (1964). The elastic moduli of fiber-reinforced materials. *Journal of Applied Mechanics*, 31(2), 223–232.
* Schapery, R. A. (1968). Thermal expansion coefficients of composite materials based on energy principles. *Journal of Composite Materials*, 2(3), 380–404.
* Chamis, C. C. (1984). Simplified composite micromechanics equations for hygral, thermal and mechanical properties. *SAMPE Quarterly*, 15(3), 14–23.
* Barbero, E. J. (2017). *Introduction to Composite Materials Design*, 3rd ed. CRC Press.
* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
