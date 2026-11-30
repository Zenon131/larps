"""
Quick diagnostic for the Python <-> MATLAB <-> Simulink bridge.

Run from the project root with:
    python diagnostics/test_matlab_bridge.py

The script checks:
    1. matlab.engine can be imported.
    2. MATLAB starts from Python.
    3. Simulink is licensed.
    4. The reference model can be built/loaded.
    5. A short simulation can run.
"""

import sys
from pathlib import Path

# Allow importing sims.py from the parent directory.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    print("Step 1: importing matlab.engine...")
    try:
        import matlab.engine
    except Exception as e:
        print(f"FAILED: {e}")
        print("Run 'python diagnostics/setup_matlab_bridge.py' for setup instructions.")
        sys.exit(1)
    print("OK\n")

    print("Step 2: starting MATLAB engine...")
    try:
        eng = matlab.engine.start_matlab()
    except Exception as e:
        print(f"FAILED: {e}")
        sys.exit(1)
    print(f"OK (MATLAB version: {eng.version()})\n")

    print("Step 3: checking Simulink license...")
    try:
        ok = eng.license("test", "Simulink", nargout=1)
    except Exception as e:
        print(f"FAILED: {e}")
        eng.quit()
        sys.exit(1)
    if ok:
        print("OK - Simulink is licensed.\n")
    else:
        print("FAILED - Simulink is not licensed in this MATLAB session.")
        eng.quit()
        sys.exit(1)

    print("Step 4: building/loading reference Simulink model...")
    try:
        from sims import SIMULINK_MODEL_NAME, _ensure_simulink_model
        _ensure_simulink_model(eng, SIMULINK_MODEL_NAME)
    except Exception as e:
        print(f"FAILED: {e}")
        eng.quit()
        error_text = str(e).lower()
        if "libexpat" in error_text or "xml_setalloc" in error_text:
            print("\nThis is the known Conda Python + MATLAB-on-macOS libexpat conflict.")
            print("Workarounds:")
            print("  1. Use Python from python.org or Homebrew in a fresh venv.")
            print("  2. Run the Simulink model directly inside MATLAB (not from Python).")
            print("  3. Use the Python-native simulation in sims.py instead.")
        elif "requires simulink" in error_text or "undefined function 'new_system'" in error_text:
            print("\nSimulink is licensed, but its toolbox files are not on the")
            print("MATLAB Engine path. This usually means Simulink works in the")
            print("interactive MATLAB desktop but not in a fresh engine session.")
            print("Workarounds:")
            print("  1. Open MATLAB desktop, run 'simulink', then try connecting to it.")
            print("  2. Run the model directly inside MATLAB: see build_cnc_simulink_model.m")
            print("  3. Use the Python-native simulation in sims.py instead.")
        sys.exit(1)
    print("OK\n")

    print("Step 5: running a short Simulink simulation...")
    try:
        from sims import DEFAULT_TOOL_MATERIAL, _simulink_workspace_params
        params = _simulink_workspace_params(
            material="aluminum",
            diameter=0.001,
            length=0.010,
            tool_material=DEFAULT_TOOL_MATERIAL,
        )
        for key, value in params.items():
            eng.workspace[key] = float(value)

        results = eng.run_cnc_simulink_sim(SIMULINK_MODEL_NAME)
        print(f"OK - returned {len(results)} logged signals.\n")
        for name, signal in results.items():
            if signal["data"].size:
                print(f"  {name}: final value = {float(signal['data'][-1]):.4e}")
    except Exception as e:
        print(f"FAILED: {e}")
        eng.quit()
        sys.exit(1)

    eng.quit()
    print("\nAll checks passed. The Simulink bridge is working.")


if __name__ == "__main__":
    main()
