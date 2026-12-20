"""OmegaLauncher — one-file Windows launcher for Trading System Omega.

SIMULATION ONLY — NO REAL FINANCIAL TRANSACTIONS.

Standard library only (so the .exe stays small). It does not contain the platform:
it drives the project folder with ``uv`` (installed on first use, per user, no admin):

  1. Run the real-data study (download, walk-forward training, export zip)
  2. Open the dashboard (Streamlit, http://localhost:8501)
  3. Update the project (git pull) and dependencies
  4. Evaluate the final hold-out ONCE (asks for confirmation)
  5. Run the test suite
  6. Open the exports folder
  7. Export strategies to TradingView Pine Script

Place OmegaLauncher.exe in the project folder (next to pyproject.toml) or in its parent.
Built by .github/workflows/release.yml with PyInstaller.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

REPO_URL = "https://github.com/2Bmedusamoc/trading-system-omega"
BANNER = r"""
 ============================================================
   TRADING SYSTEM OMEGA  -  research & simulation launcher
   SIMULATION ONLY - NO REAL FINANCIAL TRANSACTIONS
 ============================================================"""


def here() -> Path:
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def find_root() -> Path | None:
    base = here()
    for cand in (base, base.parent, base / "trading-system-omega"):
        if (cand / "pyproject.toml").exists() and (cand / "src" / "trading_system").exists():
            return cand
    return None


def find_uv() -> str | None:
    uv = shutil.which("uv")
    if uv:
        return uv
    for p in (Path.home() / ".local" / "bin" / "uv.exe", Path.home() / ".cargo" / "bin" / "uv.exe"):
        if p.exists():
            return str(p)
    return None


def ensure_uv() -> str:
    uv = find_uv()
    if uv:
        return uv
    print("\n'uv' (Python & dependency manager, https://docs.astral.sh/uv/) is not installed.")
    if input("Install it now for your user account? [y/N] ").strip().lower() != "y":
        sys.exit("uv is required. Aborting.")
    subprocess.run(
        [
            "powershell",
            "-ExecutionPolicy",
            "ByPass",
            "-c",
            "irm https://astral.sh/uv/install.ps1 | iex",
        ],
        check=True,
    )
    uv = find_uv()
    if not uv:
        sys.exit("uv installation did not complete; open a new terminal and retry.")
    return uv


def use_local_uv_dirs() -> bool:
    """Work around "os error 17" (cross-drive rename) seen when %LOCALAPPDATA% is redirected,
    e.g. when launched from a sandboxed app: keep uv's cache and temp on the user drive.
    Returns False if already applied."""
    home = Path.home()
    cache, tmp = home / ".uv-cache", home / ".uv-tmp"
    if os.environ.get("UV_CACHE_DIR") == str(cache):
        return False
    cache.mkdir(exist_ok=True)
    tmp.mkdir(exist_ok=True)
    os.environ.update({"UV_CACHE_DIR": str(cache), "TMP": str(tmp), "TEMP": str(tmp)})
    return True


def run(cmd: list[str], root: Path) -> int:
    print("\n> " + " ".join(cmd))
    try:
        return subprocess.run(cmd, cwd=root).returncode
    except KeyboardInterrupt:
        return 130


def clone_if_missing() -> Path:
    git = shutil.which("git")
    target = here() / "trading-system-omega"
    print(f"\nProject folder not found next to the launcher ({here()}).")
    if not git:
        sys.exit(
            "Install Git (https://git-scm.com) or put OmegaLauncher.exe in the project folder."
        )
    if input(f"Clone {REPO_URL} into {target}? [y/N] ").strip().lower() != "y":
        sys.exit("Nothing to do.")
    subprocess.run([git, "clone", REPO_URL, str(target)], check=True)
    return target


def main() -> int:
    os.system("")  # enable ANSI on Windows consoles
    print(BANNER)
    root = find_root() or clone_if_missing()
    print(f" Project: {root}")
    uv = ensure_uv()
    synced = False

    def sync() -> bool:
        nonlocal synced
        if not synced:
            cmd = [uv, "sync", "--all-extras", "--locked"]
            synced = run(cmd, root) == 0
            if not synced and use_local_uv_dirs():
                print("Retrying with uv cache/temp in your user folder...")
                synced = run(cmd, root) == 0
        return synced

    menu = {
        "1": "Run real-data study (download + walk-forward training + export zip)",
        "2": "Open dashboard",
        "3": "Update project (git pull + dependencies)",
        "4": "Evaluate final HOLD-OUT (once per study config)",
        "5": "Run tests",
        "6": "Open exports folder",
        "7": "Export strategies to TradingView Pine Script",
        "0": "Quit",
    }
    while True:
        print("\n" + "\n".join(f"  [{k}] {v}" for k, v in menu.items()))
        choice = input("\nChoice: ").strip()
        if choice == "0":
            return 0
        if choice == "3":
            git = shutil.which("git")
            if git:
                run([git, "pull", "--ff-only"], root)
            else:
                print("Git not found: download the latest version from GitHub instead.")
            synced = False
            sync()
            continue
        if choice == "6":
            (root / "exports").mkdir(exist_ok=True)
            os.startfile(root / "exports") if os.name == "nt" else print(root / "exports")  # noqa: S606
            continue
        if not sync():
            print("Dependency installation failed - see messages above.")
            continue
        if choice == "1":
            cfg = input("Study config [studies/etf_core.toml]: ").strip() or "studies/etf_core.toml"
            run([uv, "run", "omega", "study", "--config", cfg], root)
        elif choice == "2":
            webbrowser.open("http://localhost:8501")
            print("Dashboard starting - close this window or press Ctrl+C to stop it.")
            run([uv, "run", "streamlit", "run", "app.py"], root)
        elif choice == "4":
            print("The hold-out is the last 20% of history, kept aside as an independent test.")
            print(
                "Each study configuration can use it ONCE. After that it is no longer independent."
            )
            if input("Type YES to evaluate it now: ").strip() == "YES":
                cfg = (
                    input("Study config [studies/etf_core.toml]: ").strip()
                    or "studies/etf_core.toml"
                )
                run([uv, "run", "omega", "study", "--config", cfg, "--holdout"], root)
        elif choice == "5":
            run([uv, "run", "pytest", "-q"], root)
        elif choice == "7":
            run([uv, "run", "omega", "export-pine", "--all"], root)
        else:
            print("Unknown choice.")


if __name__ == "__main__":
    try:
        code = main()
    except SystemExit as exc:
        print(exc)
        code = 1
    except Exception as exc:  # noqa: BLE001 - show the error before the window closes
        print(f"\nUnexpected error: {exc!r}")
        code = 1
    input("\nPress Enter to close...")
    sys.exit(code)
