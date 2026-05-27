"""Parseo de documentos PDF/DOCX y particionado en fragmentos (chunking)."""
from __future__ import annotations

# stdlib
import logging
import os
from pathlib import Path
from typing import Iterator

# terceros
from PyPDF2 import PdfReader

# locales
from app.core.config import settings
from app.core.exceptions import DocumentIngestionError

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS: set[str] = {".pdf", ".docx"}


def scan_data_directory(data_dir: str | None = None) -> list[Path]:
    """Recorre la carpeta /data y retorna paths de archivos PDF y DOCX."""
    base = Path(data_dir) if data_dir else Path(settings.data_dir)
    if not base.exists():
        logger.warning("El directorio '%s' no existe. Creándolo...", base)
        base.mkdir(parents=True, exist_ok=True)
        return []

    files: list[Path] = []
    for entry in base.iterdir():
        if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(entry)

    logger.info("Escaneado '%s': %d archivos encontrados", base, len(files))
    return files


def extract_text_from_pdf(path: Path) -> str:
    """Extrae texto plano de un archivo PDF."""
    try:
        reader = PdfReader(str(path))
        pages: list[str] = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
        return "\n".join(pages)
    except Exception as exc:
        raise DocumentIngestionError(f"Error al leer PDF '{path.name}': {exc}") from exc


def extract_text_from_docx(path: Path) -> str:
    """Extrae texto plano de un archivo DOCX."""
    try:
        from docx import Document
        doc = Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paragraphs)
    except Exception as exc:
        raise DocumentIngestionError(f"Error al leer DOCX '{path.name}': {exc}") from exc


def extract_text(path: Path) -> str:
    """Extrae texto de un archivo según su extensión."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(path)
    if suffix == ".docx":
        return extract_text_from_docx(path)
    raise DocumentIngestionError(f"Extensión no soportada: {suffix}")


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """Divide un texto en fragmentos con solapamiento.

    Args:
        text: Texto completo a fragmentar.
        chunk_size: Tamaño máximo de cada fragmento en caracteres.
        overlap: Cantidad de caracteres de solapamiento entre fragmentos.

    Returns:
        Lista de fragmentos de texto.
    """
    size = chunk_size or settings.chunk_size
    ov = overlap or settings.chunk_overlap

    if size <= ov:
        raise ValueError("chunk_size debe ser mayor que overlap")

    if not text.strip():
        return []

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + size, text_len)
        chunks.append(text[start:end])
        if end == text_len:
            break
        start += size - ov

    logger.debug("Texto de %d chars dividido en %d chunks", text_len, len(chunks))
    return chunks


def parse_and_chunk(
    path: Path,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[dict]:
    """Procesa un archivo completo: extrae texto y lo divide en chunks.

    Retorna una lista de dicts con:
        - text: contenido del fragmento
        - source_file: nombre del archivo original
        - chunk_index: índice del fragmento
    """
    text = extract_text(path)
    chunks = chunk_text(text, chunk_size, overlap)
    return [
        {
            "text": chunk,
            "source_file": path.name,
            "chunk_index": idx,
        }
        for idx, chunk in enumerate(chunks)
    ]
