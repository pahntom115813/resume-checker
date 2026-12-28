"""Entry point for running the app directly or from a PyInstaller bundle."""

import os
import socket
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path


def _find_free_port(preferred: int = 8501) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_and_open_browser(port: int, url: str) -> None:
    deadline = time.time() + 45
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                if os.environ.get("ARC_NO_BROWSER") != "1":
                    webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.4)


def _get_app_path() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parent
    return base / "app.py"


def main() -> None:
    try:
        app_py = _get_app_path()
        if not app_py.exists():
            raise FileNotFoundError(f"app.py not found at: {app_py}")

        root_str = str(app_py.parent)
        if root_str not in sys.path:
            sys.path.insert(0, root_str)

        port = int(os.environ.get("ARC_PORT") or _find_free_port(8501))
        url = f"http://127.0.0.1:{port}"

        os.environ["STREAMLIT_GLOBAL_DEVELOPMENT_MODE"] = "false"
        os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
        os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"
        os.environ["STREAMLIT_SERVER_FILE_WATCHER_TYPE"] = "none"

        print(f"Resume Checker running at {url}")
        print("Keep this window open while using the app. Press Ctrl+C or close it to stop.")

        threading.Thread(
            target=_wait_and_open_browser, args=(port, url), daemon=True
        ).start()

        # Run Streamlit in-process so PyInstaller onefile doesn't respawn itself.
        import streamlit.web.cli as stcli

        sys.argv = [
            "streamlit",
            "run",
            str(app_py),
            "--global.developmentMode=false",
            "--server.address=127.0.0.1",
            f"--server.port={port}",
            "--server.headless=true",
            "--server.fileWatcherType=none",
            "--browser.gatherUsageStats=false",
            "--theme.base=light",
            "--theme.primaryColor=#4f46e5",
        ]
        sys.exit(stcli.main())

    except KeyboardInterrupt:
        print("\nStopped.")
    except Exception:
        print("\nFailed to start Resume Checker:\n")
        traceback.print_exc()
        if sys.stdin and sys.stdin.isatty():
            input("\nPress Enter to close...")
        sys.exit(1)


if __name__ == "__main__":
    main()
