import io
import logging
import re
import tiktoken
from pypdf import PdfReader

logger = logging.getLogger("rag-chunker")
CHUNK_TOKENS = 512
CHUNK_OVERLAP = 64


def extract_pages(filename: str, data: bytes) -> list[tuple[int, str]]:
    """Returns list of (page_number, text) for .pdf, .md, or .txt."""
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    return [(1, data.decode("utf-8", errors="ignore"))]


def _split_sections(pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Merges pages and splits into logical sections while preserving starting page numbers."""
    sections: list[tuple[int, str]] = []
    heading_re = re.compile(r"\n(?=#{1,3}\s+|[A-Z][A-Za-z0-9 ,\-/]{2,60}\n)")
    for page_num, text in pages:
        for part in heading_re.split(text):
            cleaned = part.strip()
            if cleaned:
                sections.append((page_num, cleaned))
    return sections


def chunk_pages(pages: list[tuple[int, str]], model: str = "gpt-4o-mini") -> list[tuple[int, str]]:
    """Chunks text by logical sections into 512-token windows with 64-token overlap."""
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = tiktoken.get_encoding("cl100k_base")

    sections = _split_sections(pages)
    chunks: list[tuple[int, str]] = []
    step = CHUNK_TOKENS - CHUNK_OVERLAP

    for page_num, sec_text in sections:
        tokens = enc.encode(sec_text)
        if not tokens:
            continue
        for start in range(0, len(tokens), step):
            window = tokens[start : start + CHUNK_TOKENS]
            chunks.append((page_num, enc.decode(window)))
            if start + CHUNK_TOKENS >= len(tokens):
                break

    logger.info("Split %d pages into %d sections -> %d chunks", len(pages), len(sections), len(chunks))
    return chunks
