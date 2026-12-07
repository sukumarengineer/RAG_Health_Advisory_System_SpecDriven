# RAG Debugging Guide

## 1. PostgreSQL (`pgvector` + `tsvector`)
Connect via Database Client (`localhost:5433`, DB: `insights_engine`, `postgres` / `postgres`):

```sql
-- List uploaded documents and chunk counts
SELECT d.filename, d.s3_key, d.created_at, COUNT(c.id) AS chunk_count
FROM documents d
LEFT JOIN document_chunks c ON c.document_id = d.id
GROUP BY d.id
ORDER BY d.created_at DESC;

-- Preview chunks for uploaded documents
SELECT d.filename, c.chunk_index, c.page_number, LEFT(c.content, 120) AS preview
FROM document_chunks c
JOIN documents d ON d.id = c.document_id
ORDER BY d.created_at DESC, c.chunk_index ASC;

-- Reset all documents & chunks (for clean re-ingestion)
TRUNCATE documents CASCADE;
```

## 2. Redis (`pii:vault:*`, `llm:cache:*`, `emb:cache:*`)
```powershell
# List all keys by namespace
docker exec central-redis redis-cli KEYS "pii:vault:*"
docker exec central-redis redis-cli KEYS "llm:cache:*"
docker exec central-redis redis-cli KEYS "emb:cache:*"

# Flush all cached responses/embeddings
docker exec central-redis redis-cli FLUSHDB
```

## 3. LocalStack (S3 & SQS)
```powershell
# List uploaded files in S3
docker exec central-localstack awslocal s3 ls s3://rag-raw-documents/uploads/

# Delete all uploaded files in S3 (or a single file)
docker exec central-localstack awslocal s3 rm s3://rag-raw-documents/uploads/ --recursive
docker exec central-localstack awslocal s3 rm s3://rag-raw-documents/uploads/<filename>

# Check SQS queue & DLQ message counts
docker exec central-localstack awslocal sqs get-queue-attributes --queue-url http://localhost:4566/000000000000/rag-ingestion-queue --attribute-names ApproximateNumberOfMessages
docker exec central-localstack awslocal sqs get-queue-attributes --queue-url http://localhost:4566/000000000000/rag-ingestion-dlq --attribute-names ApproximateNumberOfMessages
```

## 4. Kubernetes (`k3d`) & KEDA
```powershell
# Stream API and Worker logs
kubectl logs -f -l app=rag-api -n rag-platform
kubectl logs -f -l app=rag-worker -n rag-platform

# Watch KEDA scale-from-zero (0 -> 1+)
kubectl get pods -n rag-platform -w
kubectl get scaledobject,hpa -n rag-platform
```

## 5. Observability
- **Arize Phoenix (`http://localhost:6006`)**: Inspect OTel traces for LLM calls, embeddings, and retrieval latency.
- **Grafana (`http://localhost:3001`, `admin`/`Admin@123`)**: View Prometheus metrics (`rag_chat_requests_total`, `rag_injection_blocked_total`, `rag_cache_hits_total`).
- **Prometheus (`http://localhost:9090`)**: Query raw metrics scraped from `/api/metrics`.

## 6. Clean Reset (Python One-Liners without `aws`/`psql` CLI)
```powershell
# 1. Delete all uploaded PDFs from LocalStack S3
python -c "import boto3; s3 = boto3.resource('s3', endpoint_url='http://localhost:4566', aws_access_key_id='test', aws_secret_access_key='test', region_name='us-east-1'); s3.Bucket('rag-raw-documents').objects.all().delete()"

# 2. Truncate documents & chunks in PostgreSQL
python -c "from sqlalchemy import create_engine, text; create_engine('postgresql://postgres:postgres@localhost:5433/insights_engine', isolation_level='AUTOCOMMIT').connect().execute(text('TRUNCATE TABLE document_chunks, documents CASCADE;'))"

# 3. Flush Redis cache
python -c "import redis; redis.from_url('redis://localhost:6379').flushdb()"
```
