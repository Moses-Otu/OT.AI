"""The fixed list of conversions a mapping may use, and the function that applies them.

Conversions named lookup_* and identifier_for_system only trim here. Resolving a value to a canonical
row needs the database, so the loaders do it with app.modules.identity.service.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import polars as pl

from app.modules.mapping.models import MappingField

HOURS = pl.Decimal(12, 4)


def _date(value: pl.Expr, options: dict) -> pl.Expr:
    return value.str.to_date(options["format"], strict=False)


def _datetime(value: pl.Expr, options: dict) -> pl.Expr:
    return value.str.to_datetime(options["format"], strict=False)


def _time(value: pl.Expr, options: dict) -> pl.Expr:
    return value.str.to_time(options["format"], strict=False)


def _decimal(value: pl.Expr, options: dict) -> pl.Expr:
    if thousands := options.get("thousands"):
        value = value.str.replace_all(thousands, "", literal=True)
    if (point := options.get("decimal", ".")) != ".":
        value = value.str.replace_all(point, ".", literal=True)
    return value.cast(pl.Decimal(20, 4), strict=False)


CONVERSIONS: dict[str, Callable[[pl.Expr, dict], pl.Expr]] = {
    "trim": lambda value, _: value,
    "parse_date": _date,
    "parse_datetime": _datetime,
    "parse_time": _time,
    "parse_decimal": _decimal,
    "parse_integer": lambda value, _: value.cast(pl.Int64, strict=False),
    "minutes_to_hours": lambda value, options: (_decimal(value, options) / 60).cast(HOURS),
    "constant": lambda _, options: pl.lit(options["value"]),
    "lookup_employee": lambda value, _: value,
    "lookup_code": lambda value, _: value,
    "identifier_for_system": lambda value, _: value,
}


@dataclass
class Row:
    """One source row: its text, its converted values by "table.field", and any problems found."""

    number: int
    raw: dict[str, str | None]
    values: dict[str, Any]
    errors: list[tuple[str, str | None]] = field(default_factory=list)
    warnings: list[tuple[str, str | None]] = field(default_factory=list)


def target_name(mapped: MappingField) -> str:
    """Name of the converted value. One file can hold identifiers for several systems."""
    name = f"{mapped.target_table}.{mapped.target_field}"
    if mapped.conversion == "identifier_for_system":
        name += f":{mapped.conversion_options['source_system']}"
    return name


def convert(frame: pl.DataFrame, fields: list[MappingField]) -> list[Row]:
    """Applies an approved mapping. A value that cannot be read becomes an error on its row."""
    cleaned = frame.with_columns(
        pl.when(pl.all().str.strip_chars() == "").then(None).otherwise(pl.all().str.strip_chars()).name.keep()
    )
    mapped = [f for f in fields if f.decision == "mapped"]
    converted = cleaned.select(
        CONVERSIONS[f.conversion](
            pl.col(f.source_name) if f.source_name else pl.lit(None), f.conversion_options or {}
        ).alias(target_name(f))
        for f in mapped
    )
    if converted.height != frame.height:  # only constants were mapped
        converted = pl.concat([converted] * frame.height)
    rows = [
        Row(number, raw, values)
        for number, (raw, values) in enumerate(
            zip(cleaned.iter_rows(named=True), converted.iter_rows(named=True), strict=True), start=1
        )
    ]
    for f in mapped:
        if f.source_name:
            for row in rows:
                if row.raw[f.source_name] is not None and row.values[target_name(f)] is None:
                    row.errors.append(("unreadable_value", f.source_name))
    return rows
