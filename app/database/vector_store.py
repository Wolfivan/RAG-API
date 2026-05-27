"""Abstracción de la base de datos vectorial Qdrant."""
from __future__ import annotations

# stdlib
import asyncio
import logging
from typing import Any

# terceros
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import Distance, PointStruct, VectorParams

# locales
from app.core.config import settings
from app.core.exceptions import RAGError

logger = logging.getLogger(__name__)


class VectorStoreError(RAGError):
    """Error en operaciones contra Qdrant."""


class VectorStore:
    """Wrapper síncrono para Qdrant.

    Encapsula la creación de colecciones y la operación de upsert de puntos.
    """

    def __init__(self, collection_name: str = "document_chunks") -> None:
        self.collection_name = collection_name
        self._client: QdrantClient | None = None

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            self._client = QdrantClient(url=settings.qdrant_url, timeout=30)
        return self._client

    def ensure_collection(self, vector_size: int = 768) -> None:
        """Crea la colección si no existe."""
        try:
            collections = self.client.get_collections().collections
            existing = {c.name for c in collections}
            if self.collection_name not in existing:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=vector_size, distance=Distance.COSINE
                    ),
                )
                logger.info("Colección '%s' creada con tamaño %d", self.collection_name, vector_size)
        except UnexpectedResponse as exc:
            raise VectorStoreError(f"Error al crear colección: {exc}") from exc

    def upsert_points(
        self,
        points: list[PointStruct],
    ) -> int:
        """Inserta o actualiza puntos en la colección. Retorna cantidad insertada."""
        if not points:
            return 0
        try:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True,
            )
            logger.info("%d puntos insertados en '%s'", len(points), self.collection_name)
            return len(points)
        except UnexpectedResponse as exc:
            raise VectorStoreError(f"Error al insertar puntos: {exc}") from exc

    async def search(self, query_vector: list[float], limit: int = 3) -> list[dict[str, Any]]:
        """Busca los puntos más cercanos al vector dado."""
        try:
            loop = asyncio.get_running_loop()
            results = await loop.run_in_executor(
                None,
                lambda: self.client.query_points(
                    collection_name=self.collection_name,
                    query=query_vector,
                    limit=limit,
                ),
            )
            return [
                {"text": hit.payload.get("text", ""), "score": hit.score, "source": hit.payload.get("source_file", "")}
                for hit in results.points
            ]
        except (UnexpectedResponse, Exception) as exc:
            raise VectorStoreError(f"Error en búsqueda vectorial: {exc}") from exc

    def collection_exists(self) -> bool:
        """Verifica si la colección existe en Qdrant."""
        try:
            collections = self.client.get_collections().collections
            return any(c.name == self.collection_name for c in collections)
        except UnexpectedResponse:
            return False

    def close(self) -> None:
        """Cierra la conexión con Qdrant."""
        if self._client is not None:
            self._client.close()
            self._client = None
