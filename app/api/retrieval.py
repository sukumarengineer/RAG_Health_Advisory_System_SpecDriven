from functools import lru_cache
import logging
from flashrank import Ranker, RerankRequest
from openai import OpenAI
from opentelemetry import trace

logger = logging.getLogger("rag-retrieval")
tracer = trace.get_tracer("rag-platform")
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.redis_client import redis_client
from app.security.injection import scan_prompt_injection

MIN_SCORE = 0.72
RRF_K = 60


@lru_cache(maxsize=1)
def _get_reranker() -> Ranker:
    return Ranker(model_name=settings.reranker_model)


def get_embedding(text_input: str) -> list[float]:
    cached = redis_client.get_embedding(text_input)
    if cached is not None:
        return cached
    client = OpenAI(base_url=settings.litellm_base_url, api_key=settings.litellm_api_key)
    resp = client.embeddings.create(model=settings.embedding_model, input=text_input, encoding_format="float", dimensions=1536)
    vec = resp.data[0].embedding
    redis_client.set_embedding(text_input, vec)
    return vec


def hybrid_search(db: Session, query: str, top_k: int = 4, department: str | None = None) -> list[dict]:
    """Runs RRF hybrid search (pgvector + tsvector) with versioning pre-filters and FlashRank reranking."""
    q_vec = get_embedding(query)
    sql = text("""
        WITH vec AS (
            SELECT c.id, c.document_id, d.filename, c.page_number, c.content,
                   ROW_NUMBER() OVER (ORDER BY c.embedding <=> CAST(:q_vec AS vector)) AS r_vec
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.is_latest = true
              AND c.status = 'active'
              AND c.effective_date <= CURRENT_DATE
              AND (CAST(:department AS VARCHAR) IS NULL OR c.department = :department)
            ORDER BY c.embedding <=> CAST(:q_vec AS vector)
            LIMIT 20
        ),
        fts AS (
            SELECT c.id,
                   ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.search_vector, plainto_tsquery('english', :q)) DESC) AS r_fts
            FROM document_chunks c
            WHERE c.is_latest = true
              AND c.status = 'active'
              AND c.effective_date <= CURRENT_DATE
              AND (CAST(:department AS VARCHAR) IS NULL OR c.department = :department)
              AND c.search_vector @@ plainto_tsquery('english', :q)
            LIMIT 20
        )
        SELECT v.id, v.document_id, v.filename, v.page_number, v.content,
               (COALESCE(1.0 / (:k + v.r_vec), 0.0) + COALESCE(1.0 / (:k + f.r_fts), 0.0)) * 61.0 AS rrf_score
        FROM vec v
        LEFT JOIN fts f ON v.id = f.id
        ORDER BY rrf_score DESC
        LIMIT :top_k
    """)
    with tracer.start_as_current_span("retrieval.hybrid_search") as span:
        span.set_attribute("input.value", query)
        rows = db.execute(sql, {"q_vec": str(q_vec), "q": query, "k": RRF_K, "top_k": 10, "department": department}).mappings().all()
        candidates = [dict(r) for r in rows if float(r["rrf_score"]) >= MIN_SCORE]
        span.set_attribute("retrieval.candidates", len(candidates))
    if not candidates:
        logger.info("Hybrid search for %r: 0 candidates above %.2f", query[:60], MIN_SCORE)
        return []

    with tracer.start_as_current_span("retrieval.flashrank") as span:
        passages = [{"id": i, "text": c["content"], "meta": c} for i, c in enumerate(candidates)]
        reranked = _get_reranker().rerank(RerankRequest(query=query, passages=passages))[:top_k]
        span.set_attribute("retrieval.reranked_count", len(reranked))

    with tracer.start_as_current_span("security.chunk_guard") as span:
        valid_chunks = []
        for item in reranked:
            chunk = item["meta"]
            chunk["rerank_score"] = float(item["score"])
            is_safe, _ = scan_prompt_injection(chunk["content"])
            if not is_safe:
                continue  # Quarantine indirect prompt injection
            valid_chunks.append(chunk)
        span.set_attribute("security.valid_chunks", len(valid_chunks))
    logger.info("Hybrid search + FlashRank for %r: %d candidates -> %d valid chunks", query[:60], len(candidates), len(valid_chunks))
    return valid_chunks
