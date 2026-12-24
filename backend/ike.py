"""Book store commands, runnable from any folder: ``python path/to/backend/ike.py books``."""

import sys

from app.cli.main import main

if __name__ == "__main__":
    sys.exit(main())
