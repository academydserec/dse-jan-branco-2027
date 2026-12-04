"""Gera o dicionário de dados (docs/DICIONARIO_DADOS.md) a partir do próprio código.

A documentação sai das mesmas estruturas que o pipeline usa (contratos da silver,
descrições da gold, checks de qualidade), então não fica desatualizada.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from janeiro_branco import config, quality
from janeiro_branco.extract.sources import REGISTRY
from janeiro_branco.load.warehouse import GOLD, SILVER_CONTRACTS


def _gold_columns(paths: config.Paths) -> dict[str, list[tuple[str, str]]]:
    if not paths.warehouse.exists():
        return {}
    with duckdb.connect(str(paths.warehouse), read_only=True) as con:
        rows = con.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns "
            "WHERE table_name LIKE 'gold_%' ORDER BY table_name, ordinal_position"
        ).fetchall()
    out: dict[str, list[tuple[str, str]]] = {}
    for t, c, typ in rows:
        out.setdefault(t, []).append((c, typ))
    return out


def write_data_dictionary(paths: config.Paths, out: Path | None = None) -> Path:
    out = out or config.PROJECT_ROOT / "docs" / "DICIONARIO_DADOS.md"
    cols = _gold_columns(paths)
    lines = [
        "# Dicionário de dados",
        "",
        "> Gerado automaticamente por `jb docs` a partir do código. Não edite à mão.",
        "",
        "## Fontes (bronze)",
        "",
        "| Fonte | Descrição | Arquivo | Granularidade | Diretórios FTP |",
        "|---|---|---|---|---|",
    ]
    for s in REGISTRY.values():
        lines.append(f"| `{s.name}` | {s.description} | `{s.prefix}…dbc` | {s.grain.value} | "
                     + "<br>".join(f"`{d}`" for d in s.dirs) + " |")
    lines += ["| `ibge` | SIDRA (população, estrutura etária, renda, Gini) e API de localidades | JSON | UF/município × ano | `apisidra.ibge.gov.br` |", ""]

    lines += ["## Silver (contratos)", "",
              "Cada dataset é lido com as colunas e tipos abaixo. Mudança de schema quebra o build.", ""]
    for name, contract in SILVER_CONTRACTS.items():
        lines += [f"### `silver_{name}`", "", "| Coluna | Tipo |", "|---|---|"]
        for c in contract.split(","):
            col, typ = c.strip().split(" ", 1)
            lines.append(f"| `{col}` | {typ} |")
        lines.append("")

    lines += ["## Gold", ""]
    for g in GOLD:
        lines += [f"### `{g.name}`", "", g.description, ""]
        if g.keys:
            lines += [f"Granularidade: uma linha por ({', '.join(f'`{k}`' for k in g.keys)}).", ""]
        if g.name in cols:
            lines += ["| Coluna | Tipo |", "|---|---|"] + [f"| `{c}` | {t} |" for c, t in cols[g.name]]
            lines.append("")

    lines += ["## Testes de qualidade", "", "| Check | Severidade | Regra |", "|---|---|---|"]
    lines += [f"| `{c.name}` | {c.severity} | {c.description} |" for c in quality.CHECKS]

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
