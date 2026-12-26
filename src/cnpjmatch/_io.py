"""Strict textual schemas for CSV and Parquet."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from ._core import Record


@dataclass(frozen=True, slots=True)
class Columns:
    """Input column mapping. Trade name is optional."""

    id: str = "id"
    cnpj: str = "cnpj"
    name: str = "name"
    municipality: str = "municipality"
    trade_name: str = "trade_name"

    def __post_init__(self) -> None:
        values = (self.id, self.cnpj, self.name, self.municipality, self.trade_name)
        if any(not isinstance(value, str) or not value for value in values):
            raise ValueError("Column names must be nonempty strings")
        if len(set(values)) != len(values):
            raise ValueError("Column mapping names must be distinct")


def _select(headers: list[str], columns: Columns) -> list[str]:
    if len(set(headers)) != len(headers):
        raise ValueError("Duplicate input column names")
    required = [columns.id, columns.cnpj, columns.name, columns.municipality]
    missing = [field for field in required if field not in headers]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    return required + ([columns.trade_name] if columns.trade_name in headers else [])


def _record(row: dict[str, object], columns: Columns) -> Record:
    def field(name: str) -> str | None:
        value = row.get(name)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{name} must be text or null; numeric identifiers are not accepted")
        return value

    return Record(
        id=field(columns.id) or "",
        cnpj=field(columns.cnpj),
        name=field(columns.name),
        municipality=field(columns.municipality),
        trade_name=field(columns.trade_name),
    )


def load_records(path: str | Path, *, columns: Columns = Columns()) -> list[Record]:
    """Read an input without modifying it. Preserve textual identifiers and leading zeros."""
    source = Path(path)
    if source.suffix.lower() == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, strict=True)
            if reader.fieldnames is None:
                raise ValueError("CSV requires a header")
            selected = _select(list(reader.fieldnames), columns)
            records = []
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Malformed CSV row {reader.line_num}")
                records.append(_record({key: row[key] for key in selected}, columns))
            return records
    if source.suffix.lower() == ".parquet":
        import pyarrow as pa  # type: ignore[import-untyped]
        import pyarrow.parquet as pq  # type: ignore[import-untyped]

        parquet = pq.ParquetFile(source)
        try:
            schema = parquet.schema_arrow
            selected = _select(schema.names, columns)
            for name in selected:
                dtype = schema.field(name).type
                if not (
                    pa.types.is_string(dtype)
                    or pa.types.is_large_string(dtype)
                    or pa.types.is_null(dtype)
                    or (
                        pa.types.is_dictionary(dtype)
                        and (
                            pa.types.is_string(dtype.value_type)
                            or pa.types.is_large_string(dtype.value_type)
                        )
                    )
                ):
                    raise ValueError(f"Parquet column {name!r} must have a textual or null type")
            return [_record(row, columns) for row in parquet.read(columns=selected).to_pylist()]
        finally:
            parquet.close()
    raise ValueError("Input must be a .csv or .parquet file")
