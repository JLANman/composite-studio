<!-- cat: Structures -->
# 20 · Tube & pressure vessel (thin-walled tube theory)

A thin-walled laminated tube with mean radius $R$ and wall laminate (x = tube axis, y = hoop).

## Membrane resultants

$$N_x = \frac{F}{2\pi R} + \underbrace{\frac{pR}{2}}_{\text{closed ends}} + \frac{M\cos\phi}{\pi R^2}, \qquad N_\theta = pR, \qquad N_{x\theta} = \frac{T}{2\pi R^2}$$

The wall is analysed with zero curvature change, so the ply stresses come from the membrane response, including ΔT as pre-stress. The bending stress varies around the circumference, so the SF is scanned in 10° steps and the minimum is reported.

**Classic pressure-vessel result:** with closed ends $N_\theta/N_x = 2$, so the optimal filament angle for a pure-pressure netting design is $\pm 54.7°$.

## Buckling: NASA SP-8007 (smeared orthotropic)

$$N_{x,cl} = \frac{2}{R}\sqrt{\sqrt{D_{11}D_{22}}\;\frac{A_{11}A_{22}-A_{12}^2}{\sqrt{A_{11}A_{22}}}}$$

which reduces to $Et^2/(R\sqrt{3(1-\nu^2)})$ for isotropic walls.

Knock-down factors for imperfection sensitivity, with $\phi = \frac{1}{16}\sqrt{R/t}$:

* Axial: $\gamma = 1 - 0.901(1 - e^{-\phi})$
* Bending: $\gamma_b = 1 - 0.731(1 - e^{-\phi})$
* Torsion: $\gamma_t = 0.67$, with $\tau_{cr} = 0.747\,\gamma_t E\,(t/R)^{5/4}(R/L)^{1/2}$ and $E = \sqrt{E_xE_y}$

The combined-load interaction $R_a + R_b + R_t^2 \le 1$ is shown as an SF.

**Use in FS:** CFRP tubes for wishbones, push-rods, anti-roll bars and steering columns. Check the bonded end fittings separately (Bonded joint tool).

## Further reading

* NASA (1968). *Buckling of Thin-Walled Circular Cylinders*. NASA SP-8007 (revised).
* Kollár, L. P., Springer, G. S. (2003). *Mechanics of Composite Structures*. Cambridge University Press.
