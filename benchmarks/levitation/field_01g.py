"""python universal-form-discovery/tools/ufd_investigate.py benchmarks/levitation/field_01g.py --out FOLDER --budget 3000000"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmarks import levitation  # noqa: E402

field = {"name": "Passive levitation at room temperature", "questions": [levitation.question(0.1)]}
