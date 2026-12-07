<!-- cat: Formula Student -->
# 34 · Layup optimiser

The optimiser does an exhaustive search over:

* **face thickness**: a *ply block* laminate (for example woven [0/45/0]) repeated 1…n times on each face (symmetric panel);
* **core material**: any selected cores from the library;
* **core thickness**: from min to max in steps.

Each candidate is evaluated exactly like the zones table (EI, strength, energy and perimeter ratios, with the zone's test knock-downs) and the passing candidates are ranked by **areal mass**. Click *Use* to create the laminate and sandwich definitions and assign them to the zone.

The design-space plot shows the minimum equivalency ratio against mass. Points above the dotted line pass. The lower-left edge of the green cloud is the mass-efficient frontier.

**Tips**

* Make a ply block that represents your manufacturing unit (for example a woven ply + a UD ply).
* Include a denser core: designs limited by indentation or core shear often get lighter with a slightly denser, thinner core.
* After optimising, check the panel in the Plate tool (buckling under chassis loads) and confirm it with tests.
