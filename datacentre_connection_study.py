"""
Data-centre demand connection study  (open-source stand-in for PowerFactory / IPSA)
==================================================================================
Question answered: "Can a phased 15 -> 30 -> 50 MW data centre connect, how much of it is FIRM,
and which connection option (33 kV on existing primary / new 132 kV / 33 kV + on-site flexibility) works?"

Options
  A  33 kV from the existing primary (2 x 60 MVA 132/33 kV), 2 circuits x 2 parallel cables, 3 km
  B  New dedicated 132 kV connection: 2 x 6 km 132 kV OHL + 2 x 80 MVA 132/33 kV at the DC site
  C  Option A + 20 MW on-site flexibility (batteries / backup generation) dispatched only on N-1

Studies
  1. Phased steady state: intact + full N-1 over ALL branches (voltage, thermal, power factor)
  2. Firm demand capacity per option (bisection under N-1) + sensitivity to existing-demand growth
  3. Voltage step on switching a 10 MW load block (planning limit 3 %, illustrative)
  4. Fault level (IEC 60909) incl. motor (cooling plant) contribution vs switchgear rating

All data ILLUSTRATIVE. Requires: pandapower, matplotlib, tabulate.   Run: python datacentre_connection_study.py   (results are saved to ./Output/, incl. study2_results.json for the dashboard)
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
PHASES = {"Phase 1": 15.0, "Phase 2": 30.0, "Phase 3": 50.0}   # MW, contracted DC demand
EXIST_PEAK = 35.0            # existing primary winter-peak demand (MW)
DC_PF = 0.98                 # DC power factor (lagging) - UPS / rectifier front-ends
TAN_DC = np.tan(np.arccos(DC_PF))
FLEX_MW = 20.0               # option C on-site flexibility available during N-1
V_MIN, V_MAX = 0.94, 1.06
LOAD_LIM = 100.0
STEP_LIM = 3.0               # % voltage step limit for a switching event (illustrative)
SWGR_KA = 20.0
BLOCK_MW = 10.0


def bid(net, name):
    return net.bus.index[net.bus.name == name][0]


# ---------------------------------------------------------------- network model
def build(option):
    net = pp.create_empty_network(name=f"Option {option}")
    gsp = pp.create_bus(net, 132, name="GSP132")
    pri = pp.create_bus(net, 33, name="PRI33")
    dc = pp.create_bus(net, 33, name="DC33")
    pp.create_ext_grid(net, gsp, vm_pu=1.0, s_sc_max_mva=5000, s_sc_min_mva=3000, rx_max=0.1, rx_min=0.1)

    def trafo(hv, lv, mva, name):
        pp.create_transformer_from_parameters(
            net, hv, lv, sn_mva=mva, vn_hv_kv=132, vn_lv_kv=33, vkr_percent=0.4, vk_percent=12.5,
            pfe_kw=30, i0_percent=0.1, tap_side="hv", tap_neutral=0, tap_min=-9, tap_max=9,
            tap_step_percent=1.4, tap_pos=0, name=name)

    trafo(gsp, pri, 60, "T1"); trafo(gsp, pri, 60, "T2")           # existing primary
    pp.create_load(net, pri, p_mw=EXIST_PEAK, q_mvar=EXIST_PEAK * 0.2, name="Existing demand")

    if option in ("A", "C"):                                          # 33 kV cables from primary
        for i in (1, 2):
            pp.create_line_from_parameters(net, pri, dc, length_km=3.0, r_ohm_per_km=0.047,
                                           x_ohm_per_km=0.100, c_nf_per_km=230, max_i_ka=0.50,
                                           parallel=2, name=f"C{i}")
    else:                                                             # dedicated 132 kV connection
        dc132 = pp.create_bus(net, 132, name="DC132")
        for i in (1, 2):
            pp.create_line_from_parameters(net, gsp, dc132, length_km=6.0, r_ohm_per_km=0.075,
                                           x_ohm_per_km=0.400, c_nf_per_km=9, max_i_ka=0.60,
                                           name=f"L{i}")
        trafo(dc132, dc, 80, "DT1"); trafo(dc132, dc, 80, "DT2")

    pp.create_load(net, dc, p_mw=0.0, q_mvar=0.0, name="DC")
    pp.create_sgen(net, dc, p_mw=0.0, q_mvar=0.0, sn_mva=FLEX_MW, name="Flex")
    return net


def branches(net):
    return list(net.line.name) + list(net.trafo.name)


def set_avc(net):
    net.controller.drop(net.controller.index, inplace=True)
    for ti in net.trafo.index[net.trafo.in_service]:
        ctrl.DiscreteTapControl(net, ti, vm_lower_pu=0.99, vm_upper_pu=1.01, side="lv")


def run_case(net, dc_mw, demand=EXIST_PEAK, outage=None, flex=0.0, control=True):
    net.load.loc[net.load.name == "Existing demand", ["p_mw", "q_mvar"]] = [demand, demand * 0.2]
    net.load.loc[net.load.name == "DC", ["p_mw", "q_mvar"]] = [dc_mw, dc_mw * TAN_DC]
    net.sgen.loc[0, ["p_mw", "q_mvar"]] = [flex if outage else 0.0, 0.0]
    net.line["in_service"] = True
    net.trafo["in_service"] = True
    if outage:
        tbl = net.line if outage in set(net.line.name) else net.trafo
        tbl.loc[tbl.name == outage, "in_service"] = False
    if control:
        set_avc(net)
    try:
        pp.runpp(net, run_control=control, calculate_voltage_angles=False)
    except Exception:
        return None
    v = net.res_bus.vm_pu[net.bus.in_service]
    r = dict(v_min=v.min(), v_max=v.max(),
             line=net.res_line.loading_percent[net.line.in_service].max() if len(net.line) else 0.0,
             trafo=net.res_trafo.loading_percent[net.trafo.in_service].max(),
             gsp_p=net.res_ext_grid.p_mw[0], gsp_q=net.res_ext_grid.q_mvar[0],
             v_dc=net.res_bus.vm_pu[bid(net, "DC33")])
    r["loading"] = max(r["line"], r["trafo"])
    r["ok"] = bool(V_MIN <= r["v_min"] and r["v_max"] <= V_MAX and r["loading"] <= LOAD_LIM)
    return r


# ---------------------------------------------------------------- 1. phased steady state + N-1
nets = {o: build(o) for o in "ABC"}
rows = []
for o, net in nets.items():
    flex = FLEX_MW if o == "C" else 0.0
    for ph, mw in PHASES.items():
        intact = run_case(net, mw)
        worst, worst_out = None, "-"
        for out in branches(net):
            r = run_case(net, mw, outage=out, flex=flex)
            if r is None:
                continue
            if worst is None or (not r["ok"] and worst["ok"]) or (r["ok"] == worst["ok"] and r["loading"] > worst["loading"]):
                worst, worst_out = r, out
        rows.append({"Option": o, "Phase": ph, "DC MW": mw,
                     "Intact OK": intact["ok"], "Intact loading %": intact["loading"],
                     "Intact V DC (pu)": intact["v_dc"],
                     "Worst N-1": worst_out, "N-1 loading %": worst["loading"],
                     "N-1 V min (pu)": worst["v_min"], "N-1 OK": worst["ok"]})
phased = pd.DataFrame(rows)

# ---------------------------------------------------------------- 2. firm capacity
def max_dc(net, outage, demand, flex):
    lo, hi = 0.0, 100.0
    r = run_case(net, hi, demand, outage, flex)
    if r and r["ok"]:
        return hi
    for _ in range(14):
        mid = (lo + hi) / 2
        r = run_case(net, mid, demand, outage, flex)
        lo, hi = (mid, hi) if (r and r["ok"]) else (lo, mid)
    return lo


firm_rows, firm = [], {}
for o, net in nets.items():
    flex = FLEX_MW if o == "C" else 0.0
    caps = {out: max_dc(net, out, EXIST_PEAK, flex) for out in branches(net)}
    limiting = min(caps, key=caps.get)
    firm[o] = (caps[limiting], limiting)
    firm_rows.append({"Option": o, "Firm DC capacity (MW)": caps[limiting], "Limiting outage": limiting})
firm_df = pd.DataFrame(firm_rows)

sens = []
for d in (EXIST_PEAK, EXIST_PEAK * 1.1, EXIST_PEAK * 1.2):
    row = {"Existing demand (MW)": d}
    for o in "AC":
        net = nets[o]
        flex = FLEX_MW if o == "C" else 0.0
        row[f"Option {o} firm (MW)"] = min(max_dc(net, out, d, flex) for out in branches(net))
    sens.append(row)
sens_df = pd.DataFrame(sens)

# ---------------------------------------------------------------- 3. voltage step
step_rows = []
for o, net in nets.items():
    for ph, mw in PHASES.items():
        base = mw - BLOCK_MW if mw > BLOCK_MW else 0.0
        run_case(net, base)                       # solve with AVC -> tap positions settle
        v0 = net.res_bus.vm_pu[bid(net, "DC33")]
        net.controller.drop(net.controller.index, inplace=True)   # taps cannot move within the event
        net.load.loc[net.load.name == "DC", ["p_mw", "q_mvar"]] = [mw, mw * TAN_DC]
        pp.runpp(net, calculate_voltage_angles=False)
        v1 = net.res_bus.vm_pu[bid(net, "DC33")]
        step_rows.append({"Option": o, "Phase": ph, f"Block {BLOCK_MW:.0f} MW step (%)": 100 * (v0 - v1),
                          "Within limit": 100 * (v0 - v1) <= STEP_LIM})
step_df = pd.DataFrame(step_rows)

# ---------------------------------------------------------------- 4. fault level
fl_rows = []
for o in "AB":
    for with_dc in (False, True):
        n = build(o)
        n.sgen.in_service = False
        if with_dc:   # 25 % of DC load is large cooling motors contributing fault current
            pp.create_motor(n, bid(n, "DC33"), pn_mech_mw=0.25 * PHASES["Phase 3"], cos_phi=0.85, cos_phi_n=0.85,
                            efficiency_percent=95, efficiency_n_percent=95, lrc_pu=6.0, vn_kv=33, rx=0.42, loading_percent=100)
        sc.calc_sc(n, case="max", ip=True)
        res = n.res_bus_sc.ikss_ka
        for b in n.bus.index:
            if n.bus.vn_kv[b] == 33:
                fl_rows.append({"Option": o, "Bus": n.bus.name[b], "DC motors": with_dc, "Ik'' (kA)": res[b]})
fl_df = pd.DataFrame(fl_rows).pivot_table(index=["Option", "Bus"], columns="DC motors", values="Ik'' (kA)").reset_index()
fl_df.columns = ["Option", "Bus", "Ik'' before (kA)", "Ik'' after (kA)"]
# existing primary board 20 kA; NEW data-centre 33 kV switchgear specified at 25 kA
fl_df["Rating (kA)"] = np.where(fl_df.Bus == "DC33", 25.0, SWGR_KA)
fl_df["Headroom (%)"] = 100 * (1 - fl_df["Ik'' after (kA)"] / fl_df["Rating (kA)"])

# ---------------------------------------------------------------- outputs
phased.to_csv(OUT_DIR / "dc_results_phased.csv", index=False)
firm_df.to_csv(OUT_DIR / "dc_results_firm.csv", index=False)

fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
w = 0.25
for i, o in enumerate("ABC"):
    d = phased[phased.Option == o]
    ax[0].bar(np.arange(3) + (i - 1) * w, d["N-1 loading %"], w, label=f"Option {o}")
ax[0].axhline(LOAD_LIM, ls="--", c="k")
ax[0].set_xticks(range(3)); ax[0].set_xticklabels([f"{p}\n{m:.0f} MW" for p, m in PHASES.items()])
ax[0].set_title("Worst N-1 loading by phase (%)"); ax[0].legend(fontsize=8)
ax[1].bar([f"Option {o}" for o in "ABC"], [firm[o][0] for o in "ABC"], color=["tab:orange", "tab:blue", "tab:green"])
for ph, mw in PHASES.items():
    ax[1].axhline(mw, ls=":", c="grey"); ax[1].text(2.45, mw + 0.8, ph, fontsize=7, ha="right")
ax[1].set_title("Firm DC capacity (MW) vs phase requirements"); ax[1].set_ylim(0, 110)
plt.tight_layout(); plt.savefig(OUT_DIR / "dc_study_charts.png", dpi=130)


# ---------------------------------------------------------------- report
def md(df, f=".2f"):
    return df.to_markdown(index=False, floatfmt=f)


def verdict(o, mw):
    return "FIRM" if firm[o][0] >= mw else f"NON-FIRM above {firm[o][0]:.0f} MW"


vt = pd.DataFrame([{"Phase": f"{p} ({m:.0f} MW)", **{f"Option {o}": verdict(o, m) for o in "ABC"}}
                   for p, m in PHASES.items()])
fl_ok = (fl_df["Ik'' after (kA)"] < fl_df["Rating (kA)"]).all()
report = f"""# Data Centre Connection Feasibility - phased 15 / 30 / 50 MW
*Illustrative data - open-source workflow (pandapower, IEC 60909).*

