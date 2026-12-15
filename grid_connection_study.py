"""
Grid connection feasibility screening study  (open-source stand-in for PowerFactory / IPSA)
=========================================================================================
Question answered: "Can a 45 MW solar + 20 MW BESS project connect at 33 kV to the
Exampleton Primary substation, and what constraints / reinforcement drive the offer?"

Studies (typical of a GB connection / DNO-style assessment):
  1. Steady-state power flow  - voltage rise, thermal loading, Q capability (PF +/-0.95)
  2. N-1 contingency          - circuit and transformer outages
  3. Firm vs non-firm capacity- max export under N-1 (-> ANM / runback scheme)
  4. Fault level              - IEC 60909, before vs after connection vs switchgear rating

All network data is ILLUSTRATIVE (not a real network). Requires: pandapower, matplotlib.
Run:  python grid_connection_study.py   (results are saved to ./Output/, incl. study1_results.json for the dashboard)
"""
import json
import datetime
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.shortcircuit as sc
import pandapower.control as ctrl
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------- output folder
# All results are written to an "Output" folder next to this script (created automatically if missing).
try:
    BASE_DIR = Path(__file__).resolve().parent
except NameError:                      # e.g. run interactively / in a notebook
    BASE_DIR = Path.cwd()
OUT_DIR = BASE_DIR / "Output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- assumptions
GEN_MW, BESS_MW = 45.0, 20.0            # requested export capacity / BESS import
DEMAND_MAX, DEMAND_MIN = 40.0, 10.0     # existing primary demand (MW), winter peak / summer min
V_MIN, V_MAX = 0.94, 1.06               # planning voltage limits at 33 kV (+/-6 %)
LOAD_LIM = 100.0                        # thermal limit, % of rating
SWGR_KA = 20.0                          # existing 33 kV switchgear short-circuit rating (kA)
PF = 0.95
TANPHI = np.tan(np.arccos(PF))
CABLE_KM = 8.0


# ---------------------------------------------------------------- network model
def build_network(with_project=True):
    net = pp.create_empty_network(name="Exampleton 132/33kV primary")
    b_gsp = pp.create_bus(net, 132, name="GSP 132kV")
    b_pri = pp.create_bus(net, 33, name="Primary 33kV")
    b_poc = pp.create_bus(net, 33, name="Project PoC 33kV")

    # Upstream 132 kV network (fault levels from DNO / NGET data)
    pp.create_ext_grid(net, b_gsp, vm_pu=1.0, s_sc_max_mva=5000, s_sc_min_mva=3000,
                       rx_max=0.1, rx_min=0.1)

    # 2 x 60 MVA 132/33 kV transformers with OLTC (+/-9 x 1.4 %)
    for i in (1, 2):
        pp.create_transformer_from_parameters(
            net, b_gsp, b_pri, sn_mva=60, vn_hv_kv=132, vn_lv_kv=33, vkr_percent=0.4,
            vk_percent=12.5, pfe_kw=30, i0_percent=0.1, tap_side="hv", tap_neutral=0,
            tap_min=-9, tap_max=9, tap_step_percent=1.4, tap_pos=0, name=f"T{i}")

    # 2 x 8 km 630 mm2 Al XLPE 33 kV cable circuits (primary -> project)
    for i in (1, 2):
        pp.create_line_from_parameters(
            net, b_pri, b_poc, length_km=CABLE_KM, r_ohm_per_km=0.047, x_ohm_per_km=0.100,
            c_nf_per_km=230, max_i_ka=0.50, name=f"C{i}")

    pp.create_load(net, b_pri, p_mw=DEMAND_MAX, q_mvar=DEMAND_MAX * 0.2, name="Existing demand")
    pp.create_sgen(net, b_poc, p_mw=0.0, q_mvar=0.0, sn_mva=GEN_MW / PF, k=1.1,
                   current_source=True, in_service=with_project, name="Solar+BESS")
    return net


