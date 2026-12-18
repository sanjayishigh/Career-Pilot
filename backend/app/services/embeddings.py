import threading
from typing import List

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.core.logging import logger

_MODEL_LOCK = threading.Lock()
_MODEL: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    """Lazy-load BAAI/bge-small-en-v1.5 exactly once per worker."""
    global _MODEL
    if _MODEL is None:
        with _MODEL_LOCK:
            if _MODEL is None:
                device = "cuda" if torch.cuda.is_available() else "cpu"
                logger.info("Loading embedding model %s on %s", settings.EMBEDDING_MODEL, device)
                try:
                    _MODEL = SentenceTransformer(settings.EMBEDDING_MODEL, device=device, local_files_only=True)
                except Exception:
                    _MODEL = SentenceTransformer(settings.EMBEDDING_MODEL, device=device)
    return _MODEL


def _chunk_text(text: str, chunk_words: int = 280, overlap_words: int = 60) -> List[str]:
    """Split long documents into overlapping windows to avoid silent 512-token truncation."""
    words = text.split()
    if not words:
        return [""]
    if len(words) <= chunk_words:
        return [" ".join(words)]

    chunks: List[str] = []
    step = max(1, chunk_words - overlap_words)
    for start in range(0, len(words), step):
        segment = words[start : start + chunk_words]
        if not segment:
            break
        chunks.append(" ".join(segment))
        if start + chunk_words >= len(words):
            break
    return chunks


def embed_document(text: str) -> List[float]:
    """
    Generate a normalized 384-dimensional BAAI/bge-small-en-v1.5 embedding.
    Long texts are chunked with overlap, encoded, mean-pooled, and L2-normalized.
    """
    return embed_documents_batch([text])[0]


def embed_documents_batch(texts: List[str]) -> List[List[float]]:
    """Batch-encode multiple documents with overlapping chunking and L2 normalization."""
    if not texts:
        return []
    model = get_embedding_model()
    all_chunks: List[str] = []
    doc_ranges: List[tuple[int, int]] = []
    for txt in texts:
        clean = " ".join((txt or "").split())
        if not clean:
            doc_ranges.append((0, 0))
            continue
        chunks = _chunk_text(clean)
        start = len(all_chunks)
        all_chunks.extend(chunks)
        doc_ranges.append((start, len(all_chunks)))

    if not all_chunks:
        return [[0.0] * 384 for _ in texts]

    all_vecs = model.encode(
        all_chunks,
        batch_size=32,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )

    out: List[List[float]] = []
    for start, end in doc_ranges:
        if start == end:
            out.append([0.0] * 384)
            continue
        pooled = np.mean(all_vecs[start:end], axis=0)
        norm = float(np.linalg.norm(pooled))
        if norm > 0:
            pooled = pooled / norm
        out.append([float(x) for x in pooled.tolist()])
    return out


def cosine_similarity(vec_a: List[float] | None, vec_b: List[float] | None) -> float:
    """Compute cosine similarity clamped to [0.0, 1.0]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    sim = float(np.dot(a, b) / (na * nb))
    return max(0.0, min(1.0, sim))
