"""Section-aware chunking for technical HLD documents."""
import re
from typing import List, Tuple, Optional


def section_aware_chunk(
    text: str,
    chunk_size: int = 1100,
    overlap: int = 200,
) -> List[Tuple[str, Optional[str]]]:
    """
    Returns list of (chunk_text, section_title).
    Prefers splitting on markdown-style headings.
    """
    if not text or not text.strip():
        return []

    # Split into sections by headings
    heading_pattern = re.compile(r"^(#{1,4}\s+.+|[A-Z][A-Za-z0-9 \-/]{3,80})$", re.MULTILINE)
    parts = re.split(r"(?=^#{1,4}\s+|^[A-Z][A-Za-z0-9 \-/]{3,80}$)", text, flags=re.MULTILINE)

    sections: List[Tuple[Optional[str], str]] = []
    current_title = None
    buffer = []

    for part in parts:
        part = part.strip()
        if not part:
            continue
        if heading_pattern.match(part.split("\n")[0].strip()):
            if buffer:
                sections.append((current_title, "\n".join(buffer)))
                buffer = []
            current_title = part.split("\n")[0].strip()[:200]
            rest = "\n".join(part.split("\n")[1:]).strip()
            if rest:
                buffer.append(rest)
        else:
            buffer.append(part)

    if buffer:
        sections.append((current_title, "\n".join(buffer)))

    if not sections:
        sections = [(None, text)]

    # Now window each section
    results: List[Tuple[str, Optional[str]]] = []
    for title, body in sections:
        if len(body) <= chunk_size:
            results.append((body, title))
            continue
        start = 0
        while start < len(body):
            end = start + chunk_size
            chunk = body[start:end]
            results.append((chunk, title))
            start = end - overlap
            if start < 0:
                start = 0
            if end >= len(body):
                break

    return results