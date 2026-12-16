"""
Data-centre dynamic stability, grid strength & fault ride-through SCREENING study (Phase 3: 50 MW)
======================================================================================
Extension to Study 2 (zero steady-state overlap). Uses pandapower IEC 60909 for grid strength
(SCR / ESCR -> EMT/PSCAD screening trigger) and a pure-Python RK4 RMS time-domain solver
for Fault Ride-Through (LVRT), cooling-motor FIDVR / stall, UPS dropout, and Active Power Recovery.

Cases (50 MW Phase 3, PF 0.98: 37.5 MW UPS + 12.5 MW cooling induction motors)
  Case 1: Option A (33 kV, Intact)     - Legacy UPS (trips < 0.80 pu for > 40 ms), 140 ms fault
  Case 2: Option A (33 kV, Intact)     - FRT-Compliant UPS, 140 ms fault
  Case 3: Option A (33 kV, Fault+N-1)  - FRT-Compliant UPS, 180 ms fault clearing T1 (FIDVR test)
  Case 4: Option B (132 kV, Fault+N-1) - FRT-Compliant UPS, 180 ms fault clearing DT1
  Case 5: Option C (33 kV+FFCI, F+N-1) - FRT-Compliant UPS + 20 MVA BESS fast Q (Kq = 8.0), clearing T1

All data ILLUSTRATIVE. Requires: pandapower, matplotlib, tabulate.
Run: python dc_dynamic_frt_study.py   (saves ./Output/study3_results.json for the dashboard)
"""
import json
import datetime
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.shortcircuit as sc
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

try:
    BASE_DIR = Path(__file__).resolve().parent
except NameError:
    BASE_DIR = Path.cwd()
OUT_DIR = BASE_DIR / "Output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- assumptions (aligned with Study 2)
DC_MW = 50.0
UPS_MW = 37.5                     # 75 % IT/UPS load
MOT_MW = 12.5                     # 25 % cooling chiller/pump induction motors
MOT_MVA = 15.0                    # motor rated MVA base
EXIST_PEAK = 35.0                 # existing PRI33 winter-peak load (MW)
NEARBY_IBR_MW = 65.0              # Study 1 nearby 45 MW solar + 20 MW BESS at PRI33 (for ESCR)
FLEX_MVA = 20.0                   # Option C BESS inverter capability for FFCI
SCR_EMT_LIM = 3.0                 # weak-grid threshold triggering EMT (PSCAD) assessment
APR_LIM_PCT = 90.0                # active power recovery >= 90 % within 500 ms post-clearance
V_LVRT_05S = 0.85                 # LVRT voltage-against-time shoulder at +0.46 s post-clearance
V_REC_TARGET = 0.90               # post-fault voltage recovery target by +1.26 s (pu)

# Network impedances on 100 MVA base (exact match to Study 2 parameters)
S_BASE = 100.0
Z_GRID_MIN = 0.003317 + 1j * 0.033168   # 3000 MVA min fault level, R/X = 0.1
Z_T_60 = 0.006667 + 1j * 0.208227       # single 60 MVA 132/33 kV, vk=12.5%, vkr=0.4%
Z_CAB_1C = 0.006474 + 1j * 0.013774     # single 33 kV circuit (2 parallel 3 km 630mm2)
Z_OHL_1C = 0.002583 + 1j * 0.013774     # single 132 kV OHL (6 km)
Z_DT_80 = 0.005000 + 1j * 0.156170      # single 80 MVA 132/33 kV, vk=12.5%, vkr=0.4%
Y_EXIST = (EXIST_PEAK - 1j * EXIST_PEAK * 0.2) / S_BASE


