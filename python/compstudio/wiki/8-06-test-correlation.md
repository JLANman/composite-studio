<!-- cat: Formula Student -->
# Test correlation (3-point bend, perimeter shear)

SES equivalency must be backed by physical tests. The *Correlation with theory* section at the bottom of the *Test data* page puts your measured load–displacement curves next to the theory used everywhere else in the app and turns the comparison into **knock-down factors** for the SES zones.

## Workflow

1. **Enter the tests in the panels at the top of the *Test data* page** (see *Test data*): one panel per physical test panel, with its layup, the raw 3-point bend and perimeter shear curves, pictures and videos.
2. **Test set-up**: one set-up per test type: the 3PB fixture (specimen width, span, loading pad), the perimeter shear fixture (punch and support hole Ø), the stiffness method and the first-failure drop. The fixture sizes are the **default** for all panels; a panel tested differently (e.g. over another span) gets its own sizes on its test card on the *Test data* page. Each panel always uses its own layup and its own fixture for the theory.
3. **All tested panels**: every panel with a curve appears automatically, once per test, with measured and theoretical **stiffness, failure load and energy absorption**, their test/theory ratios and the panel's skin thicknesses (t outer = top skin, t inner = bottom skin, t skins = both). Untick a test you can justify leaving out (e.g. bad specimen preparation, documented in your report); it stays in the table and is drawn as an open grey marker.
4. **Correlation through skin thickness**: the six test/theory ratios (stiffness, failure load, energy × 3PB, perimeter shear) are plotted against the total skin thickness and fitted. A second tab shows the measured and theoretical values themselves.
5. **Knock-downs per sandwich layup**: the fits are evaluated at the skin thickness of every sandwich layup on the *Sandwich panels* page. The correlation uses only the layups and the test panels; the SES zones are not an input. A button writes the knock-downs into the SES zones that use those layups.

## Fit through skin thickness

With $t = t_\text{outer} + t_\text{inner}$ and $r$ = test / theory, choose one fit for all quantities:

* **Constant (mean)**: $r = \bar r$.
* **Linear**: $r = a + b\,t$ (least squares).
* **Power law**: $r = a\,t^b$ (least squares of $\ln r$ against $\ln t$; needs positive values).

If all used tests have the same thickness, or a power law meets a non-positive value, the mean is used and the fit table says so. The table also gives $R^2$, the number of tests $n$, the standard deviation of the residuals and the tested thickness range. Few thicknesses with large scatter give an unreliable slope: check the $R^2$ and the plot before applying.

## Knock-downs per sandwich layup

| Fit | Sets |
|---|---|
| 3PB stiffness ratio | kd stiffness |
| 3PB failure load ratio | kd strength |
| perimeter shear failure load ratio | kd perimeter (scales the SES perimeter-shear capacity) |

The SES energy is computed from the knocked-down strength and stiffness ($E = P^2/2k$), so the energy fits are for information, like the perimeter shear stiffness (indicative theory only). A layup outside the tested thickness range gets the value at the nearest tested thickness (marked with *): the fit is not extrapolated. *Write knock-downs to the SES zones using these layups* overwrites these three kd values of every SES zone layup that uses one of the layups; they can still be edited on the *SES zones* page.

## Curve processing

The stiffness $k$ comes from one of two methods, chosen per test type in the set-up:

* **Max. two-point gradient** (default for 3-point bend):
  1. Pick $n$ points (default 300) at evenly spaced indices of the recorded curve.
  2. For every pair of picked points at least $\Delta\delta_{\min}$ apart in displacement (default 1 mm), compute the gradient
     $$g_{ij} = \frac{P_j - P_i}{\delta_j - \delta_i}, \qquad \delta_j - \delta_i \ge \Delta\delta_{\min}.$$
  3. Keep only pairs **inside the linear elastic region**:
     * both points lie before the first failure (the peak, or an earlier load drop larger than the drop setting), so unloading and the return stroke are never used;
     * the picked points between them lie on the line through them: $R^2 \ge R^2_{\min}$ (default 0.995), where $R^2$ is computed against that chord line, not a best fit. This rejects chords that cross the toe (seating) region, the softening before failure, a slip in the fixture, or that are steep only because of noise at the two end points.
  4. Take the highest positive gradient of the remaining pairs as the stiffness: $k = \max g_{ij}$.

  All pairs are checked at once with prefix sums, so 300 points (about 45 000 pairs) take a few milliseconds. If no pair reaches the $R^2$ limit, the highest gradient without it is used and the chart and table say so. Noise lowers the $R^2$ of a truly linear segment: with noise $\sigma$ on a segment of load range $\Delta P$, $R^2 \approx 1 - 12\sigma^2/\Delta P^2$, so lower the limit for noisy data and raise it (e.g. 0.999) for clean data; $R^2_{\min} = 0$ switches the linearity condition off. A small kink at the end of a segment still passes at 0.995 (a few % high in the worst case); a larger minimum spacing or a higher limit reduces this.

  The two chosen points are circled and the linear segment between them is highlighted on the curve plot; the dotted line marks the end of the elastic region. The chart with the parsed points of each panel (all picked points, the linear segment, the two gradient points, the stiffness line, theory line and a summary box) and its exports (PNG, SVG or PDF on a white background, and the picked points as CSV) are higher up on the same page, card *Parsed points & max gradient* (see *Test data*).
