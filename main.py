#!/usr/bin/env python3
"""
yt-scrape — Main entry point for the YouTube channel scraper.

This script orchestrates the full scraping pipeline:

    1. **Parse** CLI arguments (channels, file, output format, etc.).
    2. **Load** channel names from CLI args and/or a text file.
    3. **Merge** and deduplicate the combined channel list.
    4. **Scrape** each channel's About page + video listing.
    5. **Export** results to timestamped files (txt, csv, or xlsx).

Usage:
    .. code-block:: bash

        # Scrape channels and their last 100 videos
        python main.py NetworkChuck Google FaztCode -o csv

        # Scrape only 10 videos per channel
        python main.py NetworkChuck --max-videos 10

        # Skip video scraping entirely
        python main.py NetworkChuck --max-videos 0

        # Load channels from file
        python main.py -f channels.txt -o xlsx

See Also:
    Run ``python main.py --help`` for full argument documentation.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime

from dotenv import load_dotenv

from yt_scrape.channels import (
    load_channels_from_file,
    merge_channels,
    validate_channel_name,
)
from yt_scrape.cli import VALID_FORMATS, parse_args
from yt_scrape.db import save_to_db
from yt_scrape.exporters import export
from yt_scrape.logger import setup_logger
from yt_scrape.scraper import scrape_channels


def main(argv: list[str] | None = None) -> None:
    """Run the complete yt-scrape pipeline.

    This function is the single orchestration point for the entire
    application.  It is called by ``main.py`` and ``yt-scrape.py``
    (the legacy wrapper).

    Args:
        argv: Command-line argument list.  When ``None``, the standard
            ``sys.argv[1:]`` is used.

    Raises:
        SystemExit: If no channels are available after loading/merging.
    """
    # --- Step 1: Parse CLI arguments & Environment ---
    load_dotenv()
    args = parse_args(argv)
    timestamp = datetime.now()
    timestamp_str = timestamp.strftime("%Y-%m-%d_%H%M%S")

    # Initialize logger
    logger = setup_logger(args.output_dir, timestamp_str)

    try:
        # --- Step 2: Load channels from both sources ---
        cli_channels = [validate_channel_name(ch) for ch in (args.channels or [])]

        file_channels: list[str] = []
        if args.file:
            logger.info(f"📂 Loading channels from: {args.file}")
            file_channels = load_channels_from_file(args.file)
            logger.info(f"   Found {len(file_channels)} channel(s) in file.")

        # --- Step 3: Merge and deduplicate ---
        channels = merge_channels(cli_channels, file_channels)

        if not channels:
            logger.error("❌ No channels to scrape. Provide names via CLI or file.")
            sys.exit(1)

        # Fail-fast validation: Check DATABASE_URL before launching Playwright
        if args.destination in ("database", "both"):
            db_url = os.environ.get("DATABASE_URL")
            if not db_url:
                logger.error(
                    "❌ DATABASE_URL environment variable is missing!\n"
                    "Please create a .env file with your connection string before saving to the database."
                )
                sys.exit(1)

        # Print a summary of what we're about to scrape
        logger.info(f"\n🎯 Channels to scrape ({len(channels)}):")
        for ch in channels:
            logger.info(f"   • @{ch}")

        mode_str = args.mode.capitalize() if args.mode else "General"
        logger.info(f"   🛠️  Mode: {mode_str}")

        if args.max_videos > 0 and args.mode in (
            "videos",
            "shorts",
            "everything",
            "both",
        ):
            logger.info(
                f"   📹 Media per channel : up to {args.max_videos} (videos/shorts)"
            )
        else:
            logger.info("   📹 Media scraping    : disabled (general mode only)")

        screenshot_status = "enabled ✅" if args.screenshots else "disabled"
        logger.info(f"   📸 Screenshots       : {screenshot_status}")
        logger.info("")

        # --- Step 4: Scrape with progress bar and screenshots ---
        channel_results, video_results, short_results = scrape_channels(
            channels,
            headless=args.headless,
            output_dir=args.output_dir,
            timestamp_str=timestamp_str,
            max_videos=args.max_videos,
            mode=args.mode,
            take_screenshots=args.screenshots,
        )
    except KeyboardInterrupt:

        logger.warning("\n⛔ Operation cancelled by user. Exiting gracefully...")
        print("\n\n\033[91mOperation cancelled by user. Exiting gracefully...\033[0m")
        # Flush the logger's file handler before forceful exit
        for handler in logger.handlers:
            handler.flush()
        os._exit(0)

    # --- Step 5: Export results ---
    formats_to_export = VALID_FORMATS if args.output == "all" else (args.output,)

    all_ch_paths = []
    all_vid_paths = []

    for fmt in formats_to_export:
        ch_path, vid_paths = None, []
        if args.destination in ("files", "both"):
            ch_path, vid_paths = export(
                data=channel_results,
                fmt=fmt,
                output_dir=args.output_dir,
                timestamp=timestamp,
                videos=video_results if video_results else None,
                shorts=short_results if short_results else None,
                mode=args.mode,
            )
            if ch_path:
                all_ch_paths.append(ch_path)
            all_vid_paths.extend(vid_paths)

    if args.destination in ("database", "both"):
        db_url = os.environ.get("DATABASE_URL")
        if db_url:
            save_to_db(
                database_url=db_url,
                channels=channel_results,
                videos=video_results,
                shorts=short_results,
            )

    # --- Summary ---
    logger.info(f"\n{'=' * 50}")
    logger.info("  ✅ Scraping complete!")

    if args.mode in ("general", "everything", "both"):
        logger.info(f"  📊 Channels scraped : {len(channel_results)}")
        for chp in all_ch_paths:
            logger.info(f"  📁 Channel file     : {chp}")

    if args.mode in ("videos", "everything", "both"):
        logger.info(f"  📹 Videos scraped   : {len(video_results)}")
        for i, vp in enumerate(all_vid_paths):
            if "videos" in str(vp):
                prefix = (
                    "  📁 Video files      :" if i == 0 else "                      :"
                )
                logger.info(f"{prefix} {vp}")
        if not all_vid_paths and "xlsx" in formats_to_export:
            logger.info("  📁 Videos           : included in xlsx (sheet 'Videos')")

    if args.mode in ("shorts", "everything", "both"):
        logger.info(f"  📱 Shorts scraped   : {len(short_results)}")
        for i, vp in enumerate(all_vid_paths):
            if "shorts" in str(vp):
                prefix = (
                    "  📁 Short files      :" if i == 0 else "                      :"
                )
                logger.info(f"{prefix} {vp}")
        if not all_vid_paths and "xlsx" in formats_to_export:
            logger.info("  📁 Shorts           : included in xlsx (sheet 'Shorts')")

    logger.info(f"  📄 Format           : {args.output.upper()}")
    logger.info(
        f"  📝 Log file         : {args.output_dir}/logs/yt_scrape_{timestamp_str}.log"
    )
    logger.info(f"{'=' * 50}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:

        # Use os._exit(0) to exit abruptly and prevent Playwright's unhandled asyncio Task/Future tracebacks on teardown.
        print("\n\n\033[91mOperation cancelled by user. Exiting gracefully...\033[0m")
        os._exit(0)
