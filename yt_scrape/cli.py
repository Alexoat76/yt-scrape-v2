#!/usr/bin/env python3
"""
Command-line interface definition and argument parsing for yt-scrape.

This module builds the ``argparse`` parser that powers the entire CLI
experience. It exposes two public functions:

- :func:`build_parser` — Constructs and returns the parser (useful for
  generating ``--help`` text or documentation tooling).
- :func:`parse_args` — Parses an argument vector and returns a validated
  :class:`argparse.Namespace`.

Supported arguments:
    ==================  ==========================================
    Argument            Description
    ==================  ==========================================
    ``channels``        Zero or more channel names (positional).
    ``-f / --file``     Path to a channel-list text file.
    ``-o / --output``   Export format: ``txt``, ``csv``, ``xlsx``, ``json``.
    ``--output-dir``    Directory for output files.
    ``--mode``          Scrape mode: ``general``, ``videos``, ``shorts``, ``everything``.
    ``--headless``      Run browser headless (default: True).
    ==================  ==========================================

Design Decisions:
    - ``channels`` is ``nargs="*"`` (zero or more) so that ``-f`` alone
      is a valid invocation.  A custom validation step enforces that at
      least one channel source is present.
    - ``--headless`` uses ``BooleanOptionalAction`` (Python ≥ 3.9) to
      support both ``--headless`` and ``--no-headless`` flags.
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Tuple of allowed export format identifiers.
VALID_FORMATS: tuple[str, ...] = ("txt", "csv", "xlsx", "json")
VALID_CLI_FORMATS: tuple[str, ...] = ("txt", "csv", "xlsx", "json", "all")

#: Tuple of allowed scrape modes.
VALID_MODES: tuple[str, ...] = ("general", "videos", "shorts", "everything")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Construct the ``argparse.ArgumentParser`` for yt-scrape.

    The parser is configured with a descriptive help text, usage examples
    in the epilog, and all supported arguments.

    Returns:
        argparse.ArgumentParser: Ready-to-use parser instance.

    Example:
        >>> parser = build_parser()
        >>> parser.prog
        'yt-scrape'
    """
    parser = argparse.ArgumentParser(
        prog="yt-scrape",
        description=(
            "A world-class YouTube channel scraper.\n\n"
            "Scrapes general info (URL, location, subscriber count, etc.),\n"
            "long-form videos, and Shorts metadata from any public channel.\n"
            "Results are exported to timestamped files in one or more formats."
        ),
        epilog=(
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Examples (Local Python):\n"
            "  python main.py NetworkChuck                          # interactive mode\n"
            "  python main.py NetworkChuck Google FaztCode -o csv  # general info → CSV\n"
            "  python main.py NetworkChuck --mode videos -o xlsx   # videos → XLSX\n"
            "  python main.py NetworkChuck --mode shorts -o json   # shorts → JSON\n"
            "  python main.py NetworkChuck --mode everything -o all # all data, all formats\n"
            "  python main.py -f channels.txt --output xlsx\n"
            "  python main.py FaztCode -f channels.txt --output txt\n"
            "  python main.py NetworkChuck --no-headless --output-dir results\n"
            "\n"
            "Examples (Docker Compose):\n"
            "  docker compose run --rm scraper NetworkChuck -o csv\n"
            "  docker compose run --rm scraper -f channels.txt --output json\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Graceful Interruption:\n"
            "  Press Ctrl+C (Windows / Linux) or Cmd+C (Mac) at any time —\n"
            "  during interactive prompts OR while actively scraping — to\n"
            "  safely abort the operation. The program catches the interrupt\n"
            "  globally, logs a cancellation entry, and exits cleanly:\n\n"
            "    Operation cancelled by user. Exiting gracefully...\n\n"
            "  No messy tracebacks. Playwright browser instances are closed\n"
            "  automatically before exit.\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # -- Positional: channel names typed directly on the command line -------
    parser.add_argument(
        "channels",
        nargs="*",
        help=(
            "One or more YouTube channel names (without the @ prefix). "
            "Can be combined with -f/--file."
        ),
    )

    # -- Optional: channel list file ----------------------------------------
    parser.add_argument(
        "-f",
        "--file",
        type=str,
        default=None,
        metavar="FILE",
        help=(
            "Path to a text file containing channel names (one per line). "
            "Blank lines and lines starting with '#' are ignored."
        ),
    )

    # -- Optional: output format --------------------------------------------
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        choices=VALID_CLI_FORMATS,
        default=None,
        metavar="FORMAT",
        help=("Output file format: txt, csv, xlsx, json, or all. Default: csv."),
    )

    # -- Optional: output directory -----------------------------------------
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        metavar="DIR",
        help="Directory to save output files. Default: output/.",
    )

    # -- Optional: max videos per channel ------------------------------------
    parser.add_argument(
        "--max-videos",
        type=int,
        default=None,
        metavar="N",
        help=(
            "Maximum number of videos to scrape per channel. "
            "Set to 0 to skip video scraping. Default: 10."
        ),
    )

    # -- Optional: headless mode toggle -------------------------------------
    parser.add_argument(
        "--headless",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "Run the browser in headless mode (no visible window). "
            "Default: True. Use --no-headless for a visible browser."
        ),
    )

    # -- Optional: screenshots toggle ---------------------------------------
    parser.add_argument(
        "--screenshots",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Capture a screenshot of each channel page. Default: False.",
    )

    parser.add_argument(
        "--destination",
        type=str,
        choices=["files", "database", "both"],
        default=None,
        help="Output destination (files, database, both). If omitted, an interactive prompt is shown.",
    )

    # -- Optional: scrape mode ----------------------------------------------
    parser.add_argument(
        "--mode",
        type=str,
        choices=VALID_MODES,
        default=None,
        help="Scrape mode (general, videos, shorts, everything). If omitted, an interactive prompt is shown.",
    )

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and validate command-line arguments.

    This function enforces a business rule that is impossible to express
    with ``argparse`` alone: *at least one channel source must be provided*
    (either positional channel names or a ``--file``).

    Args:
        argv: Argument list to parse.  When ``None`` (the default),
            ``sys.argv[1:]`` is used — the standard behaviour for
            production runs.  Passing an explicit list is useful for
            unit testing without modifying ``sys.argv``.

    Returns:
        argparse.Namespace: Parsed namespace containing:
            - ``channels`` (list[str]): Positional channel names.
            - ``file`` (str | None): Path to channel-list file.
            - ``output`` (str): Export format identifier.
            - ``output_dir`` (str): Output directory path.
            - ``max_videos`` (int): Max videos per channel.
            - ``headless`` (bool): Headless browser flag.

    Raises:
        SystemExit: Raised by ``argparse`` if arguments are malformed or
            if neither channels nor a file is provided.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    # --- Custom validation -------------------------------------------------
    # argparse cannot express "at least one of these two must be present",
    # so we enforce it manually here.
    if not args.channels and not args.file:
        parser.error(
            "You must provide at least one channel name or a file with -f/--file."
        )

    # ANSI color codes
    YELLOW = "\033[93m"
    GREEN = "\033[92m"
    CYAN = "\033[96m"
    RED = "\033[91m"
    RESET = "\033[0m"

    # Interactive prompt for mode if not provided
    if not args.mode:
        if sys.stdin.isatty():
            print(f"\n{YELLOW}What do you want to scrape?{RESET}")
            print("  [1] General Info (Default)")
            print("  [2] Videos Only")
            print("  [3] Shorts Only")
            print("  [4] Everything")
            try:
                choice = input(f"{YELLOW}Enter choice [1-4]: {GREEN}").strip()
                print(RESET, end="")
            except (EOFError, KeyboardInterrupt):
                print(f"{RESET}\n\n{RED}Operation cancelled by user.{RESET}")
                sys.exit(0)

            if choice == "2":
                args.mode = "videos"
            elif choice == "3":
                args.mode = "shorts"
            elif choice == "4":
                args.mode = "everything"
            else:
                args.mode = "general"
        else:
            args.mode = "general"

    # Interactive prompt for output format if not provided
    if not args.output:
        if sys.stdin.isatty():
            print(f"\n{YELLOW}Choose output format:{RESET}")
            print("  [1] CSV (Default)")
            print("  [2] TXT")
            print("  [3] JSON")
            print("  [4] XLSX")
            print("  [5] All Formats")
            try:
                out_choice = input(f"{YELLOW}Enter choice [1-5]: {CYAN}").strip()
                print(RESET, end="")
            except (EOFError, KeyboardInterrupt):
                print(f"{RESET}\n\n{RED}Operation cancelled by user.{RESET}")
                sys.exit(0)

            format_map = {"1": "csv", "2": "txt", "3": "json", "4": "xlsx", "5": "all"}
            args.output = format_map.get(out_choice, "csv")
        else:
            args.output = "csv"

    # Interactive prompt for destination if not provided
    if not args.destination:
        if sys.stdin.isatty():
            print(f"\n{YELLOW}Choose output destination:{RESET}")
            print("  [1] Files only (Default)")
            print("  [2] Database only")
            print("  [3] Files + Database")
            try:
                dest_choice = input(f"{YELLOW}Enter choice [1-3]: {CYAN}").strip()
                print(RESET, end="")
            except (EOFError, KeyboardInterrupt):
                print(f"{RESET}\n\n{RED}Operation cancelled by user.{RESET}")
                sys.exit(0)

            dest_map = {"1": "files", "2": "database", "3": "both"}
            args.destination = dest_map.get(dest_choice, "files")
        else:
            args.destination = "files"

    # Interactive prompt for max videos if not provided and mode allows videos
    if args.max_videos is None:
        if args.mode in ("videos", "shorts", "everything", "both"):
            if sys.stdin.isatty():
                try:
                    v_choice = input(
                        f"\n{YELLOW}How many videos or shorts do you want to scrape per channel? [Default: 10]: {CYAN}"
                    ).strip()
                    print(RESET, end="")
                    args.max_videos = int(v_choice) if v_choice else 10
                except (EOFError, KeyboardInterrupt):
                    print(f"{RESET}\n\n{RED}Operation cancelled by user.{RESET}")
                    sys.exit(0)
                except ValueError:
                    args.max_videos = 10
                    print(RESET, end="")
            else:
                args.max_videos = 10
        else:
            args.max_videos = 0

    # Interactive prompt for screenshots if not provided
    if args.screenshots is None:
        if sys.stdin.isatty():
            try:
                s_choice = (
                    input(
                        f"\n{YELLOW}Do you want to take screenshots for each channel? (y/N): {CYAN}"
                    )
                    .strip()
                    .lower()
                )
                print(RESET, end="")
                args.screenshots = s_choice in ("y", "yes", "true")
            except (EOFError, KeyboardInterrupt):
                print(f"{RESET}\n\n{RED}Operation cancelled by user.{RESET}")
                sys.exit(0)
        else:
            args.screenshots = False

    return args
