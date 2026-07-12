"""Predetermined LLM responses for each agent type.

These responses simulate realistic LLM output for deterministic testing.
Each agent type has a corresponding response dict that matches the schema
expected by that agent's _call_llm_structured or _call_llm method.
"""

# ─────────────────────────────────────────────────────────────────────────────
# ContextIntakeAgent response
# ─────────────────────────────────────────────────────────────────────────────
CONTEXT_INTAKE_RESPONSE = {
    "validated_brief": {
        "tone": "technical",
        "audience": "Senior software engineers",
        "exclusions": [],
        "thesis": "Microservices architecture improves scalability",
        "thesis_expanded": (
            "This blog post will demonstrate how microservices architecture "
            "enables horizontal scaling and independent deployment of services, "
            "leading to improved system reliability and team autonomy."
        ),
        "target_length": {"min_words": 1500, "max_words": 2500},
        "title_preference": "Building Scalable Systems with Microservices",
        "keywords": ["microservices", "scalability", "docker", "kubernetes"],
    },
    "inferred_defaults": [
        {
            "field": "target_length",
            "original_value": "medium",
            "inferred_value": "1500-2500 words",
            "reason": "Technical audience typically expects detailed content",
        }
    ],
    "contradictions": [],
    "content_domain": "software engineering",
    "audience_segment": "backend developers",
    "complexity_score": 4,
    "source_document_type": "technical_report",
}

# ─────────────────────────────────────────────────────────────────────────────
# IngestionAgent response (for LLM-based fallback parsing)
# ─────────────────────────────────────────────────────────────────────────────
INGESTION_RESPONSE = {
    "content_blocks": [
        {
            "index": 0,
            "type": "heading",
            "content": "Introduction to Microservices",
            "metadata": {"level": 1},
        },
        {
            "index": 1,
            "type": "text",
            "content": (
                "Microservices architecture is a design approach that structures "
                "an application as a collection of loosely coupled services."
            ),
            "metadata": {},
        },
        {
            "index": 2,
            "type": "code",
            "content": "docker-compose up -d --build",
            "metadata": {"language": "bash"},
        },
        {
            "index": 3,
            "type": "heading",
            "content": "Scaling Strategies",
            "metadata": {"level": 2},
        },
        {
            "index": 4,
            "type": "text",
            "content": (
                "Horizontal scaling allows individual services to be scaled "
                "independently based on their specific load requirements."
            ),
            "metadata": {},
        },
        {
            "index": 5,
            "type": "list",
            "content": "- Container orchestration\n- Load balancing\n- Service mesh",
            "metadata": {"ordered": False, "item_count": 3},
        },
    ]
}

# ─────────────────────────────────────────────────────────────────────────────
# DiagramReconstructionAgent response
# ─────────────────────────────────────────────────────────────────────────────
DIAGRAM_RECONSTRUCTION_RESPONSE = {
    "diagrams": [
        {
            "id": "diagram_1",
            "mermaid_code": (
                "flowchart TD\n"
                "    A[Client] --> B[API Gateway]\n"
                "    B --> C[Auth Service]\n"
                "    B --> D[User Service]\n"
                "    B --> E[Order Service]\n"
                "    D --> F[(User DB)]\n"
                "    E --> G[(Order DB)]"
            ),
            "caption": "Microservices architecture with API gateway pattern",
            "diagram_type": "flowchart",
            "original_description": "System architecture overview",
            "confidence": "high",
        }
    ]
}

