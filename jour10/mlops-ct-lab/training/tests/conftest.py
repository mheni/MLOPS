import sys
from pathlib import Path

# Make train.py, promote.py, rollback.py and iris_data.py importable from the tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
