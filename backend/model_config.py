"""Resolve local model paths, allowing environment overrides."""
import os
from pathlib import Path


def configure_model():
    defaults = {
        "TRIPOSR_DIR": r"D:\AI Models\TripoSR",
        "TRIPOSR_PYTHON": r"D:\AI Models\TripoSR\.venv\Scripts\python.exe",
        "TRIPOSR_CHECKPOINT": r"D:\AI Models\TripoSR-weights",
    }
    for key, value in defaults.items():
        if key not in os.environ and Path(value).exists():
            os.environ[key] = value
    os.environ.setdefault("TRIPOSR_DEVICE", "cpu")
