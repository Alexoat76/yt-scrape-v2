"""
Core YouTube channel scraping engine using Playwright.

This module contains the heart of yt-scrape: the browser automation logic
that navigates to YouTube channel pages, opens the "About" modal, and
extracts structured metadata.  It also scrapes individual video metadata
from the channel's ``/videos`` page.

Architecture:
    The module is designed around **dependency injection**: the scraping
    functions receive a Playwright ``Page`` object rather than creating
    their own.  This makes them trivially testable with mock objects —
    no real browser is needed for unit tests.

Data Models:
    - :class:`ChannelData` — Channel-level metadata (About page).
    - :class:`VideoData` — Per-video metadata (title, URL, duration, views).

Progress Reporting:
    :func:`scrape_channels` uses ``tqdm`` to render a rich CLI progress
    bar with percentage, ETA, and per-channel status updates.

Screenshot Support:
    Each scraped channel gets a full-page screenshot saved into a
    dedicated subfolder under the output directory.

Data Cleaning:
    Raw YouTube text like ``"5.24M subscribers"`` is converted to a
    clean integer (``5240000``) via :func:`parse_count`.  This ensures
    exported data is analysis-ready without manual cleanup.

Public Functions:
    - :func:`parse_count` — Convert YouTube count strings to integers.
    - :func:`scrape_channel` — Scrape a single channel's About page.
    - :func:`scrape_channel_videos` — Scrape videos from a channel's /videos page.
    - :func:`scrape_channels` — Scrape multiple channels with progress bar.

Private Helpers:
    - :func:`_safe_text` — Fault-tolerant text extraction from locators.
    - :func:`_safe_attr` — Fault-tolerant attribute extraction from locators.
    - :func:`_take_screenshot` — Save a channel page screenshot.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from playwright.sync_api import (
    TimeoutError as PwTimeoutError,
)
from playwright.sync_api import (
    sync_playwright,
)
from tqdm import tqdm

if TYPE_CHECKING:
    # Avoid importing Page at runtime (it's only needed for type hints).
    # This keeps import time fast and avoids circular-import headaches.
    from playwright.sync_api import Page


# ---------------------------------------------------------------------------
# Data Model
# ---------------------------------------------------------------------------


@dataclass
class ChannelData:
    """Structured representation of a YouTube channel's public metadata.

    String fields default to ``"N/A"`` and numeric fields default to ``0``
    so that partial scrapes still produce valid, exportable records.

    Attributes:
        channel: Channel handle (without ``@`` prefix).
        url: Primary external URL listed on the channel's About page.
        location: Geographic location declared by the channel owner.
        member_since: Date the channel was created, as displayed by YouTube.
        subscribers: Subscriber count as a raw integer (e.g., ``5240000``).
        videos: Video count as a raw integer (e.g., ``589``).

    Example:
        >>> data = ChannelData(channel="NetworkChuck", subscribers=5240000)
        >>> data.to_dict()
        {'channel': 'NetworkChuck', 'url': 'N/A', 'location': 'N/A', ...}
    """

    channel_id: str = "N/A"
    channel: str = "N/A"
    url: str = "N/A"
    location: str = "N/A"
    member_since: str = "N/A"
    subscribers: int = 0
    videos: int = 0

    @classmethod
    def field_names(cls) -> list[str]:
        """Return an ordered list of field names.

        Useful for constructing CSV/XLSX header rows.

        Returns:
            list[str]: Field names in declaration order.
        """
        return [f.name for f in fields(cls)]

    def to_dict(self) -> dict[str, str]:
        """Serialize to an ordered dictionary.

        Returns:
            dict[str, str]: Field-name → value mapping.
        """
        return asdict(self)

    def to_list(self) -> list:
        """Serialize to an ordered list of values.

        The order matches :meth:`field_names`, making it suitable for
        writing a single CSV/XLSX row.

        Returns:
            list: Field values in declaration order (mixed str/int).
        """
        return [getattr(self, f.name) for f in fields(self)]


@dataclass
class VideoData:
    """Metadata for a single YouTube video scraped from a channel's /videos page.

    Attributes:
        channel: Channel handle this video belongs to (without ``@``).
        title: Video title text.
        url: Full YouTube URL to the video.
        duration: Video duration string (e.g., ``"12:34"``).
        views: View count as a raw integer (e.g., ``150000``).
        published: Publication age string (e.g., ``"3 weeks ago"``).

    Example:
        >>> v = VideoData(channel="NetworkChuck", title="Linux for Hackers", views=150000)
        >>> v.to_list()
        ['NetworkChuck', 'Linux for Hackers', 'N/A', 'N/A', 150000, 'N/A']
    """

    channel_id: str = "N/A"
    channel: str = "N/A"
    title: str = "N/A"
    url: str = "N/A"
    duration: str = "N/A"
    views: int = 0
    published: str = "N/A"

    @classmethod
    def field_names(cls) -> list[str]:
        """Return an ordered list of field names for CSV/XLSX headers."""
        return [f.name for f in fields(cls)]

    def to_dict(self) -> dict:
        """Serialize to an ordered dictionary."""
        return asdict(self)

    def to_list(self) -> list:
        return [getattr(self, f.name) for f in fields(self)]


@dataclass
class ShortData:
    """Metadata for a single YouTube short scraped from a channel's /shorts page.

    Attributes:
        channel: Channel handle this short belongs to (without ``@``).
        title: Short title text.
        url: Full YouTube URL to the short.
        views: View count as a raw integer (e.g., ``150000``).

    Example:
        >>> s = ShortData(channel="NetworkChuck", title="Quick tip", views=150000)
        >>> s.to_list()
        ['NetworkChuck', 'Quick tip', 'N/A', 150000]
    """

    channel_id: str = "N/A"
    channel: str = "N/A"
    title: str = "N/A"
    url: str = "N/A"
    views: int = 0

    @classmethod
    def field_names(cls) -> list[str]:
        """Return an ordered list of field names for CSV/XLSX headers."""
        return [f.name for f in fields(cls)]

    def to_dict(self) -> dict:
        """Serialize to an ordered dictionary."""
        return asdict(self)

    def to_list(self) -> list:
        """Serialize to an ordered list of values."""
        return [getattr(self, f.name) for f in fields(self)]


# ---------------------------------------------------------------------------
# Count Parsing
# ---------------------------------------------------------------------------

#: Multipliers for YouTube's abbreviated count suffixes.
_COUNT_MULTIPLIERS: dict[str, int] = {
    "K": 1_000,
    "M": 1_000_000,
    "B": 1_000_000_000,
}


def parse_count(raw: str) -> int:
    """Convert a YouTube count string to a raw integer.

    YouTube displays counts in human-readable form like
    ``"5.24M subscribers"`` or ``"2,646 videos"``.  This function
    strips the label text, interprets K/M/B suffixes, and returns
    a clean integer suitable for data analysis.

    Processing steps:
        1. Return ``0`` for empty or ``"N/A"`` values.
        2. Strip label words ("subscribers", "videos", etc.).
        3. Remove commas ("2,646" → "2646").
        4. Convert K/M/B suffix to multiplier ("5.24M" → 5240000).
        5. Parse as plain number if no suffix.

    Args:
        raw: The raw text from YouTube (e.g., ``"5.24M subscribers"``).

    Returns:
        int: The numeric count.  Returns ``0`` if parsing fails.

    Examples:
        >>> parse_count("5.24M subscribers")
        5240000
        >>> parse_count("309K subscribers")
        309000
        >>> parse_count("589 videos")
        589
        >>> parse_count("2,646 videos")
        2646
        >>> parse_count("N/A")
        0
    """
    if not raw or raw == "N/A":
        return 0

    text = raw.strip()

    # Step 2: Strip known label words
    for label in ("subscribers", "subscriber", "videos", "video", "views", "view"):
        text = text.replace(label, "").strip()

    # Step 3: Remove commas
    text = text.replace(",", "")

    if not text:
        return 0

    # Step 4: Handle K/M/B suffixes
    upper = text.upper()
    for suffix, multiplier in _COUNT_MULTIPLIERS.items():
        if upper.endswith(suffix):
            try:
                number = float(text[:-1])
                return int(number * multiplier)
            except ValueError:
                return 0

    # Step 5: Parse as plain number
    try:
        return int(float(text))
    except ValueError:
        return 0


# ---------------------------------------------------------------------------
# Private Helpers
# ---------------------------------------------------------------------------


def _extract_channel_id(page: Page) -> str:
    """Extract the immutable YouTube channel ID from canonical or RSS links."""
    try:
        # Strategy 1: RSS feed link (very reliable)
        rss_link = page.locator(
            'link[rel="alternate"][type="application/rss+xml"][title="RSS"]'
        ).get_attribute("href", timeout=3000)
        if rss_link and "channel_id=" in rss_link:
            return rss_link.split("channel_id=")[-1].split("&")[0]

        # Strategy 2: Canonical link (fallback)
        canonical = page.locator('link[rel="canonical"]').get_attribute(
            "href", timeout=3000
        )
        if canonical and "/channel/" in canonical:
            return canonical.split("/channel/")[-1]

    except Exception:
        pass
    return "N/A"


def _safe_text(locator, timeout: int = 5000) -> str:
    """Extract inner text from a Playwright locator, fault-tolerantly.

    This helper waits for the element to become visible, then reads its
    text content.  If *anything* goes wrong (timeout, missing element,
    unexpected JS error), it returns ``"N/A"`` instead of propagating
    the exception.

    Args:
        locator: A Playwright ``Locator`` pointing to the target element.
        timeout: Maximum milliseconds to wait for visibility.
            Defaults to ``5000`` (5 seconds).

    Returns:
        str: The trimmed inner text of the first matched element,
        or ``"N/A"`` on any failure.
    """
    try:
        locator.wait_for(state="visible", timeout=timeout)
        texts = locator.all_inner_texts()
        return texts[0].strip() if texts else "N/A"
    except (PwTimeoutError, IndexError, Exception):
        return "N/A"


def _safe_attr(locator, attribute: str, timeout: int = 5000) -> str:
    """Extract an HTML attribute from a Playwright locator, fault-tolerantly.

    Useful for extracting ``href`` from ``<a>`` tags without crashing
    if the element is missing or the attribute doesn't exist.

    Args:
        locator: A Playwright ``Locator`` pointing to the target element.
        attribute: The HTML attribute name to extract (e.g., ``"href"``).
        timeout: Maximum milliseconds to wait for visibility.

    Returns:
        str: The attribute value, or ``"N/A"`` on any failure.
    """
    try:
        locator.wait_for(state="visible", timeout=timeout)
        value = locator.get_attribute(attribute)
        return value.strip() if value else "N/A"
    except (PwTimeoutError, IndexError, Exception):
        return "N/A"


def _take_screenshot(
    page: Page,
    channel_name: str,
    screenshot_path: str | Path,
) -> Path | None:
    """Capture a full-page screenshot and save it to a channel-specific folder.

    Directory structure created depending on the mode is handled by the caller.

    Args:
        page: The Playwright page currently showing the channel.
        channel_name: Channel handle used for logging.
        screenshot_path: Exact file path for the screenshot.

    Returns:
        Path | None: Path to the saved screenshot, or ``None`` if the
        capture failed.
    """
    try:
        path = Path(screenshot_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path), full_page=True)
        return path

    except Exception as exc:
        # Screenshots are a nice-to-have; never let them crash the scrape
        print(f"  ⚠ Screenshot failed for @{channel_name}: {exc}")
        return None


# ---------------------------------------------------------------------------
# XPath selectors for the YouTube About modal table
# ---------------------------------------------------------------------------
# YouTube's About section is rendered as a table inside
# `#additional-info-container`.  Each row (tr) maps to a metadata field.
# These selectors may need updating if YouTube changes its DOM structure.

_XPATH_BASE = "//*[@id='additional-info-container']/table/tbody"
_XPATH_URL = f"{_XPATH_BASE}/tr[3]/td[2]/a"
_XPATH_LOCATION = f"{_XPATH_BASE}/tr[4]/td[2]"
_XPATH_MEMBER_SINCE = f"{_XPATH_BASE}/tr[5]/td[2]/yt-attributed-string/span/span"
_XPATH_SUBSCRIBERS = f"{_XPATH_BASE}/tr[6]/td[2]"
_XPATH_VIDEOS = f"{_XPATH_BASE}/tr[7]/td[2]"

# ---------------------------------------------------------------------------
# Video data extraction via ytInitialData JSON
# ---------------------------------------------------------------------------
# YouTube embeds all video metadata in a global ``ytInitialData`` JS
# variable.  Extracting from this JSON is far more reliable than DOM
# scraping because it works identically in headless and headed modes,
# is immune to shadow DOM and rendering pipeline differences, and is
# significantly faster since it avoids per-element locator queries.
#
# JSON path:
#   ytInitialData
#     .contents.twoColumnBrowseResultsRenderer.tabs[]
#       (selected tab → .content.richGridRenderer.contents[])
#         .richItemRenderer.content.lockupViewModel
#           .metadata.lockupMetadataViewModel       → title, views, published
#           .contentImage.thumbnailViewModel.overlays → duration
#           .contentId                              → video ID for URL
# ---------------------------------------------------------------------------

# JavaScript to run in the browser to extract video metadata from DOM elements.
# YouTube's shadow DOM hides elements from standard locators, but the custom
# Polymer elements expose their internal data via properties like `data` or `__data`.
_JS_EXTRACT_VIDEOS = """() => {
    const cards = Array.from(document.querySelectorAll('ytd-rich-item-renderer'));
    const videos = [];

    for (const card of cards) {
        // Find the attached data object
        const itemData = card.data || card.__data?.data || card.__data;
        if (!itemData || !itemData.content) continue;

        let title = null;
        let contentId = null;
        let duration = null;
        let views = null;
        let published = null;

        const content = itemData.content;

        // Path 1: lockupViewModel (newer YouTube layout)
        if (content.lockupViewModel) {
            const lvm = content.lockupViewModel;
            const meta = lvm.metadata?.lockupMetadataViewModel || {};
            
            title = meta.title?.content || null;
            contentId = lvm.contentId || null;

            // Duration from thumbnail badge
            const overlays = lvm.contentImage?.thumbnailViewModel?.overlays || [];
            for (const ov of overlays) {
                const badge = ov.thumbnailBottomOverlayViewModel?.badges?.[0]?.thumbnailBadgeViewModel;
                if (badge?.text) {
                    duration = badge.text;
                    break;
                }
            }

            // Views & Published from metadata rows
            const metaRows = meta.metadata?.contentMetadataViewModel?.metadataRows || [];
            for (const row of metaRows) {
                for (const part of (row.metadataParts || [])) {
                    const text = part?.text?.content || '';
                    if (text.toLowerCase().includes('view')) {
                        views = text;
                    } else if (text.toLowerCase().includes('ago') || text.toLowerCase().includes('streamed')) {
                        published = text;
                    }
                }
            }
        } 
        // Path 2: videoRenderer (classic YouTube layout)
        else if (content.videoRenderer) {
            const vr = content.videoRenderer;
            
            title = vr.title?.runs?.[0]?.text || null;
            contentId = vr.videoId || null;
            duration = vr.lengthText?.simpleText || null;
            views = vr.viewCountText?.simpleText || vr.shortViewCountText?.simpleText || null;
            published = vr.publishedTimeText?.simpleText || null;
        }

        if (title) {
            videos.push({ title, contentId, duration, views, published });
        }
    }

    return videos;
}"""


_JS_EXTRACT_SHORTS = """() => {
    const cards = Array.from(document.querySelectorAll('ytd-rich-item-renderer'));
    const shorts = [];

    for (const card of cards) {
        const anchor = card.querySelector('a.shortsLockupViewModelHostEndpoint');
        const link = anchor ? anchor.href : null;
        
        const titleEl = card.querySelector('h3.shortsLockupViewModelHostMetadataTitle a');
        const title = titleEl ? titleEl.getAttribute('title') || titleEl.textContent.trim() : null;
        
        const viewsEl = card.querySelector('.shortsLockupViewModelHostMetadataSubhead span');
        const viewsText = viewsEl ? viewsEl.textContent.trim() : null;

        if (title) {
            shorts.push({ title, link, views: viewsText });
        }
    }

    return shorts;
}"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _handle_cookie_consent(page: Page) -> None:
    """Attempt to dismiss YouTube's 'Before you continue' cookie consent dialog."""
    try:
        # YouTube often shows a cookie consent dialog in fresh sessions (like inside Docker)
        # We look for "Reject all" or "Accept all" buttons.
        dialog_btns = page.locator(
            "button:has-text('Reject all'), button:has-text('Accept all')"
        )
        if dialog_btns.count() > 0:
            dialog_btns.first.click(timeout=3000)
            page.wait_for_timeout(1000)
    except Exception:
        pass


