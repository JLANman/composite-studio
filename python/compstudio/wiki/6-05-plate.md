<!-- cat: Structures -->
# Plate

A rectangular plate of size $a \times b$ with S (simply supported), C (clamped) or F (free) on each edge (order: x = 0, x = a, y = 0, y = b). There are three analyses:

* **Buckling** under $N_x$, $N_y$, $N_{xy}$ (tension positive): SF, critical loads, and the mode shape.
* **Deflection** under pressure $q$ and/or a square patch load: $w_{\max}$, span/deflection, and the moment and shear-force fields.
* **Vibration**: the six lowest frequencies with optional added mass and in-plane prestress, plus excitation separation.

## Theory: first-order shear deformation (Mindlin)

Displacements are $w$ and the normal rotations $\psi_x$, $\psi_y$:

$$\boldsymbol\kappa = \begin{bmatrix}\psi_{x,x}\\ \psi_{y,y}\\ \psi_{x,y} + \psi_{y,x}\end{bmatrix}, \qquad \boldsymbol\gamma = \begin{bmatrix}w_{,y} + \psi_y\\ w_{,x} + \psi_x\end{bmatrix}$$

$$U = \frac12\int\!\!\int \left(\boldsymbol\kappa^T\mathbf D\boldsymbol\kappa + \boldsymbol\gamma^T\mathbf A^s\boldsymbol\gamma\right)dx\,dy$$

$$V_G = \frac12\int\!\!\int \left(N_xw_{,x}^2 + N_yw_{,y}^2 + 2N_{xy}w_{,x}w_{,y}\right)dx\,dy$$

For laminates $\mathbf A^s = \frac56\sum \bar{\mathbf G}t$. For sandwiches $A^s_{55} = G_{xz}d^2/c$ and $A^s_{44} = G_{yz}d^2/c$, which captures the large shear flexibility of sandwich panels.

**Eigenproblems.** Buckling: $\mathbf K\mathbf c = \lambda(-\mathbf K_G)\mathbf c$, solved as a standard symmetric problem after Cholesky factorisation of $\mathbf K$; SF = λ. Vibration: $(\mathbf K + \mathbf K_G(\mathbf N_0))\mathbf c = \omega^2\mathbf M\mathbf c$ with $\mathbf M$ from $I_0 = \sum\rho_kt_k$ (+ added mass) and $I_2 = \sum\rho_k(z_k^3 - z_{k-1}^3)/3$.

**D-matrix options.** *Original* uses the full D. *Neglect D16, D26* sets bending–twisting coupling to zero (unconservative for ±θ-rich laminates; useful for comparing with closed forms). *Reduced* $\tilde{\mathbf D} = \mathbf D - \mathbf B\mathbf A^{-1}\mathbf B$ accounts for B coupling in unsymmetric laminates.

**Bending only vs bending + shear.** The buckling result is also computed with very stiff transverse shear, so the *shear effect %* shows how much transverse shear deformation lowers the buckling load. It is large for sandwiches.

## Closed-form checks (SS, D16 = D26 = 0, no shear)

$$N_{x,cr} = \frac{\pi^2}{b^2}\min_m\left[D_{11}\left(\frac{mb}{a}\right)^2 + 2(D_{12}+2D_{66}) + D_{22}\left(\frac{a}{mb}\right)^2\right]$$

$$\omega_{mn}^2 = \frac{\pi^4}{I_0}\left[D_{11}\left(\frac ma\right)^4 + 2(D_{12}+2D_{66})\left(\frac ma\right)^2\left(\frac nb\right)^2 + D_{22}\left(\frac nb\right)^4\right]$$

![Buckling coefficient from the closed form above for three 2](wiki/6-05-buckling-k.svg)
<p class="cap">Buckling coefficient from the closed form above for three 8-ply (1.2 mm) T700 laminates. Beyond a / b ≈ 1 the plate buckles in half-waves of roughly the width b, so k is nearly constant and a longer panel is not weaker; only below a / b ≈ 1 does shortening the panel raise the buckling load. The ±45° laminate has the highest k because D₁₂ + 2D₆₆ is large; the comparison of actual loads also depends on √(D₁₁D₂₂).</p>

The built-in test suite checks the Ritz solver against both, plus $w = 0.00406\,qa^4/D$ for a square SS isotropic plate.

## Limits

Small deflection (a warning is shown if $|w| > h/2$); no imperfections; in-plane edges free; no cut-outs; undamped vibration only.

## Further reading

* Mindlin, R. D. (1951). Influence of rotatory inertia and shear on flexural motions of isotropic, elastic plates. *Journal of Applied Mechanics*, 18(1), 31–38.
* Whitney, J. M. (1987). *Structural Analysis of Laminated Anisotropic Plates*. Technomic.
* Reddy, J. N. (2004). *Mechanics of Laminated Composite Plates and Shells: Theory and Analysis*, 2nd ed. CRC Press.
* Leissa, A. W. (1969). *Vibration of Plates*. NASA SP-160.
