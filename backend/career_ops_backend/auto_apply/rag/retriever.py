"""
rag/retriever.py

High-level retrieval interface consumed by the pipeline and browser agent.
This is the only RAG module the rest of the codebase should import directly.
"""

import logging
from typing import Optional

from career_ops_backend.auto_apply.rag.document_loader import load_all_documents, load_user_md
from career_ops_backend.auto_apply.rag.embedder import (
    build_vector_store,
    get_store_stats,
    query_rag,
)

logger = logging.getLogger(__name__)

# Track whether the store has been initialised this process lifetime
_rag_initialised: bool = False


# ── Startup ───────────────────────────────────────────────────────────────────

def initialize_rag(force_rebuild: bool = False) -> dict:
    """
    Load all documents and build (or reuse) the vector store.
    Call once at application startup.

    Args:
        force_rebuild: If True, wipe and rebuild the store even if it exists.

    Returns:
        dict with stats about the built store.
    """
    global _rag_initialised

    if _rag_initialised and not force_rebuild:
        logger.info("RAG already initialised — skipping rebuild.")
        return get_store_stats()

    logger.info("Initialising RAG system...")
    documents = load_all_documents()

    if not documents:
        raise RuntimeError(
            "No documents found. Make sure user_data.md exists and/or "
            "place your resume PDF/DOCX in rag/documents/."
        )

    chunks_stored = build_vector_store(
        documents=documents,
        chunk_size=500,
        overlap=50,
        reset=force_rebuild,
    )

    _rag_initialised = True
    stats = get_store_stats()
    logger.info(f"RAG initialised. {chunks_stored} chunks embedded. Stats: {stats}")
    return stats


# ── Core retrieval functions ──────────────────────────────────────────────────

def get_full_user_profile() -> str:
    """
    Return the complete user_data.md content as a plain string.
    Used for filling straightforward form fields (name, email, phone, etc.)
    where the browser agent doesn't need semantic search — it needs everything.
    """
    return load_user_md()


def get_user_context(job_title: str, company: str, extra_hint: Optional[str] = None) -> str:
    """
    Retrieve the most relevant chunks from the vector store for a specific job.

    Builds a targeted query combining the job title, company, and an optional
    extra hint (e.g. a specific form question), then returns the top-k chunks
    as a concatenated context string.

    Args:
        job_title:   The job title being applied for.
        company:     The company name.
        extra_hint:  Optional extra context (e.g. "why interested in ML research").

    Returns:
        A string of relevant profile chunks, ready to be injected into
        the browser agent's task prompt.
    """
    _ensure_initialised()

    query_parts = [
        f"relevant skills and experience for {job_title} position at {company}",
    ]
    if extra_hint:
        query_parts.append(extra_hint)

    query = ". ".join(query_parts)
    context = query_rag(query)

    if not context:
        logger.warning(
            f"RAG returned no context for '{job_title}' at '{company}'. "
            "Falling back to full profile."
        )
        return get_full_user_profile()

    return context


def get_context_for_question(question_text: str) -> str:
    """
    Given a verbatim form question (e.g. 'Why do you want to work here?'),
    retrieve the most relevant profile context for answering it.

    Args:
        question_text: The exact text of the form field / essay question.

    Returns:
        Relevant profile chunks as a string.
    """
    _ensure_initialised()
    return query_rag(question_text, top_k=5)


def get_skills_context() -> str:
    """Retrieve chunks specifically about skills and technical expertise."""
    _ensure_initialised()
    return query_rag("technical skills programming languages frameworks tools")


def get_experience_context() -> str:
    """Retrieve chunks specifically about projects and experience."""
    _ensure_initialised()
    return query_rag("projects work experience contributions open source")


def get_education_context() -> str:
    """Retrieve chunks specifically about education and certifications."""
    _ensure_initialised()
    return query_rag("education degree university certifications courses")


# ── Internal helpers ──────────────────────────────────────────────────────────

def _ensure_initialised() -> None:
    """Auto-initialise RAG if not done yet (lazy init fallback)."""
    global _rag_initialised
    if not _rag_initialised:
        logger.warning(
            "RAG not yet initialised — auto-initialising now. "
            "Call initialize_rag() explicitly at startup for faster first query."
        )
        initialize_rag()
