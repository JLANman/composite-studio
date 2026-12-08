<!-- cat: Laminate design -->
# 05 · Classical Lamination Theory (CLT)

## Lamina stiffness

In material axes (plane stress):

$$\begin{bmatrix}\sigma_1\\ \sigma_2\\ \tau_{12}\end{bmatrix} = \begin{bmatrix}Q_{11}&Q_{12}&0\\ Q_{12}&Q_{22}&0\\ 0&0&Q_{66}\end{bmatrix}\begin{bmatrix}\varepsilon_1\\ \varepsilon_2\\ \gamma_{12}\end{bmatrix}$$

$$Q_{11}=\frac{E_1}{1-\nu_{12}\nu_{21}},\quad Q_{22}=\frac{E_2}{1-\nu_{12}\nu_{21}},\quad Q_{12}=\frac{\nu_{12}E_2}{1-\nu_{12}\nu_{21}},\quad Q_{66}=G_{12},\quad \nu_{21}=\nu_{12}\frac{E_2}{E_1}$$

Rotated to laminate axes with $c=\cos\theta$ and $s=\sin\theta$:

$$\bar Q_{11} = Q_{11}c^4 + 2(Q_{12}+2Q_{66})s^2c^2 + Q_{22}s^4$$

$$\bar Q_{16} = (Q_{11}-Q_{12}-2Q_{66})c^3s + (Q_{12}-Q_{22}+2Q_{66})cs^3$$

The other terms ($\bar Q_{12},\bar Q_{22},\bar Q_{26},\bar Q_{66}$) follow the same pattern.

## Laminate stiffness

With ply $k$ between $z_{k-1}$ (bottom) and $z_k$ (top):

$$A_{ij} = \sum_k \bar Q_{ij}^{(k)}(z_k - z_{k-1}),\quad B_{ij} = \tfrac12\sum_k \bar Q_{ij}^{(k)}(z_k^2 - z_{k-1}^2),\quad D_{ij} = \tfrac13\sum_k \bar Q_{ij}^{(k)}(z_k^3 - z_{k-1}^3)$$

$$\begin{bmatrix}\mathbf N\\ \mathbf M\end{bmatrix} = \begin{bmatrix}\mathbf A&\mathbf B\\ \mathbf B&\mathbf D\end{bmatrix}\begin{bmatrix}\boldsymbol\varepsilon^0\\ \boldsymbol\kappa\end{bmatrix}$$

Strains through the thickness: $\boldsymbol\varepsilon(z) = \boldsymbol\varepsilon^0 + z\boldsymbol\kappa$.

## What the terms mean

| Term | Physical meaning | Zero when |
|---|---|---|
| $A_{16}, A_{26}$ | extension–shear coupling | balanced (every +θ has a −θ) |
| $B_{ij}$ | extension–bending coupling (warping) | symmetric |
| $D_{16}, D_{26}$ | bending–twisting coupling | only 0/90 plies, or antisymmetric ±θ |

## Transverse shear

For plate and beam shear deformation: $A^s_{44,55} = \tfrac56\sum_k \bar G_{k}\,t_k$, with $\bar G_{44} = G_{23}c^2 + G_{13}s^2$ and $\bar G_{55} = G_{13}c^2 + G_{23}s^2$.

## Assumptions

Thin plate (Kirchhoff–Love), plane stress, perfect bonding and linear elastic plies. CLT is not valid near free edges (interlaminar stresses), holes or load introductions.

## Further reading

* Jones, R. M. (1999). *Mechanics of Composite Materials*, 2nd ed. Taylor & Francis.
* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
* Reddy, J. N. (2004). *Mechanics of Laminated Composite Plates and Shells: Theory and Analysis*, 2nd ed. CRC Press.
* Herakovich, C. T. (1998). *Mechanics of Fibrous Composites*. Wiley.
