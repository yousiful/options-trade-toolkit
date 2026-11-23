#!/usr/bin/env python3
"""Run the toolkit from a checkout: python otk.py <command> ..."""

import sys

from otk.cli import main

if __name__ == "__main__":
    sys.exit(main())
