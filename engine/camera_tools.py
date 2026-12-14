"""Build local CPU-only helpers once per process. No binary in the project or user cache."""
import atexit
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading


_build = {}
_lock = threading.Lock()


def native(name):
    if name not in ("motion_estimate", "wind_filter"):
        raise ValueError("Tên bộ xử lý không hợp lệ.")
    with _lock:
        if name not in _build:
            compiler = shutil.which("clang++") or shutil.which("c++")
            if not compiler:
                raise ValueError("Cần trình biên dịch C++17 cho chống rung và lọc gió. Trên Mac, cài Command Line Tools.")
            scratch = tempfile.TemporaryDirectory(prefix="editor-camera-")
            atexit.register(scratch.cleanup)
            output = Path(scratch.name) / name
            result = subprocess.run([compiler, "-O3", "-std=c++17", Path(__file__).with_name(name+".cpp"),
                                     "-o", output], capture_output=True, text=True)
            if result.returncode:
                raise ValueError(f"Không biên dịch được {name}. {result.stderr[-800:]}")
            _build[name] = output
        return _build[name]


def enabled(value, key):
    if type(value) is bool:
        return value
    if value == "auto":
        return True
    raise ValueError(f"{key} nhận true, false hoặc auto.")

