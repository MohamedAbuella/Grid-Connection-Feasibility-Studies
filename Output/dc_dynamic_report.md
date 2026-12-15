# Data Centre Dynamic Stability, Grid Strength & FRT Study - Phase 3 (50 MW)
*Illustrative data - extension to Study 2 (pandapower IEC 60909 + Python RK4 RMS dynamic model).*

## 1. Purpose (Non-Redundant Extension of Study 2)
Study 2 assessed steady-state N-1, firm MW capacity, switching steps, and static fault level.
This study tests what steady-state power flow cannot see: **grid strength (SCR/ESCR for EMT screening)**,
**UPS Fault Ride-Through vs. demand dropout**, **cooling-motor FIDVR / stalling**, and **Active Power Recovery**.

## 2. Headline Comparison
| Option   |   Min ESCR (N-1) | EMT / PSCAD Need       | Dynamic FRT & FIDVR Verdict                        | Grid Code Ready   |
|:---------|-----------------:|:-----------------------|:---------------------------------------------------|:------------------|
| Option A |             3.71 | Low/Watch (near 3.0)   | FAIL (Legacy UPS drops 37.5 MW; FRT stalls on N-1) | False             |
| Option B |             8.71 | Not triggered (strong) | PASS (132 kV strength prevents FIDVR)              | True              |
| Option C |             3.71 | Low/Watch (near 3.0)   | PASS (20 MVA FFCI prevents 33 kV FIDVR)            | True              |

## 3. Grid Strength & EMT / PSCAD Screening (IEC 60909 Min Fault Level)
| Option   | Network State   |   Ssc min (MVA) |   SCR (DC only) |   ESCR (incl. nearby IBR) | EMT / PSCAD Trigger   | Pass Threshold   |
|:---------|:----------------|----------------:|----------------:|--------------------------:|:----------------------|:-----------------|
| A        | Intact          |          705.86 |           14.12 |                      6.35 | RMS Screening OK      | True             |
| A        | N-1 (T1 out)    |          411.73 |            8.23 |                      3.71 | RMS Screening OK      | True             |
| B        | Intact          |          860.61 |           17.21 |                     14.40 | RMS Screening OK      | True             |
| B        | N-1 (DT1 out)   |          520.50 |           10.41 |                      8.71 | RMS Screening OK      | True             |
| C        | Intact          |          705.86 |           14.12 |                      6.35 | RMS Screening OK      | True             |
| C        | N-1 (T1 out)    |          411.73 |            8.23 |                      3.71 | RMS Screening OK      | True             |

## 4. Dynamic FRT & FIDVR Simulation Summary (RK4 Time-Domain)
| Case                               | Option   | UPS Mode   | Event                 |   Min Post-Fault V (pu) |   V @ +0.46s (pu) |   V @ +1.26s (pu) |   Recovery to 0.90pu (s) |   P Recovery @ 0.5s (%) |   Max Motor Slip (%) | Motor Stalled   | Compliant   |
|:-----------------------------------|:---------|:-----------|:----------------------|------------------------:|------------------:|------------------:|-------------------------:|------------------------:|---------------------:|:----------------|:------------|
| C1: Opt A Intact (Legacy UPS)      | A        | Legacy     | 140 ms fault (Intact) |                    0.90 |              1.01 |              1.01 |                     0.00 |                   25.15 |                33.30 | False           | False       |
| C2: Opt A Intact (FRT UPS)         | A        | FRT        | 140 ms fault (Intact) |                    0.90 |              1.00 |              1.00 |                     0.00 |                   99.85 |                33.50 | False           | True        |
| C3: Opt A Fault+N1 T1 (FRT UPS)    | A        | FRT        | 180 ms fault + N-1    |                    0.81 |              0.82 |              0.81 |                    10.00 |                   96.18 |               100.00 | True            | False       |
| C4: Opt B Fault+N1 DT1 (FRT UPS)   | B        | FRT        | 180 ms fault + N-1    |                    0.85 |              0.85 |              0.99 |                     0.61 |                  114.38 |                41.30 | False           | True        |
| C5: Opt C Fault+N1 T1 (FRT + FFCI) | C        | FRT        | 180 ms fault + N-1    |                    0.85 |              0.86 |              0.98 |                     0.52 |                  135.97 |                41.04 | False           | True        |

## 5. Key Engineering Conclusions
1. **Legacy UPS protection is a grid-code failure:** Under Case 1 (140 ms fault), a legacy UPS trips to battery (< 0.80 pu for > 40 ms), dropping 37.5 MW of grid demand and recovering only ~25 % active power at +500 ms (vs 90 % required).
2. **FRT-compliant UPS exposes 33 kV FIDVR risk on N-1:** When FRT keeps the 37.5 MW UPS connected alongside 12.5 MW of cooling induction motors, a 180 ms fault clearing `T1` on Option A depresses post-fault voltage below critical motor torque -> **FIDVR / motor stall**.
3. **Both Option B and Option C resolve FIDVR:** Option B (132 kV) provides higher short-circuit strength; Option C achieves the same stability at 33 kV using 20 MVA BESS Fast Fault Current Injection ($K_q = 8.0$).
4. **PSCAD / EMT trigger:** Option A/C N-1 ESCR drops near 3.0 when co-located with Study 1's 65 MW IBR plant, triggering detailed PSCAD EMT converter/PLL verification.
