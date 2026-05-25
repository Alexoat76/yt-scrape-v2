#!/usr/bin/env python3
"""
Unit tests for :mod:`yt_scrape.exporters` — channel and video export.

Test Organization:
    - :class:`TestGenerateFilename` — Timestamped filename construction.
    - :class:`TestExportTxt` — Channel plain-text report.
    - :class:`TestExportCsv` — Channel CSV structure and data.
    - :class:`TestExportXlsx` — Channel + video Excel workbook.
    - :class:`TestExportVideosTxt` — Video plain-text report.
    - :class:`TestExportVideosCsv` — Video CSV structure and data.
    - :class:`TestExportDispatcher` — High-level ``export()`` dispatcher.
"""

import csv
from datetime import datetime

import pytest

from yt_scrape.exporters import (
    export,
    export_csv,
    export_txt,
    export_videos_csv,
    export_videos_txt,
    export_xlsx,
    generate_filename,
)
from yt_scrape.scraper import ChannelData, VideoData

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_data() -> list[ChannelData]:
    """Provide two sample channels for testing exports."""
    return [
        ChannelData(
            channel="NetworkChuck",
            url="https://networkchuck.com",
            location="USA",
            member_since="Oct 10, 2016",
            subscribers=5000000,
            videos=800,
        ),
        ChannelData(
            channel="FaztCode",
            url="https://faztcode.com",
            location="Peru",
            member_since="Jan 5, 2018",
            subscribers=1200000,
            videos=600,
        ),
    ]


@pytest.fixture
def sample_videos() -> list[VideoData]:
    """Provide sample video data for testing video exports."""
    return [
        VideoData(
            channel="NetworkChuck",
            title="Linux for Hackers",
            url="https://www.youtube.com/watch?v=vid1",
            duration="15:30",
            views=500000,
            published="2 weeks ago",
        ),
        VideoData(
            channel="NetworkChuck",
            title="Docker Tutorial",
            url="https://www.youtube.com/watch?v=vid2",
            duration="22:15",
            views=300000,
            published="1 month ago",
        ),
        VideoData(
            channel="FaztCode",
            title="React Crash Course",
            url="https://www.youtube.com/watch?v=vid3",
            duration="45:00",
            views=150000,
            published="3 days ago",
        ),
    ]


@pytest.fixture
def fixed_timestamp() -> datetime:
    """Provide a fixed timestamp for deterministic filename assertions."""
    return datetime(2026, 5, 4, 19, 30, 0)


# ---------------------------------------------------------------------------
# Filename Generation
# ---------------------------------------------------------------------------


class TestGenerateFilename:
    """Verify :func:`generate_filename` produces correctly formatted names."""

    def test_csv_format(self, fixed_timestamp):
        assert (
            generate_filename(fmt="csv", timestamp=fixed_timestamp)
            == "yt_scrape_2026-05-04_193000.csv"
        )

    def test_txt_format(self, fixed_timestamp):
        assert (
            generate_filename(fmt="txt", timestamp=fixed_timestamp)
            == "yt_scrape_2026-05-04_193000.txt"
        )

    def test_xlsx_format(self, fixed_timestamp):
        assert (
            generate_filename(fmt="xlsx", timestamp=fixed_timestamp)
            == "yt_scrape_2026-05-04_193000.xlsx"
        )

    def test_custom_prefix(self, fixed_timestamp):
        name = generate_filename(prefix="report", fmt="csv", timestamp=fixed_timestamp)
        assert name == "report_2026-05-04_193000.csv"

    def test_videos_prefix(self, fixed_timestamp):
        """Video files use the 'yt_scrape_videos' prefix."""
        name = generate_filename(
            prefix="yt_scrape_videos", fmt="csv", timestamp=fixed_timestamp
        )
        assert name == "yt_scrape_videos_2026-05-04_193000.csv"

    def test_uses_current_time_when_none(self):
        name = generate_filename(fmt="csv", timestamp=None)
        assert name.startswith("yt_scrape_") and name.endswith(".csv")

    def test_filename_contains_date(self, fixed_timestamp):
        assert "2026-05-04" in generate_filename(fmt="csv", timestamp=fixed_timestamp)


