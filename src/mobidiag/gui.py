"""Entry point of the graphical app; the interface itself is in ``mobidiag.ui``."""

import sys

from .ui.app import main

__all__ = ["main"]

if __name__ == "__main__":
    sys.exit(main())
