"""Best-effort text extraction from common HLD formats."""
from pathlib import Path
from typing import Optional
import logging

logger = logging.getLogger(__name__)


def extract_text(file_path: Path) -> Optional[str]:
    suffix = file_path.suffix.lower()
    try:
        if suffix in {".md", ".markdown", ".txt"}:
            return file_path.read_text(encoding="utf-8", errors="ignore")
        if suffix == ".pdf":
            return _extract_pdf(file_path)
        if suffix in {".docx", ".doc"}:
            return _extract_docx(file_path)
    except Exception as e:
        logger.warning(f"Text extraction failed for {file_path.name}: {e}")
    return None


def _extract_pdf(path: Path) -> str:
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    parts = []
    for page in reader.pages:
        try:
            t = page.extract_text()
            if t:
                parts.append(t)
        except Exception:
            continue
    return "\n\n".join(parts)


def _extract_docx(path: Path) -> str:
    import docx
    doc = docx.Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())