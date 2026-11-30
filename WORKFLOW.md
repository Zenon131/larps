# What the Simulation Team Is Doing — A Simple Workflow

## Big picture

We are building a **fast physics-based simulator** for our desktop CNC mill. It lets us try hundreds of design choices on a laptop before we buy or cut anything.

Think of it like a video-game physics engine for the mill: we give it a tool size, a material, and cutting settings, and it tells us how much the tool bends, how hard the material pushes back, and whether vibrations could cause trouble.

---

## The workflow

```mermaid
flowchart TD
    A[Choose inputs] --> B[Run physics calculations]
    B --> C[Compare results across options]
    C --> D[Pick a feasible design]
    D --> E[Validate later with tests / FEA]

    A1[Tool material, diameter, length] --> A
    A2[Base material and size] --> A
    A3[Workpiece material] --> A
    A4[Cutting settings: rpm, feed, depth, flutes] --> A

    B1[Tool stiffness: k = 3EI/L³] --> B
    B2[Cutting forces: mechanistic model] --> B
    B3[Deflection: δ = F/k] --> B
    B4[Natural frequency and vibration check] --> B
    B5[Rough temperature estimate] --> B

    C1[Compare materials] --> C
    C2[Compare tool sizes] --> C
    C3[Compare base materials] --> C
    C4[Check 10 µm deflection target] --> C

    D1[Recommended: 3 mm dia, 5 mm stick-out, wc_co, steel base] --> D
```

---

## Step-by-step in plain English

### 1. Pick the inputs
We describe the machine we want to simulate:
- **Tool:** material (carbide or HSS), diameter, and how far it sticks out.
- **Base:** what the machine frame is made of (steel, aluminum, epoxy granite, etc.).
- **Workpiece:** what we are cutting (aluminum, steel, titanium, etc.).
- **Cutting settings:** spindle speed, feed per tooth, axial depth, number of flutes.

### 2. Calculate tool stiffness
The tool is modeled as a diving board.

```
k_tool = 3 E I / L³
```

A fatter, shorter tool is much stiffer. Stiffness grows with diameter to the **fourth power**.

### 3. Estimate cutting forces
We use a simple mechanistic model. The workpiece resists cutting, and the force depends on:
- how deep we cut,
- how fast we feed,
- the rotation angle of each tooth,
- material-specific cutting coefficients.

### 4. Compute deflection
With force and stiffness, we get deflection:

```
δ = F / k
```

We also add the small deflection from the machine base because the base is a spring in series with the tool.

### 5. Check vibration and temperature
- We estimate the tool's natural frequency and compare it to the tooth-passing frequency.
- If the cutting impacts are close to the natural frequency, vibration gets worse.
- We also do a rough temperature estimate so we know if the tool might overheat.

### 6. Compare many options
The code automatically runs the same calculations across:
- different workpiece materials,
- different base materials,
- many tool diameters and stick-out lengths.

This gives us tables and plots that show which combinations meet the 10 µm target.

### 7. Recommend a design
From the sweep, the best starting point is:

| Parameter | Value |
|---|---|
| Tool material | Tungsten carbide (wc_co) |
| Tool diameter | 3 mm |
| Tool stick-out | 5 mm |
| Base material | Steel |
| Predicted deflection | ~0.6 µm |

That is **16× better than the 10 µm target**.

### 8. Validate later
This simulator is a design explorer, not a final certification. Later we will:
- cross-check with hand calculations or FEA,
- test on a real machine,
- refine cutting coefficients with published data.

---

## What each teammate should know

| Teammate role | Why this helps them |
|---|---|
| Mechanical design | Pick tool size, stick-out, and base material with numbers behind the decision. |
| Controls / spindle | Understand vibration frequencies and what speeds to avoid. |
| Manufacturing | Know which materials are hardest to cut and what forces to expect. |
| Budget / sourcing | Compare base-material cost vs. performance. |
| Advisor / documentation | See clear, worked calculations and design rationale. |

---

## Files in this repo

| File | Purpose |
|---|---|
| `sims.py` | Main simulation code. |
| `SIMULATION_REPORT.md` | Full worked report with numbers and recommendations. |
| `WORKFLOW.md` | This file — the process we are following. |
| `materials_export.csv` | All material properties in one spreadsheet-friendly table. |
| `simulink/` | Optional MATLAB/Simulink reference model. |
| `diagnostics/` | Scripts to test the MATLAB/Python bridge. |

---

## One-sentence summary for group chat

> We run physics calculations in Python to compare tool sizes, materials, and cutting settings, then pick the cheapest combination that keeps tool deflection under 10 µm.
