import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest
from app import db

SNAP = ROOT / "data" / "turtle_snapshot.json"


@pytest.fixture()
def conn(tmp_path):
    c = db.connect(tmp_path / "t.db")
    db.init(c)
    db.seed(c, SNAP)
    return c
