# Data Centre Connection Feasibility - phased 15 / 30 / 50 MW
*Illustrative data - open-source workflow (pandapower, IEC 60909).*

## 1. Question
Can a data centre of up to 50 MW connect in the North East, and how much of it can be offered **firm** (secure to N-1)?
Existing winter peak at the primary is 35 MW (2 x 60 MVA 132/33 kV). Data-centre PF 0.98 lagging, assessed at existing winter peak.

## 2. Connection options
- **A** 33 kV from existing primary (2 circuits, each 2 parallel 630 mm2 Al cables, 3 km)
- **B** New 132 kV double-circuit OHL (6 km) + 2 x 80 MVA 132/33 kV transformers at the DC site
- **C** Option A + 20 MW on-site flexibility (BESS / backup generation) used only during N-1

## 3. Headline answer
| Phase           | Option A             | Option B   | Option C             |
|:----------------|:---------------------|:-----------|:---------------------|
| Phase 1 (15 MW) | FIRM                 | FIRM       | FIRM                 |
| Phase 2 (30 MW) | NON-FIRM above 22 MW | FIRM       | FIRM                 |
| Phase 3 (50 MW) | NON-FIRM above 22 MW | FIRM       | NON-FIRM above 41 MW |

Firm capacity: **A = 22.1 MW** (limited by T1 outage), **B = 75.6 MW** (limited by DT1), **C = 40.8 MW** (limited by T1).

## 4. Phased steady state and N-1 (all branches outaged one at a time)
| Option   | Phase   |   DC MW | Intact OK   |   Intact loading % |   Intact V DC (pu) | Worst N-1   |   N-1 loading % |   N-1 V min (pu) | N-1 OK   |
|:---------|:--------|--------:|:------------|-------------------:|-------------------:|:------------|----------------:|-----------------:|:---------|
| A        | Phase 1 |   15.00 | True        |              42.96 |               1.00 | T1          |           87.12 |             1.00 | True     |
| A        | Phase 2 |   30.00 | True        |              56.16 |               1.00 | T1          |          114.54 |             1.00 | False    |
| A        | Phase 3 |   50.00 | True        |              73.97 |               1.00 | T1          |          152.28 |             1.00 | False    |
| B        | Phase 1 |   15.00 | True        |              30.09 |               1.00 | T1          |           60.74 |             0.99 | True     |
| B        | Phase 2 |   30.00 | True        |              30.08 |               0.99 | T1          |           60.74 |             0.99 | True     |
| B        | Phase 3 |   50.00 | True        |              32.31 |               1.00 | DT1         |           65.33 |             0.99 | True     |
| C        | Phase 1 |   15.00 | True        |              42.96 |               1.00 | T1          |           53.56 |             0.99 | True     |
| C        | Phase 2 |   30.00 | True        |              56.16 |               1.00 | T1          |           80.33 |             1.00 | True     |
| C        | Phase 3 |   50.00 | True        |              73.97 |               1.00 | T1          |          117.10 |             1.00 | False    |

## 5. Firm capacity and sensitivity to existing demand growth
| Option   |   Firm DC capacity (MW) | Limiting outage   |
|:---------|------------------------:|:------------------|
| A        |                   22.05 | T1                |
| B        |                   75.57 | DT1               |
| C        |                   40.82 | T1                |

|   Existing demand (MW) |   Option A firm (MW) |   Option C firm (MW) |
|-----------------------:|---------------------:|---------------------:|
|                  35.00 |                22.05 |                40.82 |
|                  38.50 |                18.56 |                37.34 |
|                  42.00 |                15.07 |                33.84 |

Existing demand growth erodes headroom on the shared primary roughly MW-for-MW; Option B is independent of it.

## 6. Voltage step on switching a 10 MW block (taps frozen, limit 3 %)
| Option   | Phase   |   Block 10 MW step (%) | Within limit   |
|:---------|:--------|-----------------------:|:---------------|
| A        | Phase 1 |                   0.34 | True           |
| A        | Phase 2 |                   0.37 | True           |
| A        | Phase 3 |                   0.40 | True           |
| B        | Phase 1 |                   0.22 | True           |
| B        | Phase 2 |                   0.23 | True           |
| B        | Phase 3 |                   0.25 | True           |
| C        | Phase 1 |                   0.34 | True           |
| C        | Phase 2 |                   0.37 | True           |
| C        | Phase 3 |                   0.40 | True           |

## 7. Fault level (IEC 60909 max, cooling motors = 25 % of Phase 3 load, lrc 6 pu)
| Option   | Bus   |   Ik'' before (kA) |   Ik'' after (kA) |   Rating (kA) |   Headroom (%) |
|:---------|:------|-------------------:|------------------:|--------------:|---------------:|
| A        | DC33  |              14.77 |             16.47 |         25.00 |          34.11 |
| A        | PRI33 |              15.62 |             17.29 |         20.00 |          13.53 |
| B        | DC33  |              18.35 |             20.05 |         25.00 |          19.81 |
| B        | PRI33 |              15.62 |             15.67 |         20.00 |          21.65 |

Ratings assumed: existing primary board 20 kA, new data-centre switchgear 25 kA. Result: all buses within rating.
Option B creates new 33 kV switchgear at the DC site, so its duty and the 132 kV fault level must be confirmed with the network operator.

## 8. Recommendation (draft)
1. Phase 1 (15 MW): firm on the existing primary via Option A - quickest route to energisation.
2. Phase 2/3: Option A cannot deliver firm access beyond 22 MW. Either accept a non-firm / flexible offer
   (Option C lifts firm capacity to 41 MW) or progress Option B (76 MW firm, independent of existing demand growth).
3. Data centres expect N-1 security and often have backup generation, which makes a flexible / non-firm offer commercially realistic.
   Confirm what the on-site plant can contractually deliver and its response time.
4. Switching steps and UPS/rectifier harmonics must be checked at design stage (EREC P28 flicker/rapid voltage change, G5/5 harmonics).
5. Next steps: half-hourly demand profile and utilisation, protection and earthing, operational constraints, loss assessment,
   upstream 132 kV impact, costs and programme (new 132 kV assets typically carry longer lead times and consenting risk).

## 9. Assumptions and limitations
Single peak snapshot; contracted MW treated as demand (real utilisation is typically lower); no harmonic, flicker or dynamic studies;
upstream 132 kV network represented by a fixed source; motors lumped; backup generation not paralleled for fault level. All values illustrative.