## 1. Question
Can a data centre of up to {PHASES['Phase 3']:.0f} MW connect in the North East, and how much of it can be offered **firm** (secure to N-1)?
Existing winter peak at the primary is {EXIST_PEAK:.0f} MW (2 x 60 MVA 132/33 kV). Data-centre PF {DC_PF} lagging, assessed at existing winter peak.

## 2. Connection options
- **A** 33 kV from existing primary (2 circuits, each 2 parallel 630 mm2 Al cables, 3 km)
- **B** New 132 kV double-circuit OHL (6 km) + 2 x 80 MVA 132/33 kV transformers at the DC site
- **C** Option A + {FLEX_MW:.0f} MW on-site flexibility (BESS / backup generation) used only during N-1

## 3. Headline answer
{md(vt)}

Firm capacity: **A = {firm['A'][0]:.1f} MW** (limited by {firm['A'][1]} outage), **B = {firm['B'][0]:.1f} MW** (limited by {firm['B'][1]}), **C = {firm['C'][0]:.1f} MW** (limited by {firm['C'][1]}).

## 4. Phased steady state and N-1 (all branches outaged one at a time)
{md(phased)}

## 5. Firm capacity and sensitivity to existing demand growth
{md(firm_df)}

{md(sens_df)}

Existing demand growth erodes headroom on the shared primary roughly MW-for-MW; Option B is independent of it.

