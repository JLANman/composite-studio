<!-- cat: FRP basics -->
# Matrices

The matrix holds the fibres in place and carries every load the fibres cannot: stresses across the fibres, in-plane shear, and all through-thickness (interlaminar) stresses. It supports the fibres against buckling, so it also sets the **compression strength**. It protects the fibres from the environment and from abrasion. Finally, it sets the **temperature limit** of the composite.

## Thermosets and thermoplastics

**Thermosets** start as a liquid (or a tacky solid in prepreg) and **cure** by an irreversible chemical reaction into a cross-linked network. They cannot be melted again. They are easy to impregnate fibres with, because their viscosity before cure is low.

**Thermoplastics** are long-chain polymers that soften when heated and solidify when cooled, with no chemical reaction. They can be re-formed and welded and are usually much tougher. Their melt is very viscous, so impregnation needs high temperature and pressure, and processing temperatures of 300–400 °C for high-performance grades.

| Matrix | Type | Density (g/cm³) | Modulus (GPa) | Tensile strength (MPa) | Strain to failure (%) | Glass transition $T_g$ (°C, dry) | Typical use |
|---|---|---|---|---|---|---|---|
| Polyester | thermoset | 1.1–1.3 | 3–4 | 40–90 | 1.5–3 | 60–100 | boats, low-cost glass parts |
| Vinyl ester | thermoset | 1.1–1.2 | 3–3.5 | 70–85 | 4–6 | 100–150 | chemical resistance, infusion |
| Epoxy | thermoset | 1.15–1.3 | 2.8–4 | 60–90 | 2–6 | 120–220 | most structural composites |
| Bismaleimide (BMI) | thermoset | 1.2–1.3 | 3.5–4.5 | 50–90 | 1.5–3 | 230–300 | hot structure |
| Cyanate ester | thermoset | 1.2 | 3 | 70–90 | 2–4 | 200–290 | space, radomes (low moisture, low dielectric loss) |
| Phenolic | thermoset | 1.2–1.3 | 3–4 | 35–60 | 1–2 | 170–250 | fire, smoke and toxicity requirements (interiors) |
| Polyamide (PA6, PA66) | thermoplastic | 1.13–1.14 | 2–3 (dry) | 60–80 | > 20 | 50–80 (dry) | automotive, injection moulded short fibre |
| PPS | thermoplastic | 1.35 | 3.5–4 | 70–90 | 3–5 | 85–95 | aerospace secondary structure |
| PEEK | thermoplastic | 1.30 | 3.6–4 | 90–100 | > 30 | 143 | aerospace, medical, high toughness |
| PEKK | thermoplastic | 1.27–1.30 | 3.5–4.5 | 90–110 | > 20 | 155–165 | aerospace primary structure |

Typical neat-resin values. Semicrystalline thermoplastics (PA, PPS, PEEK, PEKK) keep useful stiffness above $T_g$ up to near their melting point, unlike thermosets.

## Epoxy in more detail

Epoxy is the default matrix for structural composites. It bonds well to carbon, glass and aramid, shrinks little during cure, has good mechanical properties and absorbs relatively little moisture. Formulations differ mainly in **cure temperature**:

* **Room-temperature systems** (often with a post-cure at 50–80 °C): wet lay-up and infusion. Low $T_g$ unless post-cured.
* **120 °C systems** (often called "250 °F"): many prepregs for sports, automotive and motorsport.
* **180 °C systems** ("350 °F"): aerospace primary structure, highest $T_g$ and best hot/wet properties.

**Toughened epoxies** contain thermoplastic or rubber particles. They improve impact resistance, compression after impact and delamination resistance, at the cost of some hot/wet stiffness.

## Cure

During cure a thermoset passes two important points:

* **Gelation:** the resin stops flowing. After this point it can no longer consolidate the laminate or fill voids, so pressure must be applied before gelation.
* **Vitrification:** the resin turns glassy. The reaction slows down strongly once $T_g$ approaches the cure temperature; a higher-temperature **post-cure** finishes the reaction and raises $T_g$.

A typical prepreg cure cycle: heat at 1–3 °C/min, a dwell for flow and consolidation, the cure dwell (for example 2 h at 120 °C or 180 °C) under 3–7 bar autoclave pressure or vacuum only, then cool slowly. The cure reaction is **exothermic**: thick laminates and large resin volumes can overheat, so heating rates and dwells must be adapted.

Cooling from the cure temperature locks in **residual stresses**, because the fibres and the matrix (and plies at different angles) contract differently. This is why unsymmetric laminates warp and curved parts spring in, and why the app can include thermal residual stresses in the failure analysis (see *Hygrothermal effects*).

## Glass transition and service temperature

Above the **glass transition temperature $T_g$** a polymer changes from glassy to rubbery, and its modulus drops by one to two orders of magnitude. Matrix-dominated properties (compression, shear, transverse and interlaminar strength) collapse. $T_g$ is measured by DMA or DSC; quote the method, because the values differ by 10–20 °C.

Thermosets absorb moisture (about 1–6 % of the resin weight at saturation, depending on the resin), and the absorbed water **lowers $T_g$**, roughly by 10–20 °C per 1 % of absorbed water. A common guideline is that the maximum service temperature should be at least **28 °C (50 °F) below the wet $T_g$**. Design values must cover the worst combination of temperature and moisture ("hot/wet"), which usually governs compression and shear.

## Further reading

* Pascault, J.-P., Sautereau, H., Verdu, J., Williams, R. J. J. (2002). *Thermosetting Polymers*. Marcel Dekker.
* Biron, M. (2018). *Thermoplastics and Thermoplastic Composites*, 3rd ed. William Andrew.
* CMH-17 (Composite Materials Handbook), Vol. 1 (test methods, $T_g$ and environmental conditioning) and Vol. 3 (materials and processes). SAE International.
