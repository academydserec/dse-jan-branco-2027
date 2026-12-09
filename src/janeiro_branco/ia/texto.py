"""Normalização de texto em português, usada pela busca e pelas proteções."""

from __future__ import annotations

import unicodedata


def sem_acento(texto: str) -> str:
    """Minúsculas e sem acentos: 'Ceará' -> 'ceara'."""
    decomposto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in decomposto if not unicodedata.combining(c))