def build_sc_net(option, n1_outage=None):
    """Minimal Study 2 topology for IEC 60909 minimum fault-level / SCR extraction."""
    net = pp.create_empty_network(name=f"S3 Opt {option}")
    gsp = pp.create_bus(net, 132, name="GSP132")
    pri = pp.create_bus(net, 33, name="PRI33")
    dc = pp.create_bus(net, 33, name="DC33")
    pp.create_ext_grid(net, gsp, vm_pu=1.0, s_sc_max_mva=5000, s_sc_min_mva=3000, rx_max=0.1, rx_min=0.1)

    def trafo(hv, lv, mva, name):
        pp.create_transformer_from_parameters(
            net, hv, lv, sn_mva=mva, vn_hv_kv=132, vn_lv_kv=33, vkr_percent=0.4, vk_percent=12.5,
            pfe_kw=30, i0_percent=0.1, tap_side="hv", tap_neutral=0, tap_min=-9, tap_max=9,
            tap_step_percent=1.4, tap_pos=0, name=name)

    trafo(gsp, pri, 60, "T1"); trafo(gsp, pri, 60, "T2")
    if option in ("A", "C"):
        for i in (1, 2):
            pp.create_line_from_parameters(net, pri, dc, length_km=3.0, r_ohm_per_km=0.047,
                                           x_ohm_per_km=0.100, c_nf_per_km=230, max_i_ka=0.50,
                                           parallel=2, name=f"C{i}")
    else:
        dc132 = pp.create_bus(net, 132, name="DC132")
        for i in (1, 2):
            pp.create_line_from_parameters(net, gsp, dc132, length_km=6.0, r_ohm_per_km=0.075,
                                           x_ohm_per_km=0.400, c_nf_per_km=9, max_i_ka=0.60,
                                           name=f"L{i}")
        trafo(dc132, dc, 80, "DT1"); trafo(dc132, dc, 80, "DT2")

    net.line["endtemp_degree"] = 90.0 if option in ("A", "C") else 80.0
    if n1_outage:
        tbl = net.line if n1_outage in set(net.line.name) else net.trafo
        tbl.loc[tbl.name == n1_outage, "in_service"] = False
    return net


# ---------------------------------------------------------------- 1. Grid Strength (SCR & ESCR)
scr_rows = []
for opt, n1_branch in [("A", "T1"), ("B", "DT1"), ("C", "T1")]:
    for state, out in [("Intact", None), (f"N-1 ({n1_branch} out)", n1_branch)]:
        n = build_sc_net(opt, out)
        sc.calc_sc(n, case="min", ip=False)
        dc_idx = n.bus.index[n.bus.name == "DC33"][0]
        ssc_mva = float(np.sqrt(3) * 33.0 * n.res_bus_sc.loc[dc_idx, "ikss_ka"])
        scr = ssc_mva / DC_MW
        coup = 0.94 if opt in ("A", "C") else 0.15
        escr = ssc_mva / (DC_MW + NEARBY_IBR_MW * coup)
        scr_rows.append({
            "Option": opt, "Network State": state, "Ssc min (MVA)": ssc_mva,
            "SCR (DC only)": scr, "ESCR (incl. nearby IBR)": escr,
            "EMT / PSCAD Trigger": "Required (Weak)" if min(scr, escr) < SCR_EMT_LIM else "RMS Screening OK",
            "Pass Threshold": min(scr, escr) >= SCR_EMT_LIM,
        })
scr_df = pd.DataFrame(scr_rows)


# ---------------------------------------------------------------- 2. Dynamic FRT & FIDVR Model (RK4)
def thevenin(option, n1=False):
    if option in ("A", "C"):
        z_t = Z_T_60 if n1 else (Z_T_60 / 2.0)
        z_pri = Z_GRID_MIN + z_t
        z_th_pri = z_pri / (1.0 + z_pri * Y_EXIST)
        z_th = z_th_pri + (Z_CAB_1C / 2.0)
    else:
        z_dt = Z_DT_80 if n1 else (Z_DT_80 / 2.0)
        z_th = Z_GRID_MIN + (Z_OHL_1C / 2.0) + z_dt
    return z_th


# Induction motor parameters on MOT_MVA base (representing HVAC chiller/compressor plant)
R_S, X_S, X_M, R_R, X_R, H_MOT = 0.015, 0.075, 3.0, 0.011, 0.085, 0.16
T_M0 = MOT_MW / MOT_MVA


def motor_ym_te(s, v_mag):
    """Induction motor admittance (on 100 MVA base) & electromagnetic torque (on MOT_MVA base)."""
    s_eff = max(float(s), 1e-4)
    z_rot = (R_R / s_eff) + 1j * X_R
    z_sh = (1j * X_M * z_rot) / (1j * X_M + z_rot)
    z_tot = R_S + 1j * X_S + z_sh
    y_m_pu = (MOT_MVA / S_BASE) / z_tot
    i_rot_sq = (v_mag / abs(z_tot)) ** 2 * (abs(1j * X_M / (1j * X_M + z_rot)) ** 2)
    te = i_rot_sq * (R_R / s_eff)
    return y_m_pu, te


