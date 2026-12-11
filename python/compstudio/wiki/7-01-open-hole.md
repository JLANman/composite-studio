<!-- cat: Joints -->
# Open-hole strength

## Stress concentration (Lekhnitskii, infinite orthotropic plate, load along x)

$$K_{t\infty} = 1 + \sqrt{2\left(\sqrt{\frac{E_x}{E_y}} - \nu_{xy}\right) + \frac{E_x}{G_{xy}}}$$

This gives $K_t = 3$ for isotropic and quasi-isotropic laminates, and 6–8 for 0°-dominated laminates.

**Finite width:** $K_t = K_{t\infty}\,\frac{2 + (1 - D/W)^3}{3(1 - D/W)}$ (isotropic form).

## Notched strength (Whitney–Nuismer)

Composites are less notch sensitive than $K_t$ suggests, because damage redistributes stress near the hole. With $\xi_1 = R/(R + d_0)$ and $\xi_2 = R/(R + a_0)$:

**Point stress criterion:** failure when the stress at a distance $d_0$ from the edge reaches $\sigma_0$:

$$\frac{\sigma_N}{\sigma_0} = \frac{2}{2 + \xi_1^2 + 3\xi_1^4 - (K_{t\infty} - 3)(5\xi_1^6 - 7\xi_1^8)}$$

**Average stress criterion:** failure when the average over $a_0$ reaches $\sigma_0$:

$$\frac{\sigma_N}{\sigma_0} = \frac{2(1-\xi_2)}{2 - \xi_2^2 - \xi_2^4 + (K_{t\infty} - 3)(\xi_2^6 - \xi_2^8)}$$

Here $\sigma_0$ is the unnotched laminate strength (first-ply failure under $N_x$ with the selected criterion). $d_0 \approx 1$ mm and $a_0 \approx 3.8$ mm are classic carbon/epoxy values; calibrate them from your own OHT tests (ASTM D5766).

**Hole size effect:** small holes retain more strength. As $R \to 0$, $\sigma_N \to \sigma_0$; for large holes $\sigma_N \to \sigma_0/K_t$.

![Notched-to-unnotched strength ratio versus hole size for two T700 laminates in a very wide plate](wiki/7-01-hole-size.svg)
<p class="cap">Notched-to-unnotched strength ratio versus hole size for two T700 laminates in a very wide plate. A small hole (a few mm) costs much less strength than K<sub>t</sub> suggests; the large-hole limit 1 / K<sub>t</sub> is approached only slowly. The 0°-rich laminate has a higher K<sub>t</sub> and so loses relatively more strength with large holes. The curves depend directly on d₀ and a₀: calibrate them with open-hole tension tests.</p>

## Sandwich panels as joint plates

Every joint page takes a **section**: a solid laminate, or a sandwich panel from the *Sandwich panels* page in one of two forms:

* **As is (with core):** top face, core and bottom face as one laminate. The core adds its (small) in-plane stiffness and its thickness.
* **Skins only (core removed, skins bonded):** the core is left out and the top and bottom skins are laid directly onto each other into one laminate, as where the core is cut out locally at a joint (a "core run-out" or ramped-down edge).

Strengths and stresses always use the **skin thickness** $t_s$ (all plies except the core), because the core carries no in-plane load.

For the open hole, $K_t$ comes from the A matrix of the whole section and $\sigma_0$, $\sigma_N$ are over $t_s$. Compare sections by the **notched line load** $N_x = \sigma_N t_s$ (N/mm): with a honeycomb core, *as is* and *skins only* give almost the same result. Core crushing at the hole edge and skin–core disbonds are not modelled.

## Further reading

* Lekhnitskii, S. G. (1968). *Anisotropic Plates*. Gordon and Breach.
* Whitney, J. M., Nuismer, R. J. (1974). Stress fracture criteria for laminated composites containing stress concentrations. *Journal of Composite Materials*, 8(3), 253–265.
* ASTM D5766 — Standard Test Method for Open-Hole Tensile Strength of Polymer Matrix Composite Laminates.
