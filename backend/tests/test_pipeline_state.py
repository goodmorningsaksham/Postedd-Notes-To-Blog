"""Tests for PipelineState state management."""

import pytest
from datetime import datetime, timezone

from app.pipeline.state import PipelineState, PipelineStage, STAGE_ORDER


class TestPipelineStateInitialization:
    """Test PipelineState initial values."""

    def test_default_stage_is_intake(self):
        """New state starts at INTAKE stage."""
        state = PipelineState(project_id="proj-1")
        assert state.current_stage == PipelineStage.INTAKE

    def test_default_stages_completed_empty(self):
        """New state has no completed stages."""
        state = PipelineState(project_id="proj-1")
        assert state.stages_completed == []

    def test_default_stages_remaining_has_all(self):
        """New state has all pipeline stages in remaining list."""
        state = PipelineState(project_id="proj-1")
        expected = [s.value for s in STAGE_ORDER]
        assert state.stages_remaining == expected

    def test_default_error_is_none(self):
        """New state has no error."""
        state = PipelineState(project_id="proj-1")
        assert state.error is None

    def test_default_result_is_none(self):
        """New state has no result."""
        state = PipelineState(project_id="proj-1")
        assert state.result is None

    def test_default_context_is_empty_dict(self):
        """New state has empty context."""
        state = PipelineState(project_id="proj-1")
        assert state.context == {}

    def test_started_at_is_set(self):
        """New state has a started_at timestamp."""
        state = PipelineState(project_id="proj-1")
        assert isinstance(state.started_at, datetime)
        assert state.started_at.tzinfo is not None

    def test_review_iteration_starts_at_zero(self):
        """New state has zero review iterations."""
        state = PipelineState(project_id="proj-1")
        assert state.review_iteration == 0

    def test_max_review_iterations_is_two(self):
        """Default max review iterations is 2."""
        state = PipelineState(project_id="proj-1")
        assert state.max_review_iterations == 2


class TestPipelineStateAdvanceTo:
    """Test advance_to() moves stage and updates lists."""

    def test_advance_to_moves_stage(self):
        """advance_to sets current_stage to the given stage."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.INGESTION)
        assert state.current_stage == PipelineStage.INGESTION

    def test_advance_to_adds_to_completed(self):
        """advance_to appends previous stage to stages_completed."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.INGESTION)
        assert PipelineStage.INTAKE.value in state.stages_completed

    def test_advance_to_removes_from_remaining(self):
        """advance_to removes previous stage from stages_remaining."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.INGESTION)
        assert PipelineStage.INTAKE.value not in state.stages_remaining

    def test_advance_multiple_stages(self):
        """Advancing through multiple stages accumulates completed list."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.INGESTION)
        state.advance_to(PipelineStage.DIAGRAM)
        state.advance_to(PipelineStage.CONCEPT_GRAPH)

        assert state.current_stage == PipelineStage.CONCEPT_GRAPH
        assert PipelineStage.INTAKE.value in state.stages_completed
        assert PipelineStage.INGESTION.value in state.stages_completed
        assert PipelineStage.DIAGRAM.value in state.stages_completed
        assert len(state.stages_completed) == 3

    def test_advance_to_updates_timestamp(self):
        """advance_to updates the updated_at timestamp."""
        state = PipelineState(project_id="proj-1")
        original_time = state.updated_at
        state.advance_to(PipelineStage.INGESTION)
        assert state.updated_at >= original_time

    def test_advance_from_failed_does_not_add_to_completed(self):
        """advance_to from FAILED state does not add FAILED to completed."""
        state = PipelineState(project_id="proj-1")
        state.fail("Some error")
        state.advance_to(PipelineStage.INGESTION)
        assert PipelineStage.FAILED.value not in state.stages_completed


class TestPipelineStateFail:
    """Test fail() sets stage to FAILED."""

    def test_fail_sets_stage_to_failed(self):
        """fail() moves current_stage to FAILED."""
        state = PipelineState(project_id="proj-1")
        state.fail("Something went wrong")
        assert state.current_stage == PipelineStage.FAILED

    def test_fail_sets_error_message(self):
        """fail() stores the error message."""
        state = PipelineState(project_id="proj-1")
        state.fail("Connection timeout")
        assert state.error == "Connection timeout"

    def test_fail_updates_timestamp(self):
        """fail() updates updated_at."""
        state = PipelineState(project_id="proj-1")
        original_time = state.updated_at
        state.fail("Error")
        assert state.updated_at >= original_time


class TestPipelineStateComplete:
    """Test complete() sets stage to COMPLETE with result."""

    def test_complete_sets_stage(self):
        """complete() moves current_stage to COMPLETE."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.FORMATTING)
        state.complete(result={"final_document": "content"})
        assert state.current_stage == PipelineStage.COMPLETE

    def test_complete_sets_result(self):
        """complete() stores the result dict."""
        state = PipelineState(project_id="proj-1")
        result = {"final_document": "# My Blog Post"}
        state.advance_to(PipelineStage.FORMATTING)
        state.complete(result=result)
        assert state.result == result

    def test_complete_clears_remaining(self):
        """complete() clears stages_remaining."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.FORMATTING)
        state.complete(result={})
        assert state.stages_remaining == []

    def test_complete_adds_final_stage_to_completed(self):
        """complete() adds the current stage to stages_completed."""
        state = PipelineState(project_id="proj-1")
        state.advance_to(PipelineStage.FORMATTING)
        state.complete(result={})
        assert PipelineStage.FORMATTING.value in state.stages_completed

    def test_complete_updates_timestamp(self):
        """complete() updates updated_at."""
        state = PipelineState(project_id="proj-1")
        original_time = state.updated_at
        state.complete(result={})
        assert state.updated_at >= original_time
