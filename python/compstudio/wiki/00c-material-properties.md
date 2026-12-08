<!-- cat: Start here -->
# Material properties

This page explains every field in the **Material library**: what it means, its unit, where the app uses it and where to get the value. The built-in materials have typical handbook values. Duplicate them and enter supplier datasheet or coupon test values before you rely on a result.

**Axes.** Ply properties are given in the ply's own axes:

* **1** is the fibre direction. For a fabric it is the warp direction.
* **2** is transverse to the fibres, in the plane of the ply. For a fabric it is the weft direction.
* **3** is through the thickness.

A ply at angle θ in a laminate is rotated from these axes into the laminate x–y axes (see *Classical laminate theory*).

**Strength signs.** All strengths are entered as **positive magnitudes**, compression strengths included. The failure criteria apply the sign themselves.

## Plies (lamina)

A ply is one cured layer of fibre and resin, either unidirectional (UD) tape or a woven fabric.

### Identification

| Field | Meaning |
|---|---|
| **Name** | Free text shown in all dropdowns. Include the fibre, resin and areal weight, e.g. "T700 / epoxy UD (150 gsm)". |
| **Kind (ud/fabric)** | `ud` for unidirectional tape, `fabric` for woven or non-crimp fabric. This is a label only: the solvers treat every ply as an orthotropic layer, so a fabric must have its own E2, Yt and Yc values (close to E1, Xt and Xc for a balanced weave). |
| **Source** | Where the values come from (datasheet and revision, test report, handbook). It is not used in any calculation, but fill it in so the data can be traced. |

### Elastic properties

| Field | Unit | Meaning | Used in |
|---|---|---|---|
| **E1** | MPa | Young's modulus along the fibres. It is dominated by the fibre: roughly $E_{1f}V_f$. | The Q matrix and therefore the A, B and D matrices, which drive every laminate, plate, beam, sandwich and tube result. |
| **E2** | MPa | Young's modulus transverse to the fibres. For UD it is dominated by the matrix (about 6–12 GPa for carbon/epoxy). For a balanced fabric it is close to E1. | Q matrix. |
| **G12** | MPa | In-plane shear modulus. It is dominated by the matrix (about 4–6 GPa for carbon/epoxy) and governs the ±45° stiffness of the laminate. | Q matrix. |
| **ν12** | – | Major Poisson's ratio: the contraction in direction 2 when the ply is stretched in direction 1, $\nu_{12} = -\varepsilon_2/\varepsilon_1$. Typical values are 0.25–0.35 for UD and 0.03–0.10 for fabric. The minor ratio follows from symmetry: $\nu_{21} = \nu_{12}E_2/E_1$. | Q matrix. |
| **G13** | MPa | Transverse shear modulus in the 1–3 plane. For UD it is about equal to G12. If left empty, the app uses G12. | The transverse shear stiffness H of the laminate (first-order shear deformation in the plate and beam tools). |
| **G23** | MPa | Transverse shear modulus in the 2–3 plane. For UD it is lower than G12, roughly $E_2/(2(1+\nu_{23}))$. If left empty, the app uses min(E2/3, G12). | Transverse shear stiffness H. |

The in-plane stiffness of a ply follows from these four constants:

$$Q_{11} = \frac{E_1}{1-\nu_{12}\nu_{21}},\quad Q_{22} = \frac{E_2}{1-\nu_{12}\nu_{21}},\quad Q_{12} = \nu_{12}Q_{22},\quad Q_{66} = G_{12}$$

### Thickness, density and fibre content

| Field | Unit | Meaning | Used in |
|---|---|---|---|
| **t ply** | mm | Cured ply thickness. It sets the z positions in the laminate, so it affects B and D strongly ($D \propto t^3$). Use the cured per-ply thickness, not the thickness of the uncured prepreg. You can override it per ply in the laminate builder. | Every laminate calculation, mass. |
| **ρ** | g/cm³ | Density of the cured ply. | Areal mass (kg/m²), laminate and panel mass, plate natural frequencies, the SES panel mass and the optimiser. |
| **FAW** | g/m² | Fibre areal weight: the mass of dry fibre per square metre of one ply. | Information only. The Ply calculator uses FAW to compute t from $t = \text{FAW}/(1000\,\rho_f V_f)$. |
| **Vf** | – | Fibre volume fraction, as a fraction (0.58, not 58). Stiffness and strength values only apply at the Vf they were measured at. | Information only. Use the Ply calculator or Micromechanics to see how Vf changes the other values. |

### Strengths

