"""Pipeline event bus for broadcasting stage transitions to SSE subscribers."""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class PipelineEvent:
    """A single pipeline event to be broadcast to SSE subscribers."""

    event_type: str  # "stage_change", "complete", "error"
    stage: Optional[str] = None
    progress: int = 0
    message: str = ""
    result: Optional[dict[str, Any]] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_json(self) -> str:
        """Serialize the event to a JSON string for SSE data field."""
        payload: dict[str, Any] = {
            "timestamp": self.timestamp,
        }

        if self.event_type == "stage_change":
            payload["stage"] = self.stage
            payload["progress"] = self.progress
            payload["message"] = self.message
        elif self.event_type == "complete":
            payload["result"] = self.result or {}
            payload["progress"] = 100
            payload["message"] = "Pipeline complete"
        elif self.event_type == "error":
            payload["message"] = self.message
            payload["stage"] = self.stage
            payload["progress"] = self.progress

        return json.dumps(payload)


class PipelineEventBus:
    """In-memory pub/sub event bus for pipeline events.

    Each project_id can have multiple subscribers (SSE connections).
    Events are broadcast to all subscribers of a given project.
    """

    def __init__(self):
        # project_id -> set of subscriber queues
        self._subscribers: dict[str, set[asyncio.Queue]] = {}
        self._lock = asyncio.Lock()

    async def subscribe(self, project_id: str, queue: asyncio.Queue) -> None:
        """Add a subscriber queue for a project's events."""
        async with self._lock:
            if project_id not in self._subscribers:
                self._subscribers[project_id] = set()
            self._subscribers[project_id].add(queue)
            logger.debug("[EventBus] Subscriber added for project %s (total: %d)",
                        project_id, len(self._subscribers[project_id]))

    async def unsubscribe(self, project_id: str, queue: asyncio.Queue) -> None:
        """Remove a subscriber queue for a project's events."""
        async with self._lock:
            if project_id in self._subscribers:
                self._subscribers[project_id].discard(queue)
                if not self._subscribers[project_id]:
                    del self._subscribers[project_id]
                logger.debug("[EventBus] Subscriber removed for project %s", project_id)

    async def publish(self, project_id: str, event: PipelineEvent) -> None:
        """Broadcast an event to all subscribers of a project."""
        async with self._lock:
            subscribers = self._subscribers.get(project_id, set()).copy()

        if not subscribers:
            logger.debug("[EventBus] No subscribers for project %s, event dropped", project_id)
            return

        for queue in subscribers:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("[EventBus] Queue full for a subscriber of project %s", project_id)

    async def emit_stage_change(
        self, project_id: str, stage: str, progress: int, message: str
    ) -> None:
        """Convenience: emit a stage_change event."""
        event = PipelineEvent(
            event_type="stage_change",
            stage=stage,
            progress=progress,
            message=message,
        )
        await self.publish(project_id, event)

    async def emit_complete(self, project_id: str, result: dict) -> None:
        """Convenience: emit a complete event."""
        event = PipelineEvent(
            event_type="complete",
            result=result,
        )
        await self.publish(project_id, event)

    async def emit_error(self, project_id: str, message: str, stage: Optional[str] = None, progress: int = 0) -> None:
        """Convenience: emit an error event."""
        event = PipelineEvent(
            event_type="error",
            stage=stage,
            progress=progress,
            message=message,
        )
        await self.publish(project_id, event)


# Module-level singleton
_event_bus: Optional[PipelineEventBus] = None


def get_event_bus() -> PipelineEventBus:
    """Get the global event bus singleton."""
    global _event_bus
    if _event_bus is None:
        _event_bus = PipelineEventBus()
    return _event_bus