* **Linear fit in a load window**: least squares of $P(\delta)$ in a load window before first failure (default 10–40 % of the first-failure load). Using the first failure keeps a later, higher second peak (perimeter shear) out of the stiffness.

Both methods then apply:

* **Toe compensation**: the displacement is shifted by $\delta_0$, the point where the stiffness line crosses zero load, so the line passes through the origin. This removes fixture seating and the initial indentation.
* **Peak** $P_{\max}$ and the displacement at peak. **First failure** is the first point where the load drops by more than the set percentage (default 15 %) of the running maximum. For perimeter shear this is the loaded-skin punch-through.
* **Energy absorption** to peak: $E = \int_0^{\delta_{P_{\max}}} P\,d\delta$ (trapezoid rule, toe-compensated). For perimeter shear the energy to the first peak is used. Theory: $E = P^2/2k$ (linear to failure).
* **Failure load**: 3PB the max. load, perimeter shear the 1st peak (loaded skin; marked by hand if set on the peaks card).

## Theory per test type

**3-point bend** (see *Sandwich beam* and *3-point bend test & correlation*):

$$\delta = \frac{PL^3}{48D} + \frac{PL}{4U}, \qquad D = b\,D_x, \quad U = b\,\frac{G_c d^2}{c}.$$

The failure load is the lowest of face strength, core shear, wrinkling, dimpling, crimping and indentation under the loading pad.

**Perimeter shear.** Strength per skin is $P = \pi D_\text{punch}\,t\,\tau_\text{punch}$. The first peak is compared with the loaded skin; the "both skins" value is an estimate for a second peak. The stiffness is **indicative only**: it is the series combination of an annular sandwich plate (rigid punch radius $b$, simply supported at the support-hole radius $a$), core shear in the annulus $\ln(a/b)/(2\pi S)$, and core compression under the punch $c/(E_c\pi b^2)$. The punch test is dominated by local crushing, so use the strength correlation, and calibrate $\tau_\text{punch}$ (the ply property *Sps*) from the measured first peak.

## Correlation metrics

| Metric | Meaning | Good |
|---|---|---|
| $k_\text{test}/k_\text{theory}$ | stiffness ratio | 0.9–1.1 |
| $P_\text{test}/P_\text{theory}$ | strength ratio (first failure for perimeter shear) | 0.9–1.1, and failure mode as predicted |
| $E_\text{test}/E_\text{theory}$ | energy absorption to failure | > 1 means more ductile than the linear theory |

## Reading a poor correlation

| Symptom | Likely cause |
|---|---|
| stiffness low, strength OK | core shear modulus (ribbon direction, node bond, splice), resin-starved faces, fixture compliance not removed |
| stiffness OK, strength low | local indentation under the loader (denser core or thicker skins; FS rules allow no rubber or pad between the 50 mm radius loader and the panel), core crushing, voids in the compression face |
| strength high, mode differs | the theory's governing mode is conservative (e.g. wrinkling coefficient $Q$): calibrate it rather than inflating material strengths |
| big scatter | manufacturing variability: check the cure, the core bonding (fillets) and cutting damage |

## Further reading

* ASTM D7249 — Standard Test Method for Facesheet Properties of Sandwich Constructions by Long Beam Flexure.
* ASTM D7250 — Standard Practice for Determining Sandwich Beam Flexural and Shear Stiffness.
* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
* Formula Student Germany. *FS Rules 2027* (v1.1), chapter T (technical) — use the version of your season, together with the official SES template.
