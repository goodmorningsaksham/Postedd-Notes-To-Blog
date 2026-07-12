"""Tests for the PipelineEventBus pub/sub system."""

import asyncio

import pytest
import pytest_asyncio

from app.pipeline.event_bus import PipelineEventBus, PipelineEvent


@pytest.fixture
def event_bus() -> PipelineEventBus:
    """Provide a fresh event bus instance per test."""
    return PipelineEventBus()


class TestSubscribeUnsubscribe:
    """Test subscribe and unsubscribe operations."""

    @pytest.mark.asyncio
    async def test_subscribe_adds_queue(self, event_bus: PipelineEventBus):
        """subscribe() registers a queue for the given project."""
        queue = asyncio.Queue()
        await event_bus.subscribe("proj-1", queue)
        # Internal check: subscriber set exists
        assert "proj-1" in event_bus._subscribers
        assert queue in event_bus._subscribers["proj-1"]

    @pytest.mark.asyncio
    async def test_subscribe_multiple_queues(self, event_bus: PipelineEventBus):
        """Multiple queues can subscribe to the same project."""
        q1 = asyncio.Queue()
        q2 = asyncio.Queue()
        await event_bus.subscribe("proj-1", q1)
        await event_bus.subscribe("proj-1", q2)
        assert len(event_bus._subscribers["proj-1"]) == 2

    @pytest.mark.asyncio
    async def test_unsubscribe_removes_queue(self, event_bus: PipelineEventBus):
        """unsubscribe() removes the specified queue."""
        queue = asyncio.Queue()
        await event_bus.subscribe("proj-1", queue)
        await event_bus.unsubscribe("proj-1", queue)
        assert "proj-1" not in event_bus._subscribers

    @pytest.mark.asyncio
    async def test_unsubscribe_nonexistent_queue(self, event_bus: PipelineEventBus):
        """unsubscribe() a queue that was never subscribed does not error."""
        queue = asyncio.Queue()
        # Should not raise
        await event_bus.unsubscribe("proj-1", queue)

    @pytest.mark.asyncio
    async def test_unsubscribe_one_of_many(self, event_bus: PipelineEventBus):
        """Unsubscribing one queue leaves others intact."""
        q1 = asyncio.Queue()
        q2 = asyncio.Queue()
        await event_bus.subscribe("proj-1", q1)
        await event_bus.subscribe("proj-1", q2)
        await event_bus.unsubscribe("proj-1", q1)
        assert q2 in event_bus._subscribers["proj-1"]
        assert q1 not in event_bus._subscribers["proj-1"]


class TestPublish:
    """Test event publishing behavior."""

    @pytest.mark.asyncio
    async def test_publish_delivers_to_all_subscribers(
        self, event_bus: PipelineEventBus
    ):
        """publish() delivers the event to all subscribed queues."""
        q1 = asyncio.Queue()
        q2 = asyncio.Queue()
        await event_bus.subscribe("proj-1", q1)
        await event_bus.subscribe("proj-1", q2)

        event = PipelineEvent(
            event_type="stage_change",
            stage="ingestion",
            progress=20,
            message="Running ingestion...",
        )
        await event_bus.publish("proj-1", event)

        assert not q1.empty()
        assert not q2.empty()
        assert (await q1.get()) == event
        assert (await q2.get()) == event

    @pytest.mark.asyncio
    async def test_publish_with_no_subscribers_does_not_error(
        self, event_bus: PipelineEventBus
    ):
        """publish() with no subscribers simply drops the event silently."""
        event = PipelineEvent(
            event_type="stage_change",
            stage="intake",
            progress=0,
            message="Starting...",
        )
        # Should not raise
        await event_bus.publish("nonexistent-project", event)

    @pytest.mark.asyncio
    async def test_publish_does_not_cross_projects(
        self, event_bus: PipelineEventBus
    ):
        """Events for one project do not reach subscribers of another project."""
        q_proj1 = asyncio.Queue()
        q_proj2 = asyncio.Queue()
        await event_bus.subscribe("proj-1", q_proj1)
        await event_bus.subscribe("proj-2", q_proj2)

        event = PipelineEvent(event_type="complete", result={})
        await event_bus.publish("proj-1", event)

        assert not q_proj1.empty()
        assert q_proj2.empty()

    @pytest.mark.asyncio
    async def test_publish_to_full_queue_does_not_error(
        self, event_bus: PipelineEventBus
    ):
        """publish() handles QueueFull gracefully (does not raise)."""
        # Create a queue with max size 1
        small_queue = asyncio.Queue(maxsize=1)
        await event_bus.subscribe("proj-1", small_queue)

        # Fill the queue
        event1 = PipelineEvent(event_type="stage_change", message="first")
        event2 = PipelineEvent(event_type="stage_change", message="second")
        await event_bus.publish("proj-1", event1)

        # This should not raise even though queue is full
        await event_bus.publish("proj-1", event2)
        assert small_queue.qsize() == 1


