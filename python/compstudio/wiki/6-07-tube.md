<!-- cat: Structures -->
# Tube & pressure vessel (thin-walled tube theory)

A thin-walled laminated tube with mean radius $R$ and wall laminate (x = tube axis, y = hoop).

## Membrane resultants

$$N_x = \frac{F}{2\pi R} + \underbrace{\frac{pR}{2}}_{\text{closed ends}} + \frac{M\cos\phi}{\pi R^2}, \qquad N_\theta = pR, \qquad N_{x\theta} = \frac{T}{2\pi R^2}$$

The wall is analysed with zero curvature change, so the ply stresses come from the membrane response, including ΔT as pre-stress. The bending stress varies around the circumference, so the SF is scanned in 10° steps and the minimum is reported.

**Classic pressure-vessel result:** with closed ends $N_\theta/N_x = 2$, so the optimal filament angle for a pure-pressure netting design is $\pm 54.7°$.

## Local shell buckling: NASA SP-8007 (smeared orthotropic)

$$N_{x,cl} = \frac{2}{R}\sqrt{\sqrt{D_{11}D_{22}}\;\frac{A_{11}A_{22}-A_{12}^2}{\sqrt{A_{11}A_{22}}}}$$

which reduces to $Et^2/(R\sqrt{3(1-\nu^2)})$ for isotropic walls.

Knock-down factors for imperfection sensitivity, with $\phi = \frac{1}{16}\sqrt{R/t}$:

* Axial: $\gamma = 1 - 0.901(1 - e^{-\phi})$
* Bending: $\gamma_b = 1 - 0.731(1 - e^{-\phi})$
* Torsion: $\gamma_t = 0.67$, with $\tau_{cr} = 0.747\,\gamma_t E\,(t/R)^{5/4}(R/L)^{1/2}$ and $E = \sqrt{E_xE_y}$
![The knock-down factors above as a function of the radius-to-thickness ratio](wiki/6-07-knockdown.svg)
<p class="cap">The knock-down factors above as a function of the radius-to-thickness ratio. Thin-walled tubes are very imperfection-sensitive in axial compression and bending; the thick-walled tubes usual in small structures (R / t ≈ 10–60) keep most of the classical value. The torsion and pressure factors do not depend on R / t.</p>

* External pressure ($p < 0$): $\gamma_p = 0.56$, with the larger of the moderate-length value (Windenburg–Trilling, orthotropic) and the long-tube ring value:

$$p_{cr} = \gamma_p \max\!\left(\frac{0.86\,(E_\theta^3E_x)^{1/4}\,t^{5/2}}{(1-\nu_{x\theta}\nu_{\theta x})^{3/4}\,L\,R^{3/2}},\;\frac{3D_{22}}{R^3}\right)$$

The tile *Shell buckling interaction* is $R_a + R_b + R_t^2 + R_p$, with each $R$ the load over its allowable; it must stay below 1 (green below 0.67). Internal pressure raises the axial buckling load; this is ignored (conservative). For very long tubes the torsion formula is conservative.

## Column (Euler) buckling

A slender tube under compression usually buckles as a whole column long before the wall buckles locally; for a push-rod this is normally the governing mode:

$$P_E = \frac{\pi^2\,E_x\,\pi R^3 t}{(K L)^2}, \qquad SF = \frac{P_E}{-F}$$

with $E_x$ the axial membrane modulus of the wall and the length factor $K$ = 1 (pinned–pinned, rod ends), 0.5 (clamped–clamped), 0.7 (clamped–pinned) or 2 (cantilever). Rod-end eccentricity and bending moments reduce the real load (beam-column); keep a margin.

A warning appears when $R/t < 10$: the wall is then not thin, and the thin-walled formulas lose accuracy.

## Tube field: 3D and unfolded 2D view

The *Tube field* card shows one quantity on the wall, as a **3D tube** or **unfolded** (cut along φ = 0°/360° and laid flat: x along the tube, φ around it; the circumference is $2\pi R$):

* **First-ply SF**, as above (clipped at 10).
* **Strain** $\varepsilon_x$, $\varepsilon_\theta$, $\gamma_{x\theta}$ of the mid-surface, in µε.
* **Ply stress** $\sigma_1$, $\sigma_2$, $\tau_{12}$ at mid-thickness of a chosen ply (default: the governing ply), including thermal residual stress from ΔT.
* **Deflection**: the tube is taken as **clamped at x = 0** with the loads applied at x = L, constant along it. Axial $u_x = \varepsilon_x x$, twist $u_\theta = \gamma_{x\theta} x$, radial $w = R\varepsilon_\theta$, and the beam deflection of the axis $v = -\kappa x^2/2$ with $\kappa = (\varepsilon_x(0°) - \varepsilon_x(180°))/2R$ (= $M/EI$). $|u|$ is the total. In 3D the deformed shape can be drawn, enlarged so that the largest displacement is 15 % of R.

**Ply slider.** SF, strain and stress depend on the ply. Drag the **Ply** slider beside the graph (or use the wheel or the arrow keys) to step through the plies, ply 1 at the top. Its top position, **All**, shows the governing value: the lowest SF, the mid-surface strain, or the stress of largest magnitude (with its sign). The colour scale stays the same for all plies, so the colours compare. Per ply, strain is taken at the ply's mid-thickness (it differs from the mid-surface only when the wall bends, e.g. an unsymmetric wall). The deflection is the same for all plies of the thin wall, so the slider is greyed out for it.

Stress, strain and SF do not change along x, because F, T, M and p are constant along the tube; the deflection grows from the clamped end.

**Use in FS:** CFRP tubes for wishbones, push-rods, anti-roll bars and steering columns. Check the bonded end fittings separately (Bonded joint tool).

## Further reading

* NASA (1968). *Buckling of Thin-Walled Circular Cylinders*. NASA SP-8007 (revised).
* Kollár, L. P., Springer, G. S. (2003). *Mechanics of Composite Structures*. Cambridge University Press.