def scrape_channel(
    page: Page,
    channel_name: str,
    screenshot_path: str | Path | None = None,
    progress_cb: Callable[[float], None] | None = None,
) -> ChannelData:
    """Scrape metadata from a single YouTube channel's About page.

    Workflow:
        1. Navigate to ``https://www.youtube.com/@{channel_name}``.
        2. Click the ``...more`` button to open the About modal.
        3. Wait for the ``#additional-info-container`` to appear.
        4. Extract each metadata field via XPath selectors.
        5. Optionally capture a screenshot of the channel page.

    This function is designed for **dependency injection**: it receives
    an already-created ``Page`` object, making it easy to test with
    mocks.

    Args:
        page: A Playwright ``Page`` object (browser tab).
        channel_name: YouTube channel handle without the ``@`` prefix.
        screenshot_path: Exact file path for the screenshot. If ``None``,
            screenshot capture is skipped.

    Returns:
        ChannelData: Populated dataclass.  Fields that could not be
        extracted are set to ``"N/A"``.
    """
    channel_url = f"https://www.youtube.com/@{channel_name}"
    data = ChannelData(channel_id="N/A", channel=channel_name)

    try:
        # Step 1: Navigate to the channel page
        page.goto(channel_url, wait_until="domcontentloaded", timeout=30000)
        _handle_cookie_consent(page)

        if progress_cb:
            progress_cb(0.3)  # 30% for navigation

        data.channel_id = _extract_channel_id(page)

        # Step 2: Open the About modal by clicking "...more"
        more_button = page.get_by_role("button").get_by_text("...more")
        more_button.click(timeout=10000)

        # Step 3: Wait for the About info container to become visible
        container = page.locator("//*[@id='additional-info-container']")
        container.wait_for(state="visible", timeout=10000)
        if progress_cb:
            progress_cb(0.3)  # 30% for interaction

        # Step 4: Extract each metadata field
        data.url = _safe_text(page.locator(_XPATH_URL))
        data.location = _safe_text(page.locator(_XPATH_LOCATION))
        data.member_since = _safe_text(page.locator(_XPATH_MEMBER_SINCE))

        # Step 4b: Parse subscriber/video counts into clean integers
        data.subscribers = parse_count(_safe_text(page.locator(_XPATH_SUBSCRIBERS)))
        data.videos = parse_count(_safe_text(page.locator(_XPATH_VIDEOS)))

    except PwTimeoutError:
        print(f"  ⚠ Timeout scraping @{channel_name} — some fields may be N/A")
    except Exception as exc:
        print(f"  ✗ Error scraping @{channel_name}: {exc}")

    # Step 5: Capture screenshot (if requested)
    if screenshot_path is not None:
        _take_screenshot(page, channel_name, screenshot_path)

    if progress_cb:
        progress_cb(0.4)  # 40% for extraction/screenshot

    return data


