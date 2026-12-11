<!-- cat: Joints -->
# Bonded joints

## Double lap: Volkersen shear lag

With outer adherends of thickness t and an inner adherend of 2t (balanced), each bondline carries P/2:

$$\omega^2 = \frac{G_a}{t_a}\left(\frac{1}{E t_o} + \frac{2}{E t_i}\right)l^2, \qquad \tau(x) = \bar\tau\,\frac{\omega}{2}\,\frac{\cosh(\omega x/l)}{\sinh(\omega/2)}, \qquad \tau_{\max} = \bar\tau\,\frac{\omega}{2}\coth\frac{\omega}{2}$$

Shear peaks at the overlap ends. Beyond a certain overlap the joint strength stops increasing, because the extra length carries almost no load.

## Single lap: Goland–Reissner

Load eccentricity bends the joint and causes **peel** stresses. With $\bar\sigma = P/(bt)$, $c = l/2$ and $u = \frac{1}{t}\sqrt{\frac{3(1-\nu^2)}{2}\frac{\bar\sigma}{E}}$:

$$k = \frac{1}{1 + 2\sqrt2\tanh(uc)} \quad\text{(bending moment factor)}$$

$$\tau_{\max} = \frac{\bar\sigma t}{8c}\left[\frac{\beta c}{t}(1+3k)\coth\frac{\beta c}{t} + 3(1-k)\right], \qquad \beta^2 = \frac{8G_at}{Et_a}$$

$$\sigma_{peel,\max} = \bar\sigma\left(\frac tc\right)^2\left[\frac{\lambda^2k}{2}\frac{\sinh2\lambda - \sin2\lambda}{\sinh2\lambda + \sin2\lambda} + \lambda k'\frac{\cosh2\lambda + \cos2\lambda}{\sinh2\lambda + \sin2\lambda}\right]$$

with $\lambda = \frac ct\left(\frac{6E_at}{Et_a}\right)^{1/4}$ and $k' = \frac{kc}{t}\sqrt{\frac{3(1-\nu^2)\bar\sigma}{E}}$.

![Left: the shear stress along a double lap](wiki/7-03-overlap.svg)
<p class="cap">Left: the shear stress along a double lap. Longer overlaps concentrate the load at the ends, while the middle carries almost nothing. Right: the failure load of the same joint. The double lap saturates once the overlap is several load-transfer lengths long. The single lap keeps gaining slowly, because a longer overlap rotates the joint more and reduces the bending moment factor k. Here the peel and shear limits are close for short overlaps and adhesive shear governs beyond about 20 mm.</p>

**Composite tips.** Peel usually governs: it causes interlaminar failure of the adherend's first ply. Use a ±45° or fabric ply at the bond surface, taper the adherend ends, add an adhesive fillet, and prefer double lap or scarf joints for primary structure such as suspension tube inserts. The SF is treated as a load factor (linear analysis).

## General adherends (unsymmetric or mixed laminates, bonded sandwich skins)

The formulas above assume a homogeneous adherend ($A = Et$, $D = Et^3/12$). The page uses the general form with the membrane stiffness $A = 1/a_{11}$, the bending stiffness $D = 1/d_{11}$ (plate value $D/(1-\nu_f^2)$ where the formulas have $1-\nu^2$) and the total thickness $h$:

$$u = \frac{1}{2\sqrt2}\sqrt{\frac{P}{bD}}, \qquad \omega^2 = \frac{G_a}{t_a}\left(\frac{2}{A} + \frac{h^2}{2D}\right), \qquad m = \frac{2/A}{2/A + h^2/2D}$$

$$\tau_{\max} = \frac{P}{2bc}\left[\omega c\,\big(m + (1-m)k\big)\coth\omega c + (1-m)(1-k)\right], \qquad \lambda = c\left(\frac{E_a}{2t_aD}\right)^{1/4}$$

For a homogeneous adherend $m = 1/4$ and these are exactly the Goland–Reissner expressions above. For a laminate whose outer plies differ from its inner ones (e.g. a ±45° bond-surface ply), the bending stiffness now comes from the real stack rather than from $E_x t^3/12$, so results differ slightly from older versions.

## Sandwich panels

A sandwich panel can be an adherend as **skins only**: the core is ramped down (or cut out) at the joint and the top and bottom skins are laid onto each other and bonded into one laminate, which is then an ordinary adherend.

A lap bonded onto **one skin of a full sandwich** is not covered, and the page does not offer it. There the adhesive loads one skin, and the load in the other skin has to pass through the core in shear (with skin–core peel at the end of the lap). Treating the whole sandwich as one solid adherend would overstate the stiffness at the bond line and apply the load offset over the full panel thickness. Such a joint needs a model with the core in the load path, or tests. An adherend whose laminate contains a core layer is refused with an explanation.

## Further reading

* Volkersen, O. (1938). Die Nietkraftverteilung in zugbeanspruchten Nietverbindungen mit konstanten Laschenquerschnitten. *Luftfahrtforschung*, 15, 41–47.
* Goland, M., Reissner, E. (1944). The stresses in cemented joints. *Journal of Applied Mechanics*, 11, A17–A27.
* da Silva, L. F. M., das Neves, P. J. C., Adams, R. D., Spelt, J. K. (2009). Analytical models of adhesively bonded joints — Part I: Literature survey. *International Journal of Adhesion and Adhesives*, 29(3), 319–330.