## 6. Voltage step on switching a {BLOCK_MW:.0f} MW block (taps frozen, limit {STEP_LIM:.0f} %)
{md(step_df)}

## 7. Fault level (IEC 60909 max, cooling motors = 25 % of Phase 3 load, lrc 6 pu)
{md(fl_df)}

Ratings assumed: existing primary board {SWGR_KA:.0f} kA, new data-centre switchgear 25 kA. Result: {"all buses within rating" if fl_ok else "RATING EXCEEDED - switchgear replacement required"}.
Option B creates new 33 kV switchgear at the DC site, so its duty and the 132 kV fault level must be confirmed with the network operator.

## 8. Recommendation (draft)
1. Phase 1 ({PHASES['Phase 1']:.0f} MW): {verdict('A', PHASES['Phase 1']).lower()} on the existing primary via Option A - quickest route to energisation.
2. Phase 2/3: Option A cannot deliver firm access beyond {firm['A'][0]:.0f} MW. Either accept a non-firm / flexible offer
   (Option C lifts firm capacity to {firm['C'][0]:.0f} MW) or progress Option B ({firm['B'][0]:.0f} MW firm, independent of existing demand growth).
3. Data centres expect N-1 security and often have backup generation, which makes a flexible / non-firm offer commercially realistic.
   Confirm what the on-site plant can contractually deliver and its response time.
