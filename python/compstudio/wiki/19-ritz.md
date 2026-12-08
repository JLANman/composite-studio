<!-- cat: Structures -->
# 19 · Rayleigh–Ritz method

Each field is expanded as a double series

$$w(\xi,\eta) = \sum_{i=0}^{n-1}\sum_{j=0}^{n-1} c_{ij}\;(1+\xi)^{p_0}(1-\xi)^{p_1}P_i(\xi)\;(1+\eta)^{q_0}(1-\eta)^{q_1}P_j(\eta)$$

on the normalised domain $\xi, \eta \in [-1, 1]$, where $P_i$ are Legendre polynomials. The **boundary exponents** enforce the essential conditions on each edge:

| Edge | $w$ | normal rotation | tangential rotation |
|---|---|---|---|
| S (hard simply supported) | 1 | 0 | 1 |
| C (clamped) | 1 | 1 | 1 |
| F (free) | 0 | 0 | 0 |

Natural conditions (moments and shear forces) are satisfied approximately by energy minimisation.

**Integration** uses Gauss–Legendre quadrature with $n+5$ points per direction. The stiffness, mass and geometric matrices are assembled densely ($3n^2$ unknowns).

**Convergence.** With *Convergence check* on, the problem is re-solved with $n+2$ terms per direction and flagged if the result changes by more than 1 %. Seven terms are usually enough for the fundamental mode at aspect ratios up to 2. Increase the count for long plates, high modes or strong D16/D26 coupling.

**Rigid-body check.** A plate with no clamped edge and fewer than two opposite supported edges is rejected, because K would be singular.

## Further reading

* Ritz, W. (1909). Über eine neue Methode zur Lösung gewisser Variationsprobleme der mathematischen Physik. *Journal für die reine und angewandte Mathematik*, 135, 1–61.
* Whitney, J. M. (1987). *Structural Analysis of Laminated Anisotropic Plates*. Technomic.
* Leissa, A. W. (1969). *Vibration of Plates*. NASA SP-160.