def motor_tm(s):
    """Constant-pressure chiller/compressor torque characteristic."""
    w = max(0.0, 1.0 - float(s))
    return T_M0 * (0.70 + 0.30 * (w ** 2))


# Solve exact initial slip s0 at V = 1.00 pu
lo, hi = 0.001, 0.15
for _ in range(30):
    mid = 0.5 * (lo + hi)
    _, te0 = motor_ym_te(mid, 1.0)
    lo, hi = (mid, hi) if te0 < T_M0 else (lo, mid)
S0 = 0.5 * (lo + hi)
YM0, _ = motor_ym_te(S0, 1.0)


def solve_vdc(e_th, z_th, y_m, p_ups_pu, i_q_pu):
    """Solve scalar root h(v) = |v*(1 + z_th*y_m) + z_th*(i_ups(v) + j*i_q)| - |e_th| = 0."""
    e_mag = abs(e_th)
    i_ups_max = 1.15 * (UPS_MW / S_BASE)

    def i_ups(v):
        if p_ups_pu <= 0.0:
            return 0.0
        taper = min(v / 0.12, 1.0)
        return min(p_ups_pu / max(v, 0.05), i_ups_max) * taper

    def h(v):
        iu = i_ups(v)
        return abs(v * (1.0 + z_th * y_m) + z_th * (iu + 1j * i_q_pu)) - e_mag

    grid = np.linspace(0.01, 1.35, 45)
    vals = [h(v) for v in grid]
    a, b = 0.01, 1.35
    found = False
    for k in range(len(grid) - 1, 0, -1):
        if vals[k - 1] <= 0.0 <= vals[k]:
            a, b = grid[k - 1], grid[k]
            found = True
            break
    if not found:
        v_sol = float(grid[int(np.argmin(np.abs(vals)))])
    else:
        for _ in range(25):
            m = 0.5 * (a + b)
            if h(m) <= 0.0:
                a = m
            else:
                b = m
        v_sol = 0.5 * (a + b)

    iu_sol = i_ups(v_sol)
    v_c = e_th / (1.0 + z_th * (y_m + (iu_sol + 1j * i_q_pu) / max(v_sol, 0.02)))
    return abs(v_c), v_c, iu_sol


def gb_lvrt_envelope(t, t_fault=0.10, t_clear=0.24):
    """Illustrative generator-style LVRT voltage-against-time envelope used as a reference (not a confirmed GB demand requirement)."""
    if t < t_fault:
        return 0.90
    if t < t_clear:
        return 0.10
    dt = t - t_clear
    if dt <= 0.50:
        return 0.85 * (dt / 0.10) if dt < 0.10 else 0.85
    if dt <= 1.26:
        return 0.85 + 0.05 * ((dt - 0.50) / 0.76)
    return 0.90


def simulate_frt(label, option, ups_mode="FRT", fault_ms=140, n1_after=False, ffci=False, v_fault=0.14, h_mot=None):
    H_use = H_MOT if h_mot is None else h_mot      # motor + load inertia (s); varied in the sensitivity runs
    z_intact = thevenin(option, n1=False)
    z_post = thevenin(option, n1=n1_after)
    i_pre = (YM0 + (UPS_MW / S_BASE))
    e_th0 = 1.00 * (1.0 + z_intact * i_pre)

    t_f, t_c = 0.10, 0.10 + fault_ms / 1000.0
    dt, t_end = 0.002, 2.00
    steps = int(round(t_end / dt))

    s = S0
    iq = 0.0
    p_ups_pu = UPS_MW / S_BASE
    ups_tripped = False
    uv_timer = 0.0
    p_ups_target = UPS_MW / S_BASE

    ts, vs, ps, slips, qbs = [], [], [], [], []

    def derivs(s_st, iq_st, e_cur, z_cur, p_u):
        ym, _ = motor_ym_te(s_st, 1.0)
        vm, _, _ = solve_vdc(e_cur, z_cur, ym, p_u, iq_st)
        _, te = motor_ym_te(s_st, vm)
        ds = (motor_tm(s_st) - te) / (2.0 * H_use)
        if ffci:
            dv = max(0.0, 1.00 - vm - 0.02)   # 2 % deadband, Kq = 8.0 on 20 MVA base -> full 22 MVAr by 0.84 pu
            iq_cmd = min(8.0 * dv * (FLEX_MVA / S_BASE), 1.10 * (FLEX_MVA / S_BASE))
            diq = (iq_cmd - iq_st) / 0.020
        else:
            diq = 0.0
        return ds, diq

    for k in range(steps + 1):
        t = k * dt
        if t < t_f:
            e_cur, z_cur = e_th0, z_intact
        elif t < t_c:
            e_cur, z_cur = v_fault * (e_th0 / abs(e_th0)), z_intact
        else:
            e_cur, z_cur = e_th0, z_post

        ym, _ = motor_ym_te(s, 1.0)
        vm, vc, iu = solve_vdc(e_cur, z_cur, ym, p_ups_pu, iq)
        p_mot_mw = (vc * np.conj(ym * vc)).real * S_BASE
        p_tot_mw = p_mot_mw + vm * iu * S_BASE
        q_bess_mvar = vm * iq * S_BASE

        ts.append(t); vs.append(vm); ps.append(p_tot_mw)
        slips.append(s * 100.0); qbs.append(q_bess_mvar)

        if k == steps:
            break

        k1s, k1q = derivs(s, iq, e_cur, z_cur, p_ups_pu)
        k2s, k2q = derivs(np.clip(s + 0.5 * dt * k1s, 0.0, 1.0), iq + 0.5 * dt * k1q, e_cur, z_cur, p_ups_pu)
        k3s, k3q = derivs(np.clip(s + 0.5 * dt * k2s, 0.0, 1.0), iq + 0.5 * dt * k2q, e_cur, z_cur, p_ups_pu)
        k4s, k4q = derivs(np.clip(s + dt * k3s, 0.0, 1.0), iq + dt * k3q, e_cur, z_cur, p_ups_pu)
        s = float(np.clip(s + (dt / 6.0) * (k1s + 2 * k2s + 2 * k3s + k4s), 0.0, 1.0))
        iq = float(max(0.0, iq + (dt / 6.0) * (k1q + 2 * k2q + 2 * k3q + k4q)))

        if ups_mode == "Legacy":
            if vm < 0.80:
                uv_timer += dt
                if uv_timer >= 0.040:
                    ups_tripped = True
            else:
                uv_timer = 0.0
            p_ups_pu = 0.0 if ups_tripped else p_ups_target
        else:
            if t >= t_c and vm >= 0.70:
                p_ups_pu = min(p_ups_target, p_ups_pu + (p_ups_target / 0.15) * dt)
            elif t_f <= t < t_c:
                p_ups_pu = min(p_ups_target, max(0.08, vm * p_ups_target))

    ts, vs, ps, slips, qbs = map(np.array, (ts, vs, ps, slips, qbs))
    post = ts >= t_c
    v_min_post = float(vs[post].min())
    v_07 = float(np.interp(t_c + 0.46, ts, vs))
    v_126 = float(np.interp(t_c + 1.26, ts, vs))
    idx_rec = np.where(post & (vs >= V_REC_TARGET))[0]
    rec_time = float(ts[idx_rec[0]] - t_c) if len(idx_rec) and vs[-1] >= V_REC_TARGET else None
    p_at_500ms = float(np.interp(t_c + 0.50, ts, ps))
    apr_pct = 100.0 * p_at_500ms / float(ps[0])
    max_slip = float(slips.max())
    stalled = bool(slips[-1] > 40.0 or vs[-1] < 0.85)
    compliant = bool((not stalled) and (v_07 >= V_LVRT_05S) and (v_126 >= V_REC_TARGET) and (apr_pct >= APR_LIM_PCT))

    summary = {
        "Case": label,
        "Option": option,
        "UPS Mode": ups_mode,
        "Event": f"{fault_ms} ms fault" + (" + N-1" if n1_after else " (Intact)"),
        "Min Post-Fault V (pu)": v_min_post,
        "V @ +0.46s (pu)": v_07,
        "V @ +1.26s (pu)": v_126,
        "Recovery to 0.90pu (s)": round(rec_time, 3) if rec_time is not None else None,
        "P Recovery @ 0.5s (%)": apr_pct,
        "Max Motor Slip (%)": max_slip,
        "Motor Stalled": stalled,
        "Compliant": compliant,
    }
    step_ds = 10
    waveform = {
        "case": label,
        "t": np.round(ts[::step_ds], 3).tolist(),
        "v_dc": np.round(vs[::step_ds], 4).tolist(),
        "p_mw": np.round(ps[::step_ds], 2).tolist(),
        "slip_pct": np.round(slips[::step_ds], 2).tolist(),
        "q_bess_mvar": np.round(qbs[::step_ds], 2).tolist(),
    }
    return summary, waveform