def run_case(net, demand, p_gen, q_mode="unity", outage=None):
    """Run one steady-state case. q_mode: unity | inject (lag, 0.95) | absorb (lead, 0.95)."""
    net.load.loc[0, ["p_mw", "q_mvar"]] = [demand, demand * 0.2]
    q = {"unity": 0.0, "inject": p_gen * TANPHI, "absorb": -p_gen * TANPHI}[q_mode]
    net.sgen.loc[0, ["p_mw", "q_mvar"]] = [p_gen, q]
    net.line["in_service"] = True
    net.trafo["in_service"] = True
    if outage:
        tbl = net.line if outage.startswith("C") else net.trafo
        tbl.loc[tbl.name == outage, "in_service"] = False
    # AVC: OLTC holds 33 kV busbar within 0.99-1.01 pu (one controller per in-service trafo)
    net.controller.drop(net.controller.index, inplace=True)
    for ti in net.trafo.index[net.trafo.in_service]:
        ctrl.DiscreteTapControl(net, ti, vm_lower_pu=0.99, vm_upper_pu=1.01, side="lv")
    try:
        pp.runpp(net, run_control=True, calculate_voltage_angles=False)
    except Exception:
        return None
    r = dict(
        v_pri=net.res_bus.vm_pu[1], v_poc=net.res_bus.vm_pu[2],
        line_load=net.res_line.loading_percent[net.line.in_service].max(),
        trafo_load=net.res_trafo.loading_percent[net.trafo.in_service].max(),
        gsp_p=net.res_ext_grid.p_mw[0], gsp_q=net.res_ext_grid.q_mvar[0],
        tap=int(net.trafo.tap_pos[net.trafo.in_service].iloc[0]),
    )
    r["ok"] = (V_MIN <= r["v_pri"] <= V_MAX and V_MIN <= r["v_poc"] <= V_MAX
               and r["line_load"] <= LOAD_LIM and r["trafo_load"] <= LOAD_LIM)
    return r


net = build_network()

# ---------------------------------------------------------------- 1. Steady state
scenarios = {
    "S1 Max gen / min demand (summer)": (DEMAND_MIN, GEN_MW),
    "S2 Max gen / max demand": (DEMAND_MAX, GEN_MW),
    "S3 No gen / max demand (winter peak)": (DEMAND_MAX, 0.0),
    "S4 BESS charging / max demand": (DEMAND_MAX, -BESS_MW),
}
rows = []
for sname, (d, g) in scenarios.items():
    for qm in ("unity", "inject", "absorb"):
        if g == 0 and qm != "unity":
            continue
        r = run_case(net, d, g, qm)
        rows.append(dict(scenario=sname, q_mode=qm, **r))
steady = pd.DataFrame(rows)

# ---------------------------------------------------------------- 2. N-1
outages = ["C1", "C2", "T1", "T2"]
rows = []
for oname in outages:
    for sname in ("S1 Max gen / min demand (summer)", "S4 BESS charging / max demand"):
        d, g = scenarios[sname]
        r = run_case(net, d, g, "absorb" if g > 0 else "unity", outage=oname)
        rows.append(dict(outage=oname, scenario=sname, **(r or {})))
n1 = pd.DataFrame(rows)


# ---------------------------------------------------------------- 3. Firm capacity
def max_export_under_outage(outage, demand):
    lo, hi = 0.0, GEN_MW
    for _ in range(25):
        mid = (lo + hi) / 2
        r = run_case(net, demand, mid, "absorb", outage=outage)
        if r and r["ok"]:
            lo = mid
        else:
            hi = mid
    return lo


firm = {o: max_export_under_outage(o, DEMAND_MIN) for o in ("C1", "T1")}
firm_mw = min(firm.values())

# ---------------------------------------------------------------- 4. Fault level
def fault_levels(with_project):
    n = build_network(with_project)
    sc.calc_sc(n, case="max", ip=True, branch_results=False)
    return n.res_bus_sc.loc[[1, 2], ["ikss_ka", "ip_ka"]]


fl_before, fl_after = fault_levels(False), fault_levels(True)
fl = pd.DataFrame({
    "Bus": ["Primary 33kV", "Project PoC 33kV"],
    "Ik'' before (kA)": fl_before.ikss_ka.values,
    "Ik'' after (kA)": fl_after.ikss_ka.values,
    "Rating (kA)": SWGR_KA,
})
fl["Increase (kA)"] = fl["Ik'' after (kA)"] - fl["Ik'' before (kA)"]
fl["Headroom (%)"] = 100 * (1 - fl["Ik'' after (kA)"] / fl["Rating (kA)"])

# ---------------------------------------------------------------- outputs
steady.to_csv(OUT_DIR / "results_steady_state.csv", index=False)
n1.to_csv(OUT_DIR / "results_n1.csv", index=False)

fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
s = steady[steady.q_mode != "inject"]
lbl = [f"{a.split()[0]}\n{b}" for a, b in zip(s.scenario, s.q_mode)]
cols = ["tab:green" if o else "tab:red" for o in s.ok]
ax[0].bar(lbl, s.v_poc, color=cols)
ax[0].axhline(V_MAX, ls="--", c="k"); ax[0].axhline(V_MIN, ls="--", c="k")
ax[0].set_ylim(0.93, 1.07); ax[0].set_title("Voltage at project PoC (pu)")
ax[0].tick_params(axis="x", labelsize=7)
c = n1.dropna()
lbl2 = [f"{o}\n{sn.split()[0]}" for o, sn in zip(c.outage, c.scenario)]
ax[1].bar(lbl2, c[["line_load", "trafo_load"]].max(axis=1),
          color=["tab:red" if x > LOAD_LIM else "tab:green" for x in c[["line_load", "trafo_load"]].max(axis=1)])
ax[1].axhline(LOAD_LIM, ls="--", c="k"); ax[1].set_title("N-1: worst thermal loading (%)")
ax[1].tick_params(axis="x", labelsize=7)
plt.tight_layout(); plt.savefig(OUT_DIR / "study_charts.png", dpi=130)

# ---------------------------------------------------------------- report
def md(df, floatfmt=".3f"):
    return df.to_markdown(index=False, floatfmt=floatfmt)

viol_ss = steady[~steady.ok]
viol_n1 = n1[(n1.ok == False)]
fl_ok = (fl["Ik'' after (kA)"] < SWGR_KA).all()
report = f"""# Grid Connection Feasibility Screening - {GEN_MW:.0f} MW Solar + {BESS_MW:.0f} MW BESS @ 33 kV
*Illustrative data - open-source workflow (pandapower, IEC 60909) as a substitute for PowerFactory/IPSA.*

## 1. Question
Can the project connect to Exampleton Primary (2 x 60 MVA 132/33 kV) via 2 x {CABLE_KM:.0f} km 630 mm2 Al cables
without breaching voltage, thermal or fault-level limits?

## 2. Summary of findings
| Study | Result |
|---|---|
| Voltage (+/-6 %) | {"PASS in all intact cases" if steady.ok.all() or (steady[["v_pri","v_poc"]].min().min() >= V_MIN and steady[["v_pri","v_poc"]].max().max() <= V_MAX) else "ISSUES - see section 3"}; max PoC voltage {steady.v_poc.max():.3f} pu, min {steady.v_poc.min():.3f} pu |
| Thermal, intact | {"PASS" if (steady.line_load.max() <= LOAD_LIM and steady.trafo_load.max() <= LOAD_LIM) else "FAIL"}; max cable {steady.line_load.max():.0f} %, max trafo {steady.trafo_load.max():.0f} % |
| N-1 | {"PASS" if len(viol_n1)==0 else f"{len(viol_n1)} case(s) breach limits (see section 4)"} |
| Firm export capacity (N-1) | **{firm_mw:.1f} MW** of {GEN_MW:.0f} MW requested |
| Fault level | {"PASS" if fl_ok else "FAIL"}; worst case {fl["Ik'' after (kA)"].max():.1f} kA vs {SWGR_KA:.0f} kA rating |

## 3. Steady-state power flow (OLTC/AVC enabled)
{md(steady.drop(columns=["tap"]).rename(columns={"v_pri":"V primary (pu)","v_poc":"V PoC (pu)","line_load":"Cable load (%)","trafo_load":"Trafo load (%)","gsp_p":"GSP P (MW)","gsp_q":"GSP Q (MVAr)"}))}

`q_mode`: unity = PF 1.0, inject = 0.95 lagging (exporting Q), absorb = 0.95 leading (absorbing Q).
Voltage rise at the PoC is modest (max {steady.v_poc.max():.3f} pu), so voltage is not the binding constraint. Note the trade-off: absorbing or injecting Q
raises cable current (thermal loading is highest at PF 0.95), so Q mode should be agreed with the DNO rather than assumed.

## 4. N-1 contingency (circuit C1/C2, transformer T1/T2)
{md(n1.drop(columns=["tap"]).rename(columns={"v_pri":"V primary (pu)","v_poc":"V PoC (pu)","line_load":"Cable load (%)","trafo_load":"Trafo load (%)","gsp_p":"GSP P (MW)","gsp_q":"GSP Q (MVAr)"}))}

## 5. Firm vs non-firm capacity
Maximum export keeping all limits satisfied after the outage (summer minimum demand, PF 0.95 leading, the thermally conservative case):

{chr(10).join(f"- Outage of {k}: **{v:.1f} MW**" for k, v in firm.items())}

Therefore firm capacity is **{firm_mw:.1f} MW**. The remaining {max(GEN_MW-firm_mw,0):.1f} MW can be offered as a
**non-firm / flexible connection** using an Active Network Management (ANM) scheme that runs back the project on circuit outage,
versus reinforcement (third circuit or higher-rated cable) for full firm access.

## 6. Fault level (IEC 60909, maximum case, inverter contribution 1.1 x In)
{md(fl, ".2f")}

Inverter-based plant contributes little fault current, so the increase is small. Existing switchgear rating ({SWGR_KA:.0f} kA) is assumed.

## 7. Recommendation (draft)
1. Connection at 33 kV is technically feasible subject to the items below.
2. Offer firm access up to {firm_mw:.1f} MW; remainder non-firm via ANM or reinforce cables (cost/benefit to be assessed).
3. Voltage is not binding; agree Q mode (unity vs PF 0.95 capability) with the DNO, as reactive flow increases cable loading. Confirm capability against G99 requirements.
4. Confirm fault level contribution with manufacturer data; check equipment duty, protection grading and earthing.
5. Next steps: dynamic/RMS studies (LVRT, fault ride-through), harmonics and flicker (P28/P29/G5/5), loss assessment, cost estimate.

## 8. Assumptions and limitations
Simplified single-snapshot study: no full demand profile, no upstream 132 kV constraints, plant transformer and collector network lumped,
no zero-sequence/earth faults, no dynamic modelling. All values illustrative.
"""
open(OUT_DIR / "study_report.md", "w").write(report)

