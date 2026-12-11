<!-- cat: Structures -->
# Shell: curved surfaces and imported meshes (finite elements, WIP)

The *Shell* page computes the **stiffness, deflection, ply stresses and first-ply SF** of a laminated surface of any shape: a flat panel, a cylinder or cylindrical panel, a cone, a doubly curved panel, or a **surface mesh** from CAD or a mesher. It is a linear static finite-element analysis.

## Geometry

**Parametric shapes** (x always along the length):

| Shape | Inputs | Edges for supports |
|---|---|---|
| Flat panel | length × width | x = 0, x = L, y = 0, y = W |
| Cylinder / cylindrical panel | length, radius R, arc angle (360° = closed tube); axis = x, θ = 0 at the top (+z) | ends x = 0, x = L; sides θ = ±arc/2 |
| Cone / conical panel | as the cylinder, radius R at x = 0 and the end radius at x = L | as the cylinder |
| Doubly curved panel | plan length × width, radius R along x and Ry across (0 = straight; opposite signs = saddle); apex at the centre | as the flat panel |

The element size sets the mesh; the number of elements along each edge is rounded up to an even number (a closed tube to a multiple of 4), so there are nodes on the centre lines.

**Imported meshes:** a surface mesh of the **mid-surface** of the laminate:

* **STL** (ASCII or binary), **OBJ**, **Abaqus / CalculiX .inp** (shell or membrane elements S3, S4, S4R, STRI3, M3D…; second-order elements use their corner nodes), **Gmsh .msh** (ASCII 2.2 and 4.x).
* Coincident nodes are merged, polygons with more than 4 corners are split into triangles, and all element normals are made to agree with their neighbours. *Flip normals* turns the whole surface over.
* *Scale* converts the units (1000 for a file in metres). *Subdivide* splits every element into 4 (16, 64): the stress field becomes finer, but the facets stay in their planes, so a coarse curved surface does not get smoother.
* STL files exported from CAD are tessellations for display: often long, thin triangles fanned across a face. These give poor results (a warning appears when more than 5 % of the elements have an aspect ratio above 10). Remesh the surface evenly first, e.g. in Gmsh or FreeCAD, and export .msh, .inp or .obj.

## Section: sandwich panel or solid laminate

* **Sandwich panel** (default): pick a panel from the *Sandwich panels* page. Its stack is the top face (outer surface first), the core, and the bottom face, exactly as there. The core is a layer with negligible in-plane stiffness and its transverse shear moduli $G_L$, $G_W$; with *ribbon = y* the core is turned by 90°, so L runs across.
* **Solid laminate**: any laminate of the *Laminate builder*. A laminate that contains a core layer is treated the same way as a sandwich.

The sandwich behaves as one shell: the faces carry the membrane and bending loads, the core the transverse shear (see *Transverse shear stiffness* below). Local sandwich failure modes (face wrinkling, intra-cell dimpling, core crushing under a load pad or a support) are **not** in this analysis: check them on the *Sandwich panels* page with the face loads found here.

### Core shear check

The transverse shear stress in the core, $\tau = Q\,g(z)/D$ (nearly constant through the core, $\approx Q/d$), is split along the ribbon (L) and across it (W) and checked against the core shear strengths:

$$SF_{core} = \left[\left(\frac{\tau_L}{F_{sL}}\right)^2 + \left(\frac{\tau_W}{F_{sW}}\right)^2\right]^{-1/2}$$

The *Core shear SF* tile shows the lowest value, the quantity *Core shear SF* shows it on the surface, and on the *Safety factor* view the core appears as a ply on the slider. A point load or a small pad gives a local peak in Q under the load, so use the real pad size.

## Ply directions and sides

* **Ply 1**, the top ply of the laminate (CLT, z up), lies on the side the **element normal** points to: outward on the cylinder and cone, up (+z) on the flat and doubly curved panels.
* The **0° direction** of the plies is a reference direction projected onto each element: *along the surface length* (parametric shapes: the x direction of the shape, i.e. along the generator of a cylinder or cone), or a global axis X, Y or Z. Where the reference is (nearly) normal to an element, that element's first edge is used instead, with a warning.
* Tick **Normals & 0° directions** to draw both on the surface (blue: normal, ply 1 side; magenta: 0°).

This is a single laminate everywhere; for real draped plies the fibre angles change over a doubly curved surface, which is not modelled.

## Element

Flat-facet shell elements with 6 degrees of freedom per node (3 translations, 3 rotations):

* **Membrane and bending** with the full laminate stiffness $\begin{bmatrix}A & B\\ B & D\end{bmatrix}$, so unsymmetric laminates couple stretching and bending. Strains $\boldsymbol\varepsilon = \boldsymbol\varepsilon^0 + z\boldsymbol\kappa$ with $\kappa_x = \partial\beta_x/\partial x$, $\kappa_y = \partial\beta_y/\partial y$, $\kappa_{xy} = \partial\beta_x/\partial y + \partial\beta_y/\partial x$ ($\beta$ = rotations of the normal).
* **Transverse shear** (first-order shear deformation, Reissner–Mindlin): $\gamma_{xz} = \partial w/\partial x + \beta_x$, $\gamma_{yz} = \partial w/\partial y + \beta_y$, with $\mathbf Q = \mathbf H\boldsymbol\gamma$. This is essential for sandwich panels, whose core shear adds much of the deflection.
* **MITC** assumed shear strains (MITC4 for quads, MITC3 for triangles; Bathe & Dvorkin, Lee & Bathe) sample the shear along the element edges, so thin shells do not **lock** (become far too stiff).
* A small artificial **drilling** stiffness (rotation about the normal, 10⁻⁴ of the bending terms) keeps flat regions solvable; it has no effect on the results.
* Each element is flat; a curved surface is approximated by many facets. Use enough elements across a curve (at least ~10–15° per element on a cylinder).

