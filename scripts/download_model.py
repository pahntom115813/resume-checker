"""
Pre-download the quantized all-MiniLM-L6-v2 ONNX model (~23 MB total)
into models/all-MiniLM-L6-v2-onnx so the app and EXE work 100% offline.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.matcher import download_model_if_missing, get_semantic_engine_status


def main() -> None:
    target = download_model_if_missing(progress_callback=lambda msg: print(f"[download_model] {msg}"))
    status = get_semantic_engine_status()
    print(f"[download_model] Ready at: {target}")
    print(f"[download_model] Size: {status['size_mb']} MB | Backend: {status['backend']}")


if __name__ == "__main__":
    main()