def _scroll_and_extract_items(
    page: Page,
    url: str,
    max_items: int,
    js_extract_script: str,
    progress_cb: Callable[[float], None] | None = None,
) -> list[dict]:
    """Helper to navigate, scroll, and extract raw items from a list page."""
    try:
        page.goto(url, wait_until="networkidle", timeout=30000)
        _handle_cookie_consent(page)

        if progress_cb:
            progress_cb(0.1)

        # Wait for the first item to appear
        page.locator("ytd-rich-item-renderer").first.wait_for(
            state="attached", timeout=15000
        )
        if progress_cb:
            progress_cb(0.1)

        previous_count = 0
        max_scroll_attempts = 50

        scroll_weight = 0.7
        reported_scroll = 0.0

        for _ in range(max_scroll_attempts):
            current_count = page.locator("ytd-rich-item-renderer").count()

            step = scroll_weight / max_scroll_attempts
            if progress_cb:
                progress_cb(step)
            reported_scroll += step

            if current_count >= max_items:
                break
            if current_count == previous_count:
                break

            previous_count = current_count

            page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            page.wait_for_timeout(2000)

        if progress_cb and reported_scroll < scroll_weight:
            progress_cb(scroll_weight - reported_scroll)

        raw_items = page.evaluate(js_extract_script)
        return raw_items[:max_items]

    except PwTimeoutError:
        print(f"  ⚠ Timeout loading items from {url}")
        return []
    except Exception as exc:
        print(f"  ✗ Error scraping items from {url}: {exc}")
        return []


