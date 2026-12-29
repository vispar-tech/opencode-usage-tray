"""Entry point used by PyInstaller to build the macOS .app bundle."""

import sys

from opencode_usage.cli import main

if __name__ == "__main__":
    sys.exit(main())
