#!/usr/bin/env python3
"""
Multi-format export engine for scraped YouTube channel and video data.

This module transforms :class:`~yt_scrape.scraper.ChannelData` and
:class:`~yt_scrape.scraper.VideoData` instances into timestamped output
files in one of three formats:

=======  ============  ==================================================
Format   Extension     Description
=======  ============  ==================================================
``txt``  ``.txt``      Human-readable report with aligned labels.
``csv``  ``.csv``      RFC 4180-compliant comma-separated values.
``xlsx`` ``.xlsx``     Styled Excel workbook via ``openpyxl``.
``json`` ``.json``     Structured JSON file containing both channels and videos.
=======  ============  ==================================================

Output Files:
    Each export run produces up to **two files** with the same timestamp::

        yt_scrape_2026-05-04_193000.csv         ← channel metadata
        yt_scrape_videos_2026-05-04_193000.csv  ← video details

    For XLSX, both datasets are stored in a single workbook with
    two sheets: "YouTube Channels" and "Videos".

Public Functions:
    - :func:`generate_filename` — Build a timestamped filename string.
    - :func:`export_txt` / :func:`export_videos_txt` — Plain-text reports.
    - :func:`export_csv` / :func:`export_videos_csv` — CSV files.
    - :func:`export_xlsx` — Styled Excel workbook (channels + videos sheets).
    - :func:`export_json` — JSON file with channels and videos arrays.
    - :func:`export` — High-level dispatcher (format → exporter).
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Callable

from yt_scrape.scraper import ChannelData, ShortData, VideoData

# ---------------------------------------------------------------------------
# Filename Generation
# ---------------------------------------------------------------------------


def generate_filename(
    prefix: str = "yt_scrape",
    fmt: str = "csv",
    timestamp: datetime | None = None,
) -> str:
    """Generate a timestamped filename for an export file.

    The timestamp is formatted as ``YYYY-MM-DD_HHMMSS`` to produce
    filenames that sort chronologically in any file manager.

    Args:
        prefix: Filename prefix.  Defaults to ``"yt_scrape"``.
        fmt: File extension (without the dot).  One of ``"txt"``,
            ``"csv"``, ``"xlsx"``, or ``"json"``.
        timestamp: The datetime to embed in the filename.  If ``None``,
            uses :func:`datetime.now`.

    Returns:
        str: A filename string like ``"yt_scrape_2026-05-04_193000.csv"``.

    Example:
        >>> from datetime import datetime
        >>> generate_filename(fmt="csv", timestamp=datetime(2026, 5, 4, 19, 30))
        'yt_scrape_2026-05-04_193000.csv'
    """
    ts = timestamp or datetime.now()
    ts_str = ts.strftime("%Y-%m-%d_%H%M%S")
    return f"{prefix}_{ts_str}.{fmt}"


# ---------------------------------------------------------------------------
# Channel — Text Exporter
# ---------------------------------------------------------------------------


def export_txt(data: list[ChannelData], filepath: str | Path) -> None:
    """Export channel data as a human-readable plain-text report.

    Args:
        data: List of :class:`ChannelData` instances to export.
        filepath: Destination file path (will be created/overwritten).
    """
    path = Path(filepath)
    lines: list[str] = []

    # --- Header ---
    lines.append("=" * 60)
    lines.append("  YouTube Channel Scrape Report")
    lines.append(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 60)
    lines.append("")

    # --- Channel blocks ---
    for i, channel in enumerate(data, start=1):
        lines.append(f"--- Channel {i}: @{channel.channel} ---")
        lines.append(f"  Channel ID   : {channel.channel_id}")
        lines.append(f"  URL          : {channel.url}")
        lines.append(f"  Location     : {channel.location}")
        lines.append(f"  Member Since : {channel.member_since}")
        lines.append(f"  Subscribers  : {channel.subscribers}")
        lines.append(f"  Videos       : {channel.videos}")
        lines.append("")

    # --- Footer ---
    lines.append("=" * 60)
    lines.append(f"  Total channels scraped: {len(data)}")
    lines.append("=" * 60)

    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Channel — CSV Exporter
# ---------------------------------------------------------------------------


def export_csv(data: list[ChannelData], filepath: str | Path) -> None:
    """Export channel data as a CSV file.

    Args:
        data: List of :class:`ChannelData` instances to export.
        filepath: Destination file path (will be created/overwritten).
    """
    path = Path(filepath)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(ChannelData.field_names())
        for channel in data:
            writer.writerow(channel.to_list())


# ---------------------------------------------------------------------------
# Channel — Excel Exporter
# ---------------------------------------------------------------------------


def _build_xlsx_sheet(ws, headers: list[str], rows: list[list]) -> None:
    """Populate and style a single Excel worksheet.

    Creates a header row with bold white text on a red background,
    writes all data rows, and auto-adjusts column widths.

    Args:
        ws: An ``openpyxl`` worksheet object.
        headers: Column header names.
        rows: List of row data (each row is a list of values).
    """
    from openpyxl.styles import Alignment, Font, PatternFill

    header_font = Font(bold=True, color="FFFFFF", size=12)
    header_fill = PatternFill(
        start_color="FF4444", end_color="FF4444", fill_type="solid"
    )
    header_alignment = Alignment(horizontal="center")

    # Write header row
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(
            row=1,
            column=col_idx,
            value=header.replace("_", " ").title(),
        )
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Write data rows
    for row_idx, row_data in enumerate(rows, start=2):
        for col_idx, value in enumerate(row_data, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

    # Auto-adjust column widths
    for col_idx, header in enumerate(headers, start=1):
        max_length = len(header)
        for row_idx in range(2, len(rows) + 2):
            cell_value = str(ws.cell(row=row_idx, column=col_idx).value or "")
            max_length = max(max_length, len(cell_value))
        col_letter = (
            chr(64 + col_idx)
            if col_idx <= 26
            else f"{chr(64 + col_idx // 26)}{chr(64 + col_idx % 26)}"
        )
        ws.column_dimensions[col_letter].width = min(max_length + 4, 50)


def export_xlsx(
    data: list[ChannelData],
    filepath: str | Path,
    videos: list[VideoData] | None = None,
    shorts: list[ShortData] | None = None,
) -> None:
    """Export channel (and optionally video/short) data as a styled Excel workbook.

    The workbook always contains a "YouTube Channels" sheet.  If *videos*
    is provided and non-empty, a second "Videos" sheet is added. If *shorts*
    is provided and non-empty, a "Shorts" sheet is added.

    Args:
        data: List of :class:`ChannelData` instances to export.
        filepath: Destination file path (will be created/overwritten).
        videos: Optional list of :class:`VideoData` instances.
        shorts: Optional list of :class:`ShortData` instances.

    Raises:
        ImportError: If ``openpyxl`` is not installed.
    """
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ImportError(
            "openpyxl is required for xlsx export. "
            "Install it with: pip install openpyxl"
        )

    wb = Workbook()

    # --- Sheet 1: Channel data ---
    ws_channels = wb.active
    ws_channels.title = "YouTube Channels"
    _build_xlsx_sheet(
        ws_channels,
        headers=ChannelData.field_names(),
        rows=[ch.to_list() for ch in data],
    )

    # --- Sheet 2: Video data (optional) ---
    if videos:
        ws_videos = wb.create_sheet(title="Videos")
        _build_xlsx_sheet(
            ws_videos,
            headers=VideoData.field_names(),
            rows=[v.to_list() for v in videos],
        )

    # --- Sheet 3: Short data (optional) ---
    if shorts:
        ws_shorts = wb.create_sheet(title="Shorts")
        _build_xlsx_sheet(
            ws_shorts,
            headers=ShortData.field_names(),
            rows=[s.to_list() for s in shorts],
        )

    wb.save(str(filepath))


# ---------------------------------------------------------------------------
# Channel & Video — JSON Exporter
# ---------------------------------------------------------------------------


def export_json(
    data: list[ChannelData],
    filepath: str | Path,
) -> None:
    """Export channel data as a JSON file."""
    import dataclasses

    output = {"channels": [dataclasses.asdict(ch) for ch in data]}

    path = Path(filepath)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, ensure_ascii=False)


def export_videos_json(
    videos: list[VideoData],
    filepath: str | Path,
) -> None:
    """Export video data as a JSON file."""
    import dataclasses

    output = {"videos": [dataclasses.asdict(v) for v in videos]}

    path = Path(filepath)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Video — Text Exporter
# ---------------------------------------------------------------------------


def export_videos_txt(
    videos: list[VideoData],
    filepath: str | Path,
) -> None:
    """Export video data as a human-readable plain-text report.

    Groups videos by channel with a numbered listing showing title,
    URL, duration, views, and publication date.

    Args:
        videos: List of :class:`VideoData` instances to export.
        filepath: Destination file path (will be created/overwritten).
    """
    path = Path(filepath)
    lines: list[str] = []

    lines.append("=" * 60)
    lines.append("  YouTube Video Scrape Report")
    lines.append(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 60)
    lines.append("")

    # Group videos by channel
    channels_seen: dict[str, list[VideoData]] = {}
    for v in videos:
        channels_seen.setdefault(v.channel, []).append(v)

    for ch_name, ch_videos in channels_seen.items():
        lines.append(f"=== @{ch_name} — {len(ch_videos)} video(s) ===")
        lines.append("")
        for i, v in enumerate(ch_videos, start=1):
            lines.append(f"  {i:3d}. {v.title}")
            lines.append(f"       Channel ID: {v.channel_id}")
            lines.append(f"       URL      : {v.url}")
            lines.append(f"       Duration : {v.duration}")
            lines.append(f"       Views    : {v.views}")
            lines.append(f"       Published: {v.published}")
            lines.append("")

    lines.append("=" * 60)
    lines.append(f"  Total videos scraped: {len(videos)}")
    lines.append("=" * 60)

    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Video — CSV Exporter
# ---------------------------------------------------------------------------


def export_videos_csv(
    videos: list[VideoData],
    filepath: str | Path,
) -> None:
    """Export video data as a CSV file.

    Args:
        videos: List of :class:`VideoData` instances to export.
        filepath: Destination file path (will be created/overwritten).
    """
    path = Path(filepath)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(VideoData.field_names())
        for video in videos:
            writer.writerow(video.to_list())


# ---------------------------------------------------------------------------
# Video — XLSX Exporter
# ---------------------------------------------------------------------------


def export_videos_xlsx(
    videos: list[VideoData],
    filepath: str | Path,
) -> None:
    """Export video data as a styled Excel workbook.

    Args:
        videos: List of :class:`VideoData` instances to export.
        filepath: Destination file path (will be created/overwritten).
    """
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ImportError(
            "openpyxl is required for xlsx export. "
            "Install it with: pip install openpyxl"
        )

    wb = Workbook()
    ws_videos = wb.active
    ws_videos.title = "Videos"

    _build_xlsx_sheet(
        ws_videos,
        headers=VideoData.field_names(),
        rows=[v.to_list() for v in videos],
    )

    wb.save(str(filepath))


# ---------------------------------------------------------------------------
# Short — Text Exporter
# ---------------------------------------------------------------------------


def export_shorts_txt(
    shorts: list[ShortData],
    filepath: str | Path,
) -> None:
    """Export short data as a human-readable plain-text report."""
    path = Path(filepath)
    lines: list[str] = []

    lines.append("=" * 60)
    lines.append("  YouTube Short Scrape Report")
    lines.append(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 60)
    lines.append("")

    # Group shorts by channel
    channels_seen: dict[str, list[ShortData]] = {}
    for s in shorts:
        channels_seen.setdefault(s.channel, []).append(s)

    for ch_name, ch_shorts in channels_seen.items():
        lines.append(f"=== @{ch_name} — {len(ch_shorts)} short(s) ===")
        lines.append("")
        for i, s in enumerate(ch_shorts, start=1):
            lines.append(f"  {i:3d}. {s.title}")
            lines.append(f"       Channel ID: {s.channel_id}")
            lines.append(f"       URL      : {s.url}")
            lines.append(f"       Views    : {s.views}")
            lines.append("")

    lines.append("=" * 60)
    lines.append(f"  Total shorts scraped: {len(shorts)}")
    lines.append("=" * 60)

    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Short — CSV Exporter
# ---------------------------------------------------------------------------


def export_shorts_csv(
    shorts: list[ShortData],
    filepath: str | Path,
) -> None:
    """Export short data as a CSV file."""
    path = Path(filepath)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(ShortData.field_names())
        for short in shorts:
            writer.writerow(short.to_list())


# ---------------------------------------------------------------------------
# Short — JSON Exporter
# ---------------------------------------------------------------------------


def export_shorts_json(
    shorts: list[ShortData],
    filepath: str | Path,
) -> None:
    """Export short data as a JSON file."""
    import dataclasses

    output = {"shorts": [dataclasses.asdict(s) for s in shorts]}

    path = Path(filepath)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Short — XLSX Exporter
# ---------------------------------------------------------------------------


def export_shorts_xlsx(
    shorts: list[ShortData],
    filepath: str | Path,
) -> None:
    """Export short data as a styled Excel workbook."""
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ImportError(
            "openpyxl is required for xlsx export. "
            "Install it with: pip install openpyxl"
        )

    wb = Workbook()
    ws_shorts = wb.active
    ws_shorts.title = "Shorts"

    _build_xlsx_sheet(
        ws_shorts,
        headers=ShortData.field_names(),
        rows=[s.to_list() for s in shorts],
    )

    wb.save(str(filepath))


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

#: Registry mapping format identifiers to their channel exporter functions.
_EXPORTERS: dict[str, Callable] = {
    "txt": export_txt,
    "csv": export_csv,
    "xlsx": export_xlsx,
    "json": export_json,
}

#: Registry mapping format identifiers to their video exporter functions.
_VIDEO_EXPORTERS: dict[str, Callable] = {
    "txt": export_videos_txt,
    "csv": export_videos_csv,
    "json": export_videos_json,
    "xlsx": export_videos_xlsx,
}

#: Registry mapping format identifiers to their short exporter functions.
_SHORT_EXPORTERS: dict[str, Callable] = {
    "txt": export_shorts_txt,
    "csv": export_shorts_csv,
    "json": export_shorts_json,
    "xlsx": export_shorts_xlsx,
}


def export(
    data: list[ChannelData],
    fmt: str,
    output_dir: str = "output",
    timestamp: datetime | None = None,
    videos: list[VideoData] | None = None,
    shorts: list[ShortData] | None = None,
    mode: str = "general",
) -> tuple[Path | None, list[Path]]:
    """Export channel and video data into the appropriate folder structure.

    Args:
        data: List of :class:`ChannelData` instances to export.
        fmt: Output format — one of ``"txt"``, ``"csv"``, ``"xlsx"``, or ``"json"``.
        output_dir: Root directory path for output files.
        timestamp: Datetime to embed in directory/filenames.
        videos: Optional list of :class:`VideoData` instances.
        shorts: Optional list of :class:`ShortData` instances.
        mode: Scrape mode (``general``, ``videos``, ``shorts``, ``everything``).

    Returns:
        tuple[Path | None, list[Path]]: Path to the channel file, and a list of paths
        to the generated video/short files.
    """
    if fmt not in _EXPORTERS:
        raise ValueError(
            f"Unsupported format: '{fmt}'. Choose one of: {list(_EXPORTERS.keys())}"
        )

    ts_str = (
        timestamp.strftime("%Y-%m-%d_%H%M%S")
        if timestamp
        else datetime.now().strftime("%Y-%m-%d_%H%M%S")
    )
    root_out = Path(output_dir)

    # The 'general' directory is used for channel data and the consolidated videos file
    general_dir = root_out / f"yt_scrape_general_{ts_str}"
    general_dir.mkdir(parents=True, exist_ok=True)

    ch_filepath: Path | None = None
    vid_filepaths: list[Path] = []

    # --- Export channel data ---
    if mode in ("general", "everything", "both"):
        ch_filename = f"yt_scrape_channels_{ts_str}.{fmt}"
        ch_filepath = general_dir / ch_filename

        if fmt == "xlsx":
            # XLSX: pass videos and shorts to create additional sheets in the same workbook
            export_xlsx(data, ch_filepath, videos=videos, shorts=shorts)
        else:
            _EXPORTERS[fmt](data, ch_filepath)

    # --- Export video data ---
    if mode in ("videos", "everything", "both") and videos:
        # 1. Consolidated videos file in general dir
        consolidated_vid_filename = f"yt_scrape_all_videos_{ts_str}.{fmt}"
        consolidated_vid_path = general_dir / consolidated_vid_filename
        _VIDEO_EXPORTERS[fmt](videos, consolidated_vid_path)
        vid_filepaths.append(consolidated_vid_path)

        # 2. Per-channel video files
        channels_seen: dict[str, list[VideoData]] = {}
        for v in videos:
            channels_seen.setdefault(v.channel, []).append(v)

        for ch_name, ch_videos in channels_seen.items():
            ch_dir = root_out / f"{ch_name}_{ts_str}"
            ch_dir.mkdir(parents=True, exist_ok=True)

            ch_vid_filename = f"yt_scrape_videos_{ch_name}_{ts_str}.{fmt}"
            ch_vid_path = ch_dir / ch_vid_filename
            _VIDEO_EXPORTERS[fmt](ch_videos, ch_vid_path)
            vid_filepaths.append(ch_vid_path)

    # --- Export short data ---
    if mode in ("shorts", "everything", "both") and shorts:
        # 1. Consolidated shorts file in general dir
        consolidated_short_filename = f"yt_scrape_all_shorts_{ts_str}.{fmt}"
        consolidated_short_path = general_dir / consolidated_short_filename
        _SHORT_EXPORTERS[fmt](shorts, consolidated_short_path)
        vid_filepaths.append(consolidated_short_path)

        # 2. Per-channel short files
        channels_seen_s: dict[str, list[ShortData]] = {}
        for s in shorts:
            channels_seen_s.setdefault(s.channel, []).append(s)

        for ch_name, ch_shorts in channels_seen_s.items():
            ch_dir = root_out / f"{ch_name}_{ts_str}"
            ch_dir.mkdir(parents=True, exist_ok=True)

            ch_short_filename = f"yt_scrape_shorts_{ch_name}_{ts_str}.{fmt}"
            ch_short_path = ch_dir / ch_short_filename
            _SHORT_EXPORTERS[fmt](ch_shorts, ch_short_path)
            vid_filepaths.append(ch_short_path)

    return ch_filepath, vid_filepaths
