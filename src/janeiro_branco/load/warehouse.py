"""Silver -> Gold: modelagem analítica no DuckDB, exportada em Parquet/CSV.

Dois conceitos sustentam esta camada:

* **Contrato da silver** (``SILVER_CONTRACTS``): cada dataset silver vira uma view
  com colunas e tipos explícitos. Se um transform mudar o schema, o build quebra
  aqui — e não silenciosamente no dashboard. Dataset ausente (fonte não
  extraída) vira uma tabela vazia com o mesmo schema, então a gold sempre compila.
* **Cobertura** (``silver_cobertura``): registra quais fonte/UF/ano/mês foram de
  fato processados. Indicadores só são calculados onde há cobertura, evitando
  "zeros" falsos em recortes parciais.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import duckdb

from janeiro_branco import config, reference

log = logging.getLogger(__name__)

PRE = config.PRE_PANDEMIC_YEARS
POS = config.POST_PANDEMIC_YEARS

SILVER_CONTRACTS: dict[str, str] = {
    "suicidios": "ano BIGINT, mes BIGINT, cid10 VARCHAR, cid10_3 VARCHAR, metodo VARCHAR, "
                 "cod_mun_res VARCHAR, cod_uf_res VARCHAR, idade BIGINT, faixa_etaria VARCHAR, sexo VARCHAR, "
                 "raca_cor VARCHAR, estado_civil VARCHAR, escolaridade VARCHAR, local_ocorrencia VARCHAR",
    "autoprovocada": "ano BIGINT, cod_uf_res VARCHAR, cod_mun_res VARCHAR, idade BIGINT, faixa_etaria VARCHAR, "
                     "sexo VARCHAR, raca_cor VARCHAR, local_ocorrencia VARCHAR, meio_principal VARCHAR, "
                     "reincidente BOOLEAN, obito_por_violencia BOOLEAN",
    "internacoes": "ano BIGINT, mes BIGINT, cnes VARCHAR, cod_mun_res VARCHAR, cod_uf_res VARCHAR, "
                   "cod_uf_atend VARCHAR, cid10 VARCHAR, grupo_cid VARCHAR, leito_psiquiatrico BOOLEAN, "
                   "carater VARCHAR, idade BIGINT, faixa_etaria VARCHAR, sexo VARCHAR, raca_cor VARCHAR, "
                   "dias_permanencia BIGINT, valor_total DOUBLE, obito BOOLEAN",
    "raas": "ano BIGINT, mes BIGINT, cnes VARCHAR, cod_mun_caps VARCHAR, cod_uf_caps VARCHAR, cod_mun_res VARCHAR, "
            "cod_uf_res VARCHAR, paciente_id VARCHAR, faixa_etaria VARCHAR, sexo VARCHAR, grupo_cid VARCHAR, "
            "atendimentos BIGINT, situacao_rua BOOLEAN",
    "caps": "cnes VARCHAR, cod_mun VARCHAR, cod_uf VARCHAR, competencia VARCHAR, vinculo_sus BOOLEAN",
    "leitos": "cnes VARCHAR, cod_mun VARCHAR, cod_uf VARCHAR, competencia VARCHAR, cod_leito VARCHAR, "
              "tipo_leito VARCHAR, qt_existente BIGINT, qt_sus BIGINT",
    "populacao": "cod_uf VARCHAR, ano BIGINT, populacao BIGINT, fonte VARCHAR",
    "populacao_municipio": "cod_mun VARCHAR, ano BIGINT, populacao BIGINT, fonte VARCHAR",
    "estrutura_etaria": "cod_uf VARCHAR, ano BIGINT, faixa_etaria VARCHAR, proporcao DOUBLE",
    "socioeconomico": "cod_uf VARCHAR, ano BIGINT, renda_domiciliar_pc DOUBLE, gini DOUBLE",
    "municipios": "cod_mun VARCHAR, nome_municipio VARCHAR, cod_uf VARCHAR",
    "cobertura": "fonte VARCHAR, cod_uf VARCHAR, ano BIGINT, mes BIGINT",
}


@dataclass(frozen=True)
class GoldTable:
    name: str
    description: str
    sql: str
    keys: tuple[str, ...] = ()  # granularidade: usada no teste de unicidade


GOLD: list[GoldTable] = [
    GoldTable(
        "gold_suicidio_uf_ano",
        "Óbitos por suicídio (X60–X84) e taxa bruta por 100 mil hab., por UF de residência e ano.",
        """
        SELECT u.cod_uf, u.sigla_uf, u.nome_uf, u.regiao, p.ano,
               COALESCE(o.obitos, 0) AS obitos, p.populacao,
               ROUND(COALESCE(o.obitos, 0) * 1e5 / p.populacao, 2) AS taxa_100k
        FROM (SELECT DISTINCT cod_uf, ano FROM silver_cobertura WHERE fonte = 'sim') c
        JOIN silver_populacao p USING (cod_uf, ano)
        JOIN dim_uf u USING (cod_uf)
        LEFT JOIN (SELECT cod_uf_res AS cod_uf, ano, COUNT(*) AS obitos
                   FROM silver_suicidios WHERE cod_uf_res IS NOT NULL GROUP BY ALL) o
               ON o.cod_uf = p.cod_uf AND o.ano = p.ano
        ORDER BY p.ano, u.cod_uf
        """,
        keys=("cod_uf", "ano"),
    ),
    GoldTable(
        "gold_suicidio_padronizada_uf_ano",
        "Taxa de suicídio padronizada por idade (método direto; padrão = Brasil "
        f"{config.STANDARD_POPULATION_YEAR}). Permite comparar UFs com pirâmides etárias diferentes.",
        f"""
        WITH pop_faixa AS (
            SELECT p.cod_uf, p.ano, e.faixa_etaria, p.populacao * e.proporcao AS pop
            FROM silver_populacao p
            JOIN silver_estrutura_etaria e ON e.cod_uf = p.cod_uf AND e.ano = p.ano
        ), obitos_faixa AS (
            SELECT cod_uf_res AS cod_uf, ano, faixa_etaria, COUNT(*) AS obitos
            FROM silver_suicidios WHERE faixa_etaria <> 'Ignorada' GROUP BY ALL
        ), padrao AS (
            SELECT faixa_etaria, proporcao AS peso FROM silver_estrutura_etaria
            WHERE cod_uf = 'BR' AND ano = {config.STANDARD_POPULATION_YEAR}
        )
        SELECT g.cod_uf, g.sigla_uf, g.regiao, g.ano, g.obitos, g.taxa_100k AS taxa_bruta_100k,
               ROUND(SUM(COALESCE(o.obitos, 0) / pf.pop * pd.peso) * 1e5, 2) AS taxa_padronizada_100k
        FROM gold_suicidio_uf_ano g
        JOIN pop_faixa pf ON pf.cod_uf = g.cod_uf AND pf.ano = g.ano
        JOIN padrao pd ON pd.faixa_etaria = pf.faixa_etaria
        LEFT JOIN obitos_faixa o ON o.cod_uf = pf.cod_uf AND o.ano = pf.ano AND o.faixa_etaria = pf.faixa_etaria
        GROUP BY ALL
        ORDER BY g.ano, g.cod_uf
        """,
        keys=("cod_uf", "ano"),
    ),
    GoldTable(
        "gold_suicidio_regiao_ano",
        "Série de óbitos e taxa bruta por região e para o Brasil.",
        """
        SELECT regiao, ano, SUM(obitos) AS obitos, SUM(populacao) AS populacao,
               ROUND(SUM(obitos) * 1e5 / SUM(populacao), 2) AS taxa_100k,
               COUNT(*) AS ufs_cobertas
        FROM gold_suicidio_uf_ano GROUP BY ALL
        UNION ALL
        SELECT 'Brasil', ano, SUM(obitos), SUM(populacao),
               ROUND(SUM(obitos) * 1e5 / SUM(populacao), 2), COUNT(*)
        FROM gold_suicidio_uf_ano GROUP BY ALL
        ORDER BY regiao, ano
        """,
        keys=("regiao", "ano"),
    ),
    GoldTable(
        "gold_suicidio_perfil",
        "Contagem de óbitos por suicídio segmentada (sexo, idade, raça/cor, método, escolaridade, local).",
        """
        SELECT s.ano, u.regiao, s.sexo, s.faixa_etaria, s.raca_cor, s.metodo,
               s.escolaridade, s.local_ocorrencia, COUNT(*) AS obitos
        FROM silver_suicidios s LEFT JOIN dim_uf u ON u.cod_uf = s.cod_uf_res
        GROUP BY ALL ORDER BY ALL
        """,
    ),
    GoldTable(
        "gold_suicidio_municipio_ano",
        "Óbitos e taxa por município de residência, com média móvel de 3 anos (taxas municipais "
        "são instáveis em populações pequenas) e nº de CAPS na última competência.",
        """
        WITH obitos AS (
            SELECT cod_mun_res AS cod_mun, ano, COUNT(*) AS obitos
            FROM silver_suicidios WHERE cod_uf_res IS NOT NULL GROUP BY ALL
        ), base AS (
            SELECT p.cod_mun, p.ano, p.populacao
            FROM silver_populacao_municipio p
            JOIN (SELECT DISTINCT cod_uf, ano FROM silver_cobertura WHERE fonte = 'sim') c
              ON c.cod_uf = LEFT(p.cod_mun, 2) AND c.ano = p.ano
        ), caps AS (
            SELECT cod_mun, COUNT(DISTINCT cnes) AS n_caps FROM silver_caps
            WHERE competencia = (SELECT MAX(competencia) FROM silver_caps) GROUP BY ALL
        ), j AS (
            SELECT COALESCE(b.cod_mun, o.cod_mun) AS cod_mun, COALESCE(b.ano, o.ano) AS ano,
                   COALESCE(o.obitos, 0) AS obitos, b.populacao
            FROM base b FULL JOIN obitos o ON o.cod_mun = b.cod_mun AND o.ano = b.ano
        )
        SELECT j.cod_mun, m.nome_municipio, u.sigla_uf, u.regiao, j.ano, j.obitos, j.populacao,
               ROUND(j.obitos * 1e5 / j.populacao, 2) AS taxa_100k,
               ROUND(SUM(j.obitos) OVER w * 1e5 / SUM(j.populacao) OVER w, 2) AS taxa_media_movel_3a_100k,
               j.populacao < 20000 AS populacao_pequena,
               COALESCE(c.n_caps, 0) AS n_caps
        FROM j
        LEFT JOIN silver_municipios m ON m.cod_mun = j.cod_mun
        LEFT JOIN dim_uf u ON u.cod_uf = LEFT(j.cod_mun, 2)
        LEFT JOIN caps c ON c.cod_mun = j.cod_mun
        WINDOW w AS (PARTITION BY j.cod_mun ORDER BY j.ano ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
        ORDER BY j.ano, j.cod_mun
        """,
        keys=("cod_mun", "ano"),
    ),
    GoldTable(
        "gold_autoprovocada_uf_ano",
        "Notificações de violência autoprovocada (SINAN) e taxa por 100 mil hab., por UF de residência.",
        """
        SELECT u.cod_uf, u.sigla_uf, u.regiao, p.ano,
               COALESCE(a.notificacoes, 0) AS notificacoes, p.populacao,
               ROUND(COALESCE(a.notificacoes, 0) * 1e5 / p.populacao, 2) AS taxa_100k,
               ROUND(100 * a.reincidentes / NULLIF(a.reinc_informado, 0), 1) AS pct_reincidente,
               ROUND(100 * a.feminino / NULLIF(a.notificacoes, 0), 1) AS pct_feminino
        FROM (SELECT DISTINCT cod_uf, ano FROM silver_cobertura WHERE fonte = 'sinan') c
        JOIN silver_populacao p USING (cod_uf, ano)
        JOIN dim_uf u USING (cod_uf)
        LEFT JOIN (
            SELECT cod_uf_res AS cod_uf, ano, COUNT(*) AS notificacoes,
                   COUNT(*) FILTER (WHERE reincidente) AS reincidentes,
                   COUNT(reincidente) AS reinc_informado,
                   COUNT(*) FILTER (WHERE sexo = 'Feminino') AS feminino
            FROM silver_autoprovocada GROUP BY ALL
        ) a ON a.cod_uf = p.cod_uf AND a.ano = p.ano
        ORDER BY p.ano, u.cod_uf
        """,
        keys=("cod_uf", "ano"),
    ),
    GoldTable(
        "gold_autoprovocada_perfil",
        "Notificações de violência autoprovocada segmentadas (sexo, idade, raça/cor, meio, reincidência).",
        """
        SELECT a.ano, u.regiao, a.sexo, a.faixa_etaria, a.raca_cor, a.meio_principal,
               a.local_ocorrencia, a.reincidente, COUNT(*) AS notificacoes
        FROM silver_autoprovocada a LEFT JOIN dim_uf u ON u.cod_uf = a.cod_uf_res
        GROUP BY ALL ORDER BY ALL
        """,
    ),
    GoldTable(
        "gold_internacoes_uf_ano",
        "Internações SUS com diagnóstico principal em transtornos mentais (CID F): volume, "
        "taxa, permanência, custo e óbitos, por UF de residência.",
        """
        WITH cob AS (
            SELECT cod_uf, ano, COUNT(DISTINCT mes) AS meses_cobertos
            FROM silver_cobertura WHERE fonte = 'sih' GROUP BY ALL
        ), i AS (
            SELECT cod_uf_res AS cod_uf, ano, COUNT(*) AS internacoes,
                   SUM(dias_permanencia) AS dias, SUM(valor_total) AS valor_total,
                   COUNT(*) FILTER (WHERE obito) AS obitos,
                   COUNT(*) FILTER (WHERE leito_psiquiatrico) AS em_leito_psiquiatrico
            FROM silver_internacoes WHERE cod_uf_res IS NOT NULL GROUP BY ALL
        )
        SELECT u.cod_uf, u.sigla_uf, u.regiao, c.ano, c.meses_cobertos,
               COALESCE(i.internacoes, 0) AS internacoes, p.populacao,
               ROUND(COALESCE(i.internacoes, 0) * 1e5 / p.populacao, 2) AS taxa_100k,
               ROUND(i.dias / NULLIF(i.internacoes, 0), 1) AS permanencia_media_dias,
               ROUND(i.valor_total, 2) AS valor_total,
               ROUND(i.valor_total / NULLIF(i.internacoes, 0), 2) AS valor_medio,
               i.obitos,
               ROUND(100 * i.em_leito_psiquiatrico / NULLIF(i.internacoes, 0), 1) AS pct_leito_psiquiatrico
        FROM cob c
        JOIN silver_populacao p USING (cod_uf, ano)
        JOIN dim_uf u USING (cod_uf)
        LEFT JOIN i ON i.cod_uf = c.cod_uf AND i.ano = c.ano
        ORDER BY c.ano, u.cod_uf
        """,
        keys=("cod_uf", "ano"),
    ),
    GoldTable(
        "gold_internacoes_grupo_cid",
        "Internações por grupo diagnóstico do capítulo F, sexo e faixa etária.",
        """
        SELECT i.ano, u.regiao, i.grupo_cid, i.sexo, i.faixa_etaria, i.carater,
               COUNT(*) AS internacoes, SUM(i.dias_permanencia) AS dias,
               ROUND(SUM(i.valor_total), 2) AS valor_total
        FROM silver_internacoes i LEFT JOIN dim_uf u ON u.cod_uf = i.cod_uf_res
        GROUP BY ALL ORDER BY ALL
        """,
    ),
    GoldTable(
        "gold_raas_uf_ano",
        "Produção dos CAPS (RAAS): atendimentos e pacientes distintos por UF do CAPS e ano.",
        """
        WITH cob AS (
            SELECT cod_uf, ano, COUNT(DISTINCT mes) AS meses_cobertos
            FROM silver_cobertura WHERE fonte = 'raas' GROUP BY ALL
        ), r AS (
            SELECT cod_uf_caps AS cod_uf, ano, SUM(atendimentos) AS atendimentos,
                   COUNT(DISTINCT paciente_id) AS pacientes,
                   COUNT(DISTINCT paciente_id) FILTER (WHERE situacao_rua) AS pacientes_situacao_rua
            FROM silver_raas WHERE cod_uf_caps IS NOT NULL GROUP BY ALL
        )
        SELECT u.cod_uf, u.sigla_uf, u.regiao, c.ano, c.meses_cobertos,
               COALESCE(r.atendimentos, 0) AS atendimentos, COALESCE(r.pacientes, 0) AS pacientes,
               r.pacientes_situacao_rua, p.populacao,
               ROUND(COALESCE(r.pacientes, 0) * 1e5 / p.populacao, 1) AS pacientes_100k
        FROM cob c
        JOIN silver_populacao p USING (cod_uf, ano)
        JOIN dim_uf u USING (cod_uf)
        LEFT JOIN r ON r.cod_uf = c.cod_uf AND r.ano = c.ano
        ORDER BY c.ano, u.cod_uf
        """,
        keys=("cod_uf", "ano"),
    ),
    GoldTable(
        "gold_capacidade_uf",
        "Capacidade instalada (CAPS e leitos de saúde mental, CNES) vs. demanda do ano anterior à "
        "competência (internações, pacientes em CAPS, óbitos por suicídio).",
        """
        WITH comp AS (
            SELECT DISTINCT cod_uf, competencia,
                   CAST(LEFT(competencia, 4) AS INT) AS ano_comp
            FROM (SELECT cod_uf, competencia FROM silver_caps
                  UNION ALL SELECT cod_uf, competencia FROM silver_leitos
                  UNION ALL SELECT cod_uf, printf('%04d%02d', ano, mes) FROM silver_cobertura
                            WHERE fonte = 'cnes_st')
        ), caps AS (
            SELECT cod_uf, competencia, COUNT(DISTINCT cnes) AS n_caps FROM silver_caps GROUP BY ALL
        ), leitos AS (
            SELECT cod_uf, competencia, SUM(qt_existente) AS leitos_sm, SUM(qt_sus) AS leitos_sm_sus
            FROM silver_leitos GROUP BY ALL
        )
        SELECT u.cod_uf, u.sigla_uf, u.nome_uf, u.regiao, c.competencia,
               p.populacao,
               COALESCE(k.n_caps, 0) AS n_caps,
               ROUND(COALESCE(k.n_caps, 0) * 1e5 / p.populacao, 3) AS caps_100k,
               COALESCE(l.leitos_sm, 0) AS leitos_saude_mental,
               COALESCE(l.leitos_sm_sus, 0) AS leitos_saude_mental_sus,
               ROUND(COALESCE(l.leitos_sm_sus, 0) * 1e5 / p.populacao, 2) AS leitos_sus_100k,
               c.ano_comp - 1 AS ano_demanda,
               i.internacoes AS internacoes_ano_demanda,
               ROUND(i.internacoes / NULLIF(l.leitos_sm_sus, 0), 1) AS internacoes_por_leito_sus,
               r.pacientes AS pacientes_caps_ano_demanda,
               ROUND(r.pacientes / NULLIF(k.n_caps, 0), 0) AS pacientes_por_caps,
               s.obitos AS obitos_suicidio_ano_demanda
        FROM comp c
        JOIN dim_uf u USING (cod_uf)
        JOIN silver_populacao p ON p.cod_uf = c.cod_uf
             AND p.ano = LEAST(c.ano_comp, (SELECT MAX(ano) FROM silver_populacao))
        LEFT JOIN caps k ON k.cod_uf = c.cod_uf AND k.competencia = c.competencia
        LEFT JOIN leitos l ON l.cod_uf = c.cod_uf AND l.competencia = c.competencia
        LEFT JOIN gold_internacoes_uf_ano i ON i.cod_uf = c.cod_uf AND i.ano = c.ano_comp - 1
        LEFT JOIN gold_raas_uf_ano r ON r.cod_uf = c.cod_uf AND r.ano = c.ano_comp - 1
        LEFT JOIN gold_suicidio_uf_ano s ON s.cod_uf = c.cod_uf AND s.ano = c.ano_comp - 1
        ORDER BY c.competencia, caps_100k DESC
        """,
        keys=("cod_uf", "competencia"),
    ),
    GoldTable(
        "gold_pandemia_uf",
        f"Comparação pré-pandemia {PRE} vs. pós {POS}: taxa de suicídio e de notificação de "
        "violência autoprovocada (média do período).",
        f"""
        WITH s AS (
            SELECT cod_uf, sigla_uf, nome_uf, regiao,
                   SUM(obitos) FILTER (WHERE ano IN {PRE}) * 1e5
                       / SUM(populacao) FILTER (WHERE ano IN {PRE}) AS suic_pre,
                   SUM(obitos) FILTER (WHERE ano IN {POS}) * 1e5
                       / SUM(populacao) FILTER (WHERE ano IN {POS}) AS suic_pos
            FROM gold_suicidio_uf_ano GROUP BY ALL
        ), a AS (
            SELECT cod_uf,
                   SUM(notificacoes) FILTER (WHERE ano IN {PRE}) * 1e5
                       / SUM(populacao) FILTER (WHERE ano IN {PRE}) AS notif_pre,
                   SUM(notificacoes) FILTER (WHERE ano IN {POS}) * 1e5
                       / SUM(populacao) FILTER (WHERE ano IN {POS}) AS notif_pos
            FROM gold_autoprovocada_uf_ano GROUP BY ALL
        )
        SELECT s.cod_uf, s.sigla_uf, s.nome_uf, s.regiao,
               ROUND(suic_pre, 2) AS taxa_pre, ROUND(suic_pos, 2) AS taxa_pos,
               ROUND(100 * (suic_pos / NULLIF(suic_pre, 0) - 1), 1) AS variacao_pct,
               ROUND(notif_pre, 2) AS taxa_notif_pre, ROUND(notif_pos, 2) AS taxa_notif_pos,
               ROUND(100 * (notif_pos / NULLIF(notif_pre, 0) - 1), 1) AS variacao_notif_pct
        FROM s LEFT JOIN a USING (cod_uf)
        ORDER BY variacao_pct DESC NULLS LAST
        """,
        keys=("cod_uf",),
    ),
    GoldTable(
        "gold_socioeconomico_uf_ano",
        "Indicadores de saúde mental lado a lado com renda domiciliar per capita e Gini (PNAD Contínua).",
        """
        SELECT s.cod_uf, s.sigla_uf, s.regiao, s.ano,
               s.taxa_100k AS taxa_suicidio_100k,
               pz.taxa_padronizada_100k AS taxa_suicidio_padronizada_100k,
               a.taxa_100k AS taxa_notif_autoprovocada_100k,
               i.taxa_100k AS taxa_internacoes_100k,
               se.renda_domiciliar_pc, se.gini
        FROM gold_suicidio_uf_ano s
        LEFT JOIN gold_suicidio_padronizada_uf_ano pz USING (cod_uf, ano)
        LEFT JOIN gold_autoprovocada_uf_ano a USING (cod_uf, ano)
        LEFT JOIN gold_internacoes_uf_ano i USING (cod_uf, ano)
        LEFT JOIN silver_socioeconomico se USING (cod_uf, ano)
        ORDER BY s.ano, s.cod_uf
        """,
        keys=("cod_uf", "ano"),
    ),
    GoldTable(
        "gold_correlacoes",
        "Correlação de Pearson entre UFs, por ano, de indicadores de saúde mental com renda, Gini e "
        "cobertura de CAPS. Descritivo: correlação ecológica não implica causalidade.",
        """
        WITH base AS (
            SELECT g.*, c.caps_100k
            FROM gold_socioeconomico_uf_ano g
            LEFT JOIN (SELECT cod_uf, caps_100k FROM gold_capacidade_uf
                       WHERE competencia = (SELECT MAX(competencia) FROM gold_capacidade_uf)) c
                   USING (cod_uf)
        ), pares AS (
            SELECT ano, 'taxa_suicidio_padronizada_100k' AS indicador, 'renda_domiciliar_pc' AS fator,
                   taxa_suicidio_padronizada_100k AS y, renda_domiciliar_pc AS x FROM base
            UNION ALL SELECT ano, 'taxa_suicidio_padronizada_100k', 'gini', taxa_suicidio_padronizada_100k, gini FROM base
            UNION ALL SELECT ano, 'taxa_suicidio_padronizada_100k', 'caps_100k', taxa_suicidio_padronizada_100k, caps_100k FROM base
            UNION ALL SELECT ano, 'taxa_notif_autoprovocada_100k', 'caps_100k', taxa_notif_autoprovocada_100k, caps_100k FROM base
            UNION ALL SELECT ano, 'taxa_notif_autoprovocada_100k', 'renda_domiciliar_pc', taxa_notif_autoprovocada_100k, renda_domiciliar_pc FROM base
        )
        SELECT ano, indicador, fator, COUNT(*) AS n_ufs, ROUND(CORR(y, x), 3) AS pearson_r
        FROM pares WHERE x IS NOT NULL AND y IS NOT NULL
        GROUP BY ALL HAVING COUNT(*) >= 5
        ORDER BY indicador, fator, ano
        """,
        keys=("ano", "indicador", "fator"),
    ),
]

GOLD_BY_NAME = {g.name: g for g in GOLD}


def _silver_glob(paths: config.Paths, dataset: str) -> str:
    return (paths.silver / dataset / "**" / "*.parquet").as_posix()


def _contract_select(contract: str) -> str:
    cols = [c.strip().split(" ", 1) for c in contract.split(",")]
    return ", ".join(f"CAST({name} AS {typ}) AS {name}" for name, typ in cols)


def register_silver(con: duckdb.DuckDBPyConnection, paths: config.Paths) -> dict[str, bool]:
    """Cria uma view por dataset silver aplicando o contrato. Retorna quais têm dados."""
    present = {}
    for dataset, contract in SILVER_CONTRACTS.items():
        files = list((paths.silver / dataset).rglob("*.parquet"))
        view = f"silver_{dataset}"
        # O objeto pode ter mudado de tipo entre builds (tabela vazia -> view com dados)
        kind = con.execute(
            "SELECT table_type FROM information_schema.tables WHERE table_name = ?", [view]
        ).fetchone()
        if kind:
            con.execute(f"DROP {'VIEW' if kind[0] == 'VIEW' else 'TABLE'} {view}")
        if files:
            con.execute(
                f"CREATE OR REPLACE VIEW {view} AS SELECT {_contract_select(contract)} "
                f"FROM read_parquet('{_silver_glob(paths, dataset)}', union_by_name = true)"
            )
        else:
            con.execute(f"CREATE OR REPLACE TABLE {view} ({contract})")
        present[dataset] = bool(files)
    return present


def build_gold(paths: config.Paths, export: bool = True) -> dict[str, int]:
    """(Re)constrói o warehouse DuckDB a partir da silver e gera as tabelas gold."""
    paths.ensure()
    con = duckdb.connect(str(paths.warehouse))
    try:
        con.register("_dim_uf", reference.dim_uf())
        con.execute("CREATE OR REPLACE TABLE dim_uf AS SELECT * FROM _dim_uf")
        present = register_silver(con, paths)
        log.info("silver disponível: %s", ", ".join(k for k, v in present.items() if v))

        counts: dict[str, int] = {}
        for g in GOLD:
            con.execute(f"CREATE OR REPLACE TABLE {g.name} AS {g.sql}")
            con.execute(f"COMMENT ON TABLE {g.name} IS '{g.description.replace(chr(39), chr(39) * 2)}'")
            counts[g.name] = con.execute(f"SELECT COUNT(*) FROM {g.name}").fetchone()[0]
            if export:
                for ext, fmt in (("parquet", "PARQUET"), ("csv", "CSV, HEADER")):
                    out = (paths.gold / f"{g.name}.{ext}").as_posix()
                    con.execute(f"COPY {g.name} TO '{out}' (FORMAT {fmt})")
            log.info("%s: %d linhas", g.name, counts[g.name])
        return counts
    finally:
        con.close()


def query(paths: config.Paths, sql: str):
    with duckdb.connect(str(paths.warehouse), read_only=True) as con:
        return con.execute(sql).df()


def silver_path(paths: config.Paths, dataset: str, *parts: str) -> Path:
    p = paths.silver.joinpath(dataset, *parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p
