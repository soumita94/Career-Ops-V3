"""
rag/document_loader.py

Handles loading of:
  1. user_data.md  — the user's structured profile
  2. PDF / DOCX resumes inside rag/documents/

Returns clean text strings ready for chunking and embedding.
"""

import logging
from pathlib import Path
from typing import List, Tuple

from career_ops_backend.config import DOCUMENTS_DIR, USER_DATA_MD

logger = logging.getLogger(__name__)


# ── Markdown loader ───────────────────────────────────────────────────────────

def load_user_md() -> str:
    """
    Read and return the full content of user_data.md as a single string.
    Raises FileNotFoundError if the file is missing.
    """
    if not USER_DATA_MD.exists():
        raise FileNotFoundError(f"user_data.md not found at {USER_DATA_MD}")
    text = USER_DATA_MD.read_text(encoding="utf-8")
    logger.info(f"Loaded user_data.md ({len(text)} chars).")
    return text


# ── PDF loader ────────────────────────────────────────────────────────────────

def _load_pdf(path: Path) -> str:
    """Extract all text from a PDF using PyPDF2."""
    try:
        import PyPDF2
    except ImportError:
        raise ImportError("Install PyPDF2:  pip install PyPDF2")

    text_parts: List[str] = []
    with open(path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        for page_num, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(page_text)
            else:
                logger.warning(f"Page {page_num} of {path.name} returned empty text.")
    full_text = "\n".join(text_parts)
    logger.info(f"PDF '{path.name}': extracted {len(full_text)} chars from {len(reader.pages)} pages.")
    return full_text


# ── DOCX loader ───────────────────────────────────────────────────────────────

def _load_docx(path: Path) -> str:
    """Extract all text from a .docx file using python-docx."""
    try:
        from docx import Document
    except ImportError:
        raise ImportError("Install python-docx:  pip install python-docx")

    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(paragraphs)
    logger.info(f"DOCX '{path.name}': extracted {len(full_text)} chars, {len(paragraphs)} paragraphs.")
    return full_text


# ── Generic resume loader ─────────────────────────────────────────────────────

def load_resume(filename: str) -> str:
    """
    Load a resume from rag/documents/ by filename.
    Supports .pdf and .docx formats.

    Args:
        filename: e.g. "Soumita_Google.pdf" or "resume.docx"

    Returns:
        Extracted text as a string.

    Raises:
        FileNotFoundError: if the file doesn't exist.
        ValueError: if the file format is unsupported.
    """
    path = DOCUMENTS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Resume not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _load_pdf(path)
    elif suffix == ".docx":
        return _load_docx(path)
    else:
        raise ValueError(
            f"Unsupported resume format: '{suffix}'. Supported: .pdf, .docx"
        )


# ── Bulk loader ───────────────────────────────────────────────────────────────

def load_all_documents() -> List[Tuple[str, str]]:
    """
    Load user_data.md + every PDF/DOCX file in rag/documents/.

    Returns:
        List of (source_name, text) tuples.
        source_name is used for metadata in the vector store.
    """
    documents: List[Tuple[str, str]] = []

    # 1. User profile markdown
    try:
        md_text = load_user_md()
        documents.append(("user_data.md", md_text))
    except FileNotFoundError as e:
        logger.error(e)

    # 2. Resume/CV files
    supported_exts = {".pdf", ".docx"}
    for file_path in sorted(DOCUMENTS_DIR.iterdir()):
        if file_path.suffix.lower() not in supported_exts:
            continue
        try:
            if file_path.suffix.lower() == ".pdf":
                text = _load_pdf(file_path)
            else:
                text = _load_docx(file_path)
            documents.append((file_path.name, text))
            logger.info(f"Loaded document: {file_path.name}")
        except Exception as e:
            logger.error(f"Failed to load {file_path.name}: {e}")

    logger.info(f"Total documents loaded: {len(documents)}")
    return documents


# ── Text chunker ──────────────────────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """
    Split a long text into overlapping chunks for embedding.
    Splits on newlines first to respect document structure,
    then falls back to character-level splitting.

    Args:
        text:       Full document text.
        chunk_size: Target max characters per chunk.
        overlap:    Characters of overlap between adjacent chunks.

    Returns:
        List of text chunk strings.
    """
    # Split on double-newline (paragraph boundary) first
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks: List[str] = []
    current_chunk = ""

    for para in paragraphs:
        # If a single paragraph already exceeds chunk_size, hard-split it
        if len(para) > chunk_size:
            # flush current chunk first
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = ""
            # hard split
            for i in range(0, len(para), chunk_size - overlap):
                chunks.append(para[i: i + chunk_size].strip())
        elif len(current_chunk) + len(para) + 2 > chunk_size:
            chunks.append(current_chunk.strip())
            # keep overlap: last `overlap` chars of previous chunk
            current_chunk = current_chunk[-overlap:] + "\n\n" + para
        else:
            current_chunk += ("\n\n" if current_chunk else "") + para

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    logger.debug(f"Chunked text into {len(chunks)} chunks (size≤{chunk_size}, overlap={overlap}).")
    return chunks
