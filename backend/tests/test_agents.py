"""Tests for all pipeline agents using a MockLLMProvider.

Each agent is tested with predetermined LLM responses to verify it
correctly processes input context and produces the expected output keys.
"""

import pytest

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
    EDITORIAL_REVIEW_NEEDS_REVISION_RESPONSE,
    FORMATTER_RESPONSE,
)
from app.agents.context_intake import ContextIntakeAgent
from app.agents.ingestion import IngestionAgent
from app.agents.diagram_reconstruction import DiagramReconstructionAgent
from app.agents.concept_graph import ConceptGraphAgent
from app.agents.gap_detection import GapDetectionAgent
from app.agents.drafting import DraftingAgent
from app.agents.reviewer_technical import TechnicalReviewerAgent
from app.agents.reviewer_editorial import EditorialReviewerAgent
from app.agents.formatter import FormatterAgent


# ─────────────────────────────────────────────────────────────────────────────
# ContextIntakeAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestContextIntakeAgent:
    """Test ContextIntakeAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_validated_brief(self, mock_llm: MockLLMProvider):
        """ContextIntakeAgent returns a validated_brief in its output."""
        mock_llm.set_structured_response(CONTEXT_INTAKE_RESPONSE)
        agent = ContextIntakeAgent(mock_llm)

        context = {
            "writing_brief": {
                "tone": "technical",
                "audience": "engineers",
                "thesis": "microservices are great",
            },
            "filename": "notes.md",
            "content_preview": "# Introduction\nSome content here.",
        }

        result = await agent.run(context)

        assert "writing_brief" in result
        assert result["writing_brief"]["tone"] == "technical"
        assert result["writing_brief"]["audience"] == "Senior software engineers"

    @pytest.mark.asyncio
    async def test_returns_intake_metadata(self, mock_llm: MockLLMProvider):
        """ContextIntakeAgent returns intake_metadata with enrichment data."""
        mock_llm.set_structured_response(CONTEXT_INTAKE_RESPONSE)
        agent = ContextIntakeAgent(mock_llm)

        context = {
            "writing_brief": {"tone": "conversational", "audience": "beginners"},
            "filename": "report.pdf",
            "content_preview": "Technical report content.",
        }

        result = await agent.run(context)

        assert "intake_metadata" in result
        metadata = result["intake_metadata"]
        assert metadata["content_domain"] == "software engineering"
        assert metadata["complexity_score"] == 4
        assert metadata["source_document_type"] == "technical_report"

    @pytest.mark.asyncio
    async def test_calls_llm_structured(self, mock_llm: MockLLMProvider):
        """ContextIntakeAgent calls generate_structured exactly once."""
        mock_llm.set_structured_response(CONTEXT_INTAKE_RESPONSE)
        agent = ContextIntakeAgent(mock_llm)

        context = {
            "writing_brief": {"tone": "formal", "audience": "managers"},
            "filename": "doc.txt",
            "content_preview": "Preview text.",
        }

        await agent.run(context)
        assert mock_llm.call_count == 1
        assert mock_llm.calls[0]["method"] == "generate_structured"

    @pytest.mark.asyncio
    async def test_detects_file_type(self, mock_llm: MockLLMProvider):
        """ContextIntakeAgent correctly detects file type from filename."""
        mock_llm.set_structured_response(CONTEXT_INTAKE_RESPONSE)
        agent = ContextIntakeAgent(mock_llm)

        context = {
            "writing_brief": {"tone": "technical", "audience": "devs"},
            "filename": "slides.pptx",
            "content_preview": "Slide content.",
        }

        result = await agent.run(context)
        assert result["file_type"] == "presentation"


# ─────────────────────────────────────────────────────────────────────────────
# IngestionAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestIngestionAgent:
    """Test IngestionAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_content_blocks_from_markdown(
        self, mock_llm: MockLLMProvider
    ):
        """IngestionAgent parses markdown content into content blocks locally."""
        agent = IngestionAgent(mock_llm)

        context = {
            "source_type": "upload",
            "filename": "notes.md",
            "file_type": "markdown",
            "raw_content": (
                "# Heading One\n\n"
                "A paragraph of text.\n\n"
                "## Subheading\n\n"
                "- item one\n"
                "- item two\n"
                "- item three\n\n"
                "```python\nprint('hello')\n```\n"
            ),
            "file_path": "/tmp/notes.md",
        }

        result = await agent.run(context)

        assert "content_blocks" in result
        assert "block_count" in result
        blocks = result["content_blocks"]
        assert len(blocks) >= 4  # heading, text, list, code at minimum

        # Check block types are present
        block_types = {b["type"] for b in blocks}
        assert "heading" in block_types
        assert "text" in block_types
        assert "list" in block_types
        assert "code" in block_types

    @pytest.mark.asyncio
    async def test_returns_content_blocks_from_text(self, mock_llm: MockLLMProvider):
        """IngestionAgent parses plain text content."""
        agent = IngestionAgent(mock_llm)

        context = {
            "source_type": "upload",
            "filename": "notes.txt",
            "file_type": "text",
            "raw_content": "Just a simple text paragraph.\n\nAnother paragraph here.",
            "file_path": "/tmp/notes.txt",
        }

        result = await agent.run(context)
        assert "content_blocks" in result
        assert result["block_count"] >= 1

    @pytest.mark.asyncio
    async def test_falls_back_to_llm_for_unknown_type(
        self, mock_llm: MockLLMProvider
    ):
        """IngestionAgent falls back to LLM parsing for unknown file types."""
        mock_llm.set_structured_response(INGESTION_RESPONSE)
        agent = IngestionAgent(mock_llm)

        context = {
            "source_type": "upload",
            "filename": "doc.unknown",
            "file_type": "unknown",
            "raw_content": "Some content that needs LLM parsing.",
            "file_path": "/tmp/doc.unknown",
        }

        result = await agent.run(context)
        assert "content_blocks" in result
        # LLM was called since file type is unknown
        assert mock_llm.call_count >= 1

    @pytest.mark.asyncio
    async def test_empty_content_returns_empty_blocks(
        self, mock_llm: MockLLMProvider
    ):
        """IngestionAgent returns empty blocks for empty content."""
        agent = IngestionAgent(mock_llm)

        context = {
            "source_type": "upload",
            "filename": "empty.txt",
            "file_type": "text",
            "raw_content": "",
            "file_path": "",
        }

        result = await agent.run(context)
        assert result["content_blocks"] == []
        assert result["block_count"] == 0