class TestConvenienceMethods:
    """Test emit_stage_change, emit_complete, emit_error convenience methods."""

    @pytest.mark.asyncio
    async def test_emit_stage_change(self, event_bus: PipelineEventBus):
        """emit_stage_change creates and publishes a stage_change event."""
        queue = asyncio.Queue()
        await event_bus.subscribe("proj-1", queue)

        await event_bus.emit_stage_change(
            project_id="proj-1",
            stage="ingestion",
            progress=25,
            message="Parsing document...",
        )

        event = await queue.get()
        assert event.event_type == "stage_change"
        assert event.stage == "ingestion"
        assert event.progress == 25
        assert event.message == "Parsing document..."

    @pytest.mark.asyncio
    async def test_emit_complete(self, event_bus: PipelineEventBus):
        """emit_complete creates and publishes a complete event."""
        queue = asyncio.Queue()
        await event_bus.subscribe("proj-1", queue)

        result = {"final_document": "# Blog Post"}
        await event_bus.emit_complete("proj-1", result)

        event = await queue.get()
        assert event.event_type == "complete"
        assert event.result == result

    @pytest.mark.asyncio
    async def test_emit_error(self, event_bus: PipelineEventBus):
        """emit_error creates and publishes an error event."""
        queue = asyncio.Queue()
        await event_bus.subscribe("proj-1", queue)

        await event_bus.emit_error(
            project_id="proj-1",
            message="LLM timeout",
            stage="drafting",
            progress=60,
        )

        event = await queue.get()
        assert event.event_type == "error"
        assert event.message == "LLM timeout"
        assert event.stage == "drafting"
        assert event.progress == 60

    @pytest.mark.asyncio
    async def test_emit_error_optional_stage(self, event_bus: PipelineEventBus):
        """emit_error works without specifying stage."""
        queue = asyncio.Queue()
        await event_bus.subscribe("proj-1", queue)

        await event_bus.emit_error(
            project_id="proj-1",
            message="Unknown failure",
        )

        event = await queue.get()
        assert event.event_type == "error"
        assert event.stage is None
        assert event.progress == 0


class TestPipelineEventSerialization:
    """Test PipelineEvent.to_json() serialization."""

    def test_stage_change_to_json(self):
        """stage_change event serializes with stage, progress, message."""
        event = PipelineEvent(
            event_type="stage_change",
            stage="drafting",
            progress=60,
            message="Drafting blog post...",
        )
        import json

        payload = json.loads(event.to_json())
        assert payload["stage"] == "drafting"
        assert payload["progress"] == 60
        assert payload["message"] == "Drafting blog post..."
        assert "timestamp" in payload

    def test_complete_to_json(self):
        """complete event serializes with result and progress=100."""
        event = PipelineEvent(
            event_type="complete",
            result={"word_count": 1500},
        )
        import json

        payload = json.loads(event.to_json())
        assert payload["progress"] == 100
        assert payload["result"] == {"word_count": 1500}
        assert payload["message"] == "Pipeline complete"

    def test_error_to_json(self):
        """error event serializes with message and stage."""
        event = PipelineEvent(
            event_type="error",
            message="Timeout exceeded",
            stage="ingestion",
            progress=10,
        )
        import json

        payload = json.loads(event.to_json())
        assert payload["message"] == "Timeout exceeded"
        assert payload["stage"] == "ingestion"
        assert payload["progress"] == 10
