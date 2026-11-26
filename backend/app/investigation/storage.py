"""Investigation persistence abstraction and local JSON implementation."""

import json
from abc import ABC, abstractmethod
from pathlib import Path
import threading
from typing import List, Optional, Union

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.investigation import InvestigationRecord

logger = get_logger(__name__)


class InvestigationStore(ABC):
    """Abstract interface for storing and retrieving investigation records."""

    @abstractmethod
    def save(self, record: InvestigationRecord) -> None:
        """Persist an investigation record."""
        pass

    @abstractmethod
    def get(self, investigation_id: str) -> Optional[InvestigationRecord]:
        """Retrieve an investigation record by identifier."""
        pass

    @abstractmethod
    def list_by_dataset(self, dataset_id: str) -> List[InvestigationRecord]:
        """List all investigations associated with a dataset."""
        pass

    @abstractmethod
    def list_all(self) -> List[InvestigationRecord]:
        """List all investigation records."""
        pass

    @abstractmethod
    def delete(self, investigation_id: str) -> bool:
        """Delete an investigation record."""
        pass

    @abstractmethod
    def exists(self, investigation_id: str) -> bool:
        """Check whether an investigation record exists."""
        pass


class LocalInvestigationStore(InvestigationStore):
    """Thread-safe, atomic JSON file persistence for investigation records with path traversal protection."""

    def __init__(self, base_dir: Union[str, Path, None] = None):
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.INVESTIGATION_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.Lock()

    def _get_path(self, investigation_id: str) -> Path:
        target = (self.base_dir / f"{investigation_id}.json").resolve()
        if not target.is_relative_to(self.base_dir):
            raise ValueError(f"Path traversal detected for investigation_id: {investigation_id}")
        return target

    def save(self, record: InvestigationRecord) -> None:
        """Atomically persist investigation record as JSON with thread synchronization."""
        target_path = self._get_path(record.investigation_id)
        temp_path = target_path.with_name(f"{target_path.stem}_{threading.get_ident()}.tmp")

        with self._write_lock:
            try:
                with open(temp_path, "w", encoding="utf-8") as f:
                    json.dump(record.model_dump(), f, indent=2, ensure_ascii=False)
                temp_path.replace(target_path)
                logger.info("Persisted investigation %s (status: %s)", record.investigation_id, record.status)
            except Exception as e:
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except Exception:
                        pass
                logger.error("Failed to persist investigation %s: %s", record.investigation_id, e)
                raise IOError(f"Could not save investigation record: {e}") from e

    def get(self, investigation_id: str) -> Optional[InvestigationRecord]:
        """Retrieve investigation record from storage."""
        target_path = self._get_path(investigation_id)
        if not target_path.exists():
            return None

        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return InvestigationRecord.model_validate(data)
        except Exception as e:
            logger.error("Failed to read investigation record %s: %s", investigation_id, e)
            return None

    def list_by_dataset(self, dataset_id: str) -> List[InvestigationRecord]:
        """Retrieve all investigations for a dataset, sorted newest first."""
        records = []
        for file_path in self.base_dir.glob("*.json"):
            if file_path.suffix == ".tmp":
                continue
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("dataset_id") == dataset_id:
                    records.append(InvestigationRecord.model_validate(data))
            except Exception as e:
                logger.warning("Skipping unreadable investigation file %s: %s", file_path, e)

        records.sort(key=lambda r: r.created_at, reverse=True)
        return records

    def list_all(self) -> List[InvestigationRecord]:
        """Retrieve all investigation records across datasets."""
        records = []
        for file_path in self.base_dir.glob("*.json"):
            if file_path.suffix == ".tmp":
                continue
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                records.append(InvestigationRecord.model_validate(data))
            except Exception as e:
                logger.warning("Skipping unreadable investigation file %s: %s", file_path, e)

        records.sort(key=lambda r: r.created_at, reverse=True)
        return records

    def delete(self, investigation_id: str) -> bool:
        """Delete an investigation record."""
        target_path = self._get_path(investigation_id)
        if target_path.exists():
            target_path.unlink()
            logger.info("Deleted investigation %s", investigation_id)
            return True
        return False

    def exists(self, investigation_id: str) -> bool:
        """Check if an investigation record exists."""
        return self._get_path(investigation_id).exists()
