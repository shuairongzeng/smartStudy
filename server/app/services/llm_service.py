from typing import AsyncGenerator, Optional

from openai import AsyncOpenAI

from app.config import get_settings


class LLMService:
    """Call Qwen3.5 via vLLM OpenAI-compatible API."""

    def __init__(self):
        settings = get_settings()
        self.client = AsyncOpenAI(
            base_url=settings.llm_base_url,
            api_key="not-needed",  # vLLM doesn't require a real key
        )
        self.model = settings.llm_model
        self.max_tokens = settings.llm_max_tokens

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.5,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Non-streaming chat completion."""
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or self.max_tokens,
        )
        return response.choices[0].message.content or ""

    async def chat_stream(
        self,
        messages: list[dict],
        temperature: float = 0.5,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion, yields text chunks."""
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or self.max_tokens,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                yield delta.content

    async def extract_json(
        self,
        prompt: str,
        system: str = "You are a helpful assistant that outputs valid JSON.",
    ) -> str:
        """Call LLM expecting JSON output (for memory extraction, etc.)."""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]
        return await self.chat(messages, temperature=0.1)
