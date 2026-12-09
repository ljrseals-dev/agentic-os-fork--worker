"""Back-compat entry point: python3 tests/selftest.py runs the whole stdlib test suite."""
import sys, unittest
from pathlib import Path
here = Path(__file__).resolve().parent
sys.exit(0 if unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(str(here))).wasSuccessful() else 1)