# ---------------------------------------------------------------------------
# Channel — Text Export
# ---------------------------------------------------------------------------


class TestExportTxt:
    """Verify :func:`export_txt` creates correct plain-text reports."""

    def test_creates_file(self, tmp_path, sample_data):
        fp = tmp_path / "output.txt"
        export_txt(sample_data, fp)
        assert fp.exists()

    def test_contains_channel_names(self, tmp_path, sample_data):
        fp = tmp_path / "output.txt"
        export_txt(sample_data, fp)
        content = fp.read_text()
        assert "@NetworkChuck" in content
        assert "@FaztCode" in content

    def test_contains_all_fields(self, tmp_path, sample_data):
        fp = tmp_path / "output.txt"
        export_txt(sample_data, fp)
        content = fp.read_text()
        assert "https://networkchuck.com" in content
        assert "USA" in content
        assert "5000000" in content

    def test_contains_total_count(self, tmp_path, sample_data):
        fp = tmp_path / "output.txt"
        export_txt(sample_data, fp)
        assert "Total channels scraped: 2" in fp.read_text()

    def test_empty_data(self, tmp_path):
        fp = tmp_path / "output.txt"
        export_txt([], fp)
        assert "Total channels scraped: 0" in fp.read_text()


# ---------------------------------------------------------------------------
# Channel — CSV Export
# ---------------------------------------------------------------------------


class TestExportCsv:
    """Verify :func:`export_csv` creates correct CSV files."""

    def test_creates_file(self, tmp_path, sample_data):
        fp = tmp_path / "output.csv"
        export_csv(sample_data, fp)
        assert fp.exists()

    def test_correct_headers(self, tmp_path, sample_data):
        fp = tmp_path / "output.csv"
        export_csv(sample_data, fp)
        with fp.open() as f:
            headers = next(csv.reader(f))
        assert headers == [
            "channel_id",
            "channel",
            "url",
            "location",
            "member_since",
            "subscribers",
            "videos",
        ]

    def test_correct_row_count(self, tmp_path, sample_data):
        fp = tmp_path / "output.csv"
        export_csv(sample_data, fp)
        with fp.open() as f:
            assert len(list(csv.reader(f))) == 3

    def test_data_values(self, tmp_path, sample_data):
        fp = tmp_path / "output.csv"
        export_csv(sample_data, fp)
        with fp.open() as f:
            reader = csv.reader(f)
            next(reader)
            row1 = next(reader)
        assert row1[1] == "NetworkChuck"
        assert row1[2] == "https://networkchuck.com"

    def test_empty_data(self, tmp_path):
        fp = tmp_path / "output.csv"
        export_csv([], fp)
        with fp.open() as f:
            assert len(list(csv.reader(f))) == 1


# ---------------------------------------------------------------------------
# Channel + Video — Excel Export
# ---------------------------------------------------------------------------


