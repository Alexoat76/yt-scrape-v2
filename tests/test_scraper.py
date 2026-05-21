#!/usr/bin/env python3
"""
Unit tests for :mod:`yt_scrape.scraper` — data models, helpers, and scraping logic.

All tests run **without a browser**.  Playwright ``Page`` is mocked.

Test Organization:
    - :class:`TestChannelData` — Channel dataclass tests.
    - :class:`TestVideoData` — Video dataclass tests.
    - :class:`TestParseCount` — YouTube count string → integer conversion.
    - :class:`TestSafeText` — Fault-tolerant locator text extraction.
    - :class:`TestSafeAttr` — Fault-tolerant attribute extraction.
    - :class:`TestTakeScreenshot` — Screenshot capture to channel folders.
    - :class:`TestScrapeChannel` — Channel About page scraping with mocked Page.
    - :class:`TestScrapeChannelVideos` — Video page scraping with mocked Page.
"""

from unittest.mock import MagicMock

from yt_scrape.scraper import (
    ChannelData,
    VideoData,
    _safe_attr,
    _safe_text,
    _take_screenshot,
    parse_count,
    scrape_channel,
    scrape_channel_videos,
)

# ---------------------------------------------------------------------------
# ChannelData Dataclass
# ---------------------------------------------------------------------------


class TestChannelData:
    """Verify :class:`ChannelData` construction, defaults, and serialization."""

    def test_default_fields(self):
        """String fields default to 'N/A', numeric fields default to 0."""
        data = ChannelData(channel="TestChannel")
        assert data.channel == "TestChannel"
        assert data.url == "N/A"
        assert data.location == "N/A"
        assert data.member_since == "N/A"
        assert data.subscribers == 0
        assert data.videos == 0

    def test_custom_values(self):
        data = ChannelData(
            channel="TestChannel",
            url="https://example.com",
            location="USA",
            member_since="Jan 1, 2020",
            subscribers=1000000,
            videos=500,
        )
        assert data.url == "https://example.com"
        assert data.subscribers == 1000000

    def test_field_names_returns_ordered_list(self):
        assert ChannelData.field_names() == [
            "channel_id",
            "channel",
            "url",
            "location",
            "member_since",
            "subscribers",
            "videos",
        ]

    def test_to_dict(self):
        d = ChannelData(channel="Test", url="http://t.co").to_dict()
        assert isinstance(d, dict)
        assert d["channel"] == "Test"
        assert d["location"] == "N/A"

    def test_to_list(self):
        lst = ChannelData(channel="Test", subscribers=100000).to_list()
        assert lst == ["N/A", "Test", "N/A", "N/A", "N/A", 100000, 0]

    def test_to_list_length(self):
        assert len(ChannelData(channel="T").to_list()) == len(ChannelData.field_names())


# ---------------------------------------------------------------------------
# VideoData Dataclass
# ---------------------------------------------------------------------------


class TestVideoData:
    """Verify :class:`VideoData` construction, defaults, and serialization."""

    def test_default_fields(self):
        """String fields default to 'N/A', numeric fields default to 0."""
        v = VideoData(channel="TestChannel")
        assert v.channel == "TestChannel"
        assert v.title == "N/A"
        assert v.url == "N/A"
        assert v.duration == "N/A"
        assert v.views == 0
        assert v.published == "N/A"

    def test_custom_values(self):
        v = VideoData(
            channel="NC",
            title="Linux Hacks",
            url="https://youtube.com/watch?v=x",
            duration="12:34",
            views=150000,
            published="3 weeks ago",
        )
        assert v.title == "Linux Hacks"
        assert v.views == 150000
        assert v.duration == "12:34"

    def test_field_names(self):
        assert VideoData.field_names() == [
            "channel_id",
            "channel",
            "title",
            "url",
            "duration",
            "views",
            "published",
        ]

    def test_to_dict(self):
        d = VideoData(channel="NC", title="Test").to_dict()
        assert d["channel"] == "NC"
        assert d["title"] == "Test"
        assert d["views"] == 0

    def test_to_list(self):
        lst = VideoData(channel="NC", title="Test", views=42).to_list()
        assert lst == ["N/A", "NC", "Test", "N/A", "N/A", 42, "N/A"]

    def test_to_list_length(self):
        assert len(VideoData(channel="T").to_list()) == len(VideoData.field_names())


