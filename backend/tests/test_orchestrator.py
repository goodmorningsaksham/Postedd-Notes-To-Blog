"""Tests for the PipelineOrchestrator with fully mocked agents."""

import asyncio
from unittest.mock import AsyncMock, patch, MagicMock

import pytest

from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.state import PipelineStage, PipelineState
from app.pipeline.event_bus import PipelineEventBus
from tests.conftest import MockLLMProvider
from tests.mocks.llm_responses import (
    CONTEXT_INTAKE_RESPONSE,
    INGESTION_RESPONSE,
    DIAGRAM_RECONSTRUCTION_RESPONSE,
    CONCEPT_GRAPH_RESPONSE,
    GAP_DETECTION_RESPONSE,
    DRAFTING_RESPONSE,
    TECHNICAL_REVIEW_APPROVED_RESPONSE,
    TECHNICAL_REVIEW_NEEDS_REVISION_RESPONSE,
    EDITORIAL_REVIEW_APPROVED_RESPONSE,
    FORMATTER_RESPONSE,
)


def _build_mock_agents():
    """Build a dict of mock agents that return predetermined results."""
    agents = {}

    # ContextIntakeAgent
    intake_mock = AsyncMock()
    intake_mock.run = AsyncMock(return_value={
        "writing_brief": CONTEXT_INTAKE_RESPONSE["validated_brief"],
        "intake_metadata": {
            "content_domain": "software engineering",
            "audience_segment": "backend developers",
            "complexity_score": 4,
            "source_document_type": "technical_report",
            "inferred_defaults": [],
            "contradictions": [],
        },
        "filename": "notes.md",
        "file_type": "markdown",
    })
    agents[PipelineStage.INTAKE] = intake_mock

    # IngestionAgent
    ingestion_mock = AsyncMock()
    ingestion_mock.run = AsyncMock(return_value={
        "content_blocks": INGESTION_RESPONSE["content_blocks"],
        "diagram_descriptions": "",
        "block_count": 6,
    })
    agents[PipelineStage.INGESTION] = ingestion_mock

    # DiagramReconstructionAgent
    diagram_mock = AsyncMock()
    diagram_mock.run = AsyncMock(return_value={
        "diagrams": DIAGRAM_RECONSTRUCTION_RESPONSE["diagrams"],
        "has_diagrams": True,
    })
    agents[PipelineStage.DIAGRAM] = diagram_mock

    # ConceptGraphAgent
    concept_mock = AsyncMock()
    concept_mock.run = AsyncMock(return_value={
        "concept_graph": CONCEPT_GRAPH_RESPONSE,
    })
    agents[PipelineStage.CONCEPT_GRAPH] = concept_mock

    # GapDetectionAgent
    gap_mock = AsyncMock()
    gap_mock.run = AsyncMock(return_value={
        "gaps": GAP_DETECTION_RESPONSE["gaps"],
        "overall_readiness": 0.78,
        "gap_summary": "Mostly ready.",
    })
    agents[PipelineStage.GAP_DETECTION] = gap_mock

    # DraftingAgent
    drafting_mock = AsyncMock()
    drafting_mock.run = AsyncMock(return_value={
        "draft_sections": DRAFTING_RESPONSE["draft_sections"],
        "draft_title": "Test Title",
        "draft_word_count": 1800,
    })
    agents[PipelineStage.DRAFTING] = drafting_mock

    # TechnicalReviewerAgent (APPROVED by default)
    tech_review_mock = AsyncMock()
    tech_review_mock.run = AsyncMock(return_value={
        "technical_review": TECHNICAL_REVIEW_APPROVED_RESPONSE,
        "technical_verdict": "APPROVED",
    })
    agents[PipelineStage.REVIEW_TECHNICAL] = tech_review_mock

    # EditorialReviewerAgent (APPROVED by default)
    editorial_mock = AsyncMock()
    editorial_mock.run = AsyncMock(return_value={
        "editorial_review": EDITORIAL_REVIEW_APPROVED_RESPONSE,
        "editorial_verdict": "APPROVED",
    })
    agents[PipelineStage.REVIEW_EDITORIAL] = editorial_mock

    # FormatterAgent
    formatter_mock = AsyncMock()
    formatter_mock.run = AsyncMock(return_value={
        "final_document": "# Final Blog Post\n\nContent here.",
        "final_html": "<h1>Final Blog Post</h1>",
        "final_metadata": {"title": "Test"},
        "review_flags_summary": [],
        "reading_time_minutes": 5,
        "final_word_count": 1800,
        "table_of_contents": [],
    })
    agents[PipelineStage.FORMATTING] = formatter_mock

    return agents


