import sys
from pathlib import Path

# Add the workspace root to sys.path to allow importing the 'core' package
root_path = str(Path(__file__).resolve().parents[4])
if root_path not in sys.path:
    sys.path.append(root_path)

__version__ = "0.1"
