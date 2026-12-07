import hashlib
import json
import logging
import time
import urllib.parse

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("rag-worker")
from sqlalchemy import func
from app.api.retrieval import get_embedding
from app.core.aws import get_boto3_client
from app.core.config import settings
from app.core.redis_client import redis_client
from app.db.models import Document, DocumentChunk
from app.db.session import SessionLocal
from app.worker.chunker import chunk_pages, extract_pages


def process_s3_object(bucket: str, key: str) -> None:
    logger.info("Downloading s3://%s/%s", bucket, key)
    s3 = get_boto3_client("s3")
    obj = s3.get_object(Bucket=bucket, Key=key)
    etag = obj.get("ETag", "").strip('"')
    data = obj["Body"].read()
    content_hash = hashlib.sha256(data).hexdigest()
    raw_name = key.rsplit("/", 1)[-1]
    filename = raw_name.split("_", 1)[1] if "_" in raw_name else raw_name
    doc_id = hashlib.sha256(filename.encode()).hexdigest()[:32]

    pages = extract_pages(filename, data)
    chunks = chunk_pages(pages, model=settings.chat_model)
    logger.info("Extracted %d pages and %d chunks from %s", len(pages), len(chunks), filename)

    with SessionLocal() as db:
        existing = db.get(Document, doc_id)
        if existing and existing.content_hash == content_hash:
            logger.info("Idempotent skip for %s (sha256=%s)", filename, content_hash[:12])
            return  # Idempotent skip

        if existing:
            existing.s3_key = key
            existing.etag = etag
            existing.content_hash = content_hash
            old_chunks = {c.chunk_index: c for c in existing.chunks if c.is_latest}
        else:
            db.add(Document(id=doc_id, filename=filename, s3_key=key, etag=etag, content_hash=content_hash))
            old_chunks = {}

        skipped = updated = inserted = 0
        for idx, (page_num, text_chunk) in enumerate(chunks):
            old = old_chunks.pop(idx, None)
            if old and old.content == text_chunk and old.page_number == page_num:
                skipped += 1
                continue
            vec = get_embedding(text_chunk)
            new_version = (old.version + 1) if old else 1
            if old:
                old.is_latest = False
                old.status = "deprecated"
                updated += 1
            else:
                inserted += 1
            db.add(
                DocumentChunk(
                    id=f"{doc_id}_{idx}_v{new_version}",
                    document_id=doc_id,
                    chunk_index=idx,
                    page_number=page_num,
                    content=text_chunk,
                    version=new_version,
                    status="active",
                    is_latest=True,
                    embedding=vec,
                    search_vector=func.to_tsvector("english", text_chunk),
                )
            )

        deleted = len(old_chunks)
        for stale in old_chunks.values():
            stale.is_latest = False
            stale.status = "deprecated"
        db.commit()

    purged = redis_client.purge_llm_cache()
    logger.info(
        "Indexed %s (skipped=%d, updated=%d, inserted=%d, deleted=%d) and purged %d llm:cache entries",
        filename, skipped, updated, inserted, deleted, purged,
    )


def run_consumer() -> None:
    sqs = get_boto3_client("sqs")
    queue_url = sqs.get_queue_url(QueueName=settings.sqs_queue_name)["QueueUrl"]
    logger.info("Worker started, polling SQS queue: %s", queue_url)
    while True:
        resp = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=5, WaitTimeSeconds=20)
        for msg in resp.get("Messages", []):
            body = json.loads(msg["Body"])
            for rec in body.get("Records", []):
                bucket = rec["s3"]["bucket"]["name"]
                key = urllib.parse.unquote_plus(rec["s3"]["object"]["key"])
                process_s3_object(bucket, key)
            sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=msg["ReceiptHandle"])
        time.sleep(0.5)


if __name__ == "__main__":
    run_consumer()
