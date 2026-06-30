"""
rag/embedder.py

Builds and queries a local ChromaDB vector store using OpenAI embeddings.
Model: text-embedding-3-small (1536-dim, cheap, fast, no geo-restrictions)

Requires in your .env:
    OPENAI_API_KEY=sk-...

Install:
    pip install openai chromadb

The store persists to rag/chroma_store/ so it survives restarts.
Delete chroma_store/ and rerun to rebuild if documents change.
"""

import logging
import hashlib
import time
from typing import List, Optional

from openai import OpenAI

from career_ops_backend.config import (
    CHROMA_STORE_DIR,
    CHROMA_COLLECTION_NAME,
    OPENAI_API_KEY,
    RAG_TOP_K,
)

logger = logging.getLogger(__name__)

OPENAI_EMBEDDING_MODEL = "openai/text-embedding-3-small"
OPENROUTER_BASE_URL    = "https://openrouter.ai/api/v1"

# Module-level singletons
_chroma_client = None
_collection    = None
_openai_client = None


# ── OpenAI client ─────────────────────────────────────────────────────────────

def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENROUTER_BASE_URL)
        logger.info("OpenAI client initialised.")
    return _openai_client


# ── Embed helper ──────────────────────────────────────────────────────────────

def _embed_texts(texts: List[str]) -> List[List[float]]:
    """
    Call OpenAI embeddings API for a list of texts.
    Batches in groups of 100 (well within OpenAI's limit of 2048 per request).
    """
    client = _get_openai_client()
    embeddings = []
    batch_size = 100

    for start in range(0, len(texts), batch_size):
        batch = texts[start: start + batch_size]
        try:
            response = client.embeddings.create(
                model=OPENAI_EMBEDDING_MODEL,
                input=batch,
            )
            for item in response.data:
                embeddings.append(item.embedding)
        except Exception as e:
            logger.error(f"OpenAI embed failed for batch [{start}:{start+batch_size}]: {e}")
            raise

        if start + batch_size < len(texts):
            time.sleep(0.1)  # polite pause

    return embeddings


# ── Custom ChromaDB-compatible OpenAI embedding function ─────────────────────

from chromadb import EmbeddingFunction, Documents, Embeddings

class OpenAIEmbeddingFunction(EmbeddingFunction):
    """
    Wraps OpenAI embeddings so ChromaDB can use it transparently.
    ChromaDB calls __call__(input: Documents) -> Embeddings
    """
    def __call__(self, input: Documents) -> Embeddings:  # noqa: A002
        return _embed_texts(list(input))


# ── Lazy initializers ─────────────────────────────────────────────────────────

def _get_embedding_function() -> OpenAIEmbeddingFunction:
    global _embedding_fn
    try:
        return _embedding_fn
    except NameError:
        pass
    _embedding_fn = OpenAIEmbeddingFunction()
    logger.info(f"OpenAIEmbeddingFunction ready (model={OPENAI_EMBEDDING_MODEL})")
    return _embedding_fn


