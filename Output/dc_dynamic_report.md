# Data Centre Dynamic Stability, Grid Strength & FRT Study - Phase 3 (50 MW)
*Illustrative data - extension to Study 2 (pandapower IEC 60909 + Python RK4 RMS dynamic model).*

## 1. Purpose (Non-Redundant Extension of Study 2)
Study 2 assessed steady-state N-1, firm MW capacity, switching steps, and static fault level.
This study tests what steady-state power flow cannot see: **grid strength (SCR/ESCR for EMT screening)**,
**UPS Fault Ride-Through vs. demand dropout**, **cooling-motor FIDVR / stalling**, and **Active Power Recovery**.

## 2. Headline Comparison
| Option   |   Min ESCR (N-1) | EMT / PSCAD Need                                 | Stall risk (N-1 sensitivity)               | Passes all sensitivity cases   |
|:---------|-----------------:|:-------------------------------------------------|:-------------------------------------------|:-------------------------------|
| Option A |             3.71 | Not triggered by SCR rule (min ESCR 3.71 vs 3.0) | 1/6 cases stall (base case: stalls)        | False                          |
| Option B |             8.71 | Not triggered by SCR rule (min ESCR 8.71 vs 3.0) | 0/6 cases stall (base case: rides through) | True                           |
| Option C |             3.71 | Not triggered by SCR rule (min ESCR 3.71 vs 3.0) | 0/6 cases stall (base case: rides through) | True                           |

## 3. Grid Strength & EMT / PSCAD Screening (IEC 60909 Min Fault Level)
| Option   | Network State   |   Ssc min (MVA) |   SCR (DC only) |   ESCR (incl. nearby IBR) | EMT / PSCAD Trigger   | Pass Threshold   |
|:---------|:----------------|----------------:|----------------:|--------------------------:|:----------------------|:-----------------|
| A        | Intact          |          705.86 |           14.12 |                      6.35 | RMS Screening OK      | True             |
| A        | N-1 (T1 out)    |          411.73 |            8.23 |                      3.71 | RMS Screening OK      | True             |
| B        | Intact          |          860.61 |           17.21 |                     14.40 | RMS Screening OK      | True             |
| B        | N-1 (DT1 out)   |          520.50 |           10.41 |                      8.71 | RMS Screening OK      | True             |
| C        | Intact          |          705.86 |           14.12 |                      6.35 | RMS Screening OK      | True             |
| C        | N-1 (T1 out)    |          411.73 |            8.23 |                      3.71 | RMS Screening OK      | True             |

*Indicative only: SCR/ESCR are generator-converter metrics, applied here to the data centre's grid-following front end. ESCR uses assumed coupling factors (0.94 same primary / 0.15 via 132 kV) to Study 1's plant, not a calculated value.*

## 4. Dynamic Ride-Through & FIDVR Simulation (RK4 time-domain, base assumptions)
| Case                               | Option   | UPS Mode   | Event                 |   Min Post-Fault V (pu) |   V @ +0.46s (pu) |   V @ +1.26s (pu) |   Recovery to 0.90pu (s) |   P Recovery @ 0.5s (%) |   Max Motor Slip (%) | Motor Stalled   | Compliant   |
|:-----------------------------------|:---------|:-----------|:----------------------|------------------------:|------------------:|------------------:|-------------------------:|------------------------:|---------------------:|:----------------|:------------|
| C1: Opt A Intact (Legacy UPS)      | A        | Legacy     | 140 ms fault (Intact) |                    0.90 |              1.01 |              1.01 |                     0.00 |                   25.15 |                33.30 | False           | False       |
| C2: Opt A Intact (FRT UPS)         | A        | FRT        | 140 ms fault (Intact) |                    0.90 |              1.00 |              1.00 |                     0.00 |                   99.85 |                33.50 | False           | True        |
| C3: Opt A Fault+N1 T1 (FRT UPS)    | A        | FRT        | 180 ms fault + N-1    |                    0.81 |              0.82 |              0.81 |                   nan    |                   96.18 |               100.00 | True            | False       |
| C4: Opt B Fault+N1 DT1 (FRT UPS)   | B        | FRT        | 180 ms fault + N-1    |                    0.85 |              0.85 |              0.99 |                     0.61 |                  114.38 |                41.30 | False           | True        |
| C5: Opt C Fault+N1 T1 (FRT + FFCI) | C        | FRT        | 180 ms fault + N-1    |                    0.85 |              0.86 |              0.98 |                     0.52 |                  135.97 |                41.04 | False           | True        |