### Transverse shear stiffness of the laminate

The shear stiffness $\mathbf H$ follows the real shear-stress distribution through the thickness (energy-equivalent shear correction, Whitney). Per direction (x: $\bar Q_{11}$ and $G_{xz}$; y: $\bar Q_{22}$ and $G_{yz}$ of each ply):

$$g(z) = \int_{-h/2}^{z} \bar Q(\zeta)\,(\zeta - z_n)\,d\zeta, \qquad D = \int \bar Q\,(z-z_n)^2\,dz, \qquad H = \frac{D^2}{\displaystyle\int \frac{g^2}{G}\,dz}$$

with $z_n$ the neutral axis. For a solid homogeneous plate this gives the familiar $\tfrac56 G h$; for a sandwich with thin faces it gives $G_c d^2/c$ ($d$ = distance between the face centroids, $c$ = core thickness). The plain $\tfrac56\sum G_i t_i$ would make a sandwich several times too stiff in shear. The **transverse shear stress** in each ply (and the core) is $\tau(z) = Q\,g(z)/D$, reported as the largest value in the ply.

## Supports and loads

* **Supports** on the edges of the shape, and on up to two regions of nodes selected by coordinate (e.g. *X between 0 and 0* = all nodes at X = 0). *Clamped* holds all 6 DOF; *Pinned* the 3 translations (a hinge line); *Fix ux / uy / uz only* is a roller. The structure must be held against every rigid-body motion, otherwise an error appears.
* **Pressure** $p$ acts along the element normals (+ = in the direction of the normal, i.e. internal pressure for the closed tube).
* **Force** $(F_x, F_y, F_z)$ at the centre of the surface or at the node nearest to a point, shared by all nodes within the **load pad radius** in proportion to their area (0 = a single node). A point load on a single node gives a local stress peak that grows as the mesh is refined: use a pad of the real loading size.
* **ΔT**: a uniform temperature change, with the thermal residual stresses treated as a pre-stress in the SF (as on the other pages).

## Results

* **Deflection at the load** (the pad's mean displacement along F) and **stiffness** $k = |F|/\delta$ (without the ΔT part), **max |u|**, **min first-ply SF** of the faces with the governing ply and mode, the **core shear SF** and **max core shear stress** (sandwich), mass and area.
* The **3D view** shows any quantity on the (deformed) surface: SF, core shear SF, deflection (|u|, along the normal, ux, uy, uz), strains εx, εy, γxy in the laminate axes, ply stresses σ1, σ2, τ12, transverse shear stress τ and force |Q|. Supported nodes are grey dots, the force a yellow arrow. The deformed shape is enlarged so that the largest displacement is 8 % of the model size (or drawn true to scale when it is larger).
* The **unfolded 2D view** (parametric shapes) lays the surface flat: x along the length, y or θ across.
* The **ply slider** steps through the plies for SF, strain and stress (the core too for τ); its top position *All* shows the governing value. Stresses and strains are evaluated at the **element centres**, at mid-ply.

## Accuracy and checks

The solver is checked in the test suite against closed-form results:

| Case | Reference | Error |
|---|---|---|
| Simply supported square plate, uniform pressure (16 × 16 quads) | Navier, $w = 0.00406\,qa^4/D$ | < 0.5 % |
| Cantilever strip, tip load (bending + shear) | $PL^3/3EI + PL/(\kappa GA)$ | < 0.1 % |
| Very thin cantilever (L/t = 600, no locking) | $PL^3/3EI$ | < 0.1 % |
| Open cylinder, internal pressure | $w = pR^2 a_{22}$ | < 0.2 % |
| Sandwich beam, 3-point bending | $PL^3/48D + PL/4S$ | < 1 % |
| Sandwich core shear stress and SF (ribbon along / across) | $\tau = V/(b\,d)$, $F_{sL}/\tau$, $F_{sW}/\tau$ | < 1 % |
| Unsymmetric [0/90] laminate, ΔT | CLT curvature and residual stresses | exact |

![Left: quads converge much faster than triangles; about 8 quads per half-wave of the deflected shape give an error below 1 %](wiki/6-08-convergence.svg)
<p class="cap">Left: quads converge much faster than triangles; about 8 quads per half-wave of the deflected shape give an error below 1 %. Right: curved surfaces are approximated by flat facets, which makes them slightly too stiff; keep the arc per element below about 10° for errors under 0.5 %.</p>

**Limits:** linear elastic and small deflection (no large-deflection stiffening, no buckling or post-buckling here; use the Plate and Tube pages for buckling), no face wrinkling, dimpling or core crushing under the load pad (see the Sandwich panels page and the perimeter-shear and insert checks), no contact, no draping. Meshes are limited to 60 000 elements; a few thousand elements solve in about a second.

## Further reading

* Bathe, K.-J., Dvorkin, E. N. (1985). A four-node plate bending element based on Mindlin/Reissner plate theory and a mixed interpolation. *International Journal for Numerical Methods in Engineering*, 21, 367–383.
* Lee, P.-S., Bathe, K.-J. (2004). Development of MITC isotropic triangular shell finite elements. *Computers & Structures*, 82, 945–962.
* Whitney, J. M. (1973). Shear correction factors for orthotropic laminates under static load. *Journal of Applied Mechanics*, 40, 302–304.
* Reddy, J. N. (2004). *Mechanics of Laminated Composite Plates and Shells*, 2nd ed. CRC Press.
