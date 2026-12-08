<!-- cat: Formula Student -->
# 34 · Layup optimiser

> **Work in progress.** The optimiser is still being developed; its inputs, search and results may change. Check every result on the SES zones page and with tests.

The optimiser searches for the lightest symmetric sandwich panel that passes one zone at one panel height. Each face is built, from the outer surface to the core, as

**face plies (fixed) · middle plies (searched) · core-side plies (fixed)**

and the other face is its mirror image about the core.

## Set-up

* **Zone · panel · height**: the panel to replace. The zone's requirements and the panel's knock-downs kd are used, exactly as on the SES zones page.
* **Core**: a drop-down with every core of the library, or *All cores*. The core thickness runs from min to max in steps.
* **Materials**: tick the plies (from the material library) the middle plies may use. They do not have to come from an existing laminate.
* **Ply angles**: tick 0°, 90°, +45°, −45° and the ±45° / ±21° / ±30° / ±60° pairs (a pair is one choice of two plies), and type any other single-ply angles (e.g. `15; -15`).
* **Middle plies min / max**: how many choices are stacked between the fixed plies.
* **Face plies / core-side plies**: plies that must sit on the outside (e.g. a +45° twill for impact and handling) or directly against the core (e.g. a 0° twill for bonding). List them from the outside in. Leave both empty to search the whole face.

Every ticked material × angle is one choice. The search tries every **combination** of min…max choices (with repetition), every core and every core thickness. Only the combination is searched, not the order of the middle plies: they are stacked in the order of the choices. For a sandwich face the order barely changes EI, strength or perimeter shear; reorder the plies afterwards in the laminate builder if needed.

The number of candidates is shown before you search (about 3 ms each, at most 30,000). Large searches show a progress bar and can be cancelled.

## Results

Each candidate is evaluated like the zones table (EI, strength, energy if the zone checks it, perimeter shear) and the passing ones are ranked by **areal mass**. Click *Use* to create the face laminate and the sandwich panel and assign them to the zone's panel.

The design-space plot shows the minimum equivalency ratio against mass. Points above the dotted line pass; the lower-left edge of the green cloud is the mass-efficient frontier.

**Tips**

* Start with few materials and angles and a coarse core step, then refine around the best result.
* Include a denser core: designs limited by indentation or core shear often get lighter with a slightly denser, thinner core.
* After optimising, check the panel in the Plate tool (buckling under chassis loads) and confirm it with tests.

## Further reading

* Kassapoglou, C. (2013). *Design and Analysis of Composite Structures: With Applications to Aerospace Structures*, 2nd ed. Wiley.
* Hart-Smith, L. J. (1992). The ten-percent rule for preliminary sizing of fibrous composite structures. SAWE Paper No. 2054.
