"""Exporta o snapshot de análise: gold + marts, do warehouse para ``analise/dados``.

É a ponte entre engenharia e análise: o time de dados roda o pipeline e publica
um snapshot versionado; quem analisa trabalha só com ele.
"""

from __future__ import annotations

import json
import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from janeiro_branco import config
from janeiro_branco.analytics.data import snapshot_dir
from janeiro_branco.load import warehouse

log = logging.getLogger(__name__)

# Taxa por faixa etária: numerador e denominador da MESMA cobertura (UF/ano)
_MART_FAIXA = """
WITH cob AS (SELECT DISTINCT cod_uf, ano FROM silver_cobertura WHERE fonte = '{fonte}'),
pop AS (
    SELECT p.ano, e.faixa_etaria, SUM(p.populacao * e.proporcao) AS populacao
    FROM silver_populacao p
    JOIN silver_estrutura_etaria e ON e.cod_uf = p.cod_uf AND e.ano = p.ano
    JOIN cob c ON c.cod_uf = p.cod_uf AND c.ano = p.ano
    GROUP BY ALL
), ev AS (
    SELECT t.ano, t.faixa_etaria, COUNT(*) AS eventos
    FROM {tabela} t JOIN cob c ON c.cod_uf = t.cod_uf_res AND c.ano = t.ano
    GROUP BY ALL
)
SELECT p.ano, p.faixa_etaria, COALESCE(ev.eventos, 0) AS {nome_eventos},
       ROUND(p.populacao) AS populacao,
       ROUND(COALESCE(ev.eventos, 0) * 1e5 / p.populacao, 2) AS taxa_100k
FROM pop p LEFT JOIN ev USING (ano, faixa_etaria)
ORDER BY p.ano, p.faixa_etaria
"""

MARTS = {
    "mart_suicidio_faixa_etaria": _MART_FAIXA.format(
        fonte="sim", tabela="silver_suicidios", nome_eventos="obitos"),
    "mart_autoprovocada_faixa_etaria": _MART_FAIXA.format(
        fonte="sinan", tabela="silver_autoprovocada", nome_eventos="notificacoes"),
    "dim_uf": "SELECT * FROM dim_uf ORDER BY cod_uf",
}


def _cobertura(con: duckdb.DuckDBPyConnection) -> dict:
    rows = con.execute(
        "SELECT fonte, MIN(ano), MAX(ano), COUNT(DISTINCT cod_uf) FROM silver_cobertura GROUP BY 1 ORDER BY 1"
    ).fetchall()
    return {f: {"ano_inicial": a, "ano_final": b, "ufs": n} for f, a, b, n in rows}


def exportar(paths: config.Paths | None = None, destino: Path | None = None) -> dict:
    """Gera o snapshot e devolve os metadados gravados em ``_snapshot.json``."""
    paths = paths or config.Paths()
    destino = Path(destino or snapshot_dir())
    destino.mkdir(parents=True, exist_ok=True)
    if not paths.warehouse.exists():
        raise FileNotFoundError(f"warehouse não encontrado em {paths.warehouse}: rode `jb run` antes")

    # As views silver apontam para os Parquet da silver; reabrimos com elas registradas
    con = duckdb.connect(str(paths.warehouse))
    try:
        warehouse.register_silver(con, paths)
        linhas = {}
        for g in warehouse.GOLD:
            out = (destino / f"{g.name}.parquet").as_posix()
            con.execute(f"COPY {g.name} TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            linhas[g.name] = con.execute(f"SELECT COUNT(*) FROM {g.name}").fetchone()[0]
        for name, sql in MARTS.items():
            out = (destino / f"{name}.parquet").as_posix()
            con.execute(f"COPY ({sql}) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            linhas[name] = con.execute(f"SELECT COUNT(*) FROM read_parquet('{out}')").fetchone()[0]
        cobertura = _cobertura(con)
    finally:
        con.close()

    qualidade = paths.gold / "_qualidade.json"
    if qualidade.exists():
        shutil.copy(qualidade, destino / "_qualidade.json")

    meta = {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "origem": "pipeline janeiro_branco (camada gold)",
        "cobertura": cobertura,
        "tabelas": linhas,
        "padrao_taxa_padronizada": f"Brasil {config.STANDARD_POPULATION_YEAR}",
        "periodos_pandemia": {"pre": config.PRE_PANDEMIC_YEARS, "pos": config.POST_PANDEMIC_YEARS},
    }
    (destino / "_snapshot.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("snapshot: %d tabelas em %s", len(linhas), destino)
    return meta
