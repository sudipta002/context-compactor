import os
import sys

# Automatically add the src/ directory to the path so the package is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "src")))

from context_compactor.cli import main

if __name__ == "__main__":
    main()
