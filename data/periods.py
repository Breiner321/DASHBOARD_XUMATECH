"""Utilidades de periodos trimestrales (sin dependencias de Flask).

Un periodo se representa como etiqueta "AAAA-Qn" y como índice entero
(año * 4 + trimestre - 1), que se usa para ordenar y como eje X de la regresión.
"""
from __future__ import annotations

import re
from datetime import date, datetime

_LABEL_RE = re.compile(r"^(\d{4})-Q([1-4])$")


def index_from_date(d: date | datetime) -> int:
    return d.year * 4 + (d.month - 1) // 3


def label_from_index(index: int) -> str:
    return f"{index // 4}-Q{index % 4 + 1}"


def index_from_label(label: str) -> int:
    match = _LABEL_RE.match(label.strip())
    if not match:
        raise ValueError(f"Periodo inválido: {label!r}. Formato esperado AAAA-Qn, p. ej. 2027-Q1")
    return int(match.group(1)) * 4 + int(match.group(2)) - 1


def start_date_from_index(index: int) -> date:
    return date(index // 4, (index % 4) * 3 + 1, 1)
