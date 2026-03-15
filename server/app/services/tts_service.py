import io
import tempfile
from pathlib import Path
from typing import Optional

import httpx

from app.config import get_settings


class TTSService:
    """Text-to-Speech service supporting edge-tts (dev) and CosyVoice (prod)."""

    def __init__(self):
        settings = get_settings()
        self.provider = settings.tts_provider
        self.cosyvoice_url = settings.tts_url
        self.edge_voice = settings.tts_voice

    async def synthesize(self, text: str, voice: Optional[str] = None) -> bytes:
        """Synthesize text to audio bytes (WAV/MP3)."""
        if self.provider == "cosyvoice":
            return await self._cosyvoice_tts(text, voice)
        else:
            return await self._edge_tts(text, voice)

    async def _edge_tts(self, text: str, voice: Optional[str] = None) -> bytes:
        """Use Microsoft edge-tts (free, cloud-based)."""
        import edge_tts

        voice = voice or self.edge_voice
        communicate = edge_tts.Communicate(text, voice)

        buffer = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                buffer.write(chunk["data"])
        return buffer.getvalue()

    async def _cosyvoice_tts(self, text: str, voice: Optional[str] = None) -> bytes:
        """Call self-hosted CosyVoice server."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.cosyvoice_url}/tts",
                json={"text": text, "speaker": voice or "default"},
            )
            response.raise_for_status()
            return response.content

    async def synthesize_streaming(self, text: str, voice: Optional[str] = None):
        """Stream audio chunks (for CosyVoice streaming mode)."""
        if self.provider == "cosyvoice":
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    f"{self.cosyvoice_url}/tts/stream",
                    json={"text": text, "speaker": voice or "default"},
                ) as response:
                    async for chunk in response.aiter_bytes(4096):
                        yield chunk
        else:
            # edge-tts doesn't support true streaming, return full audio
            audio = await self._edge_tts(text, voice)
            yield audio