| Field | Unit | Meaning | Used in |
|---|---|---|---|
| **Xt** | MPa | Tensile strength along the fibres (fibre failure in tension). | All failure criteria. |
| **Xc** | MPa | Compressive strength along the fibres (fibre kinking or microbuckling). It is typically 50–70 % of Xt for carbon and depends strongly on the resin and on fibre waviness. | All failure criteria. |
| **Yt** | MPa | Tensile strength transverse to the fibres (matrix cracking). It is low for UD (about 40–80 MPa), so it often gives first-ply failure in 90° plies. | All failure criteria. |
| **Yc** | MPa | Compressive strength transverse to the fibres (matrix shear fracture on an inclined plane). | All failure criteria. |
| **S12** | MPa | In-plane shear strength. | All failure criteria. If τ punch is empty, it also gives the punch shear estimate 1.3·S12. |
| **S23** | MPa | Transverse (2–3 plane) shear strength. If left empty, the app uses $0.378\,Y_c$, which follows from a fracture-plane angle of about 53° under transverse compression. | The matrix-compression mode of the Hashin criterion. |
| **ILSS** | MPa | Interlaminar shear strength, from the short-beam shear test (ASTM D2344). | Information only. No solver uses it yet. Compare it with the interlaminar shear stresses in thick laminates by hand. |
| **τ punch** (Sps) | MPa | Punch (perimeter) shear strength of the ply through its thickness, from a perimeter shear test. If left empty, the app uses 1.3·S12. | Perimeter shear strength of SES panels ($P = \pi D \sum \tau_{ps} t$), insert pull-out, the perimeter shear test theory and the optimiser. |

Use the strength level that fits the purpose: mean values to compare with tests, and B-basis values (or knocked-down values) for design. Strengths drop with temperature and moisture (hot/wet), mostly the matrix-dominated values Yt, Yc, S12 and S23.

### Thermal expansion and moisture swelling

| Field | Unit | Meaning | Used in |
|---|---|---|---|
| **α1** | 1/K | Coefficient of thermal expansion along the fibres. For carbon it is near zero or slightly negative (−0.1 to −0.5 × 10⁻⁶). | Thermal resultants, residual stresses and warping of unsymmetric laminates under ΔT. |
| **α2** | 1/K | Coefficient of thermal expansion transverse to the fibres. It is dominated by the resin (about 25–35 × 10⁻⁶ for carbon/epoxy UD). | As α1. |
| **β1** | 1/%M | Moisture swelling coefficient along the fibres: strain per 1 % absorbed moisture by weight. It is about 0 for carbon UD. | Moisture resultants under ΔM. |
| **β2** | 1/%M | Moisture swelling coefficient transverse to the fibres. It is typically 0.2–0.6 %/%, which is entered as 0.002–0.006. | As β1. |

The free strain of a ply is $\varepsilon_1 = \alpha_1\Delta T + \beta_1\Delta M$ and $\varepsilon_2 = \alpha_2\Delta T + \beta_2\Delta M$; see *Hygrothermal effects*. Leave α and β at 0 if you don't analyse temperature or moisture.

## Cores

Cores are the honeycomb, foam or balsa between the faces of a sandwich. The core axes are:

* **L** (ribbon) direction of a honeycomb, the stronger and stiffer shear direction;
* **W** direction, perpendicular to L in the plane of the panel;
* **T** (through the thickness).

For foams, L and W have the same values.

| Field | Unit | Meaning | Used in |
|---|---|---|---|
| **Name**, **Source** | – | As for plies. Name the material, cell size and density. | – |
| **Type** | – | `honeycomb`, `foam` or `balsa`. For a **honeycomb**, the in-plane stiffness is set to almost zero and dimpling is checked. **Foam** and **balsa** cores are treated as isotropic in the plane with $E = E_c$ and $G = E_c/2.6$. | Laminate stiffness of the core layer, dimpling, the 3D cell drawing. |
| **ρ** | kg/m³ | Core density. Note the unit: kg/m³, while plies use g/cm³. | Sandwich areal mass. |
| **Ec** (through-thickness) | MPa | Compression modulus through the thickness (T direction). Use the stabilised value, i.e. measured with the faces bonded on. Honeycomb datasheets often don't list it, and the PAMG-XR1 5056 seed cores contain an estimate, so replace it with a supplier or test value. | Face wrinkling $\sigma_{wr} = Q\,(E_f E_c G_c)^{1/3}$, core compression in the perimeter shear stiffness. |
| **G_L** (ribbon) | MPa | Transverse shear modulus in the L–T plane. | Sandwich shear stiffness S (shear deflection of beams and panels), wrinkling, shear crimping. |
| **G_W** | MPa | Transverse shear modulus in the W–T plane. For honeycomb it is typically about half of G_L. | As G_L, for the W direction. |
| **Fc crush** | MPa | Compressive strength through the thickness. It is datasheet "stabilised" (faces bonded) or "bare" compression. The PAMG-XR1 seed cores use the bare value, which is lower and conservative. | Local indentation and core crushing under a load pad (3-point bend checks). |
| **Fs L** | MPa | Shear strength in the L–T plane. | Core shear failure of sandwich beams and panels, insert pull-out (the lower of Fs L and Fs W is used). |
| **Fs W** | MPa | Shear strength in the W–T plane. | As Fs L, for the W direction. |
| **Cell size** | mm | Honeycomb cell size, measured across the flats of the hexagon. Leave it empty for foam. | Intracell dimpling $\sigma_{dimp} = \frac{2E_f}{1-\nu^2}\left(\frac{t_f}{s}\right)^2$ and the 3D drawing. |

