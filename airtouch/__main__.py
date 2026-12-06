"""Allow ``python -m airtouch``."""

import sys

from airtouch.app import main

if __name__ == "__main__":
    sys.exit(main())