class TestExportXlsx:
    """Verify :func:`export_xlsx` creates correct Excel workbooks."""

    def test_creates_file(self, tmp_path, sample_data):
        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp)
        assert fp.exists()

    def test_correct_channel_headers(self, tmp_path, sample_data):
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp)
        ws = load_workbook(fp).active
        headers = [ws.cell(row=1, column=i).value for i in range(1, 8)]
        assert headers == [
            "Channel Id",
            "Channel",
            "Url",
            "Location",
            "Member Since",
            "Subscribers",
            "Videos",
        ]

    def test_correct_row_count(self, tmp_path, sample_data):
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp)
        assert load_workbook(fp).active.max_row == 3

    def test_data_values(self, tmp_path, sample_data):
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp)
        ws = load_workbook(fp).active
        assert ws.cell(row=2, column=2).value == "NetworkChuck"
        assert ws.cell(row=3, column=2).value == "FaztCode"

    def test_header_is_bold(self, tmp_path, sample_data):
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp)
        assert load_workbook(fp).active.cell(row=1, column=1).font.bold is True

    def test_sheet_title(self, tmp_path, sample_data):
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp)
        assert load_workbook(fp).active.title == "YouTube Channels"

    def test_videos_sheet_created(self, tmp_path, sample_data, sample_videos):
        """When videos are provided, a 'Videos' sheet should be created."""
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp, videos=sample_videos)
        wb = load_workbook(fp)
        assert "Videos" in wb.sheetnames

    def test_videos_sheet_headers(self, tmp_path, sample_data, sample_videos):
        """The Videos sheet should have correct column headers."""
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp, videos=sample_videos)
        ws = load_workbook(fp)["Videos"]
        headers = [ws.cell(row=1, column=i).value for i in range(1, 8)]
        assert headers == [
            "Channel Id",
            "Channel",
            "Title",
            "Url",
            "Duration",
            "Views",
            "Published",
        ]

    def test_videos_sheet_row_count(self, tmp_path, sample_data, sample_videos):
        """The Videos sheet should have header + data rows."""
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp, videos=sample_videos)
        ws = load_workbook(fp)["Videos"]
        assert ws.max_row == 4  # header + 3 videos

    def test_no_videos_sheet_without_data(self, tmp_path, sample_data):
        """Without video data, only the Channels sheet should exist."""
        from openpyxl import load_workbook

        fp = tmp_path / "output.xlsx"
        export_xlsx(sample_data, fp, videos=None)
        wb = load_workbook(fp)
        assert len(wb.sheetnames) == 1


# ---------------------------------------------------------------------------
# Video — Text Export
# ---------------------------------------------------------------------------


