<!-- cat: Laminate analysis -->
# Failure criteria

Inputs are the five ply strengths: $X_t, X_c$ (fibre direction), $Y_t, Y_c$ (transverse) and $S$ (in-plane shear), all positive. Each criterion returns an **effort** $f$ with $f = 1$ at failure. The **safety factor** (strength ratio) $R$ solves $f(\boldsymbol\sigma_\text{res} + R\boldsymbol\sigma_\text{mech}) = 1$; the failure index shown is FI = 1/R.

| Criterion | Equation (2-D) | Modes |
|---|---|---|
| Maximum stress | $\max\left(\frac{\sigma_1}{X}, \frac{\sigma_2}{Y}, \frac{|\tau_{12}|}{S}\right)$ | per component |
| Maximum strain | the same with strains, $\varepsilon_{1t}^u = X_t/E_1$, … | per component |
| Tsai-Hill | $\frac{\sigma_1^2}{X^2} - \frac{\sigma_1\sigma_2}{X^2} + \frac{\sigma_2^2}{Y^2} + \frac{\tau_{12}^2}{S^2}$ | interactive (estimated) |
| Tsai-Wu | $F_1\sigma_1 + F_2\sigma_2 + F_{11}\sigma_1^2 + F_{22}\sigma_2^2 + F_{66}\tau^2 + 2F_{12}\sigma_1\sigma_2$ | interactive (estimated) |
| Hashin | fibre & matrix, tension & compression (below) | 4 |
| Puck | fibre failure + IFF modes A, B, C | 5 |
| Cuntze FMC | mode efforts combined with an exponent m | 5 |
| Sun | Hashin-type with a friction term in matrix compression | 4 |

In Tsai-Hill, $X$ and $Y$ take the tensile or compressive value according to the sign of the stress.

**Tsai-Wu coefficients:** $F_1 = \frac1{X_t}-\frac1{X_c}$, $F_{11} = \frac1{X_tX_c}$ (and likewise $F_2, F_{22}$), $F_{66} = 1/S^2$, $F_{12} = F^*_{12}\sqrt{F_{11}F_{22}}$ with default $F^*_{12} = -0.5$. The strength ratio is the positive root of $aR^2 + bR - 1 = 0$.

**Hashin (1980)**

* Fibre tension: $(\sigma_1/X_t)^2 + (\tau_{12}/S)^2 = 1$
* Fibre compression: $-\sigma_1 = X_c$
* Matrix tension: $(\sigma_2/Y_t)^2 + (\tau_{12}/S)^2 = 1$
* Matrix compression: $\left(\frac{\sigma_2}{2S_T}\right)^2 + \left[\left(\frac{Y_c}{2S_T}\right)^2 - 1\right]\frac{\sigma_2}{Y_c} + \left(\frac{\tau_{12}}{S}\right)^2 = 1$, where $S_T$ is the transverse shear strength (default $0.378Y_c$)

**Puck (action plane, 2-D)** with inclination parameters $p_{\perp\parallel}^{(+)} = 0.30$ and $p_{\perp\parallel}^{(-)} = 0.25$ (carbon/epoxy defaults):

* Mode A ($\sigma_2 \ge 0$): $\sqrt{\left(\frac{\tau}{S}\right)^2 + \left(1 - p^{(+)}\frac{Y_t}{S}\right)^2\left(\frac{\sigma_2}{Y_t}\right)^2} + p^{(+)}\frac{\sigma_2}{S}$
* Mode B (moderate $\sigma_2 < 0$): $\frac{1}{S}\left(\sqrt{\tau^2 + (p^{(-)}\sigma_2)^2} + p^{(-)}\sigma_2\right)$
* Mode C (high compression, inclined fracture plane): $\left[\left(\frac{\tau}{2(1+p_{\perp\perp}^{(-)})S}\right)^2 + \left(\frac{\sigma_2}{Y_c}\right)^2\right]\frac{Y_c}{-\sigma_2}$

Mode C is dangerous: the inclined fracture can wedge plies apart.

**Cuntze FMC:** $\text{Eff} = \left(\sum_i \text{Eff}_i^{\,m}\right)^{1/m}$ with mode efforts $\sigma_1/X_t$, $-\sigma_1/X_c$, $\sigma_2/Y_t$, $-\sigma_2/Y_c$ and $|\tau|/(S - \mu\sigma_2)$. Defaults are $m = 2.6$ and $\mu = 0.3$.

**Sun:** matrix compression uses $(\sigma_2/Y_c)^2 + \left(\frac{\tau}{S - \mu\sigma_2}\right)^2$, so transverse compression raises the apparent shear strength.

![Envelopes of one ply](wiki/5-04-envelopes.svg)
<p class="cap">Envelopes of one ply. Left: in the matrix plane the physically based criteria (Puck, Cuntze) predict higher shear strength under moderate transverse compression; Hashin and max stress do not, and are conservative there. Right: Tsai-Wu’s ellipse reaches far beyond the measured strengths in biaxial compression (lower left), which is why it can be unconservative in that quadrant. Typical T700/epoxy data, no residual stress.</p>

## Which one should you use?

* **Fibre-dominated design** (most FS laminates): Max stress or Hashin fibre modes, plus Puck for the matrix.
* **Quick conservative envelope:** Tsai-Wu (watch the biaxial compression region, which it can overpredict).
* **Matrix cracking predictions** in thick 90° blocks: Puck or Cuntze.

First-ply failure is often a matrix crack that does not end the laminate's life. Use progressive failure to see the margin to fibre failure.

## Further reading

* Tsai, S. W., Wu, E. M. (1971). A general theory of strength for anisotropic materials. *Journal of Composite Materials*, 5(1), 58–80.
* Hashin, Z. (1980). Failure criteria for unidirectional fiber composites. *Journal of Applied Mechanics*, 47(2), 329–334.
* Puck, A., Schürmann, H. (1998). Failure analysis of FRP laminates by means of physically based phenomenological models. *Composites Science and Technology*, 58(7), 1045–1067.
* Cuntze, R. G., Freund, A. (2004). The predictive capability of failure mode concept-based strength criteria for multidirectional laminates. *Composites Science and Technology*, 64(3–4), 343–377.
* Sun, C. T., Quinn, B. J., Tao, J., Oplinger, D. W. (1996). *Comparative Evaluation of Failure Analysis Methods for Composite Laminates*. DOT/FAA/AR-95/109, Federal Aviation Administration.
* Hinton, M. J., Kaddour, A. S., Soden, P. D. (eds.) (2004). *Failure Criteria in Fibre Reinforced Polymer Composites: The World-Wide Failure Exercise*. Elsevier.
* Jones, R. M. (1999). *Mechanics of Composite Materials*, 2nd ed. Taylor & Francis.
