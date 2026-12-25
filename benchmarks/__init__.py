"""Optional reproducible performance experiments. Run them from the repository root."""
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "universal-form-discovery"
# The tools exist only inside the installable skill.
sys.path.insert(0, str(SKILL))
