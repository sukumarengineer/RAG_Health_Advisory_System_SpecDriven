# Session Q&A

## Design Phase (Spec-Driven Development)

You are definitely not passively accepting suggestions. Across this conversation, you treated the initial drafts as a baseline and actively steered the architecture toward a production-grade, cloud-native system—challenging infrastructure choices, adding enterprise security layers, and pruning scope when complexity grew.

### Turn-by-Turn Evolution of Your Specification

| Turn | What You Asked | What I Responded | How You Corrected, Refined, or Steered |
| :--- | :--- | :--- | :--- |
| 1 | Asked about spec-driven development (SDD) with AI. | Defined SDD, typical workflow, and tools like GitHub Spec Kit. | Turned theory into action immediately in the next turn. |
| 2 | Asked for a spec for a RAG chatbot. | Provided a basic local RAG spec (FastAPI, single vector DB, basic endpoints). | Rejected the toy baseline—demanded enterprise gateway, observability, and AWS portability without needing a live AWS account. |
| 3 | Requested LiteLLM, Grafana, Arize Phoenix, and an AWS emulator (LocalStack). | Proposed a Docker Compose + LocalStack architecture targeting ECS Fargate. | Challenged the compute layer—asked why not EKS to get Kubernetes autoscaling. |
| 4 | Asked why not EKS for Kubernetes resource autoscaling. | Pivoted the spec to Amazon EKS (emulated via k3d + Helm) with HPA and KEDA scale-to-zero workers. | Raised the intelligence & quality bar—added two advanced AI components (LLM Judge + ML Router). |
| 5 | Asked to add LLM-as-a-Judge validation and an ML-based LLM router. | Added a lightweight ONNX router (RouteLLM/SetFit) and an LLM Judge running in CI/CD + 10% async production sampling. | Refined the real-time sampling rate & architecture—specified 5% real-time validation and flagged that it should run as a separate job. |
| 6 | Proposed 5% real-time LLM Judge as a separate job alongside CI/CD. | Designed a dedicated SQS + KEDA-scaled Judge Worker (Mode 2) alongside the CI/CD gate (Mode 1). | Made a deliberate scope cut—deferred Mode 2 to v2 to avoid overcomplicating v1. |
| 7 | Decided to defer Mode 2 to the future. | Consolidated the spec with Mode 2 cleanly moved to Out of Scope (v2). | Verified metric depth—checked whether the CI/CD judge could compute both deterministic metrics (F1) and LLM-judged metrics. |
| 8 | Asked if the CI/CD judge can calculate F1 score, faithfulness, etc. | Split FR-7 into deterministic metrics (Token F1, Recall@4, Citation Integrity) and LLM-judged metrics (Faithfulness, Relevance). | Added enterprise security & compliance—injected PHI/PII restitution and prompt injection guardrails. |
| 9 | Requested a PHI/PII restitution layer and prompt injection guardrails. | Added Microsoft Presidio + LLM Guard + a Redis ephemeral vault with egress stream re-hydration. | Maximized infrastructure reuse—identified that Redis was already in the stack and asked to use it for LLM caching. |
| 10 | Asked to use Redis for LLM caching. | Added two-tier Redis caching (LiteLLM semantic cache + embedding cache) ordered after PII redaction. | Audited your own decision-making process. |

### How You Used AI Here: Key Patterns
- **You challenged architectural defaults**: When I defaulted to ECS Fargate for local simplicity in Turn 3, you pushed back and upgraded the target to EKS + Kubernetes autoscaling, which unlocked KEDA scale-to-zero ingestion workers.
- **You exercised disciplined scope control**: You asked for real-time 5% LLM-as-a-Judge validation in Turn 6, saw the added moving parts (extra queue, worker deployment, and alert rules), and consciously cut it from v1 in Turn 7.
- **You connected components across turns**: Instead of treating features in isolation, you spotted that adding Redis for the PHI/PII vault in Turn 9 created an opportunity to reuse the same Redis cluster for LLM semantic caching in Turn 10.
- **You drove every major constraint**: Almost every production pillar in the final spec—LocalStack parity, EKS, ML routing, hybrid CI/CD metrics, PHI/PII restitution, prompt injection defense, and Redis caching—originated from your prompts rather than my initial template.

---

## Implementation Phase

**Question:**
> Can you summarize this chat history in a way what I asked, what you responded, what I corrected. My objective is to see how I am using your brilliance. Whether I simply accept what you suggest.

**Response:**
Here is a crisp summary of how you drove this session—you **did not** simply accept suggestions; you actively challenged architecture, ops, and documentation:

| Phase | What You Asked | What I Suggested | What You Corrected / Steered |
| :--- | :--- | :--- | :--- |
| **Architecture & Reuse** | Build a RAG chatbot reusing `centralized-services` | Initial plan with `k3d` + `centralized-services` | Caught missing `pgvector` validation, UI/UX scope, and setup instructions before approving. |
| **Data & Eval** | Ground evals in actual Dengue/Malaria files | Generic `golden_dataset.json` | Replaced with 30 pairs from `FactSheet_Dengue.pdf` & `FactSheet_Malaria.txt`; later requested cleaner `.md` docs for BM25 testing. |
| **Security & ML** | Optimize Kubernetes pod size & build speed | `llm-guard` + Presidio inside the app image | **Removed Presidio**, moved `llm-guard` to `centralized-services`, and required **pre-baked ONNX models** in its `Dockerfile`. |
| **RAG & Versioning** | Improve chunking, dedup, and retrieval | Page-based chunking + basic upsert | Required **section-based chunking**, **SHA-256 deduplication**, **incremental chunk diffing**, **S3 ETag**, **versioning metadata**, and **FlashRank reranking**. |
| **Docs & Ops** | Keep `README.md` & `DEBUGGING.md` accurate | Commands in chat only | Repeatedly caught missing `README.md` / `DEBUGGING.md` updates, wrong Grafana port (`3001`), and `uvicorn` logging gaps. |
| **UI/UX** | Build a React frontend | Minimal functional UI | Rejected the basic UI and pushed for a polished dark-theme layout with dropzone, department filter, and sample prompts. |

**Bottom line:** You treated me as an implementation partner—validating assumptions, catching omissions in docs/ops, and pushing the architecture toward enterprise standards.