@pytest.fixture
def mock_orchestrator(tmp_path):
    """Create an orchestrator with mocked agents and a temporary file."""
    # Create a temp source file
    source_file = tmp_path / "notes.md"
    source_file.write_text("# Test\n\nSample content for testing.\n")

    event_bus = PipelineEventBus()

    with patch("app.pipeline.orchestrator.get_llm_provider") as mock_provider_factory:
        mock_provider_factory.return_value = MockLLMProvider()

        orchestrator = PipelineOrchestrator(
            project_id="test-project-001",
            file_path=str(source_file),
            writing_brief={
                "tone": "technical",
                "audience": "engineers",
                "thesis": "test thesis",
            },
            event_bus=event_bus,
        )

    # Replace agents with mocks
    orchestrator.agents = _build_mock_agents()

    return orchestrator


class TestOrchestratorFullRun:
    """Test full pipeline run with mocked agents."""

    @pytest.mark.asyncio
    async def test_full_pipeline_run_completes(self, mock_orchestrator):
        """Full pipeline run with all agents passing completes successfully."""
        state = await mock_orchestrator.run()

        assert state.current_stage == PipelineStage.COMPLETE
        assert state.error is None
        assert state.result is not None
        assert "final_document" in state.result

    @pytest.mark.asyncio
    async def test_all_agents_called(self, mock_orchestrator):
        """Full pipeline run calls all agent run() methods."""
        await mock_orchestrator.run()

        for stage, agent_mock in mock_orchestrator.agents.items():
            assert agent_mock.run.called, f"Agent for {stage.value} was not called"

    @pytest.mark.asyncio
    async def test_state_completed_stages(self, mock_orchestrator):
        """After full run, stages_remaining is empty."""
        state = await mock_orchestrator.run()
        assert state.stages_remaining == []


class TestOrchestratorFailure:
    """Test pipeline failure handling."""

    @pytest.mark.asyncio
    async def test_pipeline_fails_on_agent_error(self, mock_orchestrator):
        """Pipeline fails gracefully when an agent raises an exception."""
        # Make the ingestion agent raise an error
        mock_orchestrator.agents[PipelineStage.INGESTION].run = AsyncMock(
            side_effect=RuntimeError("LLM timeout")
        )

        state = await mock_orchestrator.run()

        assert state.current_stage == PipelineStage.FAILED
        assert "LLM timeout" in state.error

    @pytest.mark.asyncio
    async def test_pipeline_stops_at_failed_stage(self, mock_orchestrator):
        """Pipeline stops executing subsequent agents after failure."""
        # Make diagram agent fail
        mock_orchestrator.agents[PipelineStage.DIAGRAM].run = AsyncMock(
            side_effect=ValueError("Invalid diagram data")
        )

        await mock_orchestrator.run()

        # Agents after diagram should not be called
        assert not mock_orchestrator.agents[PipelineStage.CONCEPT_GRAPH].run.called
        assert not mock_orchestrator.agents[PipelineStage.GAP_DETECTION].run.called
        assert not mock_orchestrator.agents[PipelineStage.DRAFTING].run.called


