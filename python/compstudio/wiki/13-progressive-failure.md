<!-- cat: Laminate analysis -->
# 13 · Progressive failure

After first-ply failure the laminate usually still carries load. The app uses the **ply-discount** method along a proportional load path:

1. Find the smallest load factor λ at which any intact ply fails.
2. Degrade that ply. A matrix or shear mode multiplies $E_2$ and $G_{12}$ by the knock-down (default 0.01). A fibre mode multiplies $E_1$, $E_2$ and $G_{12}$ by $10^{-4}$, which effectively removes the ply.
3. Rebuild the ABD and repeat. Plies with matrix damage are still checked for fibre failure.
4. Stop at the first fibre failure (the ultimate load), or when the laminate loses stiffness.

The output is the failure sequence and a load–strain curve with a stiffness drop at each event. The ratio ultimate/first-ply shows how much reserve there is beyond matrix cracking.

**Limitations.** Instantaneous degradation, no damage mechanics, no delamination and no in-situ strength effects. The load path is mechanical only. Use the result for ranking layups, and use tests for final strength.

## Further reading

* Garnich, M. R., Akula, V. M. K. (2009). Review of degradation models for progressive failure analysis of fiber reinforced polymer composites. *Applied Mechanics Reviews*, 62(1), 010801.
* Hinton, M. J., Kaddour, A. S., Soden, P. D. (eds.) (2004). *Failure Criteria in Fibre Reinforced Polymer Composites: The World-Wide Failure Exercise*. Elsevier.
* Kassapoglou, C. (2013). *Design and Analysis of Composite Structures: With Applications to Aerospace Structures*, 2nd ed. Wiley.
