"""Embedding providers — stub by default; OpenAI-compatible optional."""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

import httpx

from app.config.settings import Settings, get_settings

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


class StubEmbeddingProvider(EmbeddingProvider):
    """Deterministic hashed bag-of-tokens embeddings for local/tests.

    Not a production embedding model — honest stub that still supports
    keyword-aware retrieval demos without API keys.
    """

    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimensions
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            tokens = ["empty"]
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            # Spread each token across a few dimensions
            for offset in range(4):
                idx = int.from_bytes(digest[offset * 4 : offset * 4 + 4], "big") % self.dimensions
                sign = 1.0 if digest[16 + offset] % 2 == 0 else -1.0
                vec[idx] += sign
        # L2 normalize
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class OpenAICompatibleEmbeddingProvider(EmbeddingProvider):
    """Call an OpenAI-compatible /embeddings endpoint when configured."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        headers = {"Content-Type": "application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"
        payload = {
            "model": self.settings.embedding_model,
            "input": texts,
        }
        url = self.settings.llm_base_url.rstrip("/") + "/embeddings"
        with httpx.Client(timeout=60.0) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()["data"]
        # Ensure order by index
        ordered = sorted(data, key=lambda row: row.get("index", 0))
        return [list(map(float, row["embedding"])) for row in ordered]


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    cfg = settings or get_settings()
    if cfg.llm_provider == "stub":
        return StubEmbeddingProvider(dimensions=cfg.embedding_dimensions)
    return OpenAICompatibleEmbeddingProvider(cfg)
