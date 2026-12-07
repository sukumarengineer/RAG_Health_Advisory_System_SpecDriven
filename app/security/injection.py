import logging
import httpx
from app.core.config import settings

logger = logging.getLogger("rag-security")
INJECTION_THRESHOLD = 0.85


def scan_prompt_injection(text: str) -> tuple[bool, float]:
    """Calls centralized llm-guard service. Returns (is_safe, risk_score)."""
    resp = httpx.post(f"{settings.llm_guard_url}/scan/injection", json={"text": text}, timeout=120.0)
    resp.raise_for_status()
    data = resp.json()
    logger.info("Injection scan: is_safe=%s risk_score=%.3f", data["is_safe"], data["risk_score"])
    return bool(data["is_safe"]), float(data["risk_score"])
