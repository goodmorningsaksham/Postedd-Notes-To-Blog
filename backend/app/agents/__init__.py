"""Pipeline agents for the Postedd document processing pipeline.

Each agent is a specialized step that takes a context dict and returns
updates to merge back into that context.

Pipeline order:
1. ContextIntakeAgent - validates/enriches the writing brief
2. IngestionAgent - parses source files into typed content blocks
3. DiagramReconstructionAgent - identifies and reconstructs diagrams as Mermaid
4. ConceptGraphAgent - builds structured blog post outline
5. GapDetectionAgent - flags missing content, assumed context
6. DraftingAgent - writes the blog post section by section
7. TechnicalReviewerAgent - checks claims against source material
8. EditorialReviewerAgent - checks flow, clarity, tone, brief adherence
9. FormatterAgent - produces final markdown/HTML with embeds and review flags
"""

from app.agents.base import BaseAgent
from app.agents.context_intake import ContextIntakeAgent
from app.agents.ingestion import IngestionAgent
from app.agents.diagram_reconstruction import DiagramReconstructionAgent
from app.agents.concept_graph import ConceptGraphAgent
from app.agents.gap_detection import GapDetectionAgent
from app.agents.drafting import DraftingAgent
from app.agents.reviewer_technical import TechnicalReviewerAgent
from app.agents.reviewer_editorial import EditorialReviewerAgent
from app.agents.formatter import FormatterAgent

__all__ = [
    "BaseAgent",
    "ContextIntakeAgent",
    "IngestionAgent",
    "DiagramReconstructionAgent",
    "ConceptGraphAgent",
    "GapDetectionAgent",
    "DraftingAgent",
    "TechnicalReviewerAgent",
    "EditorialReviewerAgent",
    "FormatterAgent",
]

# Ordered pipeline for the orchestrator
PIPELINE_AGENTS = [
    ContextIntakeAgent,
    IngestionAgent,
    DiagramReconstructionAgent,
    ConceptGraphAgent,
    GapDetectionAgent,
    DraftingAgent,
    TechnicalReviewerAgent,
    EditorialReviewerAgent,
    FormatterAgent,
]
