"""Anthropic Claude LLM provider implementation."""

import base64
import json
import logging

import anthropic

from app.config import settings
from app.services.llm.base import LLMProvider

logger = logging.getLogger(__name__)


class AnthropicProvider(LLMProvider):
    """LLM provider using Anthropic Claude API."""

    def __init__(self):
        if not settings.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is required for the Anthropic provider")
        self.client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model_name = settings.ANTHROPIC_MODEL
        logger.info("[Anthropic] Initialized with model: %s", self.model_name)

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        max_tokens: int = 1500,
        temperature: float = 0.7,
    ) -> str:
        """Generate text using Claude."""
        logger.debug("[Anthropic] generate called, max_tokens=%d, temp=%.2f", max_tokens, temperature)

        response = await self.client.messages.create(
            model=self.model_name,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_message},
            ],
        )

        text = response.content[0].text
        logger.debug("[Anthropic] Generated %d chars", len(text))
        return text

    async def generate_with_vision(
        self,
        system_prompt: str,
        user_message: str,
        images: list[bytes],
        max_tokens: int = 2000,
    ) -> str:
        """Generate text with image inputs using Claude's vision capability."""
        logger.debug("[Anthropic] generate_with_vision called, %d images", len(images))

        # Build content blocks: text + images
        content = []
        for img_bytes in images:
            b64_data = base64.standard_b64encode(img_bytes).decode("utf-8")
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": b64_data,
                },
            })
        content.append({"type": "text", "text": user_message})

        response = await self.client.messages.create(
            model=self.model_name,
            max_tokens=max_tokens,
            temperature=0.4,
            system=system_prompt,
            messages=[
                {"role": "user", "content": content},
            ],
        )

        text = response.content[0].text
        logger.debug("[Anthropic] Vision generated %d chars", len(text))
        return text

    async def generate_structured(
        self,
        system_prompt: str,
        user_message: str,
        schema: dict,
        max_tokens: int = 1500,
    ) -> dict:
        """Generate structured JSON output using Claude."""
        logger.debug("[Anthropic] generate_structured called")

        structured_system = (
            f"{system_prompt}\n\n"
            f"You MUST respond with valid JSON conforming to this schema:\n"
            f"{json.dumps(schema, indent=2)}\n\n"
            f"Return ONLY the JSON object, no markdown fences or extra text."
        )

        response = await self.client.messages.create(
            model=self.model_name,
            max_tokens=max_tokens,
            temperature=0.3,
            system=structured_system,
            messages=[
                {"role": "user", "content": user_message},
            ],
        )

        text = response.content[0].text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3].strip()

        result = json.loads(text)
        logger.debug("[Anthropic] Structured output keys: %s", list(result.keys()))
        return result