def scrape_channel_videos(
    page: Page,
    channel_name: str,
    max_videos: int = 100,
    progress_cb: Callable[[float], None] | None = None,
) -> list[VideoData]:
    """Scrape video metadata from a channel's ``/videos`` page."""
    videos_url = f"https://www.youtube.com/@{channel_name}/videos"
    raw_videos = _scroll_and_extract_items(
        page, videos_url, max_videos, _JS_EXTRACT_VIDEOS, progress_cb
    )
    channel_id = _extract_channel_id(page)

    results: list[VideoData] = []
    for raw in raw_videos:
        video = VideoData(channel_id=channel_id, channel=channel_name)
        if raw.get("title"):
            video.title = raw["title"]
        if raw.get("contentId"):
            video.url = f"https://www.youtube.com/watch?v={raw['contentId']}"
        if raw.get("duration"):
            video.duration = raw["duration"]
        if raw.get("views"):
            video.views = parse_count(raw["views"])
        if raw.get("published"):
            video.published = raw["published"]
        results.append(video)

    if progress_cb:
        progress_cb(0.1)
    return results


def scrape_channel_shorts(
    page: Page,
    channel_name: str,
    max_shorts: int = 100,
    progress_cb: Callable[[float], None] | None = None,
) -> list[ShortData]:
    """Scrape shorts metadata from a channel's ``/shorts`` page."""
    shorts_url = f"https://www.youtube.com/@{channel_name}/shorts"
    raw_shorts = _scroll_and_extract_items(
        page, shorts_url, max_shorts, _JS_EXTRACT_SHORTS, progress_cb
    )
    channel_id = _extract_channel_id(page)

    results: list[ShortData] = []
    for raw in raw_shorts:
        short = ShortData(channel_id=channel_id, channel=channel_name)
        if raw.get("title"):
            short.title = raw["title"]
        if raw.get("link"):
            short.url = raw["link"]
        if raw.get("views"):
            short.views = parse_count(raw["views"])
        results.append(short)

    if progress_cb:
        progress_cb(0.1)
    return results


