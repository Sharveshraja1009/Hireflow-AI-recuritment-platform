"""Plain-text extraction from resume files.

.txt / .md       -> read directly (no dependencies)
.pdf             -> PyMuPDF (`pip install pymupdf`) if available
.docx            -> python-docx (`pip install python-docx`) if available

All extraction is local. Nothing is uploaded and no network call is made.
Missing optional libraries raise a clear, actionable message instead of crashing.
"""
from __future__ import annotations

from pathlib import Path

SUPPORTED = {".txt", ".md", ".text", ".pdf", ".docx"}


def extract_text(path: str | Path) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in {".txt", ".md", ".text"}:
        return p.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".pdf":
        return _extract_pdf(p)
    if suffix == ".docx":
        return _extract_docx(p)
    raise ValueError(
        f"Unsupported file type '{suffix}'. Supported: {', '.join(sorted(SUPPORTED))}."
    )


def _extract_pdf(p: Path) -> str:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise RuntimeError(
            "Reading PDF resumes needs PyMuPDF. Install it with:  pip install pymupdf\n"
            "Or convert the resume to .txt first."
        ) from exc
    doc = fitz.open(p)
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


def _extract_docx(p: Path) -> str:
    try:
        import docx  # python-docx
    except ImportError as exc:
        raise RuntimeError(
            "Reading DOCX resumes needs python-docx. Install it with:  pip install python-docx\n"
            "Or convert the resume to .txt first."
        ) from exc
    document = docx.Document(str(p))
    lines = [para.text for para in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)