CASES_DEF = [
    ("C1: Opt A Intact (Legacy UPS)", "A", "Legacy", 140, False, False),
    ("C2: Opt A Intact (FRT UPS)", "A", "FRT", 140, False, False),
    ("C3: Opt A Fault+N1 T1 (FRT UPS)", "A", "FRT", 180, True, False),
    ("C4: Opt B Fault+N1 DT1 (FRT UPS)", "B", "FRT", 180, True, False),
    ("C5: Opt C Fault+N1 T1 (FRT + FFCI)", "C", "FRT", 180, True, True),
]

frt_rows, waveforms = [], []
for args in CASES_DEF:
    sm, wf = simulate_frt(*args)
    frt_rows.append(sm)
    waveforms.append(wf)
frt_df = pd.DataFrame(frt_rows)

# ---------------------------------------------------------------- 3. Sensitivity of the stall result
# The base-case stall verdict depends on two assumed inputs: motor + load inertia H and the retained voltage
# at the fault. Re-run the three fault + N-1 cases (C3, C4, C5) across a plausible range of both.
SENS_H = (H_MOT, 0.50, 1.00)      # s
SENS_V = (0.14, 0.30)             # pu retained voltage during the fault
sens_rows = []
for args in CASES_DEF[2:]:
    for h in SENS_H:
        for vf in SENS_V:
            sm, _ = simulate_frt(*args, v_fault=vf, h_mot=h)
            sens_rows.append({
                "Case": sm["Case"].split(":")[0], "Option": sm["Option"], "H (s)": h, "Retained V (pu)": vf,
                "Min Post-Fault V (pu)": sm["Min Post-Fault V (pu)"], "Max Motor Slip (%)": sm["Max Motor Slip (%)"],
                "Motor Stalled": sm["Motor Stalled"], "Compliant": sm["Compliant"]})
sens_df = pd.DataFrame(sens_rows)


def opt_headline(opt):
    sub = sens_df[sens_df.Option == opt]
    min_escr = scr_df[scr_df.Option == opt]["ESCR (incl. nearby IBR)"].min()
    n_stall, n_all = int(sub["Motor Stalled"].sum()), len(sub)
    base = bool(sub[(sub["H (s)"] == H_MOT) & (sub["Retained V (pu)"] == 0.14)]["Motor Stalled"].iloc[0])
    return {
        "Option": f"Option {opt}",
        "Min ESCR (N-1)": round(float(min_escr), 2),
        "EMT / PSCAD Need": (f"Not triggered by SCR rule (min ESCR {min_escr:.2f} vs {SCR_EMT_LIM:.1f})" if min_escr >= SCR_EMT_LIM
                             else f"Triggered (min ESCR {min_escr:.2f} < {SCR_EMT_LIM:.1f})"),
        "Stall risk (N-1 sensitivity)": f"{n_stall}/{n_all} cases stall (base case: {'stalls' if base else 'rides through'})",
        "Passes all sensitivity cases": bool(sub["Compliant"].all()),
    }


headline_df = pd.DataFrame([opt_headline(o) for o in "ABC"])

# ---------------------------------------------------------------- 4. Model checks (assurance)
_x = (S_BASE / 3000.0) / np.sqrt(1.01)
_zt = lambda mva: complex(0.4, np.sqrt(12.5 ** 2 - 0.4 ** 2)) / 100.0 * S_BASE / mva
_ref = {"Grid (min)": (Z_GRID_MIN, complex(0.1 * _x, _x)), "T 60 MVA": (Z_T_60, _zt(60.0)),
        "Cable circuit": (Z_CAB_1C, complex(0.047, 0.100) * 3.0 / 2.0 * S_BASE / 33.0 ** 2),
        "OHL 6 km": (Z_OHL_1C, complex(0.075, 0.400) * 6.0 * S_BASE / 132.0 ** 2), "DT 80 MVA": (Z_DT_80, _zt(80.0))}
