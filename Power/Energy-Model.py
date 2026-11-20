#!/usr/bin/env python3
"""
Energy budget and battery-life model: camshaft-driven undulating-fin reef robot.

Robot: 7 rays per side (14 total), sinusoidal fin motion, body 2 ft x 1 ft x 0.5 ft,
Raspberry Pi 5 + Hailo-8L AI Kit + Teensy 4.1, depth and speed sensors.

Everything marked ASSUMPTION is a placeholder to replace with CAD values or bench
measurements. The model is deliberately simple so every number can be traced.

Structure
  electrical draw = hotel loads (compute, sensors, lights) / converter efficiency
                  + fin drive electrical power
  fin drive power = (blade-element hydrodynamic power * (1 + membrane overhead)
                     + camshaft friction) / drive efficiency
  thrust needed   = body drag + tether drag at the target speed (Lighthill-style
                    ribbon-fin thrust, scaled by a 3-D loss factor kappa_T)
"""
import math
import random
import statistics

RHO = 1025.0  # seawater density, kg/m^3
INCH_TO_M = 0.0254

BASE = dict(
    # ---- fin geometry (Taken from Fin CAD class) ----
    n_rays=6,                        # fins=6 per side (12 total)
    n_fins=2,                        # port + starboard fins
    L_fin=24 * INCH_TO_M,            # 0.6096 m (24 in hull length)
    ray_len=6 * INCH_TO_M,           # 0.1524 m (6 in fin width)
    theta_max_deg=15.0,              # 15 deg articulation angle
    waves_per_fin=(120.0 * 6) / 360.0,  # 2.0 full waves along the fin (120 deg clock angle * 6 rays)
    # ---- hydrodynamics (UPDATED from cylindrical hull model) ----
    Cd_body=0.83,                    # flat-faced cylinder approximation (H=24 in, D=12 in)
    A_front=math.pi * (6 * INCH_TO_M) ** 2,  # 0.0730 m^2 cylindrical cross-section
    Cd_tether=1.2,
    tether_d=0.006,
    tether_Leff=3.0,                 # effective cross-flow tether length, m
    kappa_T=0.5,                     # 3-D / finite-fin loss factor on ideal Lighthill thrust
    CD_ray=1.2,                      # flat-plate normal drag coefficient for a swinging ray
    # ---- drive ----
    eps_mem=0.30,                    # extra power to flex membrane/rays, fraction of hydrodynamic power
    tau_fric=0.03,                   # camshaft friction torque per shaft, N*m (seals, followers, bearings)
    n_shafts=2,                      # one camshaft per side
    eta_drive=0.49,                  # motor 0.70 * gearbox 0.85 * cam/linkage 0.90 * driver 0.92
    p_drive_idle=0.4,                # driver quiescent power while fins run, W
    f_max=200.0 / 60.0,              # 3.33 Hz max camshaft speed (200 RPM from Henry's model)
    # ---- electronics at the 5 V rail, W (datasheet/measurement typicals) ----
    pi=5.5,                          # Pi 5: ~3 W idle, up to ~8.8 W at full load
    hailo=1.5,                       # Hailo-8L: 1.5 W typical, ~2.5 W sustained peak
    teensy=0.4,                      # Teensy 4.1 plus motor-driver logic (ASSUMPTION)
    camera=1.0,                      # one camera module (ASSUMPTION)
    sensors=0.2,                     # depth + speed + IMU
    tether_link=1.0,                 # Ethernet PHY / media converter on the robot (ASSUMPTION)
    lights=10.0,                     # LED lighting, W (ASSUMPTION)
    conv_eff=0.90,
    batt_eff=0.97,
    # ---- battery ----
    usable=0.85,
    reserve=0.30,
    # ---- mission ----
    U_cruise=0.25,
    U_hold=0.05,
    U_transit=0.15,
    duty_cruise=0.75,
)

PACKS_WH = {"100 Wh": 100.0, "150 Wh": 150.0, "266 Wh": 266.0}


def drag(U, p):
    body = 0.5 * RHO * p["Cd_body"] * p["A_front"] * U ** 2
    tether = 0.5 * RHO * p["Cd_tether"] * p["tether_d"] * p["tether_Leff"] * U ** 2
    return body + tether


def thrust(f, U, p):
    b = p["ray_len"]
    a = b * math.sin(math.radians(p["theta_max_deg"]))   # tip lateral amplitude
    lam = p["L_fin"] / p["waves_per_fin"]
    k = 2 * math.pi / lam
    c = f * lam
    if c <= U:
        return 0.0
    m = RHO * math.pi * b ** 2 / 4.0                      # added mass per length
    return p["kappa_T"] * p["n_fins"] * 0.25 * m * a ** 2 * k ** 2 * (c ** 2 - U ** 2)


