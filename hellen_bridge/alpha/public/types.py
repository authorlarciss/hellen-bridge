"""Типы кольца объявлений: только данные, без поведения."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Identity:
    """Идентичность объекта: домен и вид."""

    domain: str
    kind: str