# ─────────────────────────────────────────────────────────────────────────────
# ConceptGraphAgent response
# ─────────────────────────────────────────────────────────────────────────────
CONCEPT_GRAPH_RESPONSE = {
    "sections": [
        {
            "id": "sec_intro",
            "title": "Why Microservices?",
            "subtopics": [
                "monolith pain points",
                "when to migrate",
            ],
            "key_concepts": [
                {
                    "term": "microservices",
                    "needs_definition": True,
                    "source_block_indices": [0, 1],
                },
            ],
            "order": 1,
            "estimated_words": 400,
            "diagram_ids": [],
            "priority": "essential",
        },
        {
            "id": "sec_architecture",
            "title": "Designing the Architecture",
            "subtopics": [
                "service boundaries",
                "API gateway pattern",
                "data ownership",
            ],
            "key_concepts": [
                {
                    "term": "API gateway",
                    "needs_definition": True,
                    "source_block_indices": [3, 4],
                },
            ],
            "order": 2,
            "estimated_words": 600,
            "diagram_ids": ["diagram_1"],
            "priority": "essential",
        },
        {
            "id": "sec_scaling",
            "title": "Scaling in Practice",
            "subtopics": [
                "horizontal scaling",
                "container orchestration",
            ],
            "key_concepts": [
                {
                    "term": "horizontal scaling",
                    "needs_definition": False,
                    "source_block_indices": [4, 5],
                },
            ],
            "order": 3,
            "estimated_words": 500,
            "diagram_ids": [],
            "priority": "recommended",
        },
    ],
    "relationships": [
        {
            "from_section": "sec_intro",
            "to_section": "sec_architecture",
            "type": "prerequisite",
        },
        {
            "from_section": "sec_architecture",
            "to_section": "sec_scaling",
            "type": "builds_upon",
        },
    ],
    "narrative_strategy": (
        "Start with the problem (monolith limitations), introduce the solution "
        "(microservices architecture), then demonstrate practical implementation."
    ),
    "recommended_title": "Building Scalable Systems with Microservices",
    "split_recommendation": {
        "should_split": False,
        "reason": "Content fits within target length as a single post.",
        "suggested_parts": [],
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# GapDetectionAgent response
# ─────────────────────────────────────────────────────────────────────────────
GAP_DETECTION_RESPONSE = {
    "gaps": [
        {
            "location": "sec_architecture",
            "gap_type": "missing_example",
            "description": "No concrete example of service boundary definition",
            "severity": "major",
            "suggestion": "Add an example showing how to identify service boundaries",
            "filled_content": None,
            "needs_human_review": True,
            "affected_concepts": ["service boundaries"],
        },
        {
            "location": "sec_scaling",
            "gap_type": "assumed_context",
            "description": "Docker knowledge assumed but not explained",
            "severity": "minor",
            "suggestion": "Add a brief note that readers should be familiar with Docker",
            "filled_content": (
                "This section assumes familiarity with Docker containers. "
                "If you are new to Docker, refer to the official getting started guide."
            ),
            "needs_human_review": False,
            "affected_concepts": ["Docker", "containers"],
        },
    ],
    "overall_readiness": 0.78,
    "summary": (
        "The source material is largely complete. One major gap exists around "
        "concrete service boundary examples, and minor assumed context around Docker."
    ),
}

# ─────────────────────────────────────────────────────────────────────────────
# DraftingAgent response
# ─────────────────────────────────────────────────────────────────────────────
DRAFTING_RESPONSE = {
    "draft_sections": [
        {
            "heading": "Why Microservices?",
            "content": (
                "Modern applications face increasing demands for scalability and "
                "rapid deployment. **Microservices architecture** addresses these "
                "challenges by decomposing monolithic applications into independently "
                "deployable services.\n\n"
                "Each service owns its data and communicates through well-defined APIs, "
                "enabling teams to develop, test, and deploy independently."
            ),
            "diagrams_embedded": [],
            "word_count": 45,
            "review_flags": [],
        },
        {
            "heading": "Designing the Architecture",
            "content": (
                "The foundation of a microservices system is the **API gateway pattern**. "
                "The gateway serves as the single entry point for all client requests, "
                "routing them to appropriate services.\n\n"
                "```mermaid\nflowchart TD\n    A[Client] --> B[API Gateway]\n"
                "    B --> C[Auth Service]\n    B --> D[User Service]\n```"
            ),
            "diagrams_embedded": ["diagram_1"],
            "word_count": 55,
            "review_flags": [],
        },
        {
            "heading": "Scaling in Practice",
            "content": (
                "Horizontal scaling allows individual services to handle increased "
                "load by adding more instances. Container orchestration tools like "
                "Kubernetes automate this process.\n\n"
                "```bash\nkubectl scale deployment user-service --replicas=5\n```"
            ),
            "diagrams_embedded": [],
            "word_count": 35,
            "review_flags": [],
        },
    ],
    "total_word_count": 135,
    "title": "Building Scalable Systems with Microservices",
}

# ─────────────────────────────────────────────────────────────────────────────
# TechnicalReviewerAgent response — APPROVED
# ─────────────────────────────────────────────────────────────────────────────
TECHNICAL_REVIEW_APPROVED_RESPONSE = {
    "verdict": "APPROVED",
    "issues": [
        {
            "section": "Scaling in Practice",
            "issue_type": "missing_caveat",
            "description": "No mention of resource limits when scaling",
            "problematic_text": "adding more instances",
            "source_reference": "Source mentions resource constraints",
            "severity": "minor",
            "suggestion": "Add a note about setting resource limits",
        }
    ],
    "confidence_score": 0.92,
    "summary": (
        "The draft is technically accurate. All claims are traceable to the source. "
        "One minor issue regarding resource limits documentation."
    ),
    "strengths": [
        "Accurate description of API gateway pattern",
        "Code examples are syntactically correct",
    ],
}

# ─────────────────────────────────────────────────────────────────────────────
# TechnicalReviewerAgent response — NEEDS_REVISION
# ─────────────────────────────────────────────────────────────────────────────
TECHNICAL_REVIEW_NEEDS_REVISION_RESPONSE = {
    "verdict": "NEEDS_REVISION",
    "issues": [
        {
            "section": "Designing the Architecture",
            "issue_type": "factual_error",
            "description": "Incorrect claim about service discovery",
            "problematic_text": "services discover each other via DNS",
            "source_reference": "Source describes a service registry pattern",
            "severity": "major",
            "suggestion": "Replace DNS reference with service registry explanation",
        },
    ],
    "confidence_score": 0.65,
    "summary": "Major factual issue in the architecture section needs correction.",
    "strengths": ["Good code examples"],
}

# ─────────────────────────────────────────────────────────────────────────────
# EditorialReviewerAgent response — APPROVED
# ─────────────────────────────────────────────────────────────────────────────
EDITORIAL_REVIEW_APPROVED_RESPONSE = {
    "verdict": "APPROVED",
    "issues": [
        {
            "section": "Why Microservices?",
            "type": "grammar",
            "description": "Minor passive voice usage",
            "problematic_text": "are faced",
            "severity": "minor",
            "suggestion": "Use active voice: 'Applications face'",
        }
    ],
    "brief_compliance": {
        "tone_match": True,
        "audience_appropriate": True,
        "length_within_range": True,
        "exclusions_respected": True,
        "thesis_addressed": True,
        "keywords_incorporated": True,
    },
    "engagement_score": 0.85,
    "summary": (
        "Well-written post that matches the technical tone and audience. "
        "Minor grammar issues only."
    ),
    "strengths": [
        "Clear technical explanations",
        "Good use of code examples",
        "Logical flow between sections",
    ],
}

# ─────────────────────────────────────────────────────────────────────────────
# EditorialReviewerAgent response — NEEDS_REVISION
# ─────────────────────────────────────────────────────────────────────────────
EDITORIAL_REVIEW_NEEDS_REVISION_RESPONSE = {
    "verdict": "NEEDS_REVISION",
    "issues": [
        {
            "section": "Why Microservices?",
            "type": "tone_mismatch",
            "description": "Opening is too casual for technical audience",
            "problematic_text": "Hey everyone, let's talk about microservices!",
            "severity": "major",
            "suggestion": "Replace with professional technical opening",
        },
        {
            "section": "Scaling in Practice",
            "type": "flow_break",
            "description": "Abrupt transition from architecture to scaling",
            "problematic_text": "Now let's talk about scaling.",
            "severity": "major",
            "suggestion": "Add bridging sentence connecting architecture decisions to scaling needs",
        },
        {
            "section": "Overall",
            "type": "brief_deviation",
            "description": "Post is too short for target length",
            "problematic_text": "",
            "severity": "critical",
            "suggestion": "Expand each section to meet the 1500-2500 word target",
        },
    ],
    "brief_compliance": {
        "tone_match": False,
        "audience_appropriate": True,
        "length_within_range": False,
        "exclusions_respected": True,
        "thesis_addressed": True,
        "keywords_incorporated": False,
    },
    "engagement_score": 0.45,
    "summary": "Draft needs significant editorial revision for tone, flow, and length.",
    "strengths": ["Clear structure"],
}

# ─────────────────────────────────────────────────────────────────────────────
# FormatterAgent response
# ─────────────────────────────────────────────────────────────────────────────
FORMATTER_RESPONSE = {
    "final_markdown": (
        "---\n"
        "title: Building Scalable Systems with Microservices\n"
        "author: Postedd\n"
        "date: 2026-07-12\n"
        "tags: [microservices, scalability, docker, kubernetes]\n"
        "---\n\n"
        "# Building Scalable Systems with Microservices\n\n"
        "## Why Microservices?\n\n"
        "Modern applications face increasing demands for scalability.\n\n"
        "## Designing the Architecture\n\n"
        "The API gateway pattern provides a single entry point.\n\n"
        "```mermaid\nflowchart TD\n    A[Client] --> B[API Gateway]\n```\n\n"
        "*Figure 1: Microservices architecture overview*\n\n"
        "## Scaling in Practice\n\n"
        "Horizontal scaling with Kubernetes.\n\n"
        "```bash\nkubectl scale deployment user-service --replicas=5\n```\n"
    ),
    "final_html": (
        '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
        "<title>Building Scalable Systems with Microservices</title></head>"
        "<body><h1>Building Scalable Systems with Microservices</h1>"
        "<p>Modern applications face increasing demands.</p></body></html>"
    ),
    "metadata": {
        "title": "Building Scalable Systems with Microservices",
        "author": "Postedd",
        "date": "2026-07-12",
        "tags": ["microservices", "scalability", "docker", "kubernetes"],
        "description": "A guide to building scalable systems with microservices architecture",
        "reading_time": "5 min read",
    },
    "review_flags_summary": [],
    "reading_time_minutes": 5,
    "word_count": 1800,
    "table_of_contents": [
        {"level": 2, "title": "Why Microservices?", "anchor": "#why-microservices"},
        {"level": 2, "title": "Designing the Architecture", "anchor": "#designing-the-architecture"},
        {"level": 2, "title": "Scaling in Practice", "anchor": "#scaling-in-practice"},
    ],
}
