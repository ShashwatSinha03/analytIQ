"""Dataset parsing and reading engine for CSV and Excel files."""

from pathlib import Path
from typing import Optional, Tuple
import pandas as pd
from app.core.config import get_settings
from app.core.exceptions import (
    DatasetProcessingException,
    FileValidationException,
    RowLimitExceededException,
)
from app.core.logging import get_logger
from app.ingestion.validators import detect_csv_encoding

logger = get_logger(__name__)


def read_csv_dataset(file_path: Path) -> pd.DataFrame:
    """Safely parse a CSV file into a pandas DataFrame without mutating the source.

    Streams and enforces row count limits during chunk reading to avoid
    loading excessively large files into memory.
    """
    encoding = detect_csv_encoding(file_path)
    settings = get_settings()

    try:
        # Determine chunk size safely bounded by configured maximum
        chunk_size = min(10000, settings.MAX_DATASET_ROWS + 1)
        chunks = []
        total_rows = 0

        # Read in chunks to enforce row limit before exhausting server memory
        reader = pd.read_csv(
            file_path,
            encoding=encoding,
            on_bad_lines="error",
            chunksize=chunk_size,
            low_memory=False,
        )

        for chunk in reader:
            total_rows += len(chunk)
            if total_rows > settings.MAX_DATASET_ROWS:
                raise RowLimitExceededException(
                    f"Dataset row count exceeds maximum limit of {settings.MAX_DATASET_ROWS:,} rows."
                )
            chunks.append(chunk)

        if not chunks or total_rows == 0:
            raise FileValidationException("Dataset contains no data rows (empty dataset).")

        df = pd.concat(chunks, ignore_index=True)
    except pd.errors.EmptyDataError:
        raise FileValidationException("CSV file contains no data or is empty.")
    except pd.errors.ParserError as err:
        raise FileValidationException(f"Malformed CSV content: {str(err)}")
    except (FileValidationException, RowLimitExceededException):
        raise
    except Exception as err:
        raise DatasetProcessingException(f"Failed to read CSV file: {str(err)}")

    if len(df) == 0:
        raise FileValidationException("Dataset contains no data rows (empty dataset).")

    return df


def read_excel_dataset(
    file_path: Path, sheet_name: Optional[str] = None
) -> Tuple[pd.DataFrame, str]:
    """Safely parse an Excel (.xlsx) file into a pandas DataFrame.

    If sheet_name is not provided, defaults to the first available worksheet.
    Enforces row count limits before parsing the entire sheet.
    Returns (df, selected_sheet_name).
    """
    try:
        excel_file = pd.ExcelFile(file_path, engine="openpyxl")
    except Exception as err:
        raise FileValidationException(f"Unable to read Excel workbook: {str(err)}")

    available_sheets = excel_file.sheet_names
    if not available_sheets:
        raise FileValidationException("Excel workbook contains no sheets.")

    # Determine target sheet
    if sheet_name:
        if sheet_name not in available_sheets:
            raise FileValidationException(
                f"Sheet '{sheet_name}' does not exist in workbook. Available sheets: {', '.join(available_sheets)}"
            )
        target_sheet = sheet_name
    else:
        target_sheet = available_sheets[0]

    settings = get_settings()
    try:
        # Enforce row limit by parsing at most MAX_DATASET_ROWS + 1 rows
        df = excel_file.parse(sheet_name=target_sheet, nrows=settings.MAX_DATASET_ROWS + 1)
    except Exception as err:
        raise DatasetProcessingException(f"Failed to parse sheet '{target_sheet}': {str(err)}")

    if len(df) == 0 or (df.empty and len(df.columns) == 0):
        raise FileValidationException(f"Excel sheet '{target_sheet}' is empty.")

    if len(df) > settings.MAX_DATASET_ROWS:
        raise RowLimitExceededException(
            f"Dataset row count exceeds maximum limit of {settings.MAX_DATASET_ROWS:,} rows."
        )

    return df, target_sheet
