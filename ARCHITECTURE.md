# RAG Platform Architecture & Features

```text
+-------------------------------------------------------------------------+
| PRESENTATION LAYER                                                      |
|   React + Vite Frontend (:5173)                                         |
+------------------------------------+------------------------------------+
                                     | POST /api/chat (SSE), /api/documents
                                     v
+-------------------------------------------------------------------------+
| APPLICATION LAYER (k3d locally / Amazon EKS in prod)                    |
|   FastAPI rag-api (:8000) + HPA (2->10)                                 |
|   rag-worker + KEDA ScaledObject (0->10 on SQS)                         |
+------+---------------+-------------------+------------------+-----------+
       |               |                   |                  |
       v               v                   v                  v
+-------------------------------------------------------------------------+
| CENTRALIZED SERVICES LAYER (Docker locally / Managed on AWS)            |
|   LLM Guard (:8090)   |  LiteLLM (:4000) |  Arize Phoenix (:6006/:4317) |
|   (Injection + PII)   |  (Fallbacks)     |  Prometheus/Grafana (:3001)  |
+------+---------------+-------------------+------------------------------+
       |               |
       v               v
+-------------------------------------------------------------------------+
| DATA & AWS LAYER                                                        |
|   S3 (ETag) ---> SQS (+ DLQ) ---> PostgreSQL 16 + pgvector + tsvector   |
|   Redis (:6379): pii:vault:{id} | llm:cache:* | emb:cache:{sha256}      |
+-------------------------------------------------------------------------+
```

## 1. Hybrid RAG (Semantic + Keyword + RRF)
- **Vector Search**: Semantic similarity search over document embeddings stored in `pgvector` (with Redis caching).
- **Keyword Search**: Full-text keyword search using PostgreSQL `tsvector`.
- **Reciprocal Rank Fusion (RRF)**: Combines top vector and keyword candidates into a single ranked list.

## 2. Reranker (FlashRank)
- **Model**: Lightweight CPU-based cross-encoder reranker (no GPU/PyTorch overhead).
- **Flow**: Reranks top hybrid search candidates down to the most relevant chunks before security scanning.

## 3. Document Versioning & S3 ETag Tracking
- **Deduplication**: Skips duplicate file uploads using content hashing.
- **S3 ETag**: Tracks S3-assigned `ETag` values on uploaded documents.
- **Incremental Chunk Diffing**: Re-uploading a modified file skips unchanged chunks, soft-deletes obsolete chunks, and upserts only modified chunks with an incremented version.

## 4. Metadata Pre-Filtering & Conflict Resolution
- Document chunks carry version, effective date, status, latest flag, and optional department metadata.
- Retrieval enforces active, latest, and effective-dated records (plus department routing when provided).

## 5. Security & Observability
- **Centralized LLM Guard**: Scans incoming prompts and retrieved chunks for prompt injection, and redacts PII using a temporary Redis vault.
- **Stateful SSE Restitution**: Buffers streamed tokens to restore redacted PII before sending responses to the client.
- **Telemetry**: OpenTelemetry tracing to Arize Phoenix, plus Prometheus metrics and Grafana dashboards.
