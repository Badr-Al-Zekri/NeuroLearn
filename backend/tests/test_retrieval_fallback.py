import asyncio

from app.core.config import get_settings
from app.models.schemas import RetrievalRequest
from app.services import retriever
from app.services.embedding_service import embedding_service


def _retrieve(monkeypatch, provider, chunks):
    async def embed_query(query):
        return [1.0]

    class Store:
        async def search(self, **kwargs):
            return chunks

    monkeypatch.setattr(embedding_service, "embed_query", embed_query)
    monkeypatch.setattr(retriever, "get_vector_store", lambda: Store())
    monkeypatch.setattr(get_settings(), "embedding_provider", provider)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key" if provider == "gemini" else None)
    request = RetrievalRequest(query="unrelated question", top_k=3)
    return asyncio.run(retriever.retriever_service.retrieve(document_id="d", request=request)).chunks


def _low_score_chunk():
    from app.models.schemas import KnowledgeChunkMetadata, RetrievedChunk

    metadata = KnowledgeChunkMetadata.model_construct(document_id="d", chunk_index=0)
    return RetrievedChunk.model_construct(chunk_id="c", text="something else", score=0.01, metadata=metadata)


def test_real_embeddings_drop_below_threshold_chunks(monkeypatch):
    assert _retrieve(monkeypatch, "gemini", [_low_score_chunk()]) == []


def test_mock_embeddings_keep_demo_fallback(monkeypatch):
    assert len(_retrieve(monkeypatch, "mock", [_low_score_chunk()])) == 1


def test_chat_without_matching_chunks_does_not_call_the_model(monkeypatch):
    from app.models.schemas import RetrievalResponse
    from app.services import rag_service as rag

    async def no_chunks(**kwargs):
        return RetrievalResponse(query="q", chunks=[])

    async def fail(**kwargs):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(rag.rag_service, "retrieve", no_chunks)
    monkeypatch.setattr(rag.document_store, "get", lambda document_id: object())
    monkeypatch.setattr(rag.ai_orchestrator, "generate_grounded_chat", fail)

    response = asyncio.run(rag.rag_service.grounded_chat(document_id="d", history=[], message="q"))

    assert response.answer == rag.NO_MATCH_ANSWER
    assert response.source_chunks == []
