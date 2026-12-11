<!-- cat: Joints -->
# Bolted joints

## Geometry

The joint width is $W = 2Z + (\text{rows} - 1)S_z$, where Z is the side distance and $S_z$ the row pitch. The load per row is $F\,W/\text{rows}$.

## Load sharing between bolt columns

Each fastener is a shear spring with the **Huth** flexibility (mm/N):

$$C = \left(\frac{h_1+h_2}{2d}\right)^a\frac{b}{n}\left[\frac{1}{(Et)_1} + \frac{1}{n(Et)_2} + \frac{1}{2t_1E_f} + \frac{1}{2nt_2E_f}\right]$$

with n = 1 for single shear and 2 for double shear. $h$ is the total plate thickness (bolt bending), $(Et) = 1/a_{11}$ the membrane stiffness per width and $t$ the bearing thickness (the loaded skin of a sandwich, see below); for a solid laminate all three reduce to the plate's $t$ and $E_x t$. The constants are: group I (bolted metal) a = 2/3, b = 3.0; group II (riveted metal) a = 2/5, b = 2.2; group III (bolted graphite/epoxy) a = 2/3, b = 4.2, used if any plate is composite. Plate segments between bolts are bars with $k = (Et)\,w/S_x$. The resulting 1-D spring chain is solved for the bolt loads, and the first and last bolts carry the most.

![Load share per bolt column from the spring model above for a single lap of 2](wiki/7-02-bolt-share.svg)
<p class="cap">Load share per bolt column from the spring model above for a single lap of 2.4 mm quasi-isotropic CFRP and 3 mm aluminium. The end bolts carry the most, here the one at the loaded end of the composite plate. More columns relieve the end bolts only slowly, because the middle bolts are shielded by the plates’ stretching; tapering the plate ends evens out the share.</p>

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

## Sandwich panels as joint plates

Every joint page takes a **section**: a solid laminate, or a sandwich panel from the *Sandwich panels* page in one of two forms:

* **As is (with core):** top face, core and bottom face as one laminate. The core adds its (small) in-plane stiffness and its thickness.
* **Skins only (core removed, skins bonded):** the core is left out and the top and bottom skins are laid directly onto each other into one laminate, as where the core is cut out locally at a joint (a "core run-out" or ramped-down edge).

Strengths and stresses always use the **skin thickness** $t_s$ (all plies except the core), because the core carries no in-plane load.

In the bolted joint an *as is* sandwich:

* makes the bolt longer and more flexible (Huth, $h$ includes the core);
* **bears on one skin only**: the mating plate presses against one face, and the far skin gets load only through bolt bending across the unsupported core. Bearing and shear-out therefore use the skin next to the mating plate. As the page does not ask which face that is, the **thinner skin** is used (conservative). Only a sandwich that is the **middle plate of a double lap** (straps on both faces) bears on both skins;
* uses **both skins** for the net section, which also carries the by-pass load, and for the t/D check.

The table shows the bearing thickness used. A bolt straight through a honeycomb or foam core cannot be clamped and crushes the core: pot the core, use an insert (see *Inserts & hard-points*) or ramp the core down to *skins only*. A warning appears whenever a plate has a core.

## Further reading

* Huth, H. (1986). Influence of fastener flexibility on the prediction of load transfer and fatigue life for multiple-row joints. In *Fatigue in Mechanically Fastened Composite and Metallic Joints*, ASTM STP 927, 221–250.
* ASTM D5961 — Standard Test Method for Bearing Response of Polymer Matrix Composite Laminates.
* Niu, M. C. Y. (1992). *Composite Airframe Structures*. Conmilit Press.
* CMH-17 (2012). *Composite Materials Handbook*, Vol. 3: Polymer Matrix Composites — Materials Usage, Design and Analysis (CMH-17-3G). SAE International.
