#!/usr/bin/env python3
"""
Channel loading, validation, and merging utilities.

This module is the *data-ingestion layer* of yt-scrape.  It is responsible
for turning raw user input — whether from the command line or a text file —
into a clean, deduplicated list of YouTube channel handles ready for the
scraper.

Public Functions:
    - :func:`validate_channel_name` — Normalize and validate a single name.
    - :func:`load_channels_from_file` — Read channel names from a text file.
    - :func:`merge_channels` — Combine and deduplicate two channel lists.

File Format:
    The expected text-file format is simple and human-friendly::

        # Lines starting with '#' are comments
        NetworkChuck
        @Google          ← leading '@' is stripped automatically
        FaztCode

    Blank lines and leading/trailing whitespace are ignored.

Design Decisions:
    - Deduplication is **case-insensitive** (``Google`` and ``google`` are
      considered the same channel) but the *original casing of the first
      occurrence* is preserved.
    - CLI channels take priority over file channels when merging: they
      appear first in the output list and their casing wins on conflicts.
"""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def validate_channel_name(name: str) -> str:
    """Normalize and validate a YouTube channel name.

    Processing steps:
        1. Strip surrounding whitespace.
        2. Remove a leading ``@`` character (if present).
        3. Strip again (handles ``@ Google`` edge case).
        4. Reject empty results.

    Args:
        name: Raw channel name string, possibly prefixed with ``@`` or
            padded with whitespace.

    Returns:
        str: Cleaned channel name suitable for URL construction
        (e.g., ``"NetworkChuck"``).

    Raises:
        ValueError: If the name is empty or contains only whitespace
            and/or ``@`` after cleaning.

    Examples:
        >>> validate_channel_name("  @NetworkChuck  ")
        'NetworkChuck'
        >>> validate_channel_name("Google")
        'Google'
        >>> validate_channel_name("@")
        Traceback (most recent call last):
            ...
        ValueError: Invalid channel name: '@'
    """
    cleaned = name.strip().lstrip("@").strip()
    if not cleaned:
        raise ValueError(f"Invalid channel name: '{name}'")
    return cleaned


def load_channels_from_file(filepath: str | Path) -> list[str]:
    """Load channel names from a plain-text file.

    The file is read with UTF-8 encoding.  Each non-blank, non-comment
    line is treated as a single channel name and passed through
    :func:`validate_channel_name` for normalization.

    Args:
        filepath: Absolute or relative path to the channel-list file.

    Returns:
        list[str]: Ordered list of validated channel names.  An empty
        file (or one containing only comments/blanks) returns ``[]``.

    Raises:
        FileNotFoundError: If *filepath* does not point to an existing file.
        ValueError: If any line contains an invalid channel name
            (propagated from :func:`validate_channel_name`).

    Example:
        Given ``channels.txt``::

            # My favourite channels
            NetworkChuck
            @Google

        >>> load_channels_from_file("channels.txt")
        ['NetworkChuck', 'Google']
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Channel file not found: {filepath}")

    channels: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()

        # Skip blank lines and comment lines
        if not stripped or stripped.startswith("#"):
            continue

        channels.append(validate_channel_name(stripped))

    return channels


def merge_channels(
    cli_channels: list[str],
    file_channels: list[str],
) -> list[str]:
    """Merge two channel lists with case-insensitive deduplication.

    The merge strategy is:
        1. Process *cli_channels* first (they have priority).
        2. Append *file_channels* that haven't been seen yet.
        3. Comparison is lowercased, but original casing is preserved.

    This means if the CLI provides ``"networkchuck"`` and the file
    provides ``"NetworkChuck"``, the CLI version wins.

    Args:
        cli_channels: Channel names provided via CLI positional arguments.
        file_channels: Channel names loaded from a text file.

    Returns:
        list[str]: Merged, deduplicated list preserving the encounter
        order (CLI first, then file).

    Examples:
        >>> merge_channels(["A", "B"], ["C", "D"])
        ['A', 'B', 'C', 'D']
        >>> merge_channels(["NetworkChuck"], ["networkchuck", "Google"])
        ['NetworkChuck', 'Google']
        >>> merge_channels([], [])
        []
    """
    seen: set[str] = set()
    merged: list[str] = []

    for name in cli_channels + file_channels:
        key = name.lower()
        if key not in seen:
            seen.add(key)
            merged.append(name)

    return merged
