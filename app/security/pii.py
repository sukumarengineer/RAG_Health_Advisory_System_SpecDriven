import logging
import httpx
from app.core.config import settings

logger = logging.getLogger("rag-security")


def redact_pii(text: str, existing_map: dict[str, str] | None = None) -> tuple[str, dict[str, str]]:
    """Calls centralized llm-guard service for PII anonymization."""
    resp = httpx.post(
        f"{settings.llm_guard_url}/scan/pii",
        json={"text": text, "existing_map": existing_map or {}},
        timeout=120.0,
    )
    resp.raise_for_status()
    data = resp.json()
    logger.info("PII redaction: %d entities in session vault", len(data["pii_map"]))
    return data["redacted_text"], data["pii_map"]


class StreamRestitutor:
    """Stateful SSE token buffer that holds partial <... tags until > arrives and restores PII."""

    def __init__(self, pii_map: dict[str, str]):
        self.pii_map = pii_map
        self.buffer = ""

    def process_token(self, token: str) -> str:
        self.buffer += token
        output = []
        while self.buffer:
            lt_idx = self.buffer.find("<")
            if lt_idx == -1:
                output.append(self.buffer)
                self.buffer = ""
                break
            if lt_idx > 0:
                output.append(self.buffer[:lt_idx])
                self.buffer = self.buffer[lt_idx:]
            gt_idx = self.buffer.find(">")
            if gt_idx == -1:
                break
            tag = self.buffer[: gt_idx + 1]
            output.append(self.pii_map.get(tag, tag))
            self.buffer = self.buffer[gt_idx + 1 :]
        return "".join(output)

    def flush(self) -> str:
        rem = self.buffer
        self.buffer = ""
        return rem