# ---------------------------------------------------------------------------
# parse_count
# ---------------------------------------------------------------------------


class TestParseCount:
    """Verify :func:`parse_count` converts YouTube strings to integers."""

    def test_millions_with_label(self):
        assert parse_count("5.24M subscribers") == 5240000

    def test_millions_no_label(self):
        assert parse_count("14.2M") == 14200000

    def test_thousands_with_label(self):
        assert parse_count("309K subscribers") == 309000

    def test_plain_number_with_label(self):
        assert parse_count("589 videos") == 589

    def test_comma_separated_with_label(self):
        assert parse_count("2,646 videos") == 2646

    def test_large_comma_number(self):
        assert parse_count("1,234,567 subscribers") == 1234567

    def test_billions(self):
        assert parse_count("1.5B subscribers") == 1500000000

    def test_na_returns_zero(self):
        assert parse_count("N/A") == 0

    def test_empty_string_returns_zero(self):
        assert parse_count("") == 0

    def test_plain_integer(self):
        assert parse_count("42") == 42

    def test_whitespace_handling(self):
        assert parse_count("  1.5M subscribers  ") == 1500000

    def test_singular_label(self):
        assert parse_count("1 video") == 1
        assert parse_count("1 subscriber") == 1

    def test_garbage_returns_zero(self):
        assert parse_count("no data here") == 0

    def test_views_label(self):
        """View count strings like '150K views' should be parsed."""
        assert parse_count("150K views") == 150000

    def test_views_comma(self):
        """'1,234,567 views' → 1234567."""
        assert parse_count("1,234,567 views") == 1234567


# ---------------------------------------------------------------------------
# _safe_text Helper
# ---------------------------------------------------------------------------


class TestSafeText:
    """Verify :func:`_safe_text` extracts text or returns 'N/A' on failure."""

    def test_extracts_and_strips_text(self):
        loc = MagicMock()
        loc.all_inner_texts.return_value = ["  hello world  "]
        assert _safe_text(loc) == "hello world"

    def test_returns_na_on_empty_list(self):
        loc = MagicMock()
        loc.all_inner_texts.return_value = []
        assert _safe_text(loc) == "N/A"

    def test_returns_na_on_timeout(self):
        from playwright.sync_api import TimeoutError as PwTimeoutError

        loc = MagicMock()
        loc.wait_for.side_effect = PwTimeoutError("timeout")
        assert _safe_text(loc) == "N/A"

    def test_returns_na_on_unexpected_error(self):
        loc = MagicMock()
        loc.wait_for.side_effect = RuntimeError("unexpected")
        assert _safe_text(loc) == "N/A"


# ---------------------------------------------------------------------------
# _safe_attr Helper
# ---------------------------------------------------------------------------


class TestSafeAttr:
    """Verify :func:`_safe_attr` extracts attributes or returns 'N/A'."""

    def test_extracts_href(self):
        loc = MagicMock()
        loc.get_attribute.return_value = "/watch?v=abc123"
        assert _safe_attr(loc, "href") == "/watch?v=abc123"

    def test_strips_whitespace(self):
        loc = MagicMock()
        loc.get_attribute.return_value = "  /watch?v=abc  "
        assert _safe_attr(loc, "href") == "/watch?v=abc"

    def test_returns_na_on_none(self):
        loc = MagicMock()
        loc.get_attribute.return_value = None
        assert _safe_attr(loc, "href") == "N/A"

    def test_returns_na_on_timeout(self):
        from playwright.sync_api import TimeoutError as PwTimeoutError

        loc = MagicMock()
        loc.wait_for.side_effect = PwTimeoutError("timeout")
        assert _safe_attr(loc, "href") == "N/A"


