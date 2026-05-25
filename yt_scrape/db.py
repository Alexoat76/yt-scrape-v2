"""
SQL Database integration for yt-scrape.

This module provides zero-configuration table creation and robust atomic upserts 
to persist YouTube channel and video data into PostgreSQL, MySQL, or SQLite.
"""

from __future__ import annotations

import logging
from typing import Sequence

from sqlalchemy import (
    BigInteger,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
)
from sqlalchemy.engine import Engine

from yt_scrape.scraper import ChannelData, ShortData, VideoData

# Set up module logger
logger = logging.getLogger(__name__)

# SQLAlchemy Core MetaData
metadata = MetaData()

# --- Schema Definitions ---

channels_table = Table(
    "channels",
    metadata,
    Column("channel_id", String(100), primary_key=True),
    Column("channel", String(255), nullable=False),
    Column("url", String(2000)),
    Column("location", String(255)),
    Column("member_since", String(100)),
    Column("subscribers", BigInteger),
    Column("videos", Integer),
)

videos_table = Table(
    "videos",
    metadata,
    Column("url", String(2000), primary_key=True),
    Column(
        "channel_id", String(100), ForeignKey("channels.channel_id"), nullable=False
    ),
    Column("channel", String(255)),
    Column("title", String(1000)),
    Column("duration", String(100)),
    Column("views", BigInteger),
    Column("published", String(100)),
)

shorts_table = Table(
    "shorts",
    metadata,
    Column("url", String(2000), primary_key=True),
    Column(
        "channel_id", String(100), ForeignKey("channels.channel_id"), nullable=False
    ),
    Column("channel", String(255)),
    Column("title", String(1000)),
    Column("views", BigInteger),
)


def init_db(database_url: str) -> Engine:
    """Initialize the database engine and auto-create tables if they don't exist.

    Args:
        database_url: SQLAlchemy-compatible connection string.

    Returns:
        Engine: The initialized SQLAlchemy Engine.
    """
    engine = create_engine(database_url, future=True)
    metadata.create_all(engine)
    logger.debug("Database initialized and tables verified.")
    return engine


def _upsert_channels(engine: Engine, channels: Sequence[ChannelData]) -> None:
    """Perform atomic upsert for ChannelData."""
    if not channels:
        return

    data = [
        {
            "channel_id": c.channel_id,
            "channel": c.channel,
            "url": c.url,
            "location": c.location,
            "member_since": c.member_since,
            "subscribers": c.subscribers,
            "videos": c.videos,
        }
        for c in channels
    ]

    dialect = engine.dialect.name
    with engine.begin() as conn:
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as pg_insert

            stmt = pg_insert(channels_table).values(data)
            stmt = stmt.on_conflict_do_update(
                index_elements=["channel_id"],
                set_={
                    "subscribers": stmt.excluded.subscribers,
                    "videos": stmt.excluded.videos,
                    "channel": stmt.excluded.channel,
                    "url": stmt.excluded.url,
                    "location": stmt.excluded.location,
                    "member_since": stmt.excluded.member_since,
                },
            )
            conn.execute(stmt)

        elif dialect == "mysql":
            from sqlalchemy.dialects.mysql import insert as mysql_insert

            stmt = mysql_insert(channels_table).values(data)
            stmt = stmt.on_duplicate_key_update(
                subscribers=stmt.inserted.subscribers,
                videos=stmt.inserted.videos,
                channel=stmt.inserted.channel,
                url=stmt.inserted.url,
                location=stmt.inserted.location,
                member_since=stmt.inserted.member_since,
            )
            conn.execute(stmt)

        else:
            # Fallback for SQLite
            from sqlalchemy.dialects.sqlite import insert as sqlite_insert

            stmt = sqlite_insert(channels_table).values(data)
            stmt = stmt.on_conflict_do_update(
                index_elements=["channel_id"],
                set_={
                    "subscribers": stmt.excluded.subscribers,
                    "videos": stmt.excluded.videos,
                    "channel": stmt.excluded.channel,
                    "url": stmt.excluded.url,
                    "location": stmt.excluded.location,
                    "member_since": stmt.excluded.member_since,
                },
            )
            conn.execute(stmt)


def _upsert_videos(engine: Engine, videos: Sequence[VideoData]) -> None:
    """Perform atomic DO NOTHING insert for VideoData."""
    if not videos:
        return

    data = [
        {
            "url": v.url,
            "channel_id": v.channel_id,
            "channel": v.channel,
            "title": v.title,
            "duration": v.duration,
            "views": v.views,
            "published": v.published,
        }
        for v in videos
    ]

    _execute_do_nothing_insert(engine, videos_table, data)


def _upsert_shorts(engine: Engine, shorts: Sequence[ShortData]) -> None:
    """Perform atomic DO NOTHING insert for ShortData."""
    if not shorts:
        return

    data = [
        {
            "url": s.url,
            "channel_id": s.channel_id,
            "channel": s.channel,
            "title": s.title,
            "views": s.views,
        }
        for s in shorts
    ]

    _execute_do_nothing_insert(engine, shorts_table, data)


def _execute_do_nothing_insert(engine: Engine, table: Table, data: list[dict]) -> None:
    """Helper to execute an INSERT ... DO NOTHING across different dialects."""
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as pg_insert

            stmt = pg_insert(table).values(data).on_conflict_do_nothing()
            conn.execute(stmt)

        elif dialect == "mysql":
            from sqlalchemy.dialects.mysql import insert as mysql_insert

            # PyMySQL doesn't strictly have a DO NOTHING native method on the insert object that works exactly
            # like PG without passing index constraints, but we can just use insert ignore via text
            # However, sqlalchemy supports prefix_with("IGNORE") for mysql
            stmt = mysql_insert(table).values(data)
            # MySQL doesn't natively support ON CONFLICT DO NOTHING, we use prefix
            stmt = stmt.prefix_with("IGNORE")
            conn.execute(stmt)

        else:
            # Fallback for SQLite
            from sqlalchemy.dialects.sqlite import insert as sqlite_insert

            stmt = sqlite_insert(table).values(data).on_conflict_do_nothing()
            conn.execute(stmt)


def save_to_db(
    database_url: str,
    channels: Sequence[ChannelData] = (),
    videos: Sequence[VideoData] = (),
    shorts: Sequence[ShortData] = (),
) -> None:
    """Persist all scraped data to the configured SQL database.

    Automatically handles deduplication and updating of metrics.

    Args:
        database_url: SQLAlchemy-compatible connection string.
        channels: Scraped channel data.
        videos: Scraped video data.
        shorts: Scraped short data.
    """
    if not any([channels, videos, shorts]):
        return

    logger.info("💾 Saving data to SQL Database...")
    try:
        engine = init_db(database_url)
        _upsert_channels(engine, channels)
        _upsert_videos(engine, videos)
        _upsert_shorts(engine, shorts)
        logger.info("  ✅ Database save successful!")
    except Exception as e:
        logger.error(f"  ❌ Failed to save to database: {e}")
        raise