class TestOrchestratorReviewLoop:
    """Test the review feedback loop behavior."""

    @pytest.mark.asyncio
    async def test_review_loop_needs_revision_then_approved(
        self, mock_orchestrator
    ):
        """Technical review returns NEEDS_REVISION first, then APPROVED on retry."""
        call_count = {"tech": 0}

        async def tech_review_side_effect(context):
            call_count["tech"] += 1
            if call_count["tech"] == 1:
                return {
                    "technical_review": TECHNICAL_REVIEW_NEEDS_REVISION_RESPONSE,
                    "technical_verdict": "NEEDS_REVISION",
                }
            return {
                "technical_review": TECHNICAL_REVIEW_APPROVED_RESPONSE,
                "technical_verdict": "APPROVED",
            }

        mock_orchestrator.agents[PipelineStage.REVIEW_TECHNICAL].run = AsyncMock(
            side_effect=tech_review_side_effect
        )

        state = await mock_orchestrator.run()

        assert state.current_stage == PipelineStage.COMPLETE
        # Technical reviewer should have been called twice
        assert call_count["tech"] == 2
        # Drafting agent should have been called twice (original + re-draft)
        assert mock_orchestrator.agents[PipelineStage.DRAFTING].run.call_count == 2

    @pytest.mark.asyncio
    async def test_review_loop_max_retries(self, mock_orchestrator):
        """After max retries, pipeline proceeds even with NEEDS_REVISION."""
        # Technical review always returns NEEDS_REVISION
        mock_orchestrator.agents[PipelineStage.REVIEW_TECHNICAL].run = AsyncMock(
            return_value={
                "technical_review": TECHNICAL_REVIEW_NEEDS_REVISION_RESPONSE,
                "technical_verdict": "NEEDS_REVISION",
            }
        )

        state = await mock_orchestrator.run()

        # Pipeline should still complete (max retries exhausted, it continues)
        assert state.current_stage == PipelineStage.COMPLETE
        # Drafting called = 1 initial + 2 retries = 3
        assert mock_orchestrator.agents[PipelineStage.DRAFTING].run.call_count == 3


class TestOrchestratorStateUpdates:
    """Test that pipeline state is updated at each step."""

    @pytest.mark.asyncio
    async def test_state_tracks_completed_stages(self, mock_orchestrator):
        """Pipeline state tracks completed stages as agents finish."""
        state = await mock_orchestrator.run()

        # All stages should be in completed (they all passed)
        assert PipelineStage.INTAKE.value in state.stages_completed
        assert PipelineStage.INGESTION.value in state.stages_completed
        assert PipelineStage.FORMATTING.value in state.stages_completed


class TestOrchestratorEventEmission:
    """Test that events are emitted during pipeline execution."""

    @pytest.mark.asyncio
    async def test_event_bus_receives_stage_change_events(self, tmp_path):
        """Event bus receives stage_change events during run."""
        source_file = tmp_path / "notes.md"
        source_file.write_text("# Test\nContent.\n")

        event_bus = PipelineEventBus()
        queue = asyncio.Queue()
        await event_bus.subscribe("test-proj-events", queue)

        with patch("app.pipeline.orchestrator.get_llm_provider") as mock_pf:
            mock_pf.return_value = MockLLMProvider()
            orchestrator = PipelineOrchestrator(
                project_id="test-proj-events",
                file_path=str(source_file),
                writing_brief={"tone": "technical", "audience": "devs"},
                event_bus=event_bus,
            )

        orchestrator.agents = _build_mock_agents()

        await orchestrator.run()

        # Collect all events
        events = []
        while not queue.empty():
            events.append(await queue.get())

        # Should have received stage_change events plus a complete event
        stage_events = [e for e in events if e.event_type == "stage_change"]
        complete_events = [e for e in events if e.event_type == "complete"]

        assert len(stage_events) >= 5  # At least the pre-review stages
        assert len(complete_events) == 1

    @pytest.mark.asyncio
    async def test_event_bus_receives_error_on_failure(self, tmp_path):
        """Event bus receives error event when pipeline fails."""
        source_file = tmp_path / "notes.md"
        source_file.write_text("# Test\n")

        event_bus = PipelineEventBus()
        queue = asyncio.Queue()
        await event_bus.subscribe("test-proj-error", queue)

        with patch("app.pipeline.orchestrator.get_llm_provider") as mock_pf:
            mock_pf.return_value = MockLLMProvider()
            orchestrator = PipelineOrchestrator(
                project_id="test-proj-error",
                file_path=str(source_file),
                writing_brief={"tone": "technical", "audience": "devs"},
                event_bus=event_bus,
            )

        agents = _build_mock_agents()
        agents[PipelineStage.INGESTION].run = AsyncMock(
            side_effect=RuntimeError("Boom")
        )
        orchestrator.agents = agents

        await orchestrator.run()

        # Collect events
        events = []
        while not queue.empty():
            events.append(await queue.get())

        error_events = [e for e in events if e.event_type == "error"]
        assert len(error_events) == 1
        assert "Boom" in error_events[0].message