# ---------------------------------------------------------------------------
# Screenshot Capture
# ---------------------------------------------------------------------------


class TestTakeScreenshot:
    """Verify :func:`_take_screenshot` creates dirs and saves files."""

    def test_creates_channel_directory(self, tmp_path):
        mock_page = MagicMock()
        fp = tmp_path / "NetworkChuck" / "NetworkChuck.png"
        _take_screenshot(mock_page, "NetworkChuck", fp)
        assert (tmp_path / "NetworkChuck").is_dir()

    def test_calls_page_screenshot(self, tmp_path):
        mock_page = MagicMock()
        expected = tmp_path / "Google" / "Google.png"
        result = _take_screenshot(mock_page, "Google", expected)
        mock_page.screenshot.assert_called_once_with(path=str(expected), full_page=True)
        assert result == expected

    def test_returns_none_on_failure(self, tmp_path):
        mock_page = MagicMock()
        mock_page.screenshot.side_effect = RuntimeError("crash")
        assert _take_screenshot(mock_page, "Fail", tmp_path / "fail.png") is None


# ---------------------------------------------------------------------------
# scrape_channel (About Page)
# ---------------------------------------------------------------------------


class TestScrapeChannel:
    """Verify :func:`scrape_channel` with mocked Playwright Page."""

    def _build_mock_page(self, texts=None):
        page = MagicMock()
        button = MagicMock()
        page.get_by_role.return_value = button
        button.get_by_text.return_value = button
        container = MagicMock()

        def locator_side_effect(xpath):
            if xpath == "//*[@id='additional-info-container']":
                return container
            loc = MagicMock()
            for key, value in (texts or {}).items():
                if key in xpath:
                    loc.all_inner_texts.return_value = [value]
                    return loc
            loc.all_inner_texts.return_value = ["N/A"]
            return loc

        page.locator.side_effect = locator_side_effect
        return page

    def test_returns_populated_channel_data(self):
        page = self._build_mock_page(
            {
                "tr[3]": "https://networkchuck.com",
                "tr[4]": "USA",
                "tr[5]": "Oct 10, 2016",
                "tr[6]": "5M subscribers",
                "tr[7]": "800 videos",
            }
        )
        r = scrape_channel(page, "NetworkChuck")
        assert r.channel == "NetworkChuck"
        assert r.url == "https://networkchuck.com"
        assert r.subscribers == 5000000
        assert r.videos == 800

    def test_navigates_to_correct_url(self):
        page = self._build_mock_page()
        scrape_channel(page, "Google")
        page.goto.assert_called_once_with(
            "https://www.youtube.com/@Google",
            wait_until="domcontentloaded",
            timeout=30000,
        )

    def test_clicks_more_button(self):
        page = self._build_mock_page()
        scrape_channel(page, "Test")
        page.get_by_role.assert_called_with("button")

    def test_handles_timeout(self):
        from playwright.sync_api import TimeoutError as PwTimeoutError

        page = MagicMock()
        page.goto.side_effect = PwTimeoutError("timeout")
        r = scrape_channel(page, "Bad")
        assert r.channel == "Bad" and r.url == "N/A"

    def test_handles_generic_error(self):
        page = MagicMock()
        page.goto.side_effect = RuntimeError("broke")
        r = scrape_channel(page, "Err")
        assert r.channel == "Err" and r.subscribers == 0

    def test_takes_screenshot_when_path_provided(self, tmp_path):
        page = self._build_mock_page()
        scrape_channel(page, "SS", screenshot_path=tmp_path / "SS.png")
        page.screenshot.assert_called_once()

    def test_skips_screenshot_when_none(self):
        page = self._build_mock_page()
        scrape_channel(page, "NoSS", screenshot_path=None)
        page.screenshot.assert_not_called()


# ---------------------------------------------------------------------------
# scrape_channel_videos (Videos Page)
# ---------------------------------------------------------------------------


