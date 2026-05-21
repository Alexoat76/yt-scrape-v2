#!/usr/bin/env python3
"""
Unit tests for :mod:`yt_scrape.channels` — channel loading, validation, and merging.

These tests exercise the data-ingestion layer in isolation: no browser,
no network, no external dependencies.  File-based tests use pytest's
``tmp_path`` fixture for a clean, disposable filesystem.

Test Organization:
    - :class:`TestValidateChannelName` — Name normalization and rejection.
    - :class:`TestLoadChannelsFromFile` — File reading with comments, blanks.
    - :class:`TestMergeChannels` — Deduplication and ordering semantics.
"""

import pytest

from yt_scrape.channels import (
    load_channels_from_file,
    merge_channels,
    validate_channel_name,
)

# ---------------------------------------------------------------------------
# Channel Name Validation
# ---------------------------------------------------------------------------


class TestValidateChannelName:
    """Verify that :func:`validate_channel_name` normalizes and rejects correctly."""

    def test_normal_name_unchanged(self):
        """A clean name should pass through without modification."""
        assert validate_channel_name("NetworkChuck") == "NetworkChuck"

    def test_strips_at_prefix(self):
        """A leading ``@`` should be removed."""
        assert validate_channel_name("@NetworkChuck") == "NetworkChuck"

    def test_strips_surrounding_whitespace(self):
        """Leading and trailing whitespace should be stripped."""
        assert validate_channel_name("  Google  ") == "Google"

    def test_strips_at_and_whitespace_combined(self):
        """Both ``@`` and whitespace should be handled together."""
        assert validate_channel_name("  @FaztCode  ") == "FaztCode"

    def test_rejects_empty_string(self):
        """An empty string should raise ``ValueError``."""
        with pytest.raises(ValueError, match="Invalid channel name"):
            validate_channel_name("")

    def test_rejects_bare_at_sign(self):
        """A lone ``@`` should raise ``ValueError`` (nothing after it)."""
        with pytest.raises(ValueError, match="Invalid channel name"):
            validate_channel_name("@")

    def test_rejects_whitespace_only(self):
        """A string of only spaces should raise ``ValueError``."""
        with pytest.raises(ValueError, match="Invalid channel name"):
            validate_channel_name("   ")


# ---------------------------------------------------------------------------
# File Loading
# ---------------------------------------------------------------------------


class TestLoadChannelsFromFile:
    """Verify that :func:`load_channels_from_file` handles various file contents."""

    def test_reads_basic_file(self, tmp_path):
        """A file with one channel per line should produce a matching list."""
        f = tmp_path / "channels.txt"
        f.write_text("NetworkChuck\nGoogle\nFaztCode\n")
        result = load_channels_from_file(f)
        assert result == ["NetworkChuck", "Google", "FaztCode"]

    def test_skips_blank_lines(self, tmp_path):
        """Blank lines (including consecutive ones) should be ignored."""
        f = tmp_path / "channels.txt"
        f.write_text("NetworkChuck\n\n\nGoogle\n\n")
        result = load_channels_from_file(f)
        assert result == ["NetworkChuck", "Google"]

    def test_skips_comment_lines(self, tmp_path):
        """Lines starting with ``#`` should be treated as comments."""
        f = tmp_path / "channels.txt"
        f.write_text("# This is a comment\nNetworkChuck\n# Another comment\nGoogle\n")
        result = load_channels_from_file(f)
        assert result == ["NetworkChuck", "Google"]

    def test_strips_at_prefix_from_file_entries(self, tmp_path):
        """Channel names prefixed with ``@`` in the file should be cleaned."""
        f = tmp_path / "channels.txt"
        f.write_text("@NetworkChuck\n@Google\n")
        result = load_channels_from_file(f)
        assert result == ["NetworkChuck", "Google"]

    def test_handles_empty_file(self, tmp_path):
        """An empty file should return an empty list (not an error)."""
        f = tmp_path / "channels.txt"
        f.write_text("")
        result = load_channels_from_file(f)
        assert result == []

    def test_only_comments_and_blanks_returns_empty(self, tmp_path):
        """A file with only comments and blanks should return ``[]``."""
        f = tmp_path / "channels.txt"
        f.write_text("# comment\n\n# another\n")
        result = load_channels_from_file(f)
        assert result == []

    def test_nonexistent_file_raises(self):
        """A missing file should raise ``FileNotFoundError``."""
        with pytest.raises(FileNotFoundError, match="Channel file not found"):
            load_channels_from_file("/nonexistent/path/channels.txt")

    def test_strips_whitespace_around_names(self, tmp_path):
        """Leading/trailing whitespace around names should be cleaned."""
        f = tmp_path / "channels.txt"
        f.write_text("  NetworkChuck  \n  Google  \n")
        result = load_channels_from_file(f)
        assert result == ["NetworkChuck", "Google"]


# ---------------------------------------------------------------------------
# Channel Merging
# ---------------------------------------------------------------------------


class TestMergeChannels:
    """Verify that :func:`merge_channels` combines lists with correct semantics."""

    def test_merges_disjoint_lists(self):
        """Non-overlapping lists should be concatenated in order."""
        result = merge_channels(["A", "B"], ["C", "D"])
        assert result == ["A", "B", "C", "D"]

    def test_deduplicates_case_insensitively(self):
        """Channels differing only in case should be treated as duplicates."""
        result = merge_channels(["NetworkChuck"], ["networkchuck"])
        assert result == ["NetworkChuck"]

    def test_cli_channels_have_priority(self):
        """CLI channels appear first; their casing is preserved on conflicts."""
        result = merge_channels(["networkchuck"], ["NetworkChuck", "Google"])
        assert result == ["networkchuck", "Google"]

    def test_preserves_insertion_order(self):
        """The output order should follow: CLI items, then file items."""
        result = merge_channels(["C", "A"], ["B", "D"])
        assert result == ["C", "A", "B", "D"]

    def test_empty_cli_channels(self):
        """An empty CLI list should yield only file channels."""
        result = merge_channels([], ["A", "B"])
        assert result == ["A", "B"]

    def test_empty_file_channels(self):
        """An empty file list should yield only CLI channels."""
        result = merge_channels(["A", "B"], [])
        assert result == ["A", "B"]

    def test_both_empty(self):
        """Two empty lists should produce an empty result."""
        result = merge_channels([], [])
        assert result == []

    def test_multiple_overlapping_duplicates(self):
        """Multiple duplicates across both lists should all be removed."""
        result = merge_channels(["A", "B", "C"], ["b", "c", "D"])
        assert result == ["A", "B", "C", "D"]
