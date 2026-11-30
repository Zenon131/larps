# Desktop Sub-10 µm CNC Mill — Simulation Report

**Project:** MEAM Senior Design — Micron-Scale Mini CNC Mill  
**Date:** 29 September 2026  
**Model:** `sims.py` (Python-native lumped-parameter simulation)  
**Goal:** Identify a tool/base configuration that keeps cutting deflection below 10 µm.

---

## 1. Executive summary

The default tool choice — a **1 mm diameter, 10 mm stick-out tungsten-carbide end mill** — produces a peak deflection of about **340 µm**, which is **34× larger than the 10 µm precision target**.

The simulation shows that **tool geometry dominates the error budget**, while the machine-base material is secondary. A feasible design that meets the target is:

| Parameter | Value |
|---|---|
| Tool material | Tungsten carbide (wc_co) |
| Tool diameter | **3.0 mm** |
| Tool stick-out | **5.0 mm** |
| Base material | Steel |
| Workpiece | Aluminum |
| Feed per tooth | 2 µm/tooth |
| Axial depth | 0.1 mm |
| Spindle speed | 60,000 rpm |
| Flutes | 2 |

**Predicted peak deflection: 0.42 µm** — well under the 10 µm budget.

Vibration analysis shows the tool's natural frequency (~108 kHz) is far above the tooth-passing frequency (2 kHz), so resonance is unlikely.

> ⚠️ This is a first-order engineering estimate, not a final machine validation. Cutting coefficients and thermal numbers are order-of-magnitude only.

---

## 2. What the simulation does (in plain English)

The code treats the CNC mill as three mechanical pieces:

1. **The tool** — modeled as a cylindrical diving board sticking out from the spindle.
2. **The workpiece** — pushes back while being cut; the model estimates that push using a mechanistic cutting-force formula.
3. **The machine base** — modeled as a second, much stiffer diving board that also bends under load.

For each configuration the code computes:

- **Stiffness** (N/m): how much force is needed to bend something one meter.
- **Deflection** (µm): how far the tip moves under the cutting force.
- **Natural frequency** (Hz): the speed the tool wants to vibrate at if plucked.
- **Dynamic amplification**: whether the cutting tooth impacts (2 kHz) excite that natural vibration.
- **Temperature rise** (K): a rough estimate of how hot the tool tip gets.

---

## 3. Why the default tool fails

### Default configuration

| Parameter | Value |
|---|---|
| Tool material | wc_co (tungsten carbide) |
| Diameter | 1.0 mm = 0.001 m |
| Stick-out | 10.0 mm = 0.010 m |
| Peak cutting force | 26.65 N |

### Tool stiffness calculation

For a cantilever cylinder:

```
I = π D⁴ / 64
k = 3 E I / L³
```

With `E = 600 GPa = 600 × 10⁹ Pa`:

```
I = π (0.001 m)⁴ / 64
  = π × 1.0 × 10⁻¹² / 64
  = 4.91 × 10⁻¹¹ m⁴

k = 3 × (600 × 10⁹) × (4.91 × 10⁻¹¹) / (0.010)³
k = 8.84 × 10⁴ N/m
```

### Deflection under the 26.65 N peak force

```
δ = F / k
  = 26.65 N / 8.84 × 10⁴ N/m
  = 3.01 × 10⁻⁴ m
  = 301 µm
```

**Result:** the default tool deflects **~301 µm**, about **30× over the 10 µm target**.

---

## 4. Worked solution: the OK configuration

### Chosen configuration

| Parameter | Value |
|---|---|
| Tool material | wc_co |
| Diameter | 3.0 mm = 0.003 m |
| Stick-out | 5.0 mm = 0.005 m |
| Base material | Steel |
| Peak cutting force | 26.65 N |

### Step 1: tool stiffness

```
I = π (0.003)⁴ / 64
  = π × 8.1 × 10⁻¹¹ / 64
  = 3.98 × 10⁻¹² m⁴

k_tool = 3 × (600 × 10⁹) × (3.98 × 10⁻¹²) / (0.005)³
       = 5.73 × 10⁷ N/m
```

The 3 mm tool is about **650× stiffer** than the 1 mm tool because stiffness grows with diameter to the fourth power.

### Step 2: tool deflection

```
δ_tool = F / k_tool
       = 26.65 / 5.73 × 10⁷
       = 4.65 × 10⁻⁷ m
       = 0.47 µm
```

### Step 3: base stiffness

The steel base is modeled as a rectangular cantilever:

```
I_base = w h³ / 12
       = 0.10 × (0.10)³ / 12
       = 8.33 × 10⁻⁶ m⁴

k_base = 3 E I_base / L³
       = 3 × (210 × 10⁹) × (8.33 × 10⁻⁶) / (0.30)³
       = 1.94 × 10⁸ N/m
```

### Step 4: base deflection

```
δ_base = F / k_base
       = 26.65 / 1.94 × 10⁸
       = 1.37 × 10⁻⁷ m
       = 0.14 µm
```

### Step 5: total deflection (springs in series)

```
δ_total = δ_tool + δ_base
        = 0.47 µm + 0.14 µm
        = 0.60 µm
```

**Result:** the total predicted deflection is **0.60 µm**, only **6% of the 10 µm budget**.

---

## 5. Time-domain verification

The Python simulation integrates the cutting force and tool motion over time. For the OK configuration it predicts:

| Quantity | Value |
|---|---|
| Peak resultant force | 26.65 N |
| Peak deflection | **0.42 µm** |
| Peak temperature rise | 16.3 K |
| Tool natural frequency (SDOF) | 108,484 Hz |
| Exact cantilever natural frequency | 105,613 Hz |
| Tooth-passing frequency | 2,000 Hz |
| Frequency ratio r_tooth | 0.018 |
| Dynamic amplification at tooth pass | 1.000 |
| Chatter warning | False |

The time-domain deflection (0.42 µm) is close to the static estimate (0.47 µm), which gives confidence that the static budget is the right thing to watch.

---

## 6. Does tool material matter?

For the same 3 mm × 5 mm geometry:

| Tool material | E (GPa) | Stiffness (N/m) | Deflection (µm) |
|---|---|---|---|
| HSS | 210 | 2.00 × 10⁷ | 1.33 |
| wc_co | 600 | 5.73 × 10⁷ | 0.47 |

**Interpretation:** both materials pass the 10 µm target, but carbide gives a **~3× stiffer** tool and **~65% less deflection**. Carbide is preferred for margin; HSS is acceptable if cost or availability matters.

Tool material matters, but **geometry matters more** — the original 1 mm × 10 mm wc_co tool deflected 301 µm, while a 3 mm × 5 mm HSS tool deflects only 1.33 µm.

---

## 7. Base material comparison

The base is modeled as a 100 mm × 100 mm × 300 mm cantilever. At the same 26.65 N load:

| Base material | Stiffness (N/m) | Static deflection (µm) | Damping ratio ζ | Figure of merit |
|---|---|---|---|---|
| Steel | 1.94 × 10⁸ | 0.14 | 0.0015 | 0.53 |
| Cast iron | 1.02 × 10⁸ | 0.26 | 0.0050 | 0.35 |
| Aluminum | 6.48 × 10⁷ | 0.41 | 0.0010 | 0.19 |
| Granite | 4.63 × 10⁷ | 0.58 | 0.0100 | 0.31 |
| Epoxy granite | 3.70 × 10⁷ | 0.72 | 0.0202 | 0.41 |
| Concrete | 2.78 × 10⁷ | 0.96 | 0.0150 | 0.49 |

**Interpretation:** every base material adds less than 1 µm of static deflection. The total deflection is dominated by the tool (301 µm for the default tool, 0.47 µm for the OK tool). Base material mainly affects machine-level **damping** and **natural frequency**, not the 10 µm budget.

For a balanced design, **steel** scores highest on stiffness and cost; **epoxy granite** or **concrete** offer better vibration damping but lower stiffness.

---

## 8. Geometry/base sweep

The simulation swept 5 diameters × 4 stick-outs × 6 base materials = 120 combinations, holding peak force fixed at 26.65 N.

Top results that meet the 10 µm target:

| D (mm) | L (mm) | Base | Total deflection |
|---|---|---|---|
| 3.0 | 5.0 | Steel | 0.60 µm |
| 3.0 | 5.0 | Cast iron | 0.73 µm |
| 3.0 | 5.0 | Aluminum | 0.88 µm |
| 3.0 | 5.0 | Granite | 1.04 µm |
| 2.0 | 5.0 | Steel | 2.49 µm |
| 3.0 | 7.0 | Steel | 1.41 µm |

**36 of 120 combinations pass.** The pattern is clear: **short, thick tools pass; long, thin tools fail regardless of base material.**

---

## 9. Vibration and chatter check

For the OK tool:

- Spindle frequency: 1,000 Hz
- Tooth-passing frequency (2 flutes): 2,000 Hz
- Tool natural frequency: ~108,000 Hz
- Frequency ratio r_tooth = 2,000 / 108,000 ≈ 0.018

Because the forcing frequency is far below the natural frequency, the dynamic amplification factor is essentially **1.0** — meaning the tooth impacts do not excite resonance. The coarse chatter flag is **False**.

> ⚠️ This is a forced-response check only. A full regenerative chatter stability analysis (e.g., Altintas stability lobes) is not included.

---

## 10. Thermal note

The OK tool shows a predicted peak temperature rise of **16 K** over the 0.1 s simulation window. This is a very simple lumped estimate that assumes:

- 10% of cutting heat enters the tool,
- heat conducts down the full tool length,
- no convection or coolant.

Use it for order-of-magnitude checks only. For actual thermal management, a more detailed model or experiment is needed.

---

## 11. Recommendations

1. **Adopt the 3 mm × 5 mm wc_co tool on a steel base as the starting-point design.** It meets the 10 µm deflection target with margin.
2. **Recognize the trade-off:** a 3 mm tool may be too large for very fine micro-features. If smaller features are required, reduce cutting force (lower feed per tooth or axial depth) or accept larger deflection.
3. **Base material can be chosen for damping/cost after tool stiffness is solved.** Steel is the best stiffness/cost choice; epoxy granite or concrete add damping if vibration becomes a problem.
4. **Next model improvements:**
   - Calibrate cutting coefficients against published micro-milling data.
   - Add minimum chip thickness and tool runout.
   - Add regenerative chatter stability analysis.
   - Include collet/spindle compliance, which can dominate real deflection.

---

## 12. How to reproduce

```bash
cd /Users/jonathanwallace/meam_senior_design
MPLBACKEND=Agg python sims.py
```

The default run executes the focused sub-10 µm demo and prints the tables above.

To run the full comparison across all workpiece and base materials, edit the bottom of `sims.py`:

```python
SUB_TEN_MICRON_DEMO = False
```

---

*Report generated from `sims.py` output. Values are order-of-magnitude engineering estimates, not certified machine-performance numbers.*
