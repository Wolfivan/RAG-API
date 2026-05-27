"""Orquestación del pipeline de ingesta de documentos."""
from __future__ import annotations

# stdlib
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# terceros
from qdrant_client.models import PointStruct

# locales
from app.core.config import settings
from app.database.vector_store import VectorStore
from app.services.document_parser import parse_and_chunk, scan_data_directory
from app.services.embedding_service import EmbeddingProvider, get_embedding_provider

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    """Resultado de una operación de ingesta."""

    total_files: int = 0
    total_chunks: int = 0
    total_inserted: int = 0
    errors: list[str] = field(default_factory=list)
    processed_files: list[str] = field(default_factory=list)


class IngestionService:
    """Coordina el pipeline de ingesta: scan → parse → chunk → embed → upsert."""

    def __init__(
        self,
        vector_store: VectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.vector_store = vector_store or VectorStore(settings.collection_name)
        self.embedding_provider = embedding_provider or get_embedding_provider()

    async def run_ingest(self, data_dir: str | None = None) -> IngestionResult:
        """Ejecuta el pipeline completo de ingesta."""
        result = IngestionResult()

        files = scan_data_directory(data_dir)

        if not files:
            logger.info("No hay archivos nuevos para procesar.")
            return result

        result.total_files = len(files)

        logger.info(
            "Procesando %d archivo(s) con proveedor de embeddings '%s'...",
            len(files),
            type(self.embedding_provider).__name__,
        )

        all_points: list[PointStruct] = []
        for file_path in files:
            try:
                chunks = parse_and_chunk(file_path)
                if not chunks:
                    logger.warning("El archivo '%s' no generó chunks.", file_path.name)
                    continue

                for chunk_data in chunks:
                    embedding = await self.embedding_provider.generate_embedding(chunk_data["text"])
                    point = PointStruct(
                        id=self._generate_point_id(file_path, chunk_data["chunk_index"]),
                        vector=embedding,
                        payload={
                            "text": chunk_data["text"],
                            "source_file": chunk_data["source_file"],
                            "chunk_index": chunk_data["chunk_index"],
                        },
                    )
                    all_points.append(point)

                result.processed_files.append(file_path.name)
                logger.info("Chunks generados para '%s': %d", file_path.name, len(chunks))

            except Exception as exc:
                error_msg = f"Error procesando '{file_path.name}': {exc}"
                logger.error(error_msg)
                result.errors.append(error_msg)

        if not all_points:
            logger.warning("No se generaron puntos para insertar.")
            return result

        self.vector_store.ensure_collection(
            vector_size=self.embedding_provider.embedding_dimension()
        )
        result.total_chunks = len(all_points)
        result.total_inserted = self.vector_store.upsert_points(all_points)

        logger.info(
            "Ingesta completada: %d archivos, %d chunks insertados",
            result.total_files,
            result.total_inserted,
        )
        return result

    @staticmethod
    def _generate_point_id(file_path: Path, chunk_index: int) -> int:
        """Genera un ID entero único determinista usando hashlib."""
        import hashlib
        raw = f"{file_path.resolve()}:{chunk_index}".encode("utf-8")
        return int(hashlib.md5(raw).hexdigest(), 16) % (2**63)