_worst = max(abs(a - b) / abs(b) for a, b in _ref.values()) * 100.0
_ssc = lambda o: float(scr_df[(scr_df.Option == o) & (scr_df["Network State"] == "Intact")]["Ssc min (MVA)"].iloc[0])
_hand_A = S_BASE / abs(Z_GRID_MIN + Z_T_60 / 2 + Z_CAB_1C / 2)
_hand_B = S_BASE / abs(Z_GRID_MIN + Z_OHL_1C / 2 + Z_DT_80 / 2)
_, _te0 = motor_ym_te(S0, 1.0)
val_df = pd.DataFrame([
    {"Check": "Hard-coded pu impedances vs first-principles (worst of 5), %", "Model value": _worst, "Reference": 0.0,
     "Difference (%)": _worst, "Pass": bool(_worst < 1.0)},
    {"Check": "Option A min fault level at DC33 (MVA): hand Thevenin vs pandapower", "Model value": _hand_A, "Reference": _ssc("A"),
     "Difference (%)": 100 * (_hand_A - _ssc("A")) / _ssc("A"), "Pass": bool(abs(_hand_A - _ssc("A")) / _ssc("A") < 0.05)},
    {"Check": "Option B min fault level at DC33 (MVA): hand Thevenin vs pandapower", "Model value": _hand_B, "Reference": _ssc("B"),
     "Difference (%)": 100 * (_hand_B - _ssc("B")) / _ssc("B"), "Pass": bool(abs(_hand_B - _ssc("B")) / _ssc("B") < 0.05)},
    {"Check": "Motor starts in equilibrium: Te(s0) vs load torque (pu)", "Model value": _te0, "Reference": T_M0,
     "Difference (%)": 100 * (_te0 - T_M0) / T_M0, "Pass": bool(abs(_te0 - T_M0) / T_M0 < 0.001 and 0.002 < S0 < 0.03)},
])
stall = {o: (int(sens_df[sens_df.Option == o]["Motor Stalled"].sum()), int((sens_df.Option == o).sum())) for o in "ABC"}
min_escr_all = float(scr_df["ESCR (incl. nearby IBR)"].min())
apr_legacy = float(frt_df.iloc[0]["P Recovery @ 0.5s (%)"])

# ---------------------------------------------------------------- outputs
scr_df.to_csv(OUT_DIR / "dc_results_scr.csv", index=False)
sens_df.to_csv(OUT_DIR / "dc_results_sensitivity.csv", index=False)
frt_df.to_csv(OUT_DIR / "dc_results_frt_summary.csv", index=False)

fig, ax = plt.subplots(1, 2, figsize=(12.5, 4.3))
for wf in waveforms:
    ax[0].plot(wf["t"], wf["v_dc"], lw=1.8, label=wf["case"])
    ax[1].plot(wf["t"], wf["p_mw"], lw=1.8, label=wf["case"])
t_env = np.linspace(0, 2.0, 201)
ax[0].plot(t_env, [gb_lvrt_envelope(t) for t in t_env], "k--", lw=1.2, label="LVRT envelope")
ax[0].axhline(V_REC_TARGET, ls=":", c="grey")
ax[0].set_title("DC 33 kV Voltage Recovery (pu)"); ax[0].set_xlabel("Time (s)"); ax[0].set_ylim(0, 1.1)
ax[0].legend(fontsize=7, loc="lower right")
ax[1].axhline(DC_MW * 0.90, ls="--", c="k", label="90 % APR target")
ax[1].set_title("DC Active Power Recovery (MW)"); ax[1].set_xlabel("Time (s)"); ax[1].set_ylim(0, 60)
ax[1].legend(fontsize=7, loc="lower right")
plt.tight_layout(); plt.savefig(OUT_DIR / "dc_dynamic_charts.png", dpi=130)

# ---------------------------------------------------------------- report
def md(df, f=".2f"):
    return df.to_markdown(index=False, floatfmt=f)


