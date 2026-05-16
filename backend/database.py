"""
Database module for the Etsy Trending Product Finder.
Uses SQLAlchemy with async SQLite for caching search results.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from models import SearchResponse

logger = logging.getLogger(__name__)


# ── ORM Base ────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ── ORM Models ──────────────────────────────────────────────────────────────

class SearchCache(Base):
    """Cached search results keyed by keyword."""
    __tablename__ = "search_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    keyword = Column(String(200), index=True, nullable=False)
    results_json = Column(Text, nullable=False)
    result_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class SearchHistory(Base):
    """Record of all past searches."""
    __tablename__ = "search_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    keyword = Column(String(200), nullable=False)
    result_count = Column(Integer, default=0)
    searched_at = Column(DateTime, default=datetime.utcnow)


# ── Database Manager ────────────────────────────────────────────────────────

class DatabaseManager:
    """Manages database connections and cache operations."""

    def __init__(self, database_url: str = "sqlite:///./etsy_trends.db"):
        self.engine = create_engine(
            database_url,
            echo=False,
            connect_args={"check_same_thread": False} if "sqlite" in database_url else {},
        )
        self.SessionLocal = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)
        logger.info("Database initialized at %s", database_url)

    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionLocal()

    def get_cached_results(
        self, keyword: str, ttl_hours: int = 6
    ) -> Optional[SearchResponse]:
        """
        Retrieve cached search results for a keyword if they exist
        and are within the TTL window.
        """
        session = self.get_session()
        try:
            cutoff = datetime.utcnow() - timedelta(hours=ttl_hours)
            cache_entry = (
                session.query(SearchCache)
                .filter(
                    SearchCache.keyword == keyword.lower().strip(),
                    SearchCache.created_at >= cutoff,
                )
                .order_by(SearchCache.created_at.desc())
                .first()
            )

            if cache_entry is None:
                logger.info("Cache MISS for keyword: %s", keyword)
                return None

            logger.info("Cache HIT for keyword: %s", keyword)
            data = json.loads(cache_entry.results_json)
            response = SearchResponse(**data)
            response.cached = True
            return response

        except Exception as e:
            logger.error("Error reading cache for '%s': %s", keyword, str(e))
            return None
        finally:
            session.close()

    def cache_results(self, keyword: str, response: SearchResponse) -> None:
        """Store search results in the cache."""
        session = self.get_session()
        try:
            cache_entry = SearchCache(
                keyword=keyword.lower().strip(),
                results_json=response.model_dump_json(),
                result_count=response.total_results,
                created_at=datetime.utcnow(),
            )
            session.add(cache_entry)
            session.commit()
            logger.info("Cached results for keyword: %s (%d results)", keyword, response.total_results)
        except Exception as e:
            session.rollback()
            logger.error("Error caching results for '%s': %s", keyword, str(e))
        finally:
            session.close()

    def add_search_history(self, keyword: str, result_count: int) -> None:
        """Record a search in the history table."""
        session = self.get_session()
        try:
            entry = SearchHistory(
                keyword=keyword.lower().strip(),
                result_count=result_count,
                searched_at=datetime.utcnow(),
            )
            session.add(entry)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error("Error adding search history: %s", str(e))
        finally:
            session.close()

    def get_search_history(self, limit: int = 50) -> list[dict]:
        """Retrieve recent search history."""
        session = self.get_session()
        try:
            entries = (
                session.query(SearchHistory)
                .order_by(SearchHistory.searched_at.desc())
                .limit(limit)
                .all()
            )
            return [
                {
                    "keyword": e.keyword,
                    "result_count": e.result_count,
                    "searched_at": e.searched_at.isoformat(),
                }
                for e in entries
            ]
        except Exception as e:
            logger.error("Error fetching search history: %s", str(e))
            return []
        finally:
            session.close()

    def clear_expired_cache(self, ttl_hours: int = 6) -> int:
        """Remove expired cache entries. Returns number of entries removed."""
        session = self.get_session()
        try:
            cutoff = datetime.utcnow() - timedelta(hours=ttl_hours)
            deleted = (
                session.query(SearchCache)
                .filter(SearchCache.created_at < cutoff)
                .delete()
            )
            session.commit()
            logger.info("Cleared %d expired cache entries", deleted)
            return deleted
        except Exception as e:
            session.rollback()
            logger.error("Error clearing cache: %s", str(e))
            return 0
        finally:
            session.close()
