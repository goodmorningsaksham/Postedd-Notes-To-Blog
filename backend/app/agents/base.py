"""Base agent class for all pipeline agents."""

import abc
import logging
import time
from typing import Any

from app.services.llm.base import LLMProvider

logger = logging.getLogger(__name__)


class BaseAgent(abc.ABC):
    """Abstract base class for pipeline agents.

    Each agent has a name, an LLM provider, and a run() method that takes
    a context dict and returns a result dict.
    """

    name: str = "base_agent"

    # Content truncation safety constants — subclasses can override
    _MAX_INPUT_CHARS: int = 8000
    _MAX_CONTENT_CHARS: int = 8000

    def __init__(self, llm: LLMProvider):
        self.llm = llm
        self._logger = logging.getLogger(f"{__name__}.{self.name}")

    @abc.abstractmethod
    async def run(self, context: dict) -> dict:
        """Execute the agent's task given the pipeline context.

        Args:
            context: Dictionary containing all accumulated pipeline state.

        Returns:
            Dictionary with the agent's output to merge into context.
        """
        ...

    def _truncate(self, text: str, max_chars: int, label: str = "content") -> str:
        """Safely truncate text to max_chars, logging when truncation occurs.

        Args:
            text: The text to potentially truncate.
            max_chars: Maximum allowed characters.
            label: A descriptive label for log messages.

        Returns:
            The (possibly truncated) text.
        """
        if not text:
            return text
        if len(text) <= max_chars:
            return text
        self._logger.warning(
            "[%s] Truncating %s from %d to %d chars",
            self.name,
            label,
            len(text),
            max_chars,
        )
        return text[:max_chars]

    async def _call_llm(
        self,
        system: str,
        user: str,
        max_tokens: int = 1500,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> str:
        """Convenience wrapper that calls the LLM with logging and timing.

        Args:
            system: System prompt.
            user: User message.
            max_tokens: Maximum tokens to generate.
            temperature: Sampling temperature.

        Returns:
            The LLM's text response.
        """
        self._logger.info(
            "[%s] Calling LLM (max_tokens=%d, temp=%.2f, user_len=%d)",
            self.name,
            max_tokens,
            temperature,
            len(user),
        )

        start = time.perf_counter()
        try:
            result = await self.llm.generate(
                system_prompt=system,
                user_message=user,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            elapsed = time.perf_counter() - start
            self._logger.info(
                "[%s] LLM responded in %.2fs (%d chars)",
                self.name,
                elapsed,
                len(result),
            )
            return result
        except Exception:
            elapsed = time.perf_counter() - start
            self._logger.exception(
                "[%s] LLM call failed after %.2fs",
                self.name,
                elapsed,
            )
            raise

    async def _call_llm_structured(
        self,
        system: str,
        user: str,
        schema: dict,
        max_tokens: int = 1500,
    ) -> dict:
        """Convenience wrapper for structured LLM output.

        Args:
            system: System prompt.
            user: User message.
            schema: JSON schema for the expected response.
            max_tokens: Maximum tokens to generate.

        Returns:
            Parsed dict from the LLM's JSON response.
        """
        self._logger.info("[%s] Calling LLM (structured, max_tokens=%d)", self.name, max_tokens)

        start = time.perf_counter()
        try:
            result = await self.llm.generate_structured(
                system_prompt=system,
                user_message=user,
                schema=schema,
                max_tokens=max_tokens,
            )
            elapsed = time.perf_counter() - start
            self._logger.info(
                "[%s] Structured LLM responded in %.2fs (keys=%s)",
                self.name,
                elapsed,
                list(result.keys()),
            )
            return result
        except Exception:
            elapsed = time.perf_counter() - start
            self._logger.exception(
                "[%s] Structured LLM call failed after %.2fs",
                self.name,
                elapsed,
            )
            raise

    async def _safe_call_llm(
        self,
        system: str,
        user: str,
        fallback: str = "",
        max_tokens: int = 1500,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> str:
        """Call LLM with graceful degradation on failure.

        Returns the fallback string if the LLM call fails for any reason.
        """
        try:
            return await self._call_llm(
                system=system,
                user=user,
                max_tokens=max_tokens,
                temperature=temperature,
                **kwargs,
            )
        except Exception as exc:
            self._logger.error(
                "[%s] _safe_call_llm failed, returning fallback. Error: %s",
                self.name,
                exc,
            )
            return fallback

    async def _safe_call_llm_structured(
        self,
        system: str,
        user: str,
        schema: dict,
        fallback: dict | None = None,
        max_tokens: int = 1500,
    ) -> dict:
        """Call structured LLM with graceful degradation on failure.

        Returns the fallback dict (or an empty dict) if the call fails.
        """
        if fallback is None:
            fallback = {}
        try:
            return await self._call_llm_structured(
                system=system,
                user=user,
                schema=schema,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            self._logger.error(
                "[%s] _safe_call_llm_structured failed, returning fallback. Error: %s",
                self.name,
                exc,
            )
            return fallback