# ---------------------------------------------------------------- JSON results (read by the dashboard)
def _records(df):
    """DataFrame -> list of dicts (rounded to 4 dp, NaN -> null, numpy types -> plain JSON types)."""
    return json.loads(df.round(4).to_json(orient="records"))


_ren = {"v_pri": "V primary (pu)", "v_poc": "V PoC (pu)", "line_load": "Cable load (%)",
        "trafo_load": "Trafo load (%)", "gsp_p": "GSP P (MW)", "gsp_q": "GSP Q (MVAr)"}
_volt_ok = steady.ok.all() or (steady[["v_pri", "v_poc"]].min().min() >= V_MIN
                               and steady[["v_pri", "v_poc"]].max().max() <= V_MAX)
_fl_max = fl["Ik'' after (kA)"].max()
summary_rows = [
    {"Study": "Voltage (+/-6 %)",
     "Result": f"{'PASS in all intact cases' if _volt_ok else 'ISSUES - see section 3'}; max PoC voltage {steady.v_poc.max():.3f} pu, min {steady.v_poc.min():.3f} pu"},
    {"Study": "Thermal, intact",
     "Result": f"{'PASS' if (steady.line_load.max() <= LOAD_LIM and steady.trafo_load.max() <= LOAD_LIM) else 'FAIL'}; max cable {steady.line_load.max():.0f} %, max trafo {steady.trafo_load.max():.0f} %"},
    {"Study": "N-1",
     "Result": "PASS" if len(viol_n1) == 0 else f"{len(viol_n1)} case(s) breach limits (see section 4)"},
    {"Study": "Firm export capacity (N-1)", "Result": f"{firm_mw:.1f} MW of {GEN_MW:.0f} MW requested"},
    {"Study": "Fault level",
     "Result": f"{'PASS' if fl_ok else 'FAIL'}; worst case {_fl_max:.1f} kA vs {SWGR_KA:.0f} kA rating"},
]
results1 = {
    "study": "Study 1 - 45 MW solar + 20 MW BESS at 33 kV",
    "generated": datetime.datetime.now().isoformat(timespec="seconds"),
    "pandapower_version": pp.__version__,
    "assumptions": {"GEN_MW": GEN_MW, "BESS_MW": BESS_MW, "DEMAND_MAX": DEMAND_MAX, "DEMAND_MIN": DEMAND_MIN,
                    "V_MIN": V_MIN, "V_MAX": V_MAX, "LOAD_LIM": LOAD_LIM, "SWGR_KA": SWGR_KA,
                    "PF": PF, "CABLE_KM": CABLE_KM},
    "summary": summary_rows,
    "power_flow": _records(steady.drop(columns=["tap"]).rename(columns=_ren)),
    "n1": _records(n1.drop(columns=["tap"]).rename(columns=_ren)),
    "firm_by_outage": {k: round(float(v), 4) for k, v in firm.items()},
    "firm_mw": round(float(firm_mw), 4),
    "fault_level": _records(fl),
}
with open(OUT_DIR / "study1_results.json", "w", encoding="utf-8") as fh:
    json.dump(results1, fh, indent=2)
print(report)