class TestScrapeChannelVideos:
    """Verify :func:`scrape_channel_videos` with mocked Playwright Page."""

    def _build_mock_video_page(self, num_cards=3):
        """Build a mock Page simulating a /videos page.

        The implementation extracts video data from DOM nodes
        via ``page.evaluate(js)``.  We mock ``evaluate`` to return a
        list of video dicts matching the real JS function's output.
        """
        page = MagicMock()

        # Mock the locator's count method for the scrolling loop
        mock_locator = MagicMock()
        mock_locator.count.return_value = num_cards
        page.locator.return_value = mock_locator

        # Build the mock video data that evaluate will return
        mock_videos = []
        for i in range(num_cards):
            mock_videos.append(
                {
                    "title": f"Video Title {i + 1}",
                    "contentId": f"vid{i + 1}",
                    "duration": "12:34",
                    "views": "150K views",
                    "published": "3 weeks ago",
                }
            )

        # page.evaluate returns the video list for the JS extraction call
        page.evaluate.return_value = mock_videos

        return page

    def test_navigates_to_videos_url(self):
        """Should navigate to /@channel/videos."""
        page = self._build_mock_video_page(num_cards=1)
        scrape_channel_videos(page, "NetworkChuck", max_videos=10)
        page.goto.assert_called_once_with(
            "https://www.youtube.com/@NetworkChuck/videos",
            wait_until="networkidle",
            timeout=30000,
        )

    def test_extracts_video_titles(self):
        """Each video card's title should be extracted."""
        page = self._build_mock_video_page(num_cards=3)
        results = scrape_channel_videos(page, "NC", max_videos=10)
        assert len(results) == 3
        assert results[0].title == "Video Title 1"
        assert results[1].title == "Video Title 2"
        assert results[2].title == "Video Title 3"

    def test_extracts_video_urls(self):
        """Video URLs should be constructed from href attributes."""
        page = self._build_mock_video_page(num_cards=2)
        results = scrape_channel_videos(page, "NC", max_videos=10)
        assert results[0].url == "https://www.youtube.com/watch?v=vid1"
        assert results[1].url == "https://www.youtube.com/watch?v=vid2"

    def test_extracts_duration(self):
        """Duration should be extracted from badge element."""
        page = self._build_mock_video_page(num_cards=1)
        results = scrape_channel_videos(page, "NC", max_videos=10)
        assert results[0].duration == "12:34"

    def test_extracts_views_as_integer(self):
        """Views should be parsed from text to integer."""
        page = self._build_mock_video_page(num_cards=1)
        results = scrape_channel_videos(page, "NC", max_videos=10)
        assert results[0].views == 150000

    def test_extracts_published_date(self):
        """Publication date string should be captured."""
        page = self._build_mock_video_page(num_cards=1)
        results = scrape_channel_videos(page, "NC", max_videos=10)
        assert results[0].published == "3 weeks ago"

    def test_sets_channel_name_on_each_video(self):
        """Each VideoData should carry the parent channel name."""
        page = self._build_mock_video_page(num_cards=2)
        results = scrape_channel_videos(page, "FaztCode", max_videos=10)
        assert all(v.channel == "FaztCode" for v in results)

    def test_respects_max_videos_cap(self):
        """Should not return more than max_videos even if more cards exist."""
        page = self._build_mock_video_page(num_cards=5)
        results = scrape_channel_videos(page, "NC", max_videos=3)
        assert len(results) == 3

    def test_handles_timeout_gracefully(self):
        """A timeout should return an empty list, not crash."""
        from playwright.sync_api import TimeoutError as PwTimeoutError

        page = MagicMock()
        page.goto.side_effect = PwTimeoutError("timeout")
        results = scrape_channel_videos(page, "Bad", max_videos=10)
        assert results == []

    def test_handles_generic_error_gracefully(self):
        """An unexpected error should return an empty list."""
        page = MagicMock()
        page.goto.side_effect = RuntimeError("broke")
        results = scrape_channel_videos(page, "Err", max_videos=10)
        assert results == []
