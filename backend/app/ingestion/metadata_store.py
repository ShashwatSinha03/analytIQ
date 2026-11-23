"""Metadata persistence abstraction and local JSON implementation."""

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional, Union
from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.dataset import DatasetMetadata
from app.schemas.profiling import DatasetProfile

logger = get_logger(__name__)


class MetadataStore(ABC):
    """Abstract interface for storing and retrieving dataset catalog records and profiles."""

    @abstractmethod
    def save(self, metadata: DatasetMetadata, profile: DatasetProfile) -> None:
        """Persist dataset metadata and statistical profile."""
        pass

    @abstractmethod
    def get_metadata(self, dataset_id: str) -> Optional[DatasetMetadata]:
        """Retrieve metadata for a dataset by its identifier."""
        pass

    @abstractmethod
    def get_profile(self, dataset_id: str) -> Optional[DatasetProfile]:
        """Retrieve computed profile for a dataset by its identifier."""
        pass

    @abstractmethod
    def list_all(self) -> List[DatasetMetadata]:
        """List metadata for all ingested datasets."""
        pass

    @abstractmethod
    def delete(self, dataset_id: str) -> bool:
        """Delete stored metadata and profile for a dataset."""
        pass

    @abstractmethod
    def exists(self, dataset_id: str) -> bool:
        """Check whether metadata exists for a dataset."""
        pass


class LocalMetadataStore(MetadataStore):
    """Local JSON-backed metadata storage with atomic writes and path protection."""

    def __init__(self, base_dir: Union[str, Path, None] = None):
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.METADATA_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _meta_path(self, dataset_id: str) -> Path:
        target = (self.base_dir / f"{dataset_id}_meta.json").resolve()
        if not target.is_relative_to(self.base_dir):
            raise ValueError(f"Path traversal detected for dataset_id: {dataset_id}")
        return target

    def _profile_path(self, dataset_id: str) -> Path:
        target = (self.base_dir / f"{dataset_id}_profile.json").resolve()
        if not target.is_relative_to(self.base_dir):
            raise ValueError(f"Path traversal detected for dataset_id: {dataset_id}")
        return target

    def save(self, metadata: DatasetMetadata, profile: DatasetProfile) -> None:
        meta_file = self._meta_path(metadata.dataset_id)
        profile_file = self._profile_path(metadata.dataset_id)

        # Write metadata atomically
        temp_meta = meta_file.with_suffix(".tmp")
        temp_meta.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")
        temp_meta.replace(meta_file)

        # Write profile atomically
        temp_profile = profile_file.with_suffix(".tmp")
        temp_profile.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
        temp_profile.replace(profile_file)

        logger.info("Persisted metadata and profile for dataset_id: %s", metadata.dataset_id)

    def get_metadata(self, dataset_id: str) -> Optional[DatasetMetadata]:
        try:
            meta_file = self._meta_path(dataset_id)
        except ValueError:
            return None
        if not meta_file.exists():
            return None
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
            return DatasetMetadata.model_validate(data)
        except Exception as err:
            logger.error("Failed to parse metadata for dataset_id %s: %s", dataset_id, err)
            return None

    def get_profile(self, dataset_id: str) -> Optional[DatasetProfile]:
        try:
            profile_file = self._profile_path(dataset_id)
        except ValueError:
            return None
        if not profile_file.exists():
            return None
        try:
            data = json.loads(profile_file.read_text(encoding="utf-8"))
            return DatasetProfile.model_validate(data)
        except Exception as err:
            logger.error("Failed to parse profile for dataset_id %s: %s", dataset_id, err)
            return None

    def list_all(self) -> List[DatasetMetadata]:
        results: List[DatasetMetadata] = []
        for meta_file in self.base_dir.glob("*_meta.json"):
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                results.append(DatasetMetadata.model_validate(data))
            except Exception as err:
                logger.warning("Skipping corrupted metadata file %s: %s", meta_file.name, err)

        # Sort descending by upload timestamp
        results.sort(key=lambda d: d.upload_timestamp, reverse=True)
        return results

    def delete(self, dataset_id: str) -> bool:
        try:
            meta_file = self._meta_path(dataset_id)
            profile_file = self._profile_path(dataset_id)
        except ValueError:
            return False
        deleted = False

        if meta_file.exists():
            meta_file.unlink()
            deleted = True
        if profile_file.exists():
            profile_file.unlink()
            deleted = True

        if deleted:
            logger.info("Deleted metadata and profile for dataset_id: %s", dataset_id)
        return deleted

    def exists(self, dataset_id: str) -> bool:
        try:
            return self._meta_path(dataset_id).exists()
        except ValueError:
            return False