def blade_power(f, p):
    b = p["ray_len"]
    th = math.radians(p["theta_max_deg"])
    w = 2 * math.pi * f
    dx = p["L_fin"] / p["n_rays"]
    per_ray = 0.5 * RHO * p["CD_ray"] * dx * (th * w) ** 3 * (4 / (3 * math.pi)) * b ** 4 / 4.0
    return p["n_fins"] * p["n_rays"] * per_ray


def fin_elec(f, p):
    if f <= 0:
        return 0.0
    w = 2 * math.pi * f
    shaft = blade_power(f, p) * (1 + p["eps_mem"]) + p["tau_fric"] * w * p["n_shafts"]
    return shaft / p["eta_drive"] + p["p_drive_idle"]


def solve_f(U, p):
    """camshaft Hz needed for thrust = drag at speed U; None if beyond f_max."""
    D = drag(U, p)
    if U <= 0 or D <= 0:
        return 0.0
    if thrust(p["f_max"], U, p) < D:
        return None
    lo, hi = 0.0, p["f_max"]
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if thrust(mid, U, p) < D else (lo, mid)
    return hi


def max_speed(p, U_cap=2.0):
    lo, hi = 0.0, U_cap
    for _ in range(60):
        mid = (lo + hi) / 2
        if thrust(p["f_max"], mid, p) >= drag(mid, p):
            lo = mid
        else:
            hi = mid
    return lo


def fin_state(U_target, p):
    f = solve_f(U_target, p)
    if f is not None:
        return dict(U=U_target, f=f, P=fin_elec(f, p), limited=False)
    U = max_speed(p)
    return dict(U=U, f=p["f_max"], P=fin_elec(p["f_max"], p), limited=True)


def hotel(p, active=True):
    if active:
        p5 = p["pi"] + p["hailo"] + p["teensy"] + p["camera"] + p["sensors"] + p["tether_link"]
        lights = p["lights"]
    else:  # on deck: booted, idle, no lights, no inference
        p5 = 3.0 + 0.5 + p["teensy"] + 0.5 + p["sensors"] + p["tether_link"]
        lights = 0.0
    return p5 / p["conv_eff"], lights / p["conv_eff"]


def breakdown(p):
    """Battery-side power (W) for each mode, split by component."""
    h5, hl = hotel(p)
    out = {}
    for name, U in (("cruise", p["U_cruise"]), ("transit", p["U_transit"]), ("hold", p["U_hold"])):
        st = fin_state(U, p)
        out[name] = dict(U=st["U"], f=st["f"], limited=st["limited"],
                         compute_sensors=h5 / p["batt_eff"], lights=hl / p["batt_eff"],
                         fin=st["P"] / p["batt_eff"])
    d5, _ = hotel(p, active=False)
    out["deck"] = dict(U=0, f=0, limited=False, compute_sensors=d5 / p["batt_eff"], lights=0.0, fin=0.0)
    for v in out.values():
        v["total"] = v["compute_sensors"] + v["lights"] + v["fin"]
    return out


def survey_avg_power(p):
    b = breakdown(p)
    return p["duty_cruise"] * b["cruise"]["total"] + (1 - p["duty_cruise"]) * b["hold"]["total"]


def endurance_h(pack_wh, P, p, with_reserve=True):
    e = pack_wh * p["usable"] * ((1 - p["reserve"]) if with_reserve else 1.0)
    return e / P


def survey_distance_m(pack_wh, p):
    """metres of cruise track per pack (with reserve), using achieved cruise speed."""
    P = survey_avg_power(p)
    hours = endurance_h(pack_wh, P, p)
    U = breakdown(p)["cruise"]["U"]
    return hours * 3600.0 * p["duty_cruise"] * U


def cost_of_transport_wh_per_km(p):
    b = breakdown(p)["cruise"]
    return b["total"] / b["U"] / 3.6   # W / (m/s) = J/m ; J/m * 1000/3600 = Wh/km


def dive_energy_wh(p, plan=(("deck", 5), ("transit", 3.3), ("survey", 40), ("transit", 3.3), ("deck", 3))):
    b = breakdown(p)
    total = 0.0
    for mode, minutes in plan:
        if mode == "survey":
            P = survey_avg_power(p)
        else:
            P = b[mode]["total"]
        total += P * minutes / 60.0
    return total, sum(m for _, m in plan)


SCENARIOS = {
    "Low (best case)": dict(Cd_body=0.5, kappa_T=0.7, eps_mem=0.10, eta_drive=0.60, tau_fric=0.01,
                            tether_Leff=0.0, pi=3.5, hailo=1.5, camera=1.0, lights=5.0),
    "Base": dict(),
    "High (worst case)": dict(Cd_body=1.0, kappa_T=0.35, eps_mem=0.60, eta_drive=0.35, tau_fric=0.06,
                              tether_Leff=10.0, pi=8.8, hailo=2.5, camera=2.0, lights=20.0),
}


