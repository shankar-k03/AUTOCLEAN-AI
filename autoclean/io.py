"""Safe loading of uploaded datasets (CSV, XLS, XLSX).

Everything here is UI-independent so it can be unit-tested and reused.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import pandas as pd

SUPPORTED_EXTENSIONS = (".csv", ".xlsx", ".xls")
DEFAULT_MAX_MB = 200
_CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


class DatasetLoadError(Exception):
    """Raised with a user-friendly message when a file cannot be loaded."""


@dataclass
class LoadedDataset:
    df: pd.DataFrame
    filename: str
    size_bytes: int
    file_type: str
    sheet: str | None = None
    sheets: list[str] = field(default_factory=list)
    encoding: str | None = None
    warnings: list[str] = field(default_factory=list)


def _read_bytes(source: bytes | BinaryIO | Path | str) -> bytes:
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    if isinstance(source, (str, Path)):
        return Path(source).read_bytes()
    if hasattr(source, "getvalue"):
        return source.getvalue()
    return source.read()


def sanitize_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Make column names strings, trimmed, non-empty and unique."""
    notes: list[str] = []
    seen: dict[str, int] = {}
    new_names: list[str] = []
    for i, col in enumerate(df.columns, start=1):
        name = str(col).strip()
        if not name or re.match(r"^Unnamed: \d+(_level_\d+)?$", name):
            name = ""
        if not name:
            name = f"column_{i}"
            notes.append(f"Column {i} had no name and was renamed to '{name}'.")
        base = name
        if base in seen:
            seen[base] += 1
            name = f"{base}_{seen[base]}"
            notes.append(f"Duplicate column name '{base}' renamed to '{name}'.")
        else:
            seen[base] = 1
        new_names.append(name)
    out = df.copy()
    out.columns = new_names
    return out, notes


def list_sheets(source: bytes | BinaryIO | Path | str, filename: str) -> list[str]:
    ext = Path(filename).suffix.lower()
    if ext not in (".xlsx", ".xls"):
        return []
    try:
        engine = "openpyxl" if ext == ".xlsx" else "xlrd"
        return list(pd.ExcelFile(io.BytesIO(_read_bytes(source)), engine=engine).sheet_names)
    except Exception as exc:  # noqa: BLE001
        raise DatasetLoadError(_excel_error(exc)) from exc


def _excel_error(exc: Exception) -> str:
    return (
        "This Excel file could not be read. It may be corrupted, password-protected, "
        f"or not a real Excel file. ({type(exc).__name__})"
    )


def load_dataset(
    source: bytes | BinaryIO | Path | str,
    filename: str,
    sheet_name: str | int | None = None,
    max_mb: float = DEFAULT_MAX_MB,
) -> LoadedDataset:
    """Load a CSV / XLS / XLSX file into a DataFrame with validation."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DatasetLoadError(
            f"Unsupported file type '{ext or 'unknown'}'. "
            f"Please upload one of: {', '.join(SUPPORTED_EXTENSIONS)}."
        )

    data = _read_bytes(source)
    size = len(data)
    if size == 0:
        raise DatasetLoadError("The file is empty (0 bytes).")
    if size > max_mb * 1024 * 1024:
        raise DatasetLoadError(
            f"The file is {size / 1024 / 1024:.1f} MB, above the {max_mb:.0f} MB limit."
        )

    warnings: list[str] = []
    encoding: str | None = None
    sheets: list[str] = []
    sheet_used: str | None = None

    if ext == ".csv":
        df, encoding = _read_csv(data, warnings)
        file_type = "CSV"
    else:
        engine = "openpyxl" if ext == ".xlsx" else "xlrd"
        file_type = "Excel (.xlsx)" if ext == ".xlsx" else "Excel (.xls)"
        try:
            xls = pd.ExcelFile(io.BytesIO(data), engine=engine)
            sheets = list(xls.sheet_names)
            target = sheets[0] if sheet_name is None else sheet_name
            sheet_used = sheets[target] if isinstance(target, int) else target
            df = xls.parse(target)
        except (ValueError, KeyError) as exc:
            raise DatasetLoadError(f"Sheet '{sheet_name}' was not found in this workbook.") from exc
        except Exception as exc:  # noqa: BLE001
            raise DatasetLoadError(_excel_error(exc)) from exc
        if len(sheets) > 1:
            warnings.append(f"Workbook has {len(sheets)} sheets; using '{sheet_used}'.")

    if df.shape[1] == 0 or df.shape[0] == 0:
        raise DatasetLoadError("The file has no data rows or no columns.")

    df, notes = sanitize_columns(df)
    warnings.extend(notes)

    return LoadedDataset(
        df=df,
        filename=filename,
        size_bytes=size,
        file_type=file_type,
        sheet=sheet_used,
        sheets=sheets,
        encoding=encoding,
        warnings=warnings,
    )


def _read_csv(data: bytes, warnings: list[str]) -> tuple[pd.DataFrame, str]:
    last_error: Exception | None = None
    for enc in _CSV_ENCODINGS:
        try:
            df = pd.read_csv(io.BytesIO(data), encoding=enc)
            if enc not in ("utf-8-sig", "utf-8"):
                warnings.append(f"File was not UTF-8; decoded as {enc}. Check special characters.")
            return df, enc
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
        except pd.errors.EmptyDataError as exc:
            raise DatasetLoadError("The CSV file contains no data.") from exc
        except pd.errors.ParserError:
            # Try delimiter sniffing, then skip malformed lines as a last resort.
            try:
                df = pd.read_csv(io.BytesIO(data), encoding=enc, sep=None, engine="python")
                warnings.append("Delimiter was auto-detected.")
                return df, enc
            except Exception:  # noqa: BLE001
                try:
                    df = pd.read_csv(
                        io.BytesIO(data), encoding=enc, engine="python", on_bad_lines="skip"
                    )
                    warnings.append("Some malformed lines were skipped while reading the CSV.")
                    return df, enc
                except Exception as exc2:  # noqa: BLE001
                    last_error = exc2
                    break
    raise DatasetLoadError(
        f"The CSV file could not be parsed. ({type(last_error).__name__ if last_error else 'error'})"
    )
