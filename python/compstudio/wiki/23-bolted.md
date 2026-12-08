<!-- cat: Joints -->
# 23 · Bolted joints

## Geometry

The joint width is $W = 2Z + (\text{rows} - 1)S_z$, where Z is the side distance and $S_z$ the row pitch. The load per row is $F\,W/\text{rows}$.

## Load sharing between bolt columns

Each fastener is a shear spring with the **Huth** flexibility (mm/N):

$$C = \left(\frac{t_1+t_2}{2d}\right)^a\frac{b}{n}\left[\frac{1}{t_1E_1} + \frac{1}{nt_2E_2} + \frac{1}{2t_1E_f} + \frac{1}{2nt_2E_f}\right]$$

with n = 1 for single shear and 2 for double shear. The constants are: group I (bolted metal) a = 2/3, b = 3.0; group II (riveted metal) a = 2/5, b = 2.2; group III (bolted graphite/epoxy) a = 2/3, b = 4.2, used if any plate is composite. Plate segments between bolts are bars with $k = E_xtw/S_x$. The resulting 1-D spring chain is solved for the bolt loads, and the first and last bolts carry the most.

## Classical margins ($MS = \text{allowable}/\text{applied} - 1$)

| Check | Applied | Allowable |
|---|---|---|
| Bearing | $\sigma_{br} = P/(Dt)$ | $F_{br}\,k_e\,k_{cs}$ (ASTM D5961 test value) |
| Net section | $\sigma_{net} = (N_{bypass}w + P)/((w-D)t)$ | FPF uniaxial tension strength of the laminate |
| Shear-out | $\tau_{so} = P/(2et)$ | FPF pure-shear strength |
| Fastener shear | $\tau_b = P/(n_s\pi d^2/4)$ | $F_{su}$ of the bolt material |

## Design rules (warnings)

* e/D ≥ 3 and pitch/D ≥ 4 (composites prefer more than metals)
* side distance ≥ 2.5 D
* t/D ≤ 1/3, otherwise bolt bending lowers bearing strength
* at least 40 % ±45° plies in the bearing area
* no threads in bearing

Net-section failure in composites is notch-sensitive, so the FPF net-section allowable here is a screening value. Use bearing–bypass test data for final design.

## Further reading

* Huth, H. (1986). Influence of fastener flexibility on the prediction of load transfer and fatigue life for multiple-row joints. In *Fatigue in Mechanically Fastened Composite and Metallic Joints*, ASTM STP 927, 221–250.
* ASTM D5961 — Standard Test Method for Bearing Response of Polymer Matrix Composite Laminates.
* Niu, M. C. Y. (1992). *Composite Airframe Structures*. Conmilit Press.
* CMH-17 (2012). *Composite Materials Handbook*, Vol. 3: Polymer Matrix Composites — Materials Usage, Design and Analysis (CMH-17-3G). SAE International.
