"""Entry point for the standalone background daemon exe (gpmd.exe).

Runs `gpm monitor` without needing command-line arguments.
"""
import sys

from gpm.cli import main

if __name__ == "__main__":
    sys.argv = ["gpm", "monitor", *sys.argv[1:]]
    sys.exit(main())
