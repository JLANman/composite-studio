<!-- cat: Laminate analysis -->
# 09 · Hygrothermal effects

Each ply wants to expand by $\alpha\Delta T$ and $\beta\Delta M$, but its neighbours at other angles stop it. The result is **residual stress** even with no external load.

* **Cure.** Use $\Delta T = T_\text{use} - T_\text{stress-free}$. The stress-free temperature is often the cure temperature, so ΔT ≈ −100 K for a 120 °C prepreg. Residual matrix-direction tension of 20–40 MPa in cross-plies is typical, which is a large fraction of $Y_t$.
* **Symmetric laminates** stay flat ($\boldsymbol\kappa = 0$) but still carry residual stress.
* **Unsymmetric laminates** warp. A $[0/90]$ panel cured flat turns into a saddle or cylinder at room temperature.
* **Moisture** swells the matrix and partly relieves cure stresses, but it lowers the hot/wet matrix strength.

**Pre-stress option.** When "ΔT / ΔM as pre-stress" is on (the default), the residual stress is held fixed and the safety factor scales only the mechanical load: the tool finds $R$ such that $f(\boldsymbol\sigma_\text{res} + R\,\boldsymbol\sigma_\text{mech}) = 1$. If the residual stress alone fails a ply, that ply's SF is 0. Turn the option off to scale all loads together.

## Further reading

* Tsai, S. W., Hahn, H. T. (1980). *Introduction to Composite Materials*. Technomic.
* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
* Herakovich, C. T. (1998). *Mechanics of Fibrous Composites*. Wiley.