4. Switching steps and UPS/rectifier harmonics must be checked at design stage (EREC P28 flicker/rapid voltage change, G5/5 harmonics).
5. Next steps: half-hourly demand profile and utilisation, protection and earthing, operational constraints, loss assessment,
   upstream 132 kV impact, costs and programme (new 132 kV assets typically carry longer lead times and consenting risk).

## 9. Assumptions and limitations
Single peak snapshot; contracted MW treated as demand (real utilisation is typically lower); no harmonic, flicker or dynamic studies;
upstream 132 kV network represented by a fixed source; motors lumped; backup generation not paralleled for fault level. All values illustrative.
"""
open(OUT_DIR / "dc_study_report.md", "w").write(report)

# ---------------------------------------------------------------- JSON results (read by the dashboard)
def _records(df):
    """DataFrame -> list of dicts (rounded to 4 dp, NaN -> null, numpy types -> plain JSON types)."""
    return json.loads(df.round(4).to_json(orient="records"))


results2 = {
    "study": "Study 2 - phased 15 / 30 / 50 MW data centre",
    "generated": datetime.datetime.now().isoformat(timespec="seconds"),
    "pandapower_version": pp.__version__,
    "assumptions": {"PHASES": PHASES, "EXIST_PEAK": EXIST_PEAK, "DC_PF": DC_PF, "FLEX_MW": FLEX_MW,
                    "V_MIN": V_MIN, "V_MAX": V_MAX, "LOAD_LIM": LOAD_LIM, "STEP_LIM": STEP_LIM,
                    "SWGR_KA": SWGR_KA, "BLOCK_MW": BLOCK_MW},
    "headline": _records(vt),
    "phased": _records(phased),
    "firm": _records(firm_df),
    "sensitivity": _records(sens_df),
    "voltage_step": _records(step_df),
    "fault_level": _records(fl_df),
}
with open(OUT_DIR / "study2_results.json", "w", encoding="utf-8") as fh:
    json.dump(results2, fh, indent=2)
print(report)
