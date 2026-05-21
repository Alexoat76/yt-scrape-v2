#!/usr/bin/env python3
"""
Unit tests for :mod:`yt_scrape.cli` — CLI argument parsing.

These tests verify that the ``argparse``-based CLI correctly handles
all supported arguments, defaults, and validation rules without
launching any browser or touching the network.

Test Organization:
    - :class:`TestBuildParser` — Parser construction sanity checks.
    - :class:`TestParseArgsChannels` — Positional channel name parsing.
    - :class:`TestParseArgsFile` — ``-f / --file`` option handling.
    - :class:`TestParseArgsCombined` — CLI + file interactions.
    - :class:`TestParseArgsOutputFormat` — ``-o / --output`` choices.
    - :class:`TestParseArgsOutputDir` — ``--output-dir`` default/custom.
    - :class:`TestParseArgsHeadless` — ``--headless / --no-headless``.
    - :class:`TestParseArgsValidation` — Error cases and edge conditions.
"""

import pytest

from yt_scrape.cli import build_parser, parse_args

# ---------------------------------------------------------------------------
# Parser Construction
# ---------------------------------------------------------------------------


class TestBuildParser:
    """Verify that :func:`build_parser` returns a properly configured parser."""

    def test_returns_argument_parser(self):
        """Parser object should be non-None with correct program name."""
        parser = build_parser()
        assert parser is not None
        assert parser.prog == "yt-scrape"


# ---------------------------------------------------------------------------
# Channel Names from CLI
# ---------------------------------------------------------------------------


class TestParseArgsChannels:
    """Verify positional channel name parsing."""

    def test_single_channel(self):
        """A single positional argument should be captured as a one-item list."""
        args = parse_args(["NetworkChuck"])
        assert args.channels == ["NetworkChuck"]

    def test_multiple_channels(self):
        """Multiple positional arguments should all be captured in order."""
        args = parse_args(["NetworkChuck", "Google", "FaztCode"])
        assert args.channels == ["NetworkChuck", "Google", "FaztCode"]


# ---------------------------------------------------------------------------
# File Option
# ---------------------------------------------------------------------------


class TestParseArgsFile:
    """Verify the ``-f / --file`` option for loading channels from a file."""

    def test_short_flag(self):
        """``-f`` should set ``args.file`` and leave ``args.channels`` empty."""
        args = parse_args(["-f", "channels.txt"])
        assert args.file == "channels.txt"
        assert args.channels == []

    def test_long_flag(self):
        """``--file`` should work identically to ``-f``."""
        args = parse_args(["--file", "my_channels.txt"])
        assert args.file == "my_channels.txt"


# ---------------------------------------------------------------------------
# Combined: CLI + File
# ---------------------------------------------------------------------------


class TestParseArgsCombined:
    """Verify that CLI channels and file option can coexist."""

    def test_channels_and_file(self):
        """Both positional channels and a file path should be captured."""
        args = parse_args(["FaztCode", "-f", "channels.txt"])
        assert args.channels == ["FaztCode"]
        assert args.file == "channels.txt"


# ---------------------------------------------------------------------------
# Output Format
# ---------------------------------------------------------------------------


class TestParseArgsOutputFormat:
    """Verify the ``-o / --output`` format selection."""

    def test_default_is_csv(self):
        """When no ``-o`` flag is provided, the default should be ``csv``."""
        args = parse_args(["NetworkChuck"])
        assert args.output == "csv"

    def test_txt_format(self):
        """``-o txt`` should set output to ``txt``."""
        args = parse_args(["NetworkChuck", "-o", "txt"])
        assert args.output == "txt"

    def test_xlsx_format(self):
        """``--output xlsx`` should set output to ``xlsx``."""
        args = parse_args(["NetworkChuck", "--output", "xlsx"])
        assert args.output == "xlsx"

    def test_invalid_format_exits(self):
        """An unrecognized format like ``pdf`` should cause a SystemExit."""
        with pytest.raises(SystemExit):
            parse_args(["NetworkChuck", "-o", "pdf"])


# ---------------------------------------------------------------------------
# Output Directory
# ---------------------------------------------------------------------------


class TestParseArgsOutputDir:
    """Verify the ``--output-dir`` option."""

    def test_default_is_output(self):
        """When not specified, output directory should default to ``output``."""
        args = parse_args(["NetworkChuck"])
        assert args.output_dir == "output"

    def test_custom_directory(self):
        """A custom ``--output-dir`` value should be captured verbatim."""
        args = parse_args(["NetworkChuck", "--output-dir", "/tmp/results"])
        assert args.output_dir == "/tmp/results"


# ---------------------------------------------------------------------------
# Headless Mode
# ---------------------------------------------------------------------------


class TestParseArgsHeadless:
    """Verify the ``--headless / --no-headless`` toggle."""

    def test_default_is_true(self):
        """Headless mode should be enabled by default."""
        args = parse_args(["NetworkChuck"])
        assert args.headless is True

    def test_no_headless_flag(self):
        """``--no-headless`` should disable headless mode."""
        args = parse_args(["NetworkChuck", "--no-headless"])
        assert args.headless is False

    def test_explicit_headless_flag(self):
        """``--headless`` should explicitly enable headless mode."""
        args = parse_args(["NetworkChuck", "--headless"])
        assert args.headless is True


# ---------------------------------------------------------------------------
# Max Videos
# ---------------------------------------------------------------------------


class TestParseArgsMaxVideos:
    """Verify the ``--max-videos`` option."""

    def test_default_is_10(self):
        """When not specified, max_videos should default to 10."""
        args = parse_args(["NetworkChuck", "--mode", "videos"])
        assert args.max_videos == 10

    def test_custom_value(self):
        """A custom ``--max-videos`` value should be captured."""
        args = parse_args(["NetworkChuck", "--max-videos", "50"])
        assert args.max_videos == 50

    def test_zero_disables_video_scraping(self):
        """``--max-videos 0`` should set the value to 0."""
        args = parse_args(["NetworkChuck", "--max-videos", "0"])
        assert args.max_videos == 0

    def test_ten_videos(self):
        """``--max-videos 10`` for quick testing."""
        args = parse_args(["NetworkChuck", "--max-videos", "10"])
        assert args.max_videos == 10


# ---------------------------------------------------------------------------
# Validation / Error Cases
# ---------------------------------------------------------------------------


class TestParseArgsValidation:
    """Verify error handling for invalid argument combinations."""

    def test_no_channels_no_file_exits(self):
        """Providing neither channels nor a file should cause a SystemExit."""
        with pytest.raises(SystemExit):
            parse_args([])

    def test_only_output_option_exits(self):
        """An output flag without any channel source should exit."""
        with pytest.raises(SystemExit):
            parse_args(["-o", "csv"])
