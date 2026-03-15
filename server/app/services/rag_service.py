"""RAG service: retrieve relevant knowledge for answering questions."""

from typing import Optional

from loguru import logger

from app.config import get_settings


class RAGService:
    """Retrieval-Augmented Generation pipeline."""

    def __init__(self, embedding_service=None, qdrant_client=None):
        self.settings = get_settings()
        self.embedding = embedding_service
        self.qdrant = qdrant_client

    async def retrieve(
        self,
        query: str,
        subject: Optional[str] = None,
        grade: Optional[int] = None,
        limit: int = 5,
    ) -> str:
        """
        Retrieve relevant knowledge chunks for a query.
        Returns formatted context string for prompt injection.

        Full implementation in Phase 3 (requires Qdrant + Embedding + Reranker).
        """
        if not self.qdrant or not self.embedding:
            logger.debug("RAG not initialized, returning empty context")
            return ""

        try:
            # 1. Embed query
            query_vector = await self.embedding.embed(query)

            # 2. Search Qdrant with metadata filters
            filters = {}
            if subject:
                filters["subject"] = subject
            if grade:
                filters["grade"] = grade

            results = await self.qdrant.search(
                collection_name=self.settings.qdrant_collection_knowledge,
                query_vector=query_vector,
                query_filter=filters,
                limit=20,
            )

            # 3. TODO: Rerank with Qwen-Reranker-4B (Phase 3)

            # 4. Format top results
            chunks = []
            for r in results[:limit]:
                source = r.payload.get("source", "未知")
                text = r.payload.get("text", "")
                chunks.append(f"[来源: {source}]\n{text}")

            return "\n\n".join(chunks)

        except Exception as e:
            logger.warning(f"RAG retrieval failed: {e}")
            return ""