# ─────────────────────────────────────────────────────────────────────────────
# DiagramReconstructionAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestDiagramReconstructionAgent:
    """Test DiagramReconstructionAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_diagrams_list(self, mock_llm: MockLLMProvider):
        """DiagramReconstructionAgent returns a diagrams list."""
        mock_llm.set_structured_response(DIAGRAM_RECONSTRUCTION_RESPONSE)
        agent = DiagramReconstructionAgent(mock_llm)

        context = {
            "content_blocks": [
                {
                    "index": 0,
                    "type": "diagram",
                    "content": "Architecture showing client -> gateway -> services",
                    "metadata": {"diagram_type": "flowchart"},
                }
            ],
            "diagram_images": [],
            "diagram_descriptions": "System architecture overview with API gateway",
            "intake_metadata": {"content_domain": "software engineering"},
        }

        result = await agent.run(context)

        assert "diagrams" in result
        assert "has_diagrams" in result
        assert result["has_diagrams"] is True
        diagrams = result["diagrams"]
        assert len(diagrams) == 1
        assert diagrams[0]["id"] == "diagram_1"
        assert diagrams[0]["diagram_type"] == "flowchart"
        assert "mermaid_code" in diagrams[0]
        assert "flowchart" in diagrams[0]["mermaid_code"]

    @pytest.mark.asyncio
    async def test_no_diagrams_returns_empty(self, mock_llm: MockLLMProvider):
        """DiagramReconstructionAgent returns empty when no diagrams detected."""
        agent = DiagramReconstructionAgent(mock_llm)

        context = {
            "content_blocks": [
                {"index": 0, "type": "text", "content": "Just text", "metadata": {}}
            ],
            "diagram_images": [],
            "diagram_descriptions": "",
            "intake_metadata": {"content_domain": "general"},
        }

        result = await agent.run(context)
        assert result["diagrams"] == []
        assert result["has_diagrams"] is False

    @pytest.mark.asyncio
    async def test_validates_mermaid_syntax(self, mock_llm: MockLLMProvider):
        """DiagramReconstructionAgent validates Mermaid syntax of produced diagrams."""
        mock_llm.set_structured_response(DIAGRAM_RECONSTRUCTION_RESPONSE)
        agent = DiagramReconstructionAgent(mock_llm)

        context = {
            "content_blocks": [
                {
                    "index": 0,
                    "type": "diagram",
                    "content": "Flow diagram",
                    "metadata": {"diagram_type": "flowchart"},
                }
            ],
            "diagram_images": [],
            "diagram_descriptions": "A flowchart",
            "intake_metadata": {"content_domain": "engineering"},
        }

        result = await agent.run(context)
        # The agent adds valid_syntax field
        assert result["diagrams"][0]["valid_syntax"] is True


# ─────────────────────────────────────────────────────────────────────────────
# ConceptGraphAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestConceptGraphAgent:
    """Test ConceptGraphAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_concept_graph(self, mock_llm: MockLLMProvider):
        """ConceptGraphAgent returns a concept_graph structure."""
        mock_llm.set_structured_response(CONCEPT_GRAPH_RESPONSE)
        agent = ConceptGraphAgent(mock_llm)

        context = {
            "content_blocks": INGESTION_RESPONSE["content_blocks"],
            "writing_brief": {
                "tone": "technical",
                "audience": "Senior engineers",
                "target_length": {"min_words": 1500, "max_words": 2500},
                "thesis": "Microservices enable scaling",
                "exclusions": [],
                "title_preference": "Scalable Systems",
            },
            "diagrams": DIAGRAM_RECONSTRUCTION_RESPONSE["diagrams"],
            "intake_metadata": {
                "content_domain": "software engineering",
                "complexity_score": 4,
            },
        }

        result = await agent.run(context)

        assert "concept_graph" in result
        graph = result["concept_graph"]
        assert "sections" in graph
        assert "relationships" in graph
        assert "narrative_strategy" in graph
        assert "recommended_title" in graph
        assert len(graph["sections"]) == 3

    @pytest.mark.asyncio
    async def test_sections_have_required_fields(self, mock_llm: MockLLMProvider):
        """Each section in concept_graph has required fields."""
        mock_llm.set_structured_response(CONCEPT_GRAPH_RESPONSE)
        agent = ConceptGraphAgent(mock_llm)

        context = {
            "content_blocks": [],
            "writing_brief": {"tone": "technical", "audience": "devs"},
            "diagrams": [],
            "intake_metadata": {},
        }

        result = await agent.run(context)
        for section in result["concept_graph"]["sections"]:
            assert "id" in section
            assert "title" in section
            assert "subtopics" in section
            assert "key_concepts" in section
            assert "order" in section