def scen(over):
    p = dict(BASE)
    p.update(over)
    return p


def report():
    print("=" * 72)
    print("BASE-CASE POWER BREAKDOWN (battery side, W)")
    print("=" * 72)
    p = scen({})
    b = breakdown(p)
    print(f"{'mode':<9}{'speed m/s':>10}{'cam Hz':>8}{'compute+sens':>14}{'lights':>8}{'fins':>8}{'TOTAL':>8}")
    for m in ("deck", "hold", "transit", "cruise"):
        v = b[m]
        print(f"{m:<9}{v['U']:>10.2f}{v['f']:>8.2f}{v['compute_sensors']:>14.1f}{v['lights']:>8.1f}"
              f"{v['fin']:>8.1f}{v['total']:>8.1f}")
    print(f"survey average ({int(p['duty_cruise']*100)}% cruise / {int((1-p['duty_cruise'])*100)}% hold): "
          f"{survey_avg_power(p):.1f} W")
    print(f"still-water top speed at {p['f_max']} Hz: {max_speed(p):.2f} m/s")
    print(f"drag at cruise: {drag(p['U_cruise'], p):.2f} N "
          f"(body {0.5*RHO*p['Cd_body']*p['A_front']*p['U_cruise']**2:.2f} N, tether rest)")

    print()
    print("=" * 72)
    print("SCENARIOS: average survey power and endurance")
    print("=" * 72)
    for name, over in SCENARIOS.items():
        p = scen(over)
        P = survey_avg_power(p)
        b = breakdown(p)
        lim = " (speed-limited at f_max)" if b["cruise"]["limited"] else ""
        print(f"\n{name}: {P:.1f} W average{lim}; cruise reaches {b['cruise']['U']:.2f} m/s, "
              f"fins {b['cruise']['fin']:.1f} W of {b['cruise']['total']:.1f} W")
        for label, wh in PACKS_WH.items():
            print(f"   {label:<26} {endurance_h(wh, P, p):5.1f} h with 30% reserve, "
                  f"{endurance_h(wh, P, p, False):5.1f} h to cutoff")
        e, mins = dive_energy_wh(p)
        print(f"   {mins:.0f}-min dive plan uses {e:.0f} Wh -> "
              f"{150*p['usable']*(1-p['reserve'])/e:.1f} dives per 150 Wh pack (with reserve)")

    print()
    print("=" * 72)
    print("SENSITIVITY (150 Wh pack, with reserve). Distance accounts for speed limits.")
    print("=" * 72)
    p0 = scen({})
    base_life = endurance_h(150, survey_avg_power(p0), p0)
    base_dist = survey_distance_m(150, p0)
    print(f"base: {base_life:.2f} h, {base_dist:.0f} m of cruise track, "
          f"cost of transport {cost_of_transport_wh_per_km(p0):.0f} Wh/km")
    sweeps = [
        ("lights W", "lights", 0.0, 20.0),
        ("Pi 5 load W", "pi", 3.0, 8.8),
        ("body Cd", "Cd_body", 0.5, 1.0),
        ("tether eff. length m", "tether_Leff", 0.0, 10.0),
        ("fin thrust factor kappa_T", "kappa_T", 0.8, 0.3),
        ("membrane overhead", "eps_mem", 0.1, 0.6),
        ("drive efficiency", "eta_drive", 0.60, 0.35),
        ("camshaft friction N*m", "tau_fric", 0.01, 0.06),
        ("cam swing angle deg", "theta_max_deg", 40.0, 22.0),
        ("ray length m", "ray_len", 0.09, 0.05),
        ("max camshaft Hz", "f_max", 7.0, 3.5),
    ]
    rows = []
    for label, key, good, bad in sweeps:
        pg = scen({key: good}); pb = scen({key: bad})
        rows.append((label, good, endurance_h(150, survey_avg_power(pg), pg), survey_distance_m(150, pg),
                     breakdown(pg)["cruise"]["U"],
                     bad, endurance_h(150, survey_avg_power(pb), pb), survey_distance_m(150, pb),
                     breakdown(pb)["cruise"]["U"]))
    rows.sort(key=lambda r: -abs(r[3] - r[7]))
    for r in rows:
        print(f"  {r[0]:<27} {r[1]:>5}: {r[2]:.2f} h {r[3]:>5.0f} m @{r[4]:.2f} m/s"
              f" | {r[5]:>5}: {r[6]:.2f} h {r[7]:>5.0f} m @{r[8]:.2f} m/s")

    print()
    print("=" * 72)
    print("MONTE CARLO (5000 draws, 150 Wh pack, survey endurance with reserve)")
    print("=" * 72)
    random.seed(7)
    lives, powers, fins = [], [], []
    for _ in range(5000):
        over = dict(
            Cd_body=random.uniform(0.5, 1.0), kappa_T=random.uniform(0.3, 0.8),
            eps_mem=random.uniform(0.1, 0.6), eta_drive=random.uniform(0.35, 0.60),
            tau_fric=random.uniform(0.01, 0.06), tether_Leff=random.choice([0.0, 3.0, 10.0]),
            pi=random.uniform(4.0, 8.8), hailo=random.uniform(1.5, 2.5),
            camera=random.uniform(1.0, 2.0), lights=random.uniform(5.0, 20.0),
        )
        p = scen(over)
        P = survey_avg_power(p)
        powers.append(P)
        lives.append(endurance_h(150, P, p))
        fins.append(breakdown(p)["cruise"]["fin"])

    def pct(x, q):
        s = sorted(x)
        return s[int(q * (len(s) - 1))]
    print(f"average survey power W: P10 {pct(powers,.1):.0f}  P50 {pct(powers,.5):.0f}  P90 {pct(powers,.9):.0f}")
    print(f"fin power at cruise W:  P10 {pct(fins,.1):.0f}  P50 {pct(fins,.5):.0f}  P90 {pct(fins,.9):.0f}")
    print(f"endurance h (150 Wh):   P10 {pct(lives,.1):.1f}  P50 {pct(lives,.5):.1f}  P90 {pct(lives,.9):.1f}"
          f"  (P90 here = optimistic tail)")
    for label, wh in PACKS_WH.items():
        ok = sum(endurance_h(wh, P, BASE) >= 2.0 for P in powers) / len(powers)
        print(f"share of draws meeting 2 h with 30% reserve, {label}: {ok:.0%}")
    need = [2.0 * P / (BASE["usable"] * (1 - BASE["reserve"])) for P in powers]
    print(f"pack Wh needed for 2 h with reserve: P50 {pct(need,.5):.0f}  P90 {pct(need,.9):.0f}")

