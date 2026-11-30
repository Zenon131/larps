"""
Helper to detect the installed MATLAB version and configure the Python
MATLAB engine bridge. Run this before trying to use Simulink from sims.py.

Usage:
    python setup_matlab_bridge.py

The script:
    1. Looks for MATLAB installations in /Applications.
    2. Prints the detected release and path.
    3. Suggests the matching matlabengine package version.

For a full bridge test, run:
    python test_matlab_bridge.py
"""

import re
import sys
from pathlib import Path


# Map MATLAB release names to matlabengine PyPI versions.
# See https://pypi.org/project/matlabengine/
MATLAB_TO_ENGINE = {
    "R2024a": "24.1.3",
    "R2024b": "24.2.2",
    "R2025a": "25.1.2",
    "R2025b": "25.2.2",
    "R2026a": "26.1.12",
}


def find_matlab_installations():
    """Return a list of (release_name, app_path) tuples found on disk."""
    apps_dir = Path("/Applications")
    if not apps_dir.exists():
        return []

    matches = []
    pattern = re.compile(r"MATLAB_(R\d{4}[ab])\.app")
    for entry in apps_dir.iterdir():
        m = pattern.match(entry.name)
        if m and entry.is_dir():
            matches.append((m.group(1), str(entry)))
    return sorted(matches)


def is_conda_python():
    """Return True if running in a Conda environment."""
    return (
        sys.prefix != sys.base_prefix
        or Path(sys.prefix, "conda-meta").exists()
        or "conda" in sys.version.lower()
    )


def main():
    installations = find_matlab_installations()
    if not installations:
        print("No MATLAB installations found in /Applications.")
        print("Install MATLAB in /Applications/MATLAB_R####a.app or set DYLD_LIBRARY_PATH manually.")
        sys.exit(1)

    print("Detected MATLAB installations:")
    for release, path in installations:
        engine_version = MATLAB_TO_ENGINE.get(release, "unknown")
        print(f"  {release}: {path}")
        print(f"    matching matlabengine: {engine_version}")

    chosen_release, chosen_path = installations[-1]
    engine_version = MATLAB_TO_ENGINE.get(chosen_release, "unknown")

    print(f"\nSelected MATLAB: {chosen_release} at {chosen_path}")
    print(f"Recommended matlabengine: {engine_version}")

    print(f"\n1. Install the matching engine (one-time):")
    if engine_version != "unknown":
        print(f"       python -m pip install matlabengine=={engine_version}")
    else:
        print("       (unknown release; check https://pypi.org/project/matlabengine/)")

    print(f"\n2. Test the bridge:")
    print(f"       python test_matlab_bridge.py")

    if sys.platform == "darwin" and is_conda_python():
        print("\n⚠️  macOS + Conda Python warning:")
        print("   The MATLAB Engine API can trigger a libexpat dylib conflict")
        print("   (MATLAB's libexpat shadows Conda Python's). If test_matlab_bridge.py")
        print("   fails at the model-build step with a symbol error, try one of:")
        print("     a) Use Python from python.org or Homebrew in a fresh venv.")
        print("     b) Run the Simulink model directly inside MATLAB, not from Python.")
        print("     c) Use the Python-native simulation in sims.py (no MATLAB needed).")


if __name__ == "__main__":
    main()
