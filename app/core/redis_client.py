import hashlib
import json
import redis
from app.core.config import settings

PII_VAULT_TTL = 900
LLM_CACHE_TTL = 3600
EMB_CACHE_TTL = 86400


class RedisClient:
    def __init__(self, url: str | None = None):
        self.client = redis.from_url(url or settings.redis_url, decode_responses=True)

    # 1. pii:vault:{session_id}
    def set_pii_map(self, session_id: str, mapping: dict[str, str]) -> None:
        key = f"pii:vault:{session_id}"
        self.client.setex(key, PII_VAULT_TTL, json.dumps(mapping))

    def get_pii_map(self, session_id: str) -> dict[str, str]:
        raw = self.client.get(f"pii:vault:{session_id}")
        return json.loads(raw) if raw else {}

    # 2. llm:cache:*
    @staticmethod
    def _llm_cache_key(redacted_prompt: str, chunk_ids: list[str]) -> str:
        payload = f"{redacted_prompt}::{','.join(sorted(chunk_ids))}"
        digest = hashlib.sha256(payload.encode()).hexdigest()
        return f"llm:cache:{digest}"

    def get_llm_cache(self, redacted_prompt: str, chunk_ids: list[str]) -> str | None:
        return self.client.get(self._llm_cache_key(redacted_prompt, chunk_ids))

    def set_llm_cache(self, redacted_prompt: str, chunk_ids: list[str], response: str) -> None:
        self.client.setex(self._llm_cache_key(redacted_prompt, chunk_ids), LLM_CACHE_TTL, response)

    def purge_llm_cache(self) -> int:
        keys = list(self.client.scan_iter(match="llm:cache:*"))
        return self.client.delete(*keys) if keys else 0

    # 3. emb:cache:{sha256}
    @staticmethod
    def _emb_cache_key(text: str) -> str:
        return f"emb:cache:{hashlib.sha256(text.encode()).hexdigest()}"

    def get_embedding(self, text: str) -> list[float] | None:
        raw = self.client.get(self._emb_cache_key(text))
        return json.loads(raw) if raw else None

    def set_embedding(self, text: str, vector: list[float]) -> None:
        self.client.setex(self._emb_cache_key(text), EMB_CACHE_TTL, json.dumps(vector))


redis_client = RedisClient()
