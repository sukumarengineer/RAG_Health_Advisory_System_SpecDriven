# Production-Grade RAG Chatbot

A cloud-parity Retrieval-Augmented Generation (RAG) backend running locally on **k3d + [centralized-services](file:///C:/Users/Sukumar/OneDrive/Documents/ai-projects/centralized-services)** (LocalStack, PostgreSQL 16 + pgvector, Redis, LiteLLM, Prometheus/Grafana, Arize Phoenix) and deploying to **Amazon EKS** with zero application code changes.

## Prerequisites
- Docker Desktop + `k3d`, `kubectl`, `helm`, `awscli` (or `awslocal`)
- Running `centralized-services` stack (`.\manage.ps1 -Target docker -Action up`)

## Quick Start (Local via k3d)
```bash
# 1. Start centralized-services (Docker)
docker compose -f C:\Users\Sukumar\OneDrive\Documents\ai-projects\centralized-services\docker-compose.yml up -d

# 2. Deploy RAG platform into k3d
cp .env.example .env
bash infra/local-setup.sh
kubectl get pods -n rag-platform
```

## Service URLs & Ports

### `health-advisory-specdriven` (k3d)
| Service | URL / Endpoint |
| :--- | :--- |
| **RAG API (`rag-api`)** | `http://localhost:8000` (`/api/health`, `/docs`) |
| **RAG Frontend (`rag-frontend`)** | `http://localhost:5173` |

### `centralized-services` (Docker)
| Service | URL / Endpoint |
| :--- | :--- |
| **LiteLLM Proxy / Admin UI** | `http://localhost:4000` / `http://localhost:4000/ui` (`admin` / `sk-master-proxy-key-1234`) |
| **LLM Guard (Injection + PII)** | `http://localhost:8090` (`/scan/injection`, `/scan/pii`) |
| **LocalStack (S3 / SQS / SM)** | `http://localhost:4566` |
| **PostgreSQL 16 (`pgvector`)** | `localhost:5433` (DB: `insights_engine`, `postgres` / `postgres`) |
| **Redis** | `localhost:6379` |
| **Redis Commander** | `http://localhost:8081` |
| **Arize Phoenix (UI / OTLP)** | `http://localhost:6006` / `localhost:4317` |
| **Prometheus / Grafana** | `http://localhost:9090` / `http://localhost:3001` (`admin`/`Admin@123`) |

<details>
<summary>Optional: Run without k3d (direct Python)</summary>

```powershell
.\.venv\Scripts\Activate.ps1
k3d cluster stop rag-local
$env:PYTHONPATH="."; python localstack/init_aws.py
alembic upgrade head
uvicorn app.api.main:app --reload --port 8001
# In a separate terminal:
python -m app.worker.consumer
# Frontend dev server:
cd frontend && npm install && npm run dev
```
</details>

## Viewing Logs (k3d & Docker)
```powershell
# k3d: rag-api logs
kubectl logs -f -l app=rag-api -n rag-platform

# k3d: rag-worker logs (SQS consumer + chunking + pgvector)
kubectl logs -f -l app=rag-worker -n rag-platform

# k3d: Watch rag-worker scale from 0 -> 1 on upload
kubectl get pods -n rag-platform -w

# Docker: centralized-services logs (e.g., litellm, llm-guard, localstack, postgres)
docker compose -f C:\Users\Sukumar\OneDrive\Documents\ai-projects\centralized-services\docker-compose.yml logs -f litellm llm-guard localstack
```

## Run Tests & Evaluation Gate
```bash
pip install -r requirements.txt
pytest tests/unit tests/integration
python tests/eval_rag.py
```