def _get_client():
    global _chroma_client
    if _chroma_client is None:
        import chromadb
        CHROMA_STORE_DIR.mkdir(parents=True, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(path=str(CHROMA_STORE_DIR))
        logger.info(f"ChromaDB client initialised at {CHROMA_STORE_DIR}")
    return _chroma_client


def _get_collection(create_if_missing: bool = True):
    global _collection
    if _collection is None:
        client = _get_client()
        emb_fn = _get_embedding_function()
        if create_if_missing:
            _collection = client.get_or_create_collection(
                name=CHROMA_COLLECTION_NAME,
                embedding_function=emb_fn,
                metadata={"hnsw:space": "cosine"},
            )
        else:
            _collection = client.get_collection(
                name=CHROMA_COLLECTION_NAME,
                embedding_function=emb_fn,
            )
        logger.info(
            f"Collection '{CHROMA_COLLECTION_NAME}' ready "
            f"({_collection.count()} documents)."
        )
    return _collection


# ── ID helpers ────────────────────────────────────────────────────────────────

def _make_chunk_id(source: str, index: int, text: str) -> str:
    digest = hashlib.md5(text.encode()).hexdigest()[:8]
    return f"{source}__chunk{index}__{digest}"


# ── Public API (signatures unchanged — pipeline stays compatible) ─────────────

def build_vector_store(
    documents: List[tuple],
    chunk_size: int = 500,
    overlap: int = 50,
    reset: bool = False,
) -> int:
    """
    Embed and store all document chunks into ChromaDB using OpenAI embeddings.

    Args:
        documents:  List of (source_name, raw_text) tuples.
        chunk_size: Characters per chunk.
        overlap:    Character overlap between chunks.
        reset:      If True, wipe the collection before re-inserting.

    Returns:
        Total number of chunks stored.
    """
    from career_ops_backend.auto_apply.rag.document_loader import chunk_text

    collection = _get_collection(create_if_missing=True)

    if reset:
        client = _get_client()
        client.delete_collection(CHROMA_COLLECTION_NAME)
        global _collection
        _collection = None
        collection = _get_collection(create_if_missing=True)
        logger.info("Collection reset (wiped and recreated).")

    all_ids:       List[str]  = []
    all_texts:     List[str]  = []
    all_metadatas: List[dict] = []

    for source_name, raw_text in documents:
        chunks = chunk_text(raw_text, chunk_size=chunk_size, overlap=overlap)
        for i, chunk in enumerate(chunks):
            chunk_id = _make_chunk_id(source_name, i, chunk)
            all_ids.append(chunk_id)
            all_texts.append(chunk)
            all_metadatas.append({"source": source_name, "chunk_index": i})

    if not all_texts:
        logger.warning("No text chunks to embed — vector store is empty.")
        return 0

    # Upsert in batches of 100
    batch_size = 100
    for start in range(0, len(all_texts), batch_size):
        collection.upsert(
            ids=all_ids[start: start + batch_size],
            documents=all_texts[start: start + batch_size],
            metadatas=all_metadatas[start: start + batch_size],
        )
        logger.debug(f"Upserted batch [{start}:{start+batch_size}]")

    total = collection.count()
    logger.info(
        f"Vector store built: {len(all_texts)} chunks upserted. "
        f"Collection total: {total} documents."
    )
    return len(all_texts)


def query_rag(question: str, top_k: Optional[int] = None) -> str:
    """
    Query the vector store and return the top-k most relevant chunks.

    Args:
        question: Natural language query.
        top_k:    Number of chunks to retrieve (default: config.RAG_TOP_K).

    Returns:
        Relevant chunks joined by '---'.
    """
    k = top_k or RAG_TOP_K
    collection = _get_collection(create_if_missing=False)

    if collection.count() == 0:
        logger.warning("Vector store is empty — call build_vector_store first.")
        return ""

    # Embed the query
    try:
        query_embedding = _embed_texts([question])[0]
    except Exception as e:
        logger.error(f"Failed to embed query: {e}")
        return ""

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks = results.get("documents", [[]])[0]
    metas  = results.get("metadatas",  [[]])[0]

    if not chunks:
        logger.warning(f"No results for query: '{question}'")
        return ""

    parts = []
    for chunk, meta in zip(chunks, metas):
        source = meta.get("source", "unknown")
        parts.append(f"[Source: {source}]\n{chunk}")

    context = "\n---\n".join(parts)
    logger.debug(f"RAG query '{question[:60]}' → {len(chunks)} chunks retrieved.")
    return context


def get_store_stats() -> dict:
    """Return basic stats about the vector store."""
    try:
        collection = _get_collection(create_if_missing=False)
        return {
            "collection":      CHROMA_COLLECTION_NAME,
            "total_chunks":    collection.count(),
            "store_path":      str(CHROMA_STORE_DIR),
            "embedding_model": OPENAI_EMBEDDING_MODEL,
        }
    except Exception as e:
        return {"error": str(e)}
