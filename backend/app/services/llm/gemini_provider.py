"""Google Gemini LLM provider implementation."""

import json
import logging

import google.generativeai as genai

from app.config import settings
from app.services.llm.base import LLMProvider

logger = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """LLM provider using Google Gemini API."""

    def __init__(self):
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is required for the Gemini provider")
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model_name = settings.GEMINI_MODEL
        self.model = genai.GenerativeModel(self.model_name)
        logger.info("[Gemini] Initialized with model: %s", self.model_name)

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        max_tokens: int = 1500,
        temperature: float = 0.7,
    ) -> str:
        """Generate text using Gemini."""
        logger.debug("[Gemini] generate called, max_tokens=%d, temp=%.2f", max_tokens, temperature)

        model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=system_prompt,
        )

        response = await model.generate_content_async(
            user_message,
            generation_config=genai.GenerationConfig(
                max_output_tokens=max_tokens,
                temperature=temperature,
            ),
        )

        text = response.text
        logger.debug("[Gemini] Generated %d chars", len(text))
        return text

    async def generate_with_vision(
        self,
        system_prompt: str,
        user_message: str,
        images: list[bytes],
        max_tokens: int = 2000,
    ) -> str:
        """Generate text with image inputs using Gemini's vision capability."""
        logger.debug("[Gemini] generate_with_vision called, %d images", len(images))

        model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=system_prompt,
        )

        # Build content parts: text + images
        parts = [user_message]
        for img_bytes in images:
            parts.append({
                "mime_type": "image/png",
                "data": img_bytes,
            })

        response = await model.generate_content_async(
            parts,
            generation_config=genai.GenerationConfig(
                max_output_tokens=max_tokens,
                temperature=0.4,
            ),
        )

        text = response.text
        logger.debug("[Gemini] Vision generated %d chars", len(text))
        return text

    async def generate_structured(
        self,
        system_prompt: str,
        user_message: str,
        schema: dict,
        max_tokens: int = 1500,
    ) -> dict:
        """Generate structured JSON output using Gemini."""
        logger.debug("[Gemini] generate_structured called")

        # Append schema instruction to system prompt
        structured_system = (
            f"{system_prompt}\n\n"
            f"You MUST respond with valid JSON conforming to this schema:\n"
            f"{json.dumps(schema, indent=2)}\n\n"
            f"Return ONLY the JSON object, no markdown fences or extra text."
        )

        model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=structured_system,
        )

        response = await model.generate_content_async(
            user_message,
            generation_config=genai.GenerationConfig(
                max_output_tokens=max_tokens,
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )

        text = response.text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3].strip()

        result = json.loads(text)
        logger.debug("[Gemini] Structured output keys: %s", list(result.keys()))
        return result
