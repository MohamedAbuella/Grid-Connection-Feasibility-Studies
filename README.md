# Grid Connection Feasibility Studies & Interactive Dashboard (Solar + BESS and Data Centre)

[![Explore Interactive Dashboard](https://img.shields.io/badge/📊_Explore_Interactive_Dashboard-Click_Here-blue?style=for-the-badge)](https://MohamedAbuella.github.io/Grid-Connection-Feasibility-Studies)

Two open-source, Python-based **grid connection feasibility screening studies** and an interactive dashboard, built with **pandapower** (AC power flow and IEC 60909 short-circuit) as an open alternative to commercial tools such as DIgSILENT PowerFactory and IPSA. Both studies answer the core consultancy question: **"Can this project physically connect to the grid, and on what terms?"**

- **Study 1 – Generation:** a 45 MW solar + 20 MW BESS project connecting at 33 kV.
- **Study 2 – Demand:** a phased 15 / 30 / 50 MW data centre, compared across three connection options.

> All network data is **illustrative** (a fictional "Exampleton" 132/33 kV primary substation). It is not a real network and the results are screening-level only.

## Overview

For each study the scripts build a network model, run the studies below, and write a draft consultant-style report, charts, CSV tables and JSON results. The dashboard presents inputs and outputs for either study via a **Study 1 / Study 2 toggle**, with live re-screening against adjustable limits.

| Study | What it covers |
| :--- | :--- |
| Steady-state power flow | Voltage rise/drop (OLTC automatic voltage control), thermal loading, reactive-power modes |
| N-1 contingency | Every circuit/transformer outaged in turn (voltage and thermal) |
| Firm vs non-firm capacity | Maximum export/demand secure to N-1, found by bisection |
| Fault level | IEC 60909 maximum case, before vs after connection vs switchgear rating |
| Voltage step (Study 2) | Switching a 10 MW load block against a 3 % planning limit |
| Demand-growth sensitivity (Study 2) | Firm capacity versus growth in existing demand |

## Repository Structure

```text
Grid-Connection-Feasibility-Studies-Dashboard/
├── index.html                          # Interactive dashboard (GitHub Pages entry point)
├── grid_connection_study.py            # Study 1: 45 MW solar + 20 MW BESS at 33 kV
├── datacentre_connection_study.py      # Study 2: phased data centre, options A / B / C
├── requirements.txt                    # Python dependencies
├── LICENSE
├── README.md
└── Output/                             # Created automatically by the scripts
    ├── study_report.md                 # Study 1 draft report
    ├── study_charts.png                # Study 1 charts
    ├── results_steady_state.csv        # Study 1 power-flow results
    ├── results_n1.csv                  # Study 1 N-1 results
    ├── dc_study_report.md              # Study 2 draft report
    ├── dc_study_charts.png             # Study 2 charts
    ├── dc_results_phased.csv           # Study 2 phased / N-1 results
    ├── dc_results_firm.csv             # Study 2 firm capacity per option
    ├── study1_results.json             # Study 1 main results (read by the dashboard)
    └── study2_results.json             # Study 2 main results (read by the dashboard)
```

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

## Key Benchmark Findings

Results below are from the reference run (pandapower 2.14). Newer pandapower versions give slightly different numbers because tap-control behaviour differs.

### Study 1 – Generation connection

| Check | Result |
| :--- | :--- |
| Voltage (±6 %) | Pass in all intact cases; PoC voltage 0.990–1.021 pu |
| Thermal, intact | Pass; maximum cable 83 %, maximum transformer 52 % |
| N-1 | 4 of 8 cases breach limits: cable outage at full summer export (cable at 166 %) and transformer outage during BESS charging at peak (remaining transformer at 103 %) |
| **Firm export capacity** | **27.3 MW** of 45 MW requested (limited by a cable outage) |
| Fault level | Pass; worst case 16.5 kA against a 20 kA rating (project adds about 0.9 kA) |

The remaining 17.7 MW can be offered as a **non-firm / flexible connection** with an Active Network Management (ANM) run-back on circuit outage, or removed by reinforcement (third circuit or larger cable).

### Study 2 – Data-centre demand connection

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

## Dashboard

`index.html` is a single self-contained page (no server, no internet connection required).

- **Study toggle:** switch between Study 1 and Study 2; the navigation, overview, data browser and file list follow.
- **Screening limits (live re-screen):** change thermal %, voltage min/max and the switching-step limit to re-screen every pass/fail flag and chart.
- **Interactive views:** reactive-mode and option filters, a requested-capacity slider (firm vs non-firm split), N-1 charts and fault-level tables.
- **Data & Output Browser:** every table from the JSON results, with CSV download.
- **Results as JSON:** each script writes its main results to `Output/study1_results.json` and `Output/study2_results.json`. When the dashboard is hosted (GitHub Pages) or served with `python -m http.server`, it reads these files directly; otherwise it uses an embedded copy.
- **Reload your own results:** when opened by double-click, click **Browse Folder** and select the repository folder; the dashboard loads the two JSON files from `Output/`.

Note: the sidebar limits re-screen results that were already calculated. Firm capacity values only change when you edit the scripts and re-run them.

## How to Run Locally

### 1. View the dashboard
Open `index.html` in a web browser (or use the hosted GitHub Pages link above).

### 2. Re-run the studies
```bash
pip install -r requirements.txt
python grid_connection_study.py
python datacentre_connection_study.py
```
Each script creates an `Output/` folder next to itself (if missing) and writes its report, charts, CSVs and JSON results there. Then open the dashboard and use **Browse Folder** to reload the new results (or simply refresh the page if you are serving the folder over HTTP).

### 3. Change parameters
Edit the assumptions block at the top of each script (for example `GEN_MW`, `BESS_MW`, `CABLE_KM`, `PHASES`, `FLEX_MW`, `V_MIN`, `V_MAX`, `LOAD_LIM`) or the network data in `build_network()` / `build()`, and re-run.

## Assumptions and Limitations

Single-snapshot screening studies: no half-hourly demand/generation profiles, fixed upstream source, lumped plant and collector networks, no zero-sequence or earth-fault analysis, and no dynamic, harmonic, flicker or protection studies. Contracted data-centre MW is treated as demand. Next steps in a real assessment would include time-series analysis, dynamic/RMS studies (fault ride-through), power-quality assessment (flicker, harmonics), protection and earthing, losses and cost-benefit comparison of reinforcement versus flexible connection.

## License

MIT License – see [`LICENSE`](./LICENSE).
