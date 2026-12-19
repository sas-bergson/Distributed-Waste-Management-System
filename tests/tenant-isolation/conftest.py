import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "tenancy" / "python"))
sys.path.insert(0, str(ROOT / "tests" / "tenant-isolation"))
