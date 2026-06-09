"""Abstract base collector with 3-level fallback pattern."""
from __future__ import annotations

import abc
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class CollectedItem:
    """Normalised item from any collector."""

    id: str
    title: str
    text: str
    source: str
    url: str
    ticker: str | None
    category: str
    published_at: datetime
    metadata: dict = field(default_factory=dict)


class AbstractCollector(abc.ABC):
    """Base class for all data collectors.

    Implements the 3-level fallback pattern:
      Level 1 (primary)   — fast, preferred source
      Level 2 (fallback)  — triggered after 3 consecutive primary failures
      Level 3 (emergency) — triggered if fallback also fails

    Subclasses must implement:
      _collect_primary()   — always
      _collect_fallback()  — recommended
      _collect_emergency() — optional (default returns [])
    """

    MAX_CONSECUTIVE_FAILURES = 3

    def __init__(self) -> None:
        self._consecutive_failures = 0
        self._current_level = 1

    async def collect(self) -> list[CollectedItem]:
        """Collect items using the appropriate fallback level."""
        for level in range(self._current_level, 4):
            try:
                if level == 1:
                    items = await self._collect_primary()
                elif level == 2:
                    items = await self._collect_fallback()
                else:
                    items = await self._collect_emergency()

                # Success — reset counters
                if level > self._current_level:
                    logger.info(
                        "%s: recovered at level %d, resetting to level 1",
                        self.__class__.__name__,
                        level,
                    )
                self._consecutive_failures = 0
                self._current_level = 1
                return items

            except Exception as exc:
                self._consecutive_failures += 1
                logger.warning(
                    "%s level-%d failed (consecutive=%d): %s",
                    self.__class__.__name__,
                    level,
                    self._consecutive_failures,
                    exc,
                )
                if self._consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                    logger.error(
                        "%s: %d consecutive failures — escalating to level %d",
                        self.__class__.__name__,
                        self._consecutive_failures,
                        min(level + 1, 3),
                    )
                    self._current_level = min(level + 1, 3)

                if level == 3:
                    logger.error(
                        "%s: all fallback levels exhausted — returning empty",
                        self.__class__.__name__,
                    )
                    return []

        return []

    @abc.abstractmethod
    async def _collect_primary(self) -> list[CollectedItem]:
        """Primary collection method."""

    async def _collect_fallback(self) -> list[CollectedItem]:
        """Fallback method (level 2). Override in subclasses."""
        return []

    async def _collect_emergency(self) -> list[CollectedItem]:
        """Emergency method (level 3). Override in subclasses."""
        return []
