"""Download the Silero VAD ONNX model (MIT licence) from the silero-vad wheel on PyPI.

Using the wheel avoids a PyTorch dependency: we only need the .onnx file.
"""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

DEST = Path(__file__).resolve().parent.parent / "models" / "silero_vad.onnx"


def main() -> None:
    if DEST.exists():
        print(f"already present: {DEST}")
        return
    DEST.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "--no-deps", "-q", "-d", tmp, "silero-vad==6.3"],
                       check=True)
        wheel = next(Path(tmp).glob("silero_vad-*.whl"))
        with zipfile.ZipFile(wheel) as z:
            DEST.write_bytes(z.read("silero_vad/data/silero_vad.onnx"))
    print(f"saved {DEST} ({DEST.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
