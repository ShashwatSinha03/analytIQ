"""Physical file storage abstraction and local filesystem implementation."""

import os
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO, Union
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageBackend(ABC):
    """Abstract base class defining physical file storage operations."""

    @abstractmethod
    def save_file(self, dataset_id: str, source: Union[Path, BinaryIO], extension: str) -> str:
        """Save a file into storage and return its internal storage reference."""
        pass

    @abstractmethod
    def get_file_path(self, dataset_id: str, extension: str) -> Path:
        """Get the filesystem path for reading the dataset file."""
        pass

    @abstractmethod
    def delete_file(self, dataset_id: str, extension: str) -> bool:
        """Safely delete the stored file from storage."""
        pass

    @abstractmethod
    def file_exists(self, dataset_id: str, extension: str) -> bool:
        """Check if a file exists in storage."""
        pass


class LocalFileStorage(StorageBackend):
    """Local filesystem storage implementation with directory traversal protection."""

    def __init__(self, base_dir: Union[str, Path, None] = None):
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.DATA_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, dataset_id: str, extension: str) -> Path:
        clean_ext = extension.lstrip(".").lower()
        # Enforce generated dataset_id format to prevent path traversal
        filename = f"{dataset_id}.{clean_ext}"
        target_path = (self.base_dir / filename).resolve()

        if not target_path.is_relative_to(self.base_dir):
            raise ValueError(f"Path traversal attempt detected for dataset_id: {dataset_id}")

        return target_path

    def save_file(self, dataset_id: str, source: Union[Path, BinaryIO], extension: str) -> str:
        target_path = self._resolve_safe_path(dataset_id, extension)

        if isinstance(source, Path):
            # Move or copy from temporary file
            shutil.copy2(source, target_path)
        else:
            # Stream from file-like object
            with open(target_path, "wb") as dst:
                shutil.copyfileobj(source, dst, length=1024 * 1024)

        logger.info("Persisted original dataset file for dataset_id: %s (format: %s)", dataset_id, extension)
        return target_path.name

    def get_file_path(self, dataset_id: str, extension: str) -> Path:
        target_path = self._resolve_safe_path(dataset_id, extension)
        if not target_path.exists():
            raise FileNotFoundError(f"Storage file for dataset_id '{dataset_id}' does not exist.")
        return target_path

    def delete_file(self, dataset_id: str, extension: str) -> bool:
        try:
            target_path = self._resolve_safe_path(dataset_id, extension)
            if target_path.exists():
                target_path.unlink()
                logger.info("Deleted dataset storage file for dataset_id: %s", dataset_id)
                return True
            return False
        except Exception as err:
            logger.error("Failed to delete storage file for dataset_id %s: %s", dataset_id, err)
            return False

    def file_exists(self, dataset_id: str, extension: str) -> bool:
        try:
            target_path = self._resolve_safe_path(dataset_id, extension)
            return target_path.exists()
        except Exception:
            return False