A blank "Recovery to 0.90pu" means the voltage did not recover within the 2 s window. "Compliant" means the illustrative screening criteria were met; it is not a confirmed Grid Code requirement for demand.

## 5. Sensitivity of the Stall Result (inertia H, retained fault voltage)
| Case   | Option   |   H (s) |   Retained V (pu) |   Min Post-Fault V (pu) |   Max Motor Slip (%) | Motor Stalled   | Compliant   |
|:-------|:---------|--------:|------------------:|------------------------:|---------------------:|:----------------|:------------|
| C3     | A        |    0.16 |              0.14 |                    0.81 |               100.00 | True            | False       |
| C3     | A        |    0.16 |              0.30 |                    0.82 |                36.16 | False           | True        |
| C3     | A        |    0.50 |              0.14 |                    0.85 |                14.79 | False           | True        |
| C3     | A        |    0.50 |              0.30 |                    0.86 |                12.30 | False           | True        |
| C3     | A        |    1.00 |              0.14 |                    0.89 |                 8.04 | False           | True        |
| C3     | A        |    1.00 |              0.30 |                    0.90 |                 6.83 | False           | True        |
| C4     | B        |    0.16 |              0.14 |                    0.85 |                41.30 | False           | True        |
| C4     | B        |    0.16 |              0.30 |                    0.85 |                35.64 | False           | True        |
| C4     | B        |    0.50 |              0.14 |                    0.88 |                14.72 | False           | True        |
| C4     | B        |    0.50 |              0.30 |                    0.89 |                12.09 | False           | True        |
| C4     | B        |    1.00 |              0.14 |                    0.91 |                 8.01 | False           | True        |
| C4     | B        |    1.00 |              0.30 |                    0.92 |                 6.74 | False           | True        |
| C5     | C        |    0.16 |              0.14 |                    0.85 |                41.04 | False           | True        |
| C5     | C        |    0.16 |              0.30 |                    0.86 |                34.78 | False           | True        |
| C5     | C        |    0.50 |              0.14 |                    0.89 |                14.58 | False           | True        |
| C5     | C        |    0.50 |              0.30 |                    0.90 |                11.67 | False           | True        |
| C5     | C        |    1.00 |              0.14 |                    0.93 |                 7.93 | False           | True        |
| C5     | C        |    1.00 |              0.30 |                    0.94 |                 6.54 | False           | True        |

## 6. Model Checks (assurance)
| Check                                                               |   Model value |   Reference |   Difference (%) | Pass   |
|:--------------------------------------------------------------------|--------------:|------------:|-----------------:|:-------|
| Hard-coded pu impedances vs first-principles (worst of 5), %        |         0.003 |       0.000 |            0.003 | True   |
| Option A min fault level at DC33 (MVA): hand Thevenin vs pandapower |       692.007 |     705.860 |           -1.963 | True   |
| Option B min fault level at DC33 (MVA): hand Thevenin vs pandapower |       844.925 |     860.614 |           -1.823 | True   |
| Motor starts in equilibrium: Te(s0) vs load torque (pu)             |         0.833 |       0.833 |            0.000 | True   |

## 7. Key Engineering Conclusions (screening level)
1. **A legacy UPS trip is a system-security risk:** in Case 1 (140 ms fault) it transfers to battery (< 0.80 pu for > 40 ms), dropping 37.5 MW of demand and recovering about 25 % of active power at +500 ms (screening target 90 %). Whether a demand fault ride-through requirement applies must be confirmed with the DNO / NESO; generator clauses such as ECC.6.3.15 do not directly apply to demand.
2. **The cooling-motor stall result depends on assumptions:** Option A stalls in the base case (180 ms fault + T1 outage), but only 1 of 6 sensitivity cases stall; Option B 0 of 6, Option C 0 of 6. Motor inertia and the retained voltage at the fault must be confirmed from vendor and network data before drawing a verdict.
3. **Option differences are real but modest here:** Option B (higher strength at 132 kV) and Option C (20 MVA fast reactive injection) both give a higher post-fault voltage than Option A in the same event.
4. **EMT / PSCAD:** the minimum ESCR is 3.71 (N-1) against the 3.0 rule, so the SCR screen is not triggered. The coupling factors are assumed, and detailed converter / PLL verification in PSCAD is still recommended for the UPS front end.
