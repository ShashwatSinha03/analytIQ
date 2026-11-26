"""Validators for file extensions, content integrity, size, and encoding."""

import os
import zipfile
from pathlib import Path
from typing import Tuple
from fastapi import UploadFile
from app.core.config import get_settings
from app.core.exceptions import FileTooLargeException, FileValidationException
from app.core.logging import get_logger

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}
ZIP_MAGIC_BYTES = b"PK\x03\x04"


def sanitize_filename(filename: str) -> str:
    """Sanitize uploaded filename to prevent directory traversal and control-character injection."""
    if not filename:
        raise FileValidationException("Filename cannot be empty.")

    # Extract base filename without directory components
    clean_name = Path(filename).name.strip()

    # Strip null bytes and non-printable control characters
    clean_name = clean_name.replace("\x00", "").replace("\r", "").replace("\n", "")
    clean_name = "".join(c for c in clean_name if c.isprintable()).strip()

    # Prevent relative traversal tokens that might survive
    clean_name = clean_name.lstrip(".").strip()

    if not clean_name:
        raise FileValidationException("Filename is invalid or empty after sanitization.")

    # Bound maximum filename length
    if len(clean_name) > 255:
        suffix = Path(clean_name).suffix
        clean_name = clean_name[: 255 - len(suffix)] + suffix

    return clean_name


def validate_file_extension(filename: str) -> str:
    """Validate that the file extension is supported and return normalized extension."""
    if not filename:
        raise FileValidationException("Filename cannot be empty.")

    clean = sanitize_filename(filename)
    suffix = Path(clean).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise FileValidationException(
            f"Unsupported file format '{suffix}'. Only .csv and .xlsx files are supported."
        )
    return suffix.lstrip(".")


def validate_xlsx_content(file_path: Path) -> None:
    """Verify that file content is a valid, uncorrupted Excel (.xlsx) archive."""
    try:
        with open(file_path, "rb") as f:
            header = f.read(4)
            if header != ZIP_MAGIC_BYTES:
                raise FileValidationException(
                    "Corrupt or invalid Excel file. File does not match valid OpenXML format."
                )

        if not zipfile.is_zipfile(file_path):
            raise FileValidationException(
                "Corrupt Excel file. Archive integrity verification failed."
            )

        with zipfile.ZipFile(file_path, "r") as zf:
            infolist = zf.infolist()

            # Guard against archive entry flooding
            if len(infolist) > 1000:
                raise FileValidationException("Excel file contains too many archive entries (suspicious archive).")

            # Guard against zip bomb / excessive uncompressed size
            settings = get_settings()
            max_uncompressed_bytes = settings.MAX_UPLOAD_SIZE_BYTES * 5
            total_uncompressed = sum(info.file_size for info in infolist)
            if total_uncompressed > max_uncompressed_bytes:
                raise FileValidationException(
                    f"Excel file uncompressed size ({total_uncompressed // (1024 * 1024)} MB) "
                    f"exceeds safety threshold ({max_uncompressed_bytes // (1024 * 1024)} MB)."
                )

            # Guard against pathological compression ratios
            total_compressed = sum(info.compress_size for info in infolist)
            if total_compressed > 0 and (total_uncompressed / total_compressed) > 100.0:
                raise FileValidationException("Excel file exhibits suspicious compression ratio (potential zip bomb).")

            namelist = zf.namelist()
            # Valid xlsx files must contain workbook or content types XML
            if not any("workbook.xml" in name or "[Content_Types].xml" in name for name in namelist):
                raise FileValidationException(
                    "Invalid Excel file structure. Missing required workbook definitions."
                )
    except FileValidationException:
        raise
    except zipfile.BadZipFile:
        raise FileValidationException("Corrupt Excel file: bad zip archive.")
    except Exception as err:
        raise FileValidationException(f"Failed to validate Excel file contents: {str(err)}")


def detect_csv_encoding(file_path: Path) -> str:
    """Detect workable encoding for a CSV file without loading entire file into memory."""
    encodings_to_try = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]

    # Read a sample chunk
    with open(file_path, "rb") as f:
        sample = f.read(64 * 1024)

    if not sample:
        raise FileValidationException("Uploaded file is empty (0 bytes).")

    # Detect binary data disguised as CSV (presence of null bytes)
    if b"\x00" in sample:
        raise FileValidationException(
            "Invalid CSV file content. Binary data detected."
        )

    for enc in encodings_to_try:
        try:
            sample.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue

    # Fallback to latin-1 which can decode any byte sequence
    return "latin-1"


def stream_upload_to_temp(upload_file: UploadFile, temp_path: Path) -> int:
    """Stream uploaded file to a temporary file while enforcing max size limit.

    Returns the total bytes written.
    """
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    bytes_written = 0
    chunk_size = 1024 * 1024  # 1MB chunks

    try:
        with open(temp_path, "wb") as f:
            while True:
                chunk = upload_file.file.read(chunk_size)
                if not chunk:
                    break
                bytes_written += len(chunk)
                if bytes_written > max_bytes:
                    raise FileTooLargeException(
                        f"File size exceeds maximum allowed limit of {max_bytes // (1024 * 1024)} MB."
                    )
                f.write(chunk)
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise

    if bytes_written == 0:
        if temp_path.exists():
            temp_path.unlink()
        raise FileValidationException("Uploaded file is empty (0 bytes).")

    return bytes_written