class TestExportVideosTxt:
    """Verify :func:`export_videos_txt` creates correct video reports."""

    def test_creates_file(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.txt"
        export_videos_txt(sample_videos, fp)
        assert fp.exists()

    def test_contains_video_titles(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.txt"
        export_videos_txt(sample_videos, fp)
        content = fp.read_text()
        assert "Linux for Hackers" in content
        assert "Docker Tutorial" in content
        assert "React Crash Course" in content

    def test_contains_video_urls(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.txt"
        export_videos_txt(sample_videos, fp)
        content = fp.read_text()
        assert "watch?v=vid1" in content

    def test_groups_by_channel(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.txt"
        export_videos_txt(sample_videos, fp)
        content = fp.read_text()
        assert "@NetworkChuck" in content
        assert "@FaztCode" in content

    def test_contains_total_count(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.txt"
        export_videos_txt(sample_videos, fp)
        assert "Total videos scraped: 3" in fp.read_text()

    def test_empty_data(self, tmp_path):
        fp = tmp_path / "videos.txt"
        export_videos_txt([], fp)
        assert "Total videos scraped: 0" in fp.read_text()


# ---------------------------------------------------------------------------
# Video — CSV Export
# ---------------------------------------------------------------------------


class TestExportVideosCsv:
    """Verify :func:`export_videos_csv` creates correct CSV files."""

    def test_creates_file(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.csv"
        export_videos_csv(sample_videos, fp)
        assert fp.exists()

    def test_correct_headers(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.csv"
        export_videos_csv(sample_videos, fp)
        with fp.open() as f:
            headers = next(csv.reader(f))
        assert headers == [
            "channel_id",
            "channel",
            "title",
            "url",
            "duration",
            "views",
            "published",
        ]

    def test_correct_row_count(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.csv"
        export_videos_csv(sample_videos, fp)
        with fp.open() as f:
            assert len(list(csv.reader(f))) == 4  # header + 3 videos

    def test_data_values(self, tmp_path, sample_videos):
        fp = tmp_path / "videos.csv"
        export_videos_csv(sample_videos, fp)
        with fp.open() as f:
            reader = csv.reader(f)
            next(reader)
            row1 = next(reader)
        assert row1[1] == "NetworkChuck"
        assert row1[2] == "Linux for Hackers"

    def test_empty_data(self, tmp_path):
        fp = tmp_path / "videos.csv"
        export_videos_csv([], fp)
        with fp.open() as f:
            assert len(list(csv.reader(f))) == 1


# ---------------------------------------------------------------------------
# Export Dispatcher
# ---------------------------------------------------------------------------


class TestExportDispatcher:
    """Verify the high-level :func:`export` dispatcher."""

    def test_csv_dispatch(self, tmp_path, sample_data, fixed_timestamp):
        ch_path, vid_paths = export(sample_data, "csv", str(tmp_path), fixed_timestamp)
        assert ch_path is not None and ch_path.exists() and ch_path.suffix == ".csv"
        assert not vid_paths  # no videos provided

    def test_txt_dispatch(self, tmp_path, sample_data, fixed_timestamp):
        ch_path, vid_paths = export(sample_data, "txt", str(tmp_path), fixed_timestamp)
        assert ch_path is not None and ch_path.exists() and ch_path.suffix == ".txt"
        assert not vid_paths

    def test_json_dispatch(self, tmp_path, sample_data, fixed_timestamp):
        ch_path, vid_paths = export(sample_data, "json", str(tmp_path), fixed_timestamp)
        assert ch_path is not None and ch_path.exists() and ch_path.suffix == ".json"
        assert not vid_paths

    def test_xlsx_dispatch(self, tmp_path, sample_data, fixed_timestamp):
        ch_path, vid_paths = export(sample_data, "xlsx", str(tmp_path), fixed_timestamp)
        assert ch_path is not None and ch_path.exists() and ch_path.suffix == ".xlsx"
        assert not vid_paths

    def test_csv_with_videos(
        self, tmp_path, sample_data, sample_videos, fixed_timestamp
    ):
        """When videos are provided with CSV, a separate video file is created."""
        ch_path, vid_paths = export(
            sample_data,
            "csv",
            str(tmp_path),
            fixed_timestamp,
            videos=sample_videos,
            mode="both",
        )
        assert ch_path is not None and ch_path.exists()
        assert vid_paths and len(vid_paths) > 0 and vid_paths[0].exists()
        assert "videos" in vid_paths[0].name

    def test_txt_with_videos(
        self, tmp_path, sample_data, sample_videos, fixed_timestamp
    ):
        """When videos are provided with TXT, a separate video file is created."""
        ch_path, vid_paths = export(
            sample_data,
            "txt",
            str(tmp_path),
            fixed_timestamp,
            videos=sample_videos,
            mode="both",
        )
        assert ch_path is not None and ch_path.exists()
        assert vid_paths and len(vid_paths) > 0 and vid_paths[0].exists()

    def test_xlsx_with_videos_separate_files(
        self, tmp_path, sample_data, sample_videos, fixed_timestamp
    ):
        """For XLSX, videos now go into separate files just like other formats, in addition to the second sheet."""
        ch_path, vid_paths = export(
            sample_data,
            "xlsx",
            str(tmp_path),
            fixed_timestamp,
            videos=sample_videos,
            mode="both",
        )
        assert ch_path is not None and ch_path.exists()
        assert vid_paths and len(vid_paths) > 0 and vid_paths[0].exists()

    def test_json_with_videos_separate_files(
        self, tmp_path, sample_data, sample_videos, fixed_timestamp
    ):
        """For JSON, videos go into separate files."""
        ch_path, vid_paths = export(
            sample_data,
            "json",
            str(tmp_path),
            fixed_timestamp,
            videos=sample_videos,
            mode="both",
        )
        assert ch_path is not None and ch_path.exists()
        assert vid_paths and len(vid_paths) > 0 and vid_paths[0].exists()

    def test_creates_output_directory(self, tmp_path, sample_data, fixed_timestamp):
        out_dir = tmp_path / "new_subdir" / "results"
        ch_path, _ = export(sample_data, "csv", str(out_dir), fixed_timestamp)
        assert out_dir.exists() and ch_path.exists()

    def test_invalid_format_raises(self, sample_data, fixed_timestamp):
        with pytest.raises(ValueError, match="Unsupported format"):
            export(sample_data, "pdf", "output", fixed_timestamp)