def scrape_channels(
    channel_names: list[str],
    headless: bool = True,
    output_dir: str = "output",
    timestamp_str: str = "",
    max_videos: int = 10,
    mode: str = "general",
    take_screenshots: bool = False,
) -> tuple[list[ChannelData], list[VideoData], list[ShortData]]:
    """Scrape multiple YouTube channels with a progress bar.

    For each channel, scrapes both the About page metadata and the
    latest videos from the ``/videos`` page.  Launches a **single**
    Firefox browser instance and reuses one page (tab) for efficiency.

    Args:
        channel_names: List of channel handles (without ``@``).
        headless: ``True`` for headless mode (no visible browser window).
        output_dir: Root directory for output generation.
        timestamp_str: Common timestamp string for folder generation.
        max_videos: Maximum videos to scrape per channel.
        mode: Scrape mode (``general``, ``videos``, ``shorts``, ``everything``).

    Returns:
        tuple[list[ChannelData], list[VideoData], list[ShortData]]: A tuple of
        (channel_results, all_video_results, all_short_results).
    """
    channel_results: list[ChannelData] = []
    video_results: list[VideoData] = []
    short_results: list[ShortData] = []

    with sync_playwright() as pw:
        browser = pw.firefox.launch(headless=headless, slow_mo=1000)
        # Force English locale to ensure selectors like '...more' match perfectly
        page = browser.new_page(locale="en-US")

        # --- Overall Progress bar ---
        total_steps = len(channel_names) * 100
        overall_progress = tqdm(
            total=total_steps,
            desc="Global Progress",
            unit="%",
            bar_format="{l_bar}{bar}|[{elapsed}<{remaining}]",
            colour="blue",
            ncols=80,
            position=0,
            leave=True,
        )

        for channel_name in channel_names:
            # --- Per-Channel Progress bar ---
            channel_progress = tqdm(
                total=100,
                desc=f"@{channel_name}",
                unit="%",
                bar_format="{l_bar}{bar}|[{elapsed}<{remaining}]",
                colour="green",
                ncols=80,
                position=1,
                leave=False,
            )

            # Determine weights for the smooth updates
            if mode == "general":
                about_weight = 100.0
                video_weight = 0.0
                short_weight = 0.0
            elif mode == "videos":
                about_weight = 10.0  # Reserve 10% for screenshot
                video_weight = 90.0
                short_weight = 0.0
            elif mode == "shorts":
                about_weight = 10.0
                video_weight = 0.0
                short_weight = 90.0
            else:  # everything
                if max_videos > 0:
                    about_weight = 20.0
                    video_weight = 40.0
                    short_weight = 40.0
                else:
                    about_weight = 100.0
                    video_weight = 0.0
                    short_weight = 0.0

            def make_progress_cb(weight: float) -> Callable[[float], None]:
                def cb(fraction: float) -> None:
                    inc = fraction * weight
                    channel_progress.update(inc)
                    overall_progress.update(inc)

                return cb

            # Determine screenshot path based on mode
            root_out = Path(output_dir)
            screenshot_path = None
            if take_screenshots:
                if mode in ("general", "everything"):
                    screenshot_path = (
                        root_out
                        / f"yt_scrape_general_{timestamp_str}"
                        / "screenshots"
                        / f"{channel_name}.png"
                    )
                else:
                    screenshot_path = (
                        root_out
                        / f"{channel_name}_{timestamp_str}"
                        / f"{channel_name}.png"
                    )

            # Scrape channel About page
            if mode in ("general", "everything"):
                data = scrape_channel(
                    page,
                    channel_name,
                    screenshot_path=screenshot_path,
                    progress_cb=make_progress_cb(about_weight),
                )
                channel_results.append(data)
            else:
                # Capture screenshot even if not scraping general info
                if screenshot_path:
                    try:
                        page.goto(
                            f"https://www.youtube.com/@{channel_name}", timeout=60000
                        )
                        page.wait_for_load_state("networkidle", timeout=15000)
                        _take_screenshot(page, channel_name, screenshot_path)
                    except Exception as e:
                        print(
                            f"  ⚠ Failed to capture screenshot for @{channel_name}: {e}"
                        )

                # Manually progress the 10% for the screenshot
                make_progress_cb(about_weight)(1.0)

            # Scrape channel videos (if enabled)
            if mode in ("videos", "everything") and max_videos > 0:
                videos = scrape_channel_videos(
                    page,
                    channel_name,
                    max_videos=max_videos,
                    progress_cb=make_progress_cb(video_weight),
                )
                video_results.extend(videos)

            # Scrape channel shorts (if enabled)
            if mode in ("shorts", "everything") and max_videos > 0:
                shorts = scrape_channel_shorts(
                    page,
                    channel_name,
                    max_shorts=max_videos,
                    progress_cb=make_progress_cb(short_weight),
                )
                short_results.extend(shorts)

            # Manually snap to 100% when this channel is fully complete
            remaining = 100.0 - channel_progress.n
            if remaining > 0:
                channel_progress.update(remaining)
                overall_progress.update(remaining)

            channel_progress.close()

        overall_progress.close()
        browser.close()

    return channel_results, video_results, short_results