import matplotlib.pyplot as plt


def plot_results():
    fig, axes = plt.subplots(1, 2, figsize=(14, 10))
    fig.suptitle("Reef Robot Energy Budget & Battery Life", fontsize=14, fontweight="bold")

    # 1. Power Breakdown by Mode (Base Case)
    ax1 = axes[0]
    p_base = scen({})
    b = breakdown(p_base)
    modes = ["deck", "hold", "transit", "cruise"]
    comp = [b[m]["compute_sensors"] for m in modes]
    lights = [b[m]["lights"] for m in modes]
    fins = [b[m]["fin"] for m in modes]
    totals = [b[m]["total"] for m in modes]

    x = range(len(modes))
    ax1.bar(x, comp, label="Compute + Sensors", color="#d16c13")
    ax1.bar(x, lights, bottom=comp, label="Lights", color="#3182ce")
    ax1.bar(x, fins, bottom=[c + l for c, l in zip(comp, lights)], label="Fin Drive", color="#e53e3e")

    for i, t in enumerate(totals):
        ax1.text(i, t + 0.8, f"{t:.1f} W", ha="center", va="bottom", fontweight="bold")

    ax1.set_title("Base-Case Power Breakdown by Mode")
    ax1.set_ylabel("Power (W)")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels([f"{m}\n({b[m]['U']:.2f} m/s)" for m in modes])
    ax1.set_ylim(0, max(totals) * 1.18)
    ax1.legend()

    # 2. Endurance Hours by Battery Pack & Scenario (with 30% reserve)
    ax2 = axes[1]
    pack_labels = list(PACKS_WH.keys())
    pack_whs = list(PACKS_WH.values())
    scen_names = list(SCENARIOS.keys())
    colors = ["#d16c13", "#3182ce", "#e53e3e"]
    bar_w = 0.25

    for idx, (s_name, color) in enumerate(zip(scen_names, colors)):
        p_s = scen(SCENARIOS[s_name])
        P_s = survey_avg_power(p_s)
        hrs = [endurance_h(wh, P_s, p_s, with_reserve=True) for wh in pack_whs]
        positions = [i + (idx - 1) * bar_w for i in range(len(pack_labels))]
        bars = ax2.bar(positions, hrs, width=bar_w, label=s_name, color=color)
        for bar, h in zip(bars, hrs):
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.1, f"{h:.1f}h",
                     ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    ax2.axhline(4.0, color="gray", linestyle="--", linewidth=1, label="4.0 h target")
    ax2.set_title("Survey Endurance by Battery Pack (30% Reserve)")
    ax2.set_ylabel("Hours")
    ax2.set_xticks(range(len(pack_labels)))
    ax2.set_xticklabels(pack_labels)
    ax2.set_ylim(0, 7.5)
    ax2.legend()
    plt.tight_layout()
    plt.savefig("reef_robot_plots.png", dpi=300)
    plt.show()
if __name__ == "__main__":
    report()
    plot_results()    
