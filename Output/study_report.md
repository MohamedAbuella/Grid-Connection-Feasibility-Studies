# Grid Connection Feasibility Screening - 45 MW Solar + 20 MW BESS @ 33 kV
*Illustrative data - open-source workflow (pandapower, IEC 60909) as a substitute for PowerFactory/IPSA.*

## 1. Question
Can the project connect to Exampleton Primary (2 x 60 MVA 132/33 kV) via 2 x 8 km 630 mm2 Al cables
without breaching voltage, thermal or fault-level limits?

## 2. Summary of findings
| Study | Result |
|---|---|
| Voltage (+/-6 %) | PASS in all intact cases; max PoC voltage 1.021 pu, min 0.990 pu |
| Thermal, intact | PASS; max cable 83 %, max trafo 52 % |
| N-1 | 4 case(s) breach limits (see section 4) |
| Firm export capacity (N-1) | **27.3 MW** of 45 MW requested |
| Fault level | PASS; worst case 16.5 kA vs 20 kA rating |

## 3. Steady-state power flow (OLTC/AVC enabled)
| scenario                             | q_mode   |   V primary (pu) |   V PoC (pu) |   Cable load (%) |   Trafo load (%) |   GSP P (MW) |   GSP Q (MVAr) | ok   |
|:-------------------------------------|:---------|-----------------:|-------------:|-----------------:|-----------------:|-------------:|---------------:|:-----|
| S1 Max gen / min demand (summer)     | unity    |            0.999 |        1.007 |           78.216 |           28.936 |      -34.555 |          2.825 | True |
| S1 Max gen / min demand (summer)     | inject   |            1.000 |        1.014 |           82.466 |           30.879 |      -34.515 |        -11.730 | True |
| S1 Max gen / min demand (summer)     | absorb   |            0.998 |        1.000 |           82.877 |           32.429 |      -34.506 |         17.991 | True |
| S2 Max gen / max demand              | unity    |            1.007 |        1.014 |           77.629 |            7.418 |       -4.596 |          7.623 | True |
| S2 Max gen / max demand              | inject   |            1.008 |        1.021 |           81.904 |            7.138 |       -4.562 |         -7.108 | True |
| S2 Max gen / max demand              | absorb   |            0.991 |        0.993 |           83.444 |           19.569 |       -4.532 |         23.041 | True |
| S3 No gen / max demand (winter peak) | unity    |            1.005 |        1.005 |            2.214 |           34.178 |       40.116 |          8.533 | True |
| S4 BESS charging / max demand        | unity    |            1.003 |        1.000 |           35.058 |           51.006 |       60.251 |         10.777 | True |
| S4 BESS charging / max demand        | inject   |            0.996 |        0.990 |           37.190 |           52.315 |       60.265 |         17.583 | True |
| S4 BESS charging / max demand        | absorb   |            1.010 |        1.009 |           37.245 |           50.330 |       60.256 |          4.101 | True |

`q_mode`: unity = PF 1.0, inject = 0.95 lagging (exporting Q), absorb = 0.95 leading (absorbing Q).
Voltage rise at the PoC is modest (max 1.021 pu), so voltage is not the binding constraint. Note the trade-off: absorbing or injecting Q
raises cable current (thermal loading is highest at PF 0.95), so Q mode should be agreed with the DNO rather than assumed.

## 4. N-1 contingency (circuit C1/C2, transformer T1/T2)
| outage   | scenario                         |   V primary (pu) |   V PoC (pu) |   Cable load (%) |   Trafo load (%) |   GSP P (MW) |   GSP Q (MVAr) | ok    |
|:---------|:---------------------------------|-----------------:|-------------:|-----------------:|-----------------:|-------------:|---------------:|:------|
| C1       | S1 Max gen / min demand (summer) |            0.996 |        1.000 |          165.713 |           32.736 |      -34.118 |         19.472 | False |
| C1       | S4 BESS charging / max demand    |            1.002 |        0.995 |           70.320 |           51.188 |       60.322 |         11.588 | True  |
| C2       | S1 Max gen / min demand (summer) |            0.996 |        1.000 |          165.713 |           32.736 |      -34.118 |         19.472 | False |
| C2       | S4 BESS charging / max demand    |            1.002 |        0.995 |           70.320 |           51.188 |       60.322 |         11.588 | True  |
| T1       | S1 Max gen / min demand (summer) |            0.994 |        0.997 |           83.160 |           66.032 |      -34.484 |         19.508 | True  |
| T1       | S4 BESS charging / max demand    |            1.003 |        1.000 |           35.063 |          103.438 |       60.342 |         14.511 | False |
| T2       | S1 Max gen / min demand (summer) |            0.994 |        0.997 |           83.160 |           66.032 |      -34.484 |         19.508 | True  |
| T2       | S4 BESS charging / max demand    |            1.003 |        1.000 |           35.063 |          103.438 |       60.342 |         14.511 | False |

## 5. Firm vs non-firm capacity
Maximum export keeping all limits satisfied after the outage (summer minimum demand, PF 0.95 leading, the thermally conservative case):

- Outage of C1: **27.3 MW**
- Outage of T1: **45.0 MW**

Therefore firm capacity is **27.3 MW**. The remaining 17.7 MW can be offered as a
**non-firm / flexible connection** using an Active Network Management (ANM) scheme that runs back the project on circuit outage,
versus reinforcement (third circuit or higher-rated cable) for full firm access.

## 6. Fault level (IEC 60909, maximum case, inverter contribution 1.1 x In)
| Bus              |   Ik'' before (kA) |   Ik'' after (kA) |   Rating (kA) |   Increase (kA) |   Headroom (%) |
|:-----------------|-------------------:|------------------:|--------------:|----------------:|---------------:|
| Primary 33kV     |              15.62 |             16.53 |         20.00 |            0.91 |          17.35 |
| Project PoC 33kV |              11.92 |             12.83 |         20.00 |            0.91 |          35.84 |

Inverter-based plant contributes little fault current, so the increase is small. Existing switchgear rating (20 kA) is assumed.

## 7. Recommendation (draft)
1. Connection at 33 kV is technically feasible subject to the items below.
2. Offer firm access up to 27.3 MW; remainder non-firm via ANM or reinforce cables (cost/benefit to be assessed).
3. Voltage is not binding; agree Q mode (unity vs PF 0.95 capability) with the DNO, as reactive flow increases cable loading. Confirm capability against G99 requirements.
4. Confirm fault level contribution with manufacturer data; check equipment duty, protection grading and earthing.
5. Next steps: dynamic/RMS studies (LVRT, fault ride-through), harmonics and flicker (P28/P29/G5/5), loss assessment, cost estimate.

## 8. Assumptions and limitations
Simplified single-snapshot study: no full demand profile, no upstream 132 kV constraints, plant transformer and collector network lumped,
no zero-sequence/earth faults, no dynamic modelling. All values illustrative.
