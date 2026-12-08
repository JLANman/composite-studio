<!-- cat: Laminate analysis -->
# 08 · Laminate response

Given resultants $\mathbf N$ and $\mathbf M$ and environmental changes $\Delta T$ and $\Delta M$:

$$\begin{bmatrix}\boldsymbol\varepsilon^0\\ \boldsymbol\kappa\end{bmatrix} = \begin{bmatrix}\mathbf a&\mathbf b\\ \mathbf b^T&\mathbf d\end{bmatrix}\begin{bmatrix}\mathbf N + \mathbf N^T\Delta T + \mathbf N^M\Delta M\\ \mathbf M + \mathbf M^T\Delta T + \mathbf M^M\Delta M\end{bmatrix}$$

The response tab splits the result into its **mechanical**, **thermal** and **moisture** parts. Ply stresses subtract the free expansion:

$$\boldsymbol\sigma_k(z) = \bar{\mathbf Q}_k\left(\boldsymbol\varepsilon^0 + z\boldsymbol\kappa - \boldsymbol\alpha_k\Delta T - \boldsymbol\beta_k\Delta M\right)$$

**Resultants from structures.** $N = \sigma_\text{avg} h$. For a beam of width $b$ under a moment $M_b$, $M_x = M_b/b$. The Plate tool reports $M_x$, $M_y$ and $M_{xy}$ at the critical point so you can enter them here.

## Further reading

* Jones, R. M. (1999). *Mechanics of Composite Materials*, 2nd ed. Taylor & Francis.
* Kollár, L. P., Springer, G. S. (2003). *Mechanics of Composite Structures*. Cambridge University Press.
