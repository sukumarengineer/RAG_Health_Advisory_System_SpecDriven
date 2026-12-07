import hashlib
import json
import logging
import uuid

logger = logging.getLogger("rag-api")
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse
from openai import OpenAI
from opentelemetry import trace
from prometheus_client import generate_latest
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.api.retrieval import get_embedding, hybrid_search
from app.core.aws import get_boto3_client
from app.core.config import settings
from app.core.redis_client import redis_client
from app.core.telemetry import (
    CACHE_HITS_TOTAL,
    CACHE_MISSES_TOTAL,
    CHAT_REQUESTS_TOTAL,
    INJECTION_BLOCKED_TOTAL,
)
from app.db.models import Document, DocumentChunk, Feedback
from app.db.session import get_db
from app.security.injection import scan_prompt_injection
from app.security.pii import StreamRestitutor, redact_pii

router = APIRouter(prefix="/api")

ALLOWED_EXTS = {".pdf", ".md", ".txt"}
MAX_FILE_BYTES = 25 * 1024 * 1024
REFUSAL_MSG = "I couldn't find information about that in the provided documents."


class ChatRequest(BaseModel):
    session_id: str
    message: str
    history: list[dict[str, str]] = []
    department: str | None = None


class FeedbackRequest(BaseModel):
    session_id: str
    rating: int
    comment: str | None = None


class ChunkUpdateRequest(BaseModel):
    content: str
    page_number: int | None = None


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/metrics")
def metrics():
    return PlainTextResponse(generate_latest().decode("utf-8"), media_type="text/plain")


@router.post("/documents", status_code=202)
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    filename = file.filename or ""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Only .pdf, .md, .txt files are allowed.")
    data = await file.read()
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 25 MB limit.")

    content_hash = hashlib.sha256(data).hexdigest()
    existing = db.query(Document).filter(Document.content_hash == content_hash).first()
    if existing:
        logger.info("Duplicate upload skipped for %s (sha256=%s, doc_id=%s)", filename, content_hash[:12], existing.id)
        return {"status": "duplicate_skipped", "document_id": existing.id, "s3_key": existing.s3_key}

    s3_key = f"uploads/{uuid.uuid4()}_{filename}"
    s3 = get_boto3_client("s3")
    s3.put_object(Bucket=settings.s3_bucket_name, Key=s3_key, Body=data)
    logger.info("Uploaded %s (%d bytes, sha256=%s) to s3://%s/%s", filename, len(data), content_hash[:12], settings.s3_bucket_name, s3_key)
    return {"status": "accepted", "s3_key": s3_key}


@router.post("/feedback", status_code=201)
def submit_feedback(req: FeedbackRequest, db: Session = Depends(get_db)):
    fb = Feedback(session_id=req.session_id, rating=req.rating, comment=req.comment)
    db.add(fb)
    db.commit()
    return {"status": "recorded"}


@router.patch("/chunks/{chunk_id}")
def update_chunk(chunk_id: str, req: ChunkUpdateRequest, db: Session = Depends(get_db)):
    chunk = db.get(DocumentChunk, chunk_id)
    if not chunk:
        raise HTTPException(status_code=404, detail="Chunk not found.")
    chunk.content = req.content
    if req.page_number is not None:
        chunk.page_number = req.page_number
    chunk.embedding = get_embedding(req.content)
    chunk.search_vector = func.to_tsvector("english", req.content)
    db.commit()
    purged = redis_client.purge_llm_cache()
    logger.info("Updated chunk %s and purged %d llm:cache entries", chunk_id, purged)
    return {"status": "updated", "chunk_id": chunk_id}


@router.delete("/chunks/{chunk_id}")
def delete_chunk(chunk_id: str, db: Session = Depends(get_db)):
    chunk = db.get(DocumentChunk, chunk_id)
    if not chunk:
        raise HTTPException(status_code=404, detail="Chunk not found.")
    db.delete(chunk)
    db.commit()
    purged = redis_client.purge_llm_cache()
    logger.info("Deleted chunk %s and purged %d llm:cache entries", chunk_id, purged)
    return {"status": "deleted", "chunk_id": chunk_id}


@router.post("/chat")
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    with trace.get_tracer("rag-platform").start_as_current_span("security.ingress_scan") as span:
        # 1. Prompt Injection Shield (Ingress)
        is_safe, _ = scan_prompt_injection(req.message)
        if not is_safe:
            span.set_attribute("security.blocked", True)
            logger.warning("Blocked prompt injection for session %s", req.session_id)
            INJECTION_BLOCKED_TOTAL.labels(stage="ingress").inc()
            CHAT_REQUESTS_TOTAL.labels(status="blocked").inc()
            raise HTTPException(status_code=400, detail="Prompt injection detected.")

        # 2. PHI/PII Redaction (Ingress)
        existing_map = redis_client.get_pii_map(req.session_id)
        redacted_query, updated_map = redact_pii(req.message, existing_map)
        if updated_map:
            redis_client.set_pii_map(req.session_id, updated_map)
        span.set_attribute("security.pii_redacted", bool(updated_map))

    # 3. Hybrid Retrieval + Chunk Guard (using last 3 redacted turns)
    recent_turns = [t.get("content", "") for t in req.history[-3:]]
    search_query = " ".join(recent_turns + [redacted_query]).strip()
    chunks = hybrid_search(db, search_query, top_k=4, department=req.department)
    logger.info("Session %s: retrieved %d valid chunks", req.session_id, len(chunks))

    def event_stream():
        if not chunks:
            CHAT_REQUESTS_TOTAL.labels(status="refusal").inc()
            yield f"data: {json.dumps({'token': REFUSAL_MSG, 'done': True})}\n\n"
            return

        chunk_ids = [c["id"] for c in chunks]
        restitutor = StreamRestitutor(updated_map)

        # 4. PII-Safe Semantic Cache & LLM Call
        cached_resp = redis_client.get_llm_cache(redacted_query, chunk_ids)
        if cached_resp is not None:
            logger.info("Session %s: LLM cache HIT (skipped LiteLLM)", req.session_id)
            CACHE_HITS_TOTAL.inc()
            CHAT_REQUESTS_TOTAL.labels(status="cache_hit").inc()
            restored = restitutor.process_token(cached_resp) + restitutor.flush()
            yield f"data: {json.dumps({'token': restored, 'done': True})}\n\n"
            return

        CACHE_MISSES_TOTAL.inc()
        logger.info("Session %s: LLM cache MISS (calling LiteLLM)", req.session_id)
        context_str = "\n\n".join(
            f"[{c['filename']}, p. {c['page_number']}]\n{c['content']}" for c in chunks
        )
        system_prompt = f"{settings.system_prompt}\n\nContext:\n{context_str}"

        client = OpenAI(base_url=settings.litellm_base_url, api_key=settings.litellm_api_key)
        stream = client.chat.completions.create(
            model=settings.chat_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": redacted_query},
            ],
            stream=True,
        )

        full_redacted = []
        for chunk in stream:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                full_redacted.append(delta)
                # 5. PHI/PII Restitution (Egress)
                out = restitutor.process_token(delta)
                if out:
                    yield f"data: {json.dumps({'token': out, 'done': False})}\n\n"

        rem = restitutor.flush()
        if rem:
            yield f"data: {json.dumps({'token': rem, 'done': False})}\n\n"

        redis_client.set_llm_cache(redacted_query, chunk_ids, "".join(full_redacted))
        CHAT_REQUESTS_TOTAL.labels(status="ok").inc()
        yield f"data: {json.dumps({'token': '', 'done': True})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
