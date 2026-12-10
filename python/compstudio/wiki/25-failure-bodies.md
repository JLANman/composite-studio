<!-- cat: Laminate analysis -->
# 25 · 3D failure bodies

A **failure body** is the closed surface of all stress (or load) states at which a criterion predicts failure. Inside the body the ply or laminate survives; the strength ratio of any load point is the distance to the surface along the ray from the origin through that point.

## Ply failure body ($\sigma_1, \sigma_2, \tau_{12}$)

For a ply material and criterion $f$, the surface is (drag the **Ply material** slider beside the graph to step through the ply materials of the library)

$$\{\,\boldsymbol\sigma : f(\boldsymbol\sigma) = 1\,\}.$$

The app samples ray directions $\hat{\mathbf u}$ on a sphere. Each direction is scaled by the ply strengths, $\mathbf d = \hat{\mathbf u}\odot\big(\tfrac{X_t+X_c}{2}, \tfrac{Y_t+Y_c}{2}, S\big)$, so the grid resolves the long fibre axis and the short matrix axes equally well. For every direction it finds the strength ratio $R$ with $f(R\,\mathbf d) = 1$ and plots $R\,\mathbf d$. All bodies are star-shaped about the origin, so one $R$ per ray is enough.

What the shapes tell you:

| Criterion | Shape | Notes |
|---|---|---|
| Maximum stress / strain | box (strain: sheared box from Poisson coupling) | no interaction, so the corners are unconservative under combined loads |
| Tsai-Hill | ellipsoid per octant | different tension/compression strengths make it discontinuous at $\sigma = 0$ |
| Tsai-Wu | single smooth ellipsoid, shifted by the linear terms $F_1, F_2$ | closed only if $F_{12}^2 < F_{11}F_{22}$ (here $F^*_{12} = -0.5$) |
| Hashin, Puck, Cuntze, Sun | piecewise surfaces, one patch per mode | colour by mode to see which mechanism governs each region |

Colouring by mode (single criterion) shows, for example, how far a little in-plane shear moves the fibre-tension cap, and where Puck's inclined-fracture mode C takes over under high transverse compression.

## Laminate failure body (resultant space)

For a laminate, pick any three of $N_x, N_y, N_{xy}, M_x, M_y, M_{xy}$ (the other three are zero). For each direction $\mathbf d$ in that 3-D subspace, the first-ply strength ratio is

$$R(\mathbf d) = \min_{\text{plies},\,z} R_\text{ply}\big(\mathbf T\,\bar{\mathbf Q}\,(\boldsymbol\varepsilon^0 + z\boldsymbol\kappa)\big), \qquad \begin{bmatrix}\boldsymbol\varepsilon^0\\ \boldsymbol\kappa\end{bmatrix} = \mathbf{abd}\,\mathbf d.$$

The body is the set of points $R(\mathbf d)\,\mathbf d$. Colouring by **governing ply** shows which ply controls each part of the envelope, which is useful when deciding where to add or re-orient plies. Thermal residual stresses are left out here: with a pre-stress the body is no longer star-shaped about the origin. Use the 2-D envelope or the first-ply failure table on *Laminate analysis* for cured-state checks.

## Practical use

* Put your design load as the marker. The dashed ray ends where the first body is reached, and its length relative to the marker is the safety factor.
* Compare criteria: where the bodies differ a lot, test data decides which one to trust. Interactive criteria and mode-based criteria disagree most under combined $\sigma_2$–$\tau_{12}$.
* Resolution: medium (≈ 3 000 rays) is usually enough. The faceted edges on max-stress boxes come from the sampling and are not physical.

## Further reading

* Tsai, S. W., Wu, E. M. (1971). A general theory of strength for anisotropic materials. *Journal of Composite Materials*, 5(1), 58–80.
* Hashin, Z. (1980). Failure criteria for unidirectional fiber composites. *Journal of Applied Mechanics*, 47(2), 329–334.
* Puck, A., Schürmann, H. (1998). Failure analysis of FRP laminates by means of physically based phenomenological models. *Composites Science and Technology*, 58(7), 1045–1067.
* Cuntze, R. G., Freund, A. (2004). The predictive capability of failure mode concept-based strength criteria for multidirectional laminates. *Composites Science and Technology*, 64(3–4), 343–377.
* Hinton, M. J., Kaddour, A. S., Soden, P. D. (eds.) (2004). *Failure Criteria in Fibre Reinforced Polymer Composites: The World-Wide Failure Exercise*. Elsevier.
