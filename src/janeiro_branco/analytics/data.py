"""Acesso ao snapshot de dados da análise (``analise/dados``).

O snapshot é uma cópia versionada da camada gold (mais alguns *marts* de análise),
em Parquet. Quem só quer analisar não precisa rodar o pipeline de engenharia:
clona o repositório e já tem os dados.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import duckdb
import pandas as pd

from janeiro_branco import config

SNAPSHOT_DIR = Path(os.environ.get("JB_SNAPSHOT_DIR", config.PROJECT_ROOT / "analise" / "dados"))


def snapshot_dir() -> Path:
    return Path(os.environ.get("JB_SNAPSHOT_DIR", SNAPSHOT_DIR))


def tabelas() -> list[str]:
    return sorted(p.stem for p in snapshot_dir().glob("*.parquet"))


@lru_cache(maxsize=64)
def _load(name: str, root: str) -> pd.DataFrame:
    path = Path(root) / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} não existe. Gere o snapshot com `jb snapshot` (veja analise/README.md)."
        )
    return pd.read_parquet(path)


def carregar(name: str) -> pd.DataFrame:
    """Lê uma tabela do snapshot (com cache). Ex.: ``carregar('gold_suicidio_uf_ano')``."""
    return _load(name, str(snapshot_dir())).copy()


def metadados() -> dict:
    p = snapshot_dir() / "_snapshot.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def conectar() -> duckdb.DuckDBPyConnection:
    """Conexão DuckDB em memória com uma view para cada tabela do snapshot.

    Permite escrever SQL direto sobre os dados, como nos arquivos de ``analise/sql``.
    """
    con = duckdb.connect()
    for t in tabelas():
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{(snapshot_dir() / t).as_posix()}.parquet')")
    return con


def sql(query: str) -> pd.DataFrame:
    with conectar() as con:
        return con.execute(query).df()


def sql_arquivo(path: str | Path) -> pd.DataFrame:
    """Executa um arquivo .sql de ``analise/sql`` (a última instrução devolve o resultado)."""
    path = Path(path)
    if not path.is_absolute():
        path = config.PROJECT_ROOT / "analise" / "sql" / path
    return sql(path.read_text(encoding="utf-8"))


def _area_assinada(anel: list) -> float:
    """Fórmula do cadarço: > 0 = anti-horário, < 0 = horário (em lon/lat)."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0, *_), (x1, y1, *_) in zip(anel, anel[1:], strict=False)) / 2


def reorientar_para_d3(geo: dict) -> dict:
    """Coloca anéis externos no sentido HORÁRIO e buracos no anti-horário.

    O GeoJSON do IBGE segue a RFC 7946 (externo anti-horário), mas o d3-geo — usado pelo
    Plotly — interpreta essa orientação como "o globo inteiro menos o polígono" e pinta
    um retângulo no lugar do mapa.
    """
    def fix(poligono):
        out = []
        for i, anel in enumerate(poligono):
            horario = _area_assinada(anel) < 0
            externo = i == 0
            out.append(anel if horario == externo else anel[::-1])
        return out

    for f in geo["features"]:
        g = f["geometry"]
        if g["type"] == "Polygon":
            g["coordinates"] = fix(g["coordinates"])
        elif g["type"] == "MultiPolygon":
            g["coordinates"] = [fix(p) for p in g["coordinates"]]
    return geo


def geojson_uf() -> dict:
    """Malha das UFs (IBGE), já orientada para o Plotly. ``properties.codarea`` = código da UF."""
    geo = json.loads((snapshot_dir() / "geo" / "uf.json").read_text(encoding="utf-8"))
    return reorientar_para_d3(geo)
