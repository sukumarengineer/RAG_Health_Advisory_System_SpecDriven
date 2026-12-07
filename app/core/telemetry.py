from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from openinference.instrumentation.openai import OpenAIInstrumentor
from prometheus_client import Counter
from app.core.config import settings

CHAT_REQUESTS_TOTAL = Counter("rag_chat_requests_total", "Total chat requests", ["status"])
INJECTION_BLOCKED_TOTAL = Counter("rag_injection_blocked_total", "Prompt injections blocked", ["stage"])
CACHE_HITS_TOTAL = Counter("rag_cache_hits_total", "Semantic cache hits")
CACHE_MISSES_TOTAL = Counter("rag_cache_misses_total", "Semantic cache misses")


def init_telemetry() -> None:
    resource = Resource.create({"service.name": settings.otel_service_name})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=settings.phoenix_collector_endpoint, insecure=True)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    OpenAIInstrumentor().instrument(tracer_provider=provider)
