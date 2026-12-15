"""Camada de persistência SQLite para coleções e metadados de imagens (RF01, RF07)."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.pdi.base import ApproachName


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class CollectionRecord:
    id: str
    name: str
    created_at: str


@dataclass(frozen=True)
class ImageRecord:
    id: str
    collection_id: str
    filename: str
    label: str
    file_path: str
    width: int
    height: int
    trad_faiss_id: int | None
    deep_faiss_id: int | None
    created_at: str


class Database:
    """Repositório SQLite leve com abertura de conexão por operação (thread-safe)."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS collections (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS images (
                    id TEXT PRIMARY KEY,
                    collection_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    label TEXT NOT NULL DEFAULT '',
                    file_path TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    trad_faiss_id INTEGER,
                    deep_faiss_id INTEGER,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_images_collection
                    ON images(collection_id);
                CREATE INDEX IF NOT EXISTS idx_images_trad_faiss
                    ON images(collection_id, trad_faiss_id);
                CREATE INDEX IF NOT EXISTS idx_images_deep_faiss
                    ON images(collection_id, deep_faiss_id);
                """
            )

    @staticmethod
    def _row_to_image(row: sqlite3.Row) -> ImageRecord:
        return ImageRecord(
            id=row["id"],
            collection_id=row["collection_id"],
            filename=row["filename"],
            label=row["label"],
            file_path=row["file_path"],
            width=int(row["width"]),
            height=int(row["height"]),
            trad_faiss_id=int(row["trad_faiss_id"]) if row["trad_faiss_id"] is not None else None,
            deep_faiss_id=int(row["deep_faiss_id"]) if row["deep_faiss_id"] is not None else None,
            created_at=row["created_at"],
        )

    def ensure_collection(self, collection_id: str, name: str | None = None) -> CollectionRecord:
        display_name = name or collection_id
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, name, created_at FROM collections WHERE id = ?",
                (collection_id,),
            ).fetchone()
            if row is not None:
                return CollectionRecord(id=row["id"], name=row["name"], created_at=row["created_at"])

            now = _utc_now_iso()
            conn.execute(
                "INSERT INTO collections (id, name, created_at) VALUES (?, ?, ?)",
                (collection_id, display_name, now),
            )
            return CollectionRecord(id=collection_id, name=display_name, created_at=now)

    def collection_exists(self, collection_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM collections WHERE id = ?",
                (collection_id,),
            ).fetchone()
            return row is not None

    def list_collections(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.name, c.created_at, COUNT(i.id) AS image_count
                FROM collections c
                LEFT JOIN images i ON i.collection_id = c.id
                GROUP BY c.id, c.name, c.created_at
                ORDER BY c.created_at ASC, c.id ASC
                """
            ).fetchall()
            return [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "created_at": row["created_at"],
                    "image_count": int(row["image_count"]),
                }
                for row in rows
            ]

    def insert_image(self, record: ImageRecord) -> ImageRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO images (
                    id, collection_id, filename, label, file_path,
                    width, height, trad_faiss_id, deep_faiss_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.collection_id,
                    record.filename,
                    record.label,
                    record.file_path,
                    record.width,
                    record.height,
                    record.trad_faiss_id,
                    record.deep_faiss_id,
                    record.created_at,
                ),
            )
        return record

    def list_images(self, collection_id: str) -> list[ImageRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM images
                WHERE collection_id = ?
                ORDER BY created_at ASC, filename ASC
                """,
                (collection_id,),
            ).fetchall()
            return [self._row_to_image(row) for row in rows]

    def get_image(self, image_id: str) -> ImageRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
            return self._row_to_image(row) if row is not None else None

    def get_images_by_faiss_ids(
        self, collection_id: str, approach: ApproachName, faiss_ids: list[int]
    ) -> dict[int, ImageRecord]:
        if not faiss_ids:
            return {}
        col_name = "trad_faiss_id" if approach == "traditional" else "deep_faiss_id"
        placeholders = ",".join("?" for _ in faiss_ids)
        query = f"""
            SELECT * FROM images
            WHERE collection_id = ? AND {col_name} IN ({placeholders})
        """
        with self._connect() as conn:
            rows = conn.execute(query, (collection_id, *faiss_ids)).fetchall()

        mapping: dict[int, ImageRecord] = {}
        for row in rows:
            rec = self._row_to_image(row)
            key = rec.trad_faiss_id if approach == "traditional" else rec.deep_faiss_id
            if key is not None:
                mapping[key] = rec
        return mapping

    def update_faiss_ids(self, image_id: str, trad_faiss_id: int, deep_faiss_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE images
                SET trad_faiss_id = ?, deep_faiss_id = ?
                WHERE id = ?
                """,
                (trad_faiss_id, deep_faiss_id, image_id),
            )

    def delete_collection(self, collection_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM collections WHERE id = ?", (collection_id,))
            return cur.rowcount > 0
