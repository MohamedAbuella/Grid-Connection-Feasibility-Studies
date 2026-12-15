# Grid Connection Feasibility Studies & Interactive Dashboard (Solar + BESS and Data Centre)

[![Explore Interactive Dashboard](https://img.shields.io/badge/📊_Explore_Interactive_Dashboard-Click_Here-blue?style=for-the-badge)](https://MohamedAbuella.github.io/Grid-Connection-Feasibility-Studies)

Three open-source, Python-based **grid connection feasibility studies** and an interactive dashboard, built with **pandapower** (AC power flow and IEC 60909 short-circuit) and a pure-Python RK4 time-domain solver as an open alternative to commercial tools such as DIgSILENT PowerFactory and IPSA. Together, the studies answer both core consultancy questions: **"Can this project physically connect to the grid, on what firm/non-firm terms, and will it ride through faults stably?"**

- **Study 1 – Generation (Static):** a 45 MW solar + 20 MW BESS project connecting at 33 kV.
- **Study 2 – Demand (Static):** a phased 15 / 30 / 50 MW data centre, compared across three connection options.
- **Study 3 – Demand (Dynamic & Grid Code):** a non-redundant dynamic extension of Study 2 (50 MW Phase 3), evaluating grid strength (SCR/ESCR for EMT screening), UPS Fault Ride-Through vs. demand dropout, cooling-motor FIDVR, and fast reactive current injection.

> All network data is **illustrative** (a fictional "Exampleton" 132/33 kV primary substation). It is not a real network and the results are screening-level only.

## Overview

For each study the scripts build a network model, run the assessments below, and write a consultant-style Markdown report, charts, CSV tables, and JSON results. The dashboard presents inputs and outputs for all three studies via a **Study 1 / Study 2 / Study 3 toggle**, with live re-screening against adjustable limits.

| Study | What it covers |
| :--- | :--- |
| Steady-state power flow (Study 1) | Voltage rise/drop (OLTC automatic voltage control), thermal loading, reactive-power modes |
| N-1 contingency (Studies 1 & 2) | Every circuit/transformer outaged in turn (voltage and thermal) |
| Firm vs non-firm capacity (Studies 1 & 2) | Maximum export/demand secure to N-1, found by bisection |
| Fault level (Studies 1 & 2) | IEC 60909 maximum case, before vs after connection vs switchgear rating |
| Voltage step & demand growth (Study 2) | Switching a 10 MW load block (3 % limit) and firm capacity vs existing-demand growth |
| Grid strength / EMT trigger (Study 3) | Minimum IEC 60909 fault-level SCR and ESCR (including nearby inverter plant) vs weak-grid threshold |
| Dynamic FRT, FIDVR & APR (Study 3) | RK4 time-domain simulation of 140–180 ms faults, Legacy vs FRT UPS, cooling-motor stall/FIDVR, and Option C fast reactive injection |

## Study Inputs

### Study 1 – 45 MW Solar + 20 MW BESS at 33 kV

| Item | Value |
| :--- | :--- |
| Upstream network | 132 kV, 5,000 / 3,000 MVA maximum / minimum fault level |
| Primary substation | 2 × 60 MVA 132/33 kV transformers, OLTC ±9 × 1.4 % with automatic voltage control (0.99–1.01 pu) |
| Connection | 2 × 8 km 33 kV cable circuits (630 mm² Al, 0.5 kA) |
| Existing demand | 40 MW winter peak, 10 MW summer minimum |
| Project | 45 MW solar export, 20 MW BESS charging |
| Scenarios | S1 max generation / minimum demand, S2 max generation / max demand, S3 no generation / peak, S4 BESS charging / peak |
| Reactive-power modes | Unity, 0.95 lagging (inject), 0.95 leading (absorb) |
| Limits | Voltage ±6 %, thermal 100 %, switchgear 20 kA |

### Study 2 – Phased Data Centre (15 / 30 / 50 MW)

| Option | Description |
| :--- | :--- |
| **A** | 33 kV from the existing primary: 2 circuits, each of 2 parallel 630 mm² Al cables, 3 km |
| **B** | New dedicated 132 kV connection: 2 × 6 km OHL + 2 × 80 MVA 132/33 kV transformers at the site |
| **C** | Option A + 20 MW on-site flexibility (batteries / backup generation) dispatched only during N-1 |

Existing primary demand 35 MW winter peak; data-centre power factor 0.98 lagging; cooling motors modelled as 25 % of Phase 3 load for fault contribution (locked-rotor current 6 pu); limits as Study 1 plus a 3 % switching voltage-step limit; new data-centre switchgear rated 25 kA.

### Study 3 – 50 MW Data Centre Dynamic Stability, SCR & FRT (Phase 3 Extension)

| Item | Value |
| :--- | :--- |
| Dynamic load split (50 MW) | 37.5 MW IT/UPS (75 %) + 12.5 MW cooling induction motors on 15 MVA base (25 %) |
| Grid strength (IEC 60909 min) | 3,000 MVA upstream minimum fault level; ESCR includes Study 1's 65 MW inverter plant at the primary |
| UPS protection modes | Legacy (trips to battery if $V < 0.80\text{ pu}$ for $> 40\text{ ms}$) vs FRT-compliant ride-through |
| Fault scenarios | 140 ms fault (Intact) and 180 ms fault clearing a primary/site transformer (N-1) |
| Option C dynamic support | 20 MVA BESS/STATCOM Fast Fault Current Injection ($K_q = 8.0$) during voltage dips |
| Screening thresholds | SCR/ESCR $\ge 3.0$ (EMT/PSCAD trigger), LVRT recovery ($\ge 0.85\text{ pu}$ at $+0.46\text{ s}$, $\ge 0.90\text{ pu}$ by $+1.26\text{ s}$), Active Power Recovery $\ge 90\ \%$ at $+0.5\text{ s}$ |

## Key Benchmark Findings

Results below are from the reference run (pandapower 2.14). Newer pandapower versions may give slightly different numbers because tap-control behaviour differs.

### Study 1 – Generation connection

| Check | Result |
| :--- | :--- |
| Voltage (±6 %) | Pass in all intact cases; PoC voltage 0.990–1.021 pu |
| Thermal, intact | Pass; maximum cable 83 %, maximum transformer 52 % |
| N-1 | 4 of 8 cases breach limits: cable outage at full summer export (cable at 166 %) and transformer outage during BESS charging at peak (remaining transformer at 103 %) |
| **Firm export capacity** | **27.3 MW** of 45 MW requested (limited by a cable outage) |
| Fault level | Pass; worst case 16.5 kA against a 20 kA rating (project adds about 0.9 kA) |

The remaining 17.7 MW can be offered as a **non-firm / flexible connection** with an Active Network Management (ANM) run-back on circuit outage, or removed by reinforcement (third circuit or larger cable).

### Study 2 – Data-centre demand connection (steady state)

| Phase | Option A | Option B | Option C |
| :--- | :---: | :---: | :---: |
| Phase 1 (15 MW) | Firm | Firm | Firm |
| Phase 2 (30 MW) | Non-firm above 22 MW | Firm | Firm |
| Phase 3 (50 MW) | Non-firm above 22 MW | Firm | Non-firm above 41 MW |

| Option | Firm demand capacity | Limiting outage |
| :--- | :---: | :---: |
| A (33 kV, existing primary) | 22.1 MW | Transformer T1 |
| B (new 132 kV) | 75.6 MW | Site transformer DT1 |
| C (A + 20 MW flexibility) | 40.8 MW | Transformer T1 |

- Existing-demand growth erodes Option A/C headroom roughly MW for MW (Option A: 22.1 → 15.1 MW firm at 20 % growth). Option B is independent of it.
- A 10 MW switching block causes at most a 0.40 % voltage step (limit 3 %).
- Fault level passes on all 33 kV buses (highest case 17.3 kA at the existing primary against 20 kA; 20.1 kA at the new site board against 25 kA).

### Study 3 – Data-centre dynamic stability, SCR & FRT (50 MW)

| Option | Min SCR / ESCR (N-1) | Dynamic FRT & FIDVR Outcome |
| :--- | :---: | :--- |
| **A** (33 kV) | 8.23 / 3.71 | **Fail:** Legacy UPS drops 37.5 MW on intact 140 ms fault (only ~25 % APR); FRT UPS causes cooling-motor stall (FIDVR) under 180 ms fault + T1 outage |
| **B** (new 132 kV) | 10.41 / 8.71 | **Pass:** Stronger 132 kV grid keeps post-fault torque above load torque; cooling motors re-accelerate smoothly |
| **C** (33 kV + 20 MVA FFCI) | 8.23 / 3.71 | **Pass:** Fast reactive current injection boosts post-fault 33 kV voltage, preventing FIDVR at lower cost than 132 kV reinforcement (ESCR near 3.0 warrants EMT/PSCAD check) |

## Dashboard

`index.html` is a single self-contained page (no server, no internet connection required).

- **Study toggle:** switch between Study 1, Study 2, and Study 3; the navigation, overview, data browser, and file list follow automatically.
- **Screening limits (live re-screen):** change thermal %, voltage min/max, switching-step limit, SCR threshold, APR %, and recovery voltage to re-screen pass/fail flags and charts live.
- **Interactive views:** reactive-mode and option filters, requested-capacity sliders (firm vs non-firm split), N-1 and fault-level charts, and SVG time-domain waveforms ($V_{dc}(t)$, $P_{dc}(t)$, and motor slip $s(t)$) for Study 3.
- **Data & Output Browser:** every table from the JSON results, with CSV download.
- **Results as JSON:** each script writes its main results to `Output/study1_results.json`, `Output/study2_results.json`, and `Output/study3_results.json`. When the dashboard is hosted (GitHub Pages) or served with `python -m http.server`, it reads these files directly; otherwise it uses an embedded copy.
- **Reload your own results:** when opened by double-click, click **Browse Folder** and select the repository folder; the dashboard loads all three JSON files from `Output/`.

Note: the sidebar limits re-screen results that were already calculated. Firm capacity values and time-domain waveforms only change when you edit the scripts and re-run them.

## How to Run Locally

### 1. View the dashboard
Open `index.html` in a web browser (or use the hosted GitHub Pages link above).

### 2. Re-run the studies
```bash
pip install -r requirements.txt
python grid_connection_study.py
python datacentre_connection_study.py
python dc_dynamic_frt_study.py