# ─────────────────────────────────────────────────────────────────────────────
# GapDetectionAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestGapDetectionAgent:
    """Test GapDetectionAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_gaps_list(self, mock_llm: MockLLMProvider):
        """GapDetectionAgent returns a gaps list."""
        mock_llm.set_structured_response(GAP_DETECTION_RESPONSE)
        agent = GapDetectionAgent(mock_llm)

        context = {
            "concept_graph": CONCEPT_GRAPH_RESPONSE,
            "content_blocks": INGESTION_RESPONSE["content_blocks"],
            "writing_brief": {
                "tone": "technical",
                "audience": "engineers",
                "thesis": "test",
                "exclusions": [],
            },
            "diagrams": [],
            "intake_metadata": {
                "content_domain": "software engineering",
                "complexity_score": 4,
            },
        }

        result = await agent.run(context)

        assert "gaps" in result
        assert "overall_readiness" in result
        gaps = result["gaps"]
        assert len(gaps) == 2
        assert gaps[0]["severity"] == "major"
        assert gaps[1]["severity"] == "minor"

    @pytest.mark.asyncio
    async def test_returns_overall_readiness(self, mock_llm: MockLLMProvider):
        """GapDetectionAgent returns an overall_readiness score."""
        mock_llm.set_structured_response(GAP_DETECTION_RESPONSE)
        agent = GapDetectionAgent(mock_llm)

        context = {
            "concept_graph": {},
            "content_blocks": [],
            "writing_brief": {"tone": "formal", "audience": "execs"},
            "diagrams": [],
            "intake_metadata": {},
        }

        result = await agent.run(context)
        assert result["overall_readiness"] == 0.78

    @pytest.mark.asyncio
    async def test_gap_has_required_fields(self, mock_llm: MockLLMProvider):
        """Each gap object has the required fields."""
        mock_llm.set_structured_response(GAP_DETECTION_RESPONSE)
        agent = GapDetectionAgent(mock_llm)

        context = {
            "concept_graph": {},
            "content_blocks": [],
            "writing_brief": {"tone": "technical", "audience": "devs"},
            "diagrams": [],
            "intake_metadata": {},
        }

        result = await agent.run(context)
        for gap in result["gaps"]:
            assert "location" in gap
            assert "description" in gap
            assert "severity" in gap
            assert "suggestion" in gap
            assert "needs_human_review" in gap


# ─────────────────────────────────────────────────────────────────────────────
# DraftingAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestDraftingAgent:
    """Test DraftingAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_draft_sections(self, mock_llm: MockLLMProvider):
        """DraftingAgent returns draft_sections list."""
        mock_llm.set_structured_response(DRAFTING_RESPONSE)
        agent = DraftingAgent(mock_llm)

        context = {
            "writing_brief": {
                "tone": "technical",
                "audience": "engineers",
                "target_length": {"min_words": 1500, "max_words": 2500},
                "thesis": "test thesis",
                "exclusions": [],
                "keywords": ["microservices"],
                "title_preference": "Test Title",
            },
            "concept_graph": CONCEPT_GRAPH_RESPONSE,
            "content_blocks": INGESTION_RESPONSE["content_blocks"],
            "diagrams": DIAGRAM_RECONSTRUCTION_RESPONSE["diagrams"],
            "gaps": GAP_DETECTION_RESPONSE["gaps"],
            "review_feedback": "",
        }

        result = await agent.run(context)

        assert "draft_sections" in result
        assert "draft_title" in result
        assert "draft_word_count" in result
        sections = result["draft_sections"]
        assert len(sections) == 3
        assert sections[0]["heading"] == "Why Microservices?"

    @pytest.mark.asyncio
    async def test_draft_sections_have_required_fields(
        self, mock_llm: MockLLMProvider
    ):
        """Each draft section has heading, content, and word_count."""
        mock_llm.set_structured_response(DRAFTING_RESPONSE)
        agent = DraftingAgent(mock_llm)

        context = {
            "writing_brief": {"tone": "technical", "audience": "devs"},
            "concept_graph": {},
            "content_blocks": [],
            "diagrams": [],
            "gaps": [],
            "review_feedback": "",
        }

        result = await agent.run(context)
        for section in result["draft_sections"]:
            assert "heading" in section
            assert "content" in section
            assert "word_count" in section

    @pytest.mark.asyncio
    async def test_handles_review_feedback(self, mock_llm: MockLLMProvider):
        """DraftingAgent passes review_feedback to the LLM prompt."""
        mock_llm.set_structured_response(DRAFTING_RESPONSE)
        agent = DraftingAgent(mock_llm)

        context = {
            "writing_brief": {"tone": "technical", "audience": "devs"},
            "concept_graph": {},
            "content_blocks": [],
            "diagrams": [],
            "gaps": [],
            "review_feedback": "Fix the introduction section to be more engaging.",
        }

        result = await agent.run(context)
        # Verify the LLM was called with review feedback in the prompt
        assert mock_llm.call_count == 1
        user_msg = mock_llm.calls[0]["user_message"]
        assert "Fix the introduction" in user_msg


