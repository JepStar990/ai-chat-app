from sentence_transformers import SentenceTransformer
from typing import List
import hashlib
import json
import os

_model: SentenceTransformer = None
_cache: dict = {}
_CACHE_MAX_SIZE = 1000


def get_embedding_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    return _model


def _cache_key(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()


def embed_text(text: str) -> List[float]:
    key = _cache_key(text)
    if key in _cache:
        return _cache[key]

    model = get_embedding_model()
    embedding = model.encode(text, normalize_embeddings=True).tolist()

    if len(_cache) >= _CACHE_MAX_SIZE:
        # Evict oldest 20%
        evict_keys = list(_cache.keys())[:_CACHE_MAX_SIZE // 5]
        for k in evict_keys:
            del _cache[k]

    _cache[key] = embedding
    return embedding


def embed_texts(texts: List[str]) -> List[List[float]]:
    model = get_embedding_model()
    # Only embed uncached
    results = {}
    to_embed = []
    to_embed_keys = []

    for text in texts:
        key = _cache_key(text)
        if key in _cache:
            results[text] = _cache[key]
        else:
            to_embed.append(text)
            to_embed_keys.append(key)

    if to_embed:
        embeddings = model.encode(to_embed, normalize_embeddings=True).tolist()
        for text, key, emb in zip(to_embed, to_embed_keys, embeddings):
            _cache[key] = emb
            results[text] = emb

    return [results[text] for text in texts]