The **ribbon direction** of a sandwich, which is set per sandwich, decides whether G_L and Fs L act along x or y.

Datasheet core strengths are usually given as typical and minimum values. For design, use the minimum, and check that the values were measured at the same core thickness: shear strength and shear modulus fall as the core gets thicker.

## Fibres

Fibre properties are only used on the **Micromechanics** page to estimate UD ply properties. Carbon and aramid fibres are strongly anisotropic, so their transverse values are much lower than the axial ones.

| Field | Unit | Meaning |
|---|---|---|
| **E1f** | MPa | Axial modulus of the fibre (about 230 GPa for standard modulus carbon, 73 GPa for E-glass). |
| **E2f** | MPa | Transverse modulus of the fibre (about 15 GPa for carbon; equal to E1f for glass, which is isotropic). |
| **G12f** | MPa | Axial shear modulus of the fibre. |
| **ν12f** | – | Axial Poisson's ratio of the fibre. |
| **G23f** | MPa | Transverse shear modulus of the fibre. It is used for G23 of the ply and, in the cylinder (CCA) model, for E2. |
| **α1f**, **α2f** | 1/K | Axial and transverse thermal expansion of the fibre. |
| **ρf** | g/cm³ | Fibre density. It is used for the ply density and in the Ply calculator to convert FAW into thickness. |
| **Xtf** | MPa | Tensile strength of the fibre. The ply estimate is $X_t \approx X_{tf}\,(V_f + V_m E_m/E_{1f})$. Real UD plies reach only about 70–85 % of this because of fibre misalignment and defects. |

## Resins (matrix)

Resin properties are also only used on the Micromechanics page. The resin is treated as isotropic, with shear modulus $G_m = E_m/(2(1+\nu_m))$.

| Field | Unit | Meaning |
|---|---|---|
| **Em** | MPa | Young's modulus of the cured neat resin (about 3–4.5 GPa for epoxy). |
| **νm** | – | Poisson's ratio of the resin (about 0.35). |
| **αm** | 1/K | Thermal expansion of the resin (about 50–65 × 10⁻⁶). |
| **ρm** | g/cm³ | Resin density. |
| **Xt m** | MPa | Tensile strength of the neat resin. The app estimates the ply's $Y_t \approx 0.6\,X_{t,m}$. |
| **Xc m** | MPa | Compressive strength of the resin. The app estimates the ply's $Y_c \approx 1.6\,X_{c,m}$. |
| **S m** | MPa | Shear strength of the resin. The app uses it for the ply's S12 and ILSS, and 0.8·S m for S23. |
| **βm** | 1/%M | Moisture swelling of the resin. The app estimates the ply's $\beta_2 \approx (1+\nu_m)\,\beta_m V_m$ and sets β1 = 0. |

The strengths estimated from fibre and resin are rough. Use them for trade studies only and replace them with coupon data; see *Micromechanics*.

## Where to get the values

1. **Prepreg and core datasheets.** Check the test standard, the Vf and the cure cycle of the datasheet, and whether the values are typical, mean or minimum.
2. **Coupon tests** on your own laminates (tension ASTM D3039, compression D6641, in-plane shear D3518, short-beam shear D2344, perimeter shear as in the SES rules). Use *Correlation with theory* on the *Test data* page to compare panel tests with theory.
3. **Handbooks** (CMH-17, Daniel & Ishai, Tsai) for first estimates.

When you edit a value in the library, every laminate, sandwich and FS zone that uses the material is recalculated.

## Further reading

* CMH-17 (2012). *Composite Materials Handbook*, Vol. 3: Polymer Matrix Composites — Materials Usage, Design and Analysis (CMH-17-3G). SAE International.
* Daniel, I. M., Ishai, O. (2006). *Engineering Mechanics of Composite Materials*, 2nd ed. Oxford University Press.
* ASTM D3039 (tension), D6641 (compression), D3518 (in-plane shear), D2344 (short-beam shear), C365 (core flatwise compression).
* ASTM C273 — Standard Test Method for Shear Properties of Sandwich Core Materials.