# ─────────────────────────────────────────────────────────────────────────────
# TechnicalReviewerAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestTechnicalReviewerAgent:
    """Test TechnicalReviewerAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_technical_review_and_verdict(
        self, mock_llm: MockLLMProvider
    ):
        """TechnicalReviewerAgent returns technical_review and technical_verdict."""
        mock_llm.set_structured_response(TECHNICAL_REVIEW_APPROVED_RESPONSE)
        agent = TechnicalReviewerAgent(mock_llm)

        context = {
            "draft_sections": DRAFTING_RESPONSE["draft_sections"],
            "content_blocks": INGESTION_RESPONSE["content_blocks"],
            "concept_graph": CONCEPT_GRAPH_RESPONSE,
            "diagrams": [],
            "draft_title": "Test Title",
        }

        result = await agent.run(context)

        assert "technical_review" in result
        assert "technical_verdict" in result
        assert result["technical_verdict"] == "APPROVED"
        review = result["technical_review"]
        assert "issues" in review
        assert "confidence_score" in review
        assert "summary" in review

    @pytest.mark.asyncio
    async def test_needs_revision_verdict(self, mock_llm: MockLLMProvider):
        """TechnicalReviewerAgent can return NEEDS_REVISION."""
        mock_llm.set_structured_response(TECHNICAL_REVIEW_NEEDS_REVISION_RESPONSE)
        agent = TechnicalReviewerAgent(mock_llm)

        context = {
            "draft_sections": DRAFTING_RESPONSE["draft_sections"],
            "content_blocks": INGESTION_RESPONSE["content_blocks"],
            "concept_graph": CONCEPT_GRAPH_RESPONSE,
            "diagrams": [],
            "draft_title": "Test",
        }

        result = await agent.run(context)
        assert result["technical_verdict"] == "NEEDS_REVISION"
        assert len(result["technical_review"]["issues"]) > 0


# ─────────────────────────────────────────────────────────────────────────────
# EditorialReviewerAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestEditorialReviewerAgent:
    """Test EditorialReviewerAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_editorial_review_and_verdict(
        self, mock_llm: MockLLMProvider
    ):
        """EditorialReviewerAgent returns editorial_review and editorial_verdict."""
        mock_llm.set_structured_response(EDITORIAL_REVIEW_APPROVED_RESPONSE)
        agent = EditorialReviewerAgent(mock_llm)

        context = {
            "draft_sections": DRAFTING_RESPONSE["draft_sections"],
            "writing_brief": {
                "tone": "technical",
                "audience": "engineers",
                "target_length": {"min_words": 1500, "max_words": 2500},
                "thesis": "test",
                "exclusions": [],
                "keywords": ["microservices"],
            },
            "draft_title": "Test Title",
            "draft_word_count": 1800,
        }

        result = await agent.run(context)

        assert "editorial_review" in result
        assert "editorial_verdict" in result
        assert result["editorial_verdict"] == "APPROVED"
        review = result["editorial_review"]
        assert "issues" in review
        assert "brief_compliance" in review
        assert "engagement_score" in review

    @pytest.mark.asyncio
    async def test_needs_revision_verdict(self, mock_llm: MockLLMProvider):
        """EditorialReviewerAgent can return NEEDS_REVISION."""
        mock_llm.set_structured_response(EDITORIAL_REVIEW_NEEDS_REVISION_RESPONSE)
        agent = EditorialReviewerAgent(mock_llm)

        context = {
            "draft_sections": DRAFTING_RESPONSE["draft_sections"],
            "writing_brief": {"tone": "technical", "audience": "engineers"},
            "draft_title": "Test",
            "draft_word_count": 500,
        }

        result = await agent.run(context)
        assert result["editorial_verdict"] == "NEEDS_REVISION"
        assert len(result["editorial_review"]["issues"]) >= 2


