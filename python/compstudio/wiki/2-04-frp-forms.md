<!-- cat: FRP basics -->
# Material forms

Fibres reach the mould in one of a few semi-finished forms. The form sets the achievable fibre straightness, fibre fraction and drapability. Those in turn set the properties of the part.

## Unidirectional (UD) tape

All fibres are parallel, held together by resin (prepreg tape) or a light binder or stitching (dry UD). Fibres are straight, so UD gives the **highest stiffness and strength** in the fibre direction and allows any stacking sequence. Typical cured ply thickness is 0.10–0.25 mm; thin-ply and spread-tow tapes go below 0.05 mm. UD tape drapes poorly over double-curved shapes and splits easily along the fibres during handling.

## Woven fabrics

Two sets of tows, **warp** (along the roll) and **weft** (across), interlaced. The interlacing makes the fibres wavy (**crimp**), which costs stiffness and especially compression strength compared with two UD plies at 0°/90°. As a rough guide, the in-plane modulus is 5–15 % lower and the compression strength 10–25 % lower, depending on the weave and tow size.

| Weave | Pattern | Crimp | Drape | Stability | Notes |
|---|---|---|---|---|---|
| **Plain** | over 1, under 1 | highest | poorest | best | flat parts; holds its shape when cut |
| **Twill (2/2)** | over 2, under 2, diagonal pattern | medium | good | good | the usual cosmetic "carbon look"; good compromise |
| **Satin (4H, 5H, 8H)** | one tow passes over 3, 4 or 7 | lowest | best | poorest | complex shapes; the two faces differ (warp-rich and weft-rich), so stack them mirrored |

Fabric is described by **tow size, weave and areal weight**, e.g. "3K 2/2 twill, 200 g/m²". A balanced fabric has the same fibre amount in warp and weft, and its ply properties in the app have $E_1 \approx E_2$ and $X_t \approx Y_t$. In the app, model a fabric as one orthotropic ply with its own measured properties (see *Fabric lamina*). Treating it as two UD plies at 0°/90° overestimates stiffness and strength because it ignores the crimp.

## Non-crimp fabrics (NCF)

Layers of straight UD fibres at chosen angles (e.g. 0°/90°, ±45°, or quadraxial 0/+45/90/−45) stitched together with a light polyester thread. NCFs combine nearly UD properties with fast lay-up of several angles at once. They are the standard reinforcement for infusion and RTM of large parts (wind blades, boats, automotive, aerospace). The stitching causes small resin-rich zones.

## Other forms

* **Chopped strand mat (CSM) and random mats**: short fibres in random directions. Isotropic in plane but low stiffness and strength (low fibre fraction). Used in low-cost glass parts.
* **Short-fibre compounds** (SMC, BMC, injection-moulding granules): fibres of 0.1–50 mm in resin, for compression or injection moulding of complex, high-volume parts. Properties depend on the flow during moulding.
* **Braids and 3D textiles**: tubular braids for tubes and shafts; 3D woven preforms with through-thickness fibres for delamination resistance.
* **Tow-placement materials**: slit tape or towpreg for automated fibre placement (AFP) and filament winding.

## Prepreg or dry fibre

| | Prepreg | Dry fibre + liquid resin |
|---|---|---|
| Resin content | controlled by the supplier (typically 33–42 % by weight) | set by the process; depends on compaction and flow |
| Fibre volume fraction | high and repeatable (55–65 %) | 35–60 %, depending on the process |
| Storage | frozen at −18 °C, limited **out-time** at room temperature (days to weeks) | fibre unlimited, resin has a shelf life |
| Tack and drape | tacky, plies stay where placed | dry plies can move; binders help |
| Cure | oven or autoclave, usually 120–180 °C | room temperature or heated |
| Cost | higher material cost | lower material cost; more process development |
| Processes | hand lay-up + vacuum bag + oven or autoclave, AFP | wet lay-up, infusion, RTM, filament winding, pultrusion |

**Out-time** is the total time a prepreg spends above freezer temperature. Track it on the roll: an expired prepreg flows less, gives more voids and may not reach the full $T_g$.

## Ply thickness

The cured ply thickness follows from the fibre areal weight $FAW$, the fibre density $\rho_f$ and the fibre volume fraction:

$$t_{ply} = \frac{FAW}{\rho_f\,V_f}$$

For example, a 200 g/m² carbon fabric ($\rho_f$ = 1.78 g/cm³) at $V_f$ = 0.55 gives $t = 200/(1780 \cdot 0.55)$ m ≈ 0.20 mm. The *Ply calculator* page does this and more.

## Further reading

* Long, A. C. (ed.) (2005). *Design and Manufacture of Textile Composites*. Woodhead Publishing.
* Campbell, F. C. (2004). *Manufacturing Processes for Advanced Composites*. Elsevier.
