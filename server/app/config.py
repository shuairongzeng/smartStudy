from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "SmartStudy"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8080

    # LLM (vLLM)
    llm_base_url: str = "http://localhost:8000/v1"
    llm_model: str = "Qwen3.5-35B-A3B"
    llm_max_tokens: int = 1024
    llm_temperature_tutor: float = 0.3
    llm_temperature_companion: float = 0.7
    llm_temperature_qa: float = 0.1

    # STT (FunASR)
    stt_url: str = "http://localhost:8001"

    # TTS
    tts_provider: str = "edge-tts"  # "edge-tts" or "cosyvoice"
    tts_url: str = "http://localhost:9000"
    tts_voice: str = "zh-CN-XiaoxiaoNeural"  # edge-tts default voice

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_knowledge: str = "knowledge_base"
    qdrant_collection_memories: str = "child_memories"

    # Database
    database_url: str = "postgresql+asyncpg://smartstudy:password@localhost:5432/smartstudy"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # Embedding & Reranker
    embedding_model_path: str = "Qwen/Qwen3-Embedding-8B"
    reranker_model_path: str = "Qwen/Qwen3-Reranker-4B"

    # Memory
    memory_max_working_turns: int = 10
    memory_session_summary_max_tokens: int = 500
    memory_decay_interval_days: int = 30
    memory_decay_factor: float = 0.95
    memory_archive_threshold: float = 0.1

    # Safety
    max_response_length: int = 500
    daily_usage_limit_minutes: int = 60

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
