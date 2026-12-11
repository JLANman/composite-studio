<!-- cat: FRP basics -->
# Sandwich construction

A sandwich panel has two thin, stiff **faces** (skins) bonded to a thick, light **core**. It works like an I-beam: the faces are the flanges and carry the bending moment as tension and compression; the core is the web and carries the shear force and keeps the faces apart. The core also supports the faces against local buckling.

## Why sandwich panels are so stiff

Bending stiffness grows with the square of the distance between the faces. Splitting a solid laminate of thickness $t$ into two faces of $t/2$ and separating them with a light core:

| | Solid laminate | Sandwich, core $t$ | Sandwich, core $3t$ |
|---|---|---|---|
| Total thickness | $t$ | $2t$ | $4t$ |
| Bending stiffness | 1 | 7 | 37 |
| Bending strength (face stress limit) | 1 | 3.5 | 9.25 |
| Mass (light honeycomb core) | 1 | ≈ 1.03 | ≈ 1.06 |

Relative values for the same face material: stiffness $\propto (h^3 - c^3)$, strength $\propto (h^3 - c^3)/h$ with total thickness $h$ and core thickness $c$. The mass increase depends on the core density and the adhesive.

The price is a more complex structure: more failure modes, care with load introduction, edges and moisture, and shear deflection that is no longer negligible (see *Sandwich beam*).

## Core materials

| Core | Density (kg/m³) | Shear modulus (MPa) | Shear strength (MPa) | Notes |
|---|---|---|---|---|
| Aluminium honeycomb | 30–130 | L: 200–900, W: 90–400 | L: 0.9–5, W: 0.5–3 | highest stiffness and strength per weight; conductive (galvanic risk with carbon); crushes plastically (energy absorption) |
| Aramid paper honeycomb | 30–130 | L: 25–110, W: 15–60 | L: 0.7–3.5, W: 0.4–2 | tough, insulating, good fatigue; absorbs moisture |
| PMI foam | 30–200 | 15–150 | 0.4–5 | fine closed cells, high temperature resistance (up to 180 °C cure); machinable |
| PVC foam (cross-linked) | 40–250 | 12–100 | 0.35–4 | marine and wind; good for infusion |
| PET foam | 60–250 | 10–60 | 0.5–2 | recyclable, thermoformable, cheaper |
| End-grain balsa | 100–250 | 100–300 | 1.5–4 | high properties for its cost; absorbs resin and moisture |

Typical ranges from supplier data. Honeycomb properties depend on the direction: **L** (ribbon direction, along the continuous foil or paper strips) is about twice as stiff and strong in shear as **W** (across). The ribbon direction is part of the core definition in the app and matters for the core shear checks.

Honeycomb needs an adhesive film to bond the faces and gives a slightly dimpled surface; foams can be co-cured or infused with the faces. Closed-cell foams keep water out better than open honeycomb cells; any core needs sealed edges in a wet environment.

## Failure modes of sandwich panels

| Mode | Description |
|---|---|
| **Face failure** | tension or compression failure of a face laminate |
| **Core shear** | the core fails in shear, often near supports where the shear force is largest |
| **Face wrinkling** | short-wave local buckling of a compressed face into or away from the core; set by the face stiffness and the core stiffness |
| **Intracell dimpling** | a compressed face buckles into the cells of a honeycomb; a risk with thin faces and large cells |
| **Shear crimping** | a long-wave instability governed by the core shear stiffness |
| **Indentation / core crushing** | a concentrated load crushes the core under the face (load pads, supports, inserts, impact) |
| **Face–core debonding** | the bond fails; often starting from manufacturing defects, impact or moisture |
| **Global buckling** | the whole panel buckles; the core's shear flexibility lowers the buckling load |

The *Sandwich beam* and *Sandwich panel* pages compute these.

## Load introduction, edges and inserts

Point loads must not be applied directly to a thin face over a soft core. Common solutions:

* **Inserts**: potted or bonded metal or composite bushes that spread the load into both faces and the core (see *Perimeter shear & inserts*).
* **Potting**: filling cells around a fastener with a filled resin so that clamping and bearing loads are carried.
* **Hard points and core ramps**: replacing the core with a solid laminate locally, or ramping it down (typically at 20–45°) so that the faces join into a solid laminate at edges and joints.
* **Edge closeouts**: filling, capping or ramping edges to keep moisture out and to carry edge loads.

## Further reading

* Zenkert, D. (1995). *An Introduction to Sandwich Construction*. EMAS.
* Allen, H. G. (1969). *Analysis and Design of Structural Sandwich Panels*. Pergamon Press.
* Hexcel (2000). *HexWeb Honeycomb Sandwich Design Technology*, publication AGU 075b. Hexcel Composites.
* Bitzer, T. (1997). *Honeycomb Technology*. Chapman & Hall.
