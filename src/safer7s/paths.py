"""Where inputs live and where derived files go. Inputs are read only from data/raw (as received)."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
BUILD = ROOT / "build"
UNPACKED = BUILD / "raw"
MIDTOWN_ZIPS = ["Crash_Data.zip", "Intersection_Data.zip", "Segment_Data.zip"]


def unpack() -> Path:
    """Unpack the City's 2026 zips into build/raw (idempotent). Returns the folder."""
    UNPACKED.mkdir(parents=True, exist_ok=True)
    for name in MIDTOWN_ZIPS:
        with zipfile.ZipFile(RAW / "2026-midtown-study" / name) as z:
            z.extractall(UNPACKED)
    return UNPACKED
