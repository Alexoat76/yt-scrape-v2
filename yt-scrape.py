#!/usr/bin/env python3
"""
Legacy entry point — delegates to :func:`main.main`.

This file is kept for **backward compatibility** so that users who are
accustomed to running ``python yt-scrape.py`` continue to get the
expected behaviour.  All logic resides in :mod:`main`.

Usage:
    .. code-block:: bash

        python yt-scrape.py NetworkChuck -o csv
        python yt-scrape.py -f channels.txt --output xlsx
"""

from main import main

if __name__ == "__main__":
    main()