report = f"""# Data Centre Dynamic Stability, Grid Strength & FRT Study - Phase 3 ({DC_MW:.0f} MW)
*Illustrative data - extension to Study 2 (pandapower IEC 60909 + Python RK4 RMS dynamic model).*

## 1. Purpose (Non-Redundant Extension of Study 2)
Study 2 assessed steady-state N-1, firm MW capacity, switching steps, and static fault level.
This study tests what steady-state power flow cannot see: **grid strength (SCR/ESCR for EMT screening)**,
**UPS Fault Ride-Through vs. demand dropout**, **cooling-motor FIDVR / stalling**, and **Active Power Recovery**.

## 2. Headline Comparison
{md(headline_df)}

## 3. Grid Strength & EMT / PSCAD Screening (IEC 60909 Min Fault Level)
{md(scr_df)}

*Indicative only: SCR/ESCR are generator-converter metrics, applied here to the data centre's grid-following front end. ESCR uses assumed coupling factors (0.94 same primary / 0.15 via 132 kV) to Study 1's plant, not a calculated value.*

## 4. Dynamic Ride-Through & FIDVR Simulation (RK4 time-domain, base assumptions)
{md(frt_df)}

A blank "Recovery to 0.90pu" means the voltage did not recover within the 2 s window. "Compliant" means the illustrative screening criteria were met; it is not a confirmed Grid Code requirement for demand.

## 5. Sensitivity of the Stall Result (inertia H, retained fault voltage)
{md(sens_df)}

## 6. Model Checks (assurance)
{md(val_df, ".3f")}

## 7. Key Engineering Conclusions (screening level)
1. **A legacy UPS trip is a system-security risk:** in Case 1 (140 ms fault) it transfers to battery (< 0.80 pu for > 40 ms), dropping {UPS_MW:.1f} MW of demand and recovering about {apr_legacy:.0f} % of active power at +500 ms (screening target {APR_LIM_PCT:.0f} %). Whether a demand fault ride-through requirement applies must be confirmed with the DNO / NESO; generator clauses such as ECC.6.3.15 do not directly apply to demand.
2. **The cooling-motor stall result depends on assumptions:** Option A stalls in the base case (180 ms fault + T1 outage), but only {stall['A'][0]} of {stall['A'][1]} sensitivity cases stall; Option B {stall['B'][0]} of {stall['B'][1]}, Option C {stall['C'][0]} of {stall['C'][1]}. Motor inertia and the retained voltage at the fault must be confirmed from vendor and network data before drawing a verdict.
3. **Option differences are real but modest here:** Option B (higher strength at 132 kV) and Option C (20 MVA fast reactive injection) both give a higher post-fault voltage than Option A in the same event.
4. **EMT / PSCAD:** the minimum ESCR is {min_escr_all:.2f} (N-1) against the {SCR_EMT_LIM:.1f} rule, so the SCR screen is {"not triggered" if min_escr_all >= SCR_EMT_LIM else "triggered"}. The coupling factors are assumed, and detailed converter / PLL verification in PSCAD is still recommended for the UPS front end.
"""
open(OUT_DIR / "dc_dynamic_report.md", "w", encoding="utf-8").write(report)

# ---------------------------------------------------------------- JSON results (read by the dashboard)
def _records(df):
    return json.loads(df.round(4).to_json(orient="records"))


results3 = {
    "study": "Study 3 - 50 MW data centre dynamic stability, SCR & FRT compliance",
    "generated": datetime.datetime.now().isoformat(timespec="seconds"),
    "pandapower_version": pp.__version__,
    "assumptions": {
        "DC_MW": DC_MW, "UPS_MW": UPS_MW, "MOT_MW": MOT_MW, "FLEX_MVA": FLEX_MVA,
        "SCR_EMT_LIM": SCR_EMT_LIM, "APR_LIM_PCT": APR_LIM_PCT,
        "V_LVRT_05S": V_LVRT_05S, "V_REC_TARGET": V_REC_TARGET,
    },
    "headline": _records(headline_df),
    "sensitivity": _records(sens_df),
    "validation": _records(val_df),
    "scr": _records(scr_df),
    "frt_summary": _records(frt_df),
    "waveforms": waveforms,
}
with open(OUT_DIR / "study3_results.json", "w", encoding="utf-8") as fh:
    json.dump(results3, fh, indent=2)
print(report)