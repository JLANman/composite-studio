<!-- cat: Joints -->
# 24 · Bonded joints

## Double lap: Volkersen shear lag

With outer adherends of thickness t and an inner adherend of 2t (balanced), each bondline carries P/2:

$$\omega^2 = \frac{G_a}{t_a}\left(\frac{1}{E t_o} + \frac{2}{E t_i}\right)l^2, \qquad \tau(x) = \bar\tau\,\frac{\omega}{2}\,\frac{\cosh(\omega x/l)}{\sinh(\omega/2)}, \qquad \tau_\max = \bar\tau\,\frac{\omega}{2}\coth\frac{\omega}{2}$$

Shear peaks at the overlap ends. Beyond a certain overlap the joint strength stops increasing, because the extra length carries almost no load.

## Single lap: Goland–Reissner

Load eccentricity bends the joint and causes **peel** stresses. With $\bar\sigma = P/(bt)$, $c = l/2$ and $u = \frac{1}{t}\sqrt{\frac{3(1-\nu^2)}{2}\frac{\bar\sigma}{E}}$:

$$k = \frac{1}{1 + 2\sqrt2\tanh(uc)} \quad\text{(bending moment factor)}$$

$$\tau_\max = \frac{\bar\sigma t}{8c}\left[\frac{\beta c}{t}(1+3k)\coth\frac{\beta c}{t} + 3(1-k)\right], \qquad \beta^2 = \frac{8G_at}{Et_a}$$

$$\sigma_{peel,\max} = \bar\sigma\left(\frac tc\right)^2\left[\frac{\lambda^2k}{2}\frac{\sinh2\lambda - \sin2\lambda}{\sinh2\lambda + \sin2\lambda} + \lambda k'\frac{\cosh2\lambda + \cos2\lambda}{\sinh2\lambda + \sin2\lambda}\right]$$

with $\lambda = \frac ct\left(\frac{6E_at}{Et_a}\right)^{1/4}$ and $k' = \frac{kc}{t}\sqrt{\frac{3(1-\nu^2)\bar\sigma}{E}}$.

**Composite tips.** Peel usually governs: it causes interlaminar failure of the adherend's first ply. Use a ±45° or fabric ply at the bond surface, taper the adherend ends, add an adhesive fillet, and prefer double lap or scarf joints for primary structure such as suspension tube inserts. The SF is treated as a load factor (linear analysis).

## Further reading

* Volkersen, O. (1938). Die Nietkraftverteilung in zugbeanspruchten Nietverbindungen mit konstanten Laschenquerschnitten. *Luftfahrtforschung*, 15, 41–47.
* Goland, M., Reissner, E. (1944). The stresses in cemented joints. *Journal of Applied Mechanics*, 11, A17–A27.
* da Silva, L. F. M., das Neves, P. J. C., Adams, R. D., Spelt, J. K. (2009). Analytical models of adhesively bonded joints — Part I: Literature survey. *International Journal of Adhesion and Adhesives*, 29(3), 319–330.