# ─────────────────────────────────────────────────────────────────────────────
# FormatterAgent Tests
# ─────────────────────────────────────────────────────────────────────────────


class TestFormatterAgent:
    """Test FormatterAgent.run() with mocked LLM."""

    @pytest.mark.asyncio
    async def test_returns_final_document(self, mock_llm: MockLLMProvider):
        """FormatterAgent returns final_document markdown."""
        mock_llm.set_structured_response(FORMATTER_RESPONSE)
        agent = FormatterAgent(mock_llm)

        context = {
            "draft_sections": DRAFTING_RESPONSE["draft_sections"],
            "diagrams": DIAGRAM_RECONSTRUCTION_RESPONSE["diagrams"],
            "writing_brief": {
                "tone": "technical",
                "keywords": ["microservices"],
                "author": "Test Author",
            },
            "draft_title": "Building Scalable Systems with Microservices",
            "technical_verdict": "APPROVED",
            "editorial_verdict": "APPROVED",
            "technical_review": TECHNICAL_REVIEW_APPROVED_RESPONSE,
            "editorial_review": EDITORIAL_REVIEW_APPROVED_RESPONSE,
        }

        result = await agent.run(context)

        assert "final_document" in result
        assert "final_html" in result
        assert "final_metadata" in result
        assert "reading_time_minutes" in result
        assert "final_word_count" in result
        assert result["final_word_count"] == 1800
        assert "Building Scalable Systems" in result["final_document"]

    @pytest.mark.asyncio
    async def test_includes_table_of_contents(self, mock_llm: MockLLMProvider):
        """FormatterAgent returns a table_of_contents list."""
        mock_llm.set_structured_response(FORMATTER_RESPONSE)
        agent = FormatterAgent(mock_llm)

        context = {
            "draft_sections": DRAFTING_RESPONSE["draft_sections"],
            "diagrams": [],
            "writing_brief": {"tone": "technical"},
            "draft_title": "Test",
            "technical_verdict": "APPROVED",
            "editorial_verdict": "APPROVED",
            "technical_review": {},
            "editorial_review": {},
        }

        result = await agent.run(context)
        assert "table_of_contents" in result
        assert len(result["table_of_contents"]) == 3

    @pytest.mark.asyncio
    async def test_collects_review_flags(self, mock_llm: MockLLMProvider):
        """FormatterAgent collects review flags from draft sections."""
        mock_llm.set_structured_response(FORMATTER_RESPONSE)
        agent = FormatterAgent(mock_llm)

        sections_with_flags = [
            {
                "heading": "Intro",
                "content": "Some content",
                "word_count": 50,
                "diagrams_embedded": [],
                "review_flags": ["Needs citation for claim X"],
            }
        ]

        context = {
            "draft_sections": sections_with_flags,
            "diagrams": [],
            "writing_brief": {"tone": "technical"},
            "draft_title": "Test",
            "technical_verdict": "APPROVED",
            "editorial_verdict": "APPROVED",
            "technical_review": {},
            "editorial_review": {},
        }

        result = await agent.run(context)
        assert "review_flags_summary" in result
        assert len(result["review_flags_summary"]) >= 1
        assert result["review_flags_summary"][0]["description"] == "Needs citation for claim X"
