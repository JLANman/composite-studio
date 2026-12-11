<!-- cat: Laminate design -->
# Engineering constants

From the compliance $\begin{bmatrix}\mathbf a&\mathbf b\\ \mathbf b^T&\mathbf d\end{bmatrix} = \begin{bmatrix}\mathbf A&\mathbf B\\ \mathbf B&\mathbf D\end{bmatrix}^{-1}$:

**Membrane (in-plane) moduli**, which are what a tensile test on the laminate measures:

$$E_x = \frac{1}{a_{11}h},\quad E_y = \frac{1}{a_{22}h},\quad G_{xy} = \frac{1}{a_{66}h},\quad \nu_{xy} = -\frac{a_{12}}{a_{11}}$$

**Flexural moduli**, which are what a bending test measures. They depend on stacking order:

$$E_x^f = \frac{12}{d_{11}h^3},\quad E_y^f = \frac{12}{d_{22}h^3}$$

Putting the 0° plies on the outside raises $E_x^f$ above $E_x$; putting them in the middle lowers it.

**Shear coupling coefficients.** $\eta_{xy,x} = a_{16}/a_{11}$ is the shear strain per unit axial strain. It is zero for balanced laminates.

![A single UD ply rotated by θ](wiki/4-02-offaxis.svg)
<p class="cap">A single UD ply rotated by θ. The axial modulus falls by half within about 12° and is close to the transverse value beyond 45°. The shear coupling η peaks at only about 10° off-axis, so a small fibre misalignment in an unbalanced lay-up produces noticeable shear–extension coupling. Typical T700/epoxy data.</p>

**Free vs restrained.** Using the full ABD inverse gives "free" constants, where the laminate is allowed to curve. For an unsymmetric laminate held flat (for example bonded into a structure), $1/((A^{-1})_{11}h)$ gives the restrained value.

**Effective CTE and CME.** Under a unit ΔT with no load, $[\boldsymbol\varepsilon^0;\boldsymbol\kappa] = \mathbf{abd}\,[\mathbf N^T;\mathbf M^T]$, where

$$\mathbf N^T = \sum_k \bar{\mathbf Q}_k\boldsymbol\alpha_k (z_k-z_{k-1}), \qquad \mathbf M^T = \tfrac12\sum_k \bar{\mathbf Q}_k\boldsymbol\alpha_k(z_k^2-z_{k-1}^2)$$

Moisture works the same way with $\boldsymbol\beta$ in place of $\boldsymbol\alpha$.

## Further reading

* Jones, R. M. (1999). *Mechanics of Composite Materials*, 2nd ed. Taylor & Francis.
* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
