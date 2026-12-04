"""Orquestração com Dagster: o mesmo pipeline do CLI ``jb``, modelado como assets.

Camada fina e opcional — toda a lógica continua em ``extract``, ``transform``,
``load`` e ``quality``. Aqui só declaramos:

* **assets** por camada (bronze/silver/gold), com a linhagem desenhada pelo Dagster;
* **partições** nativas da bronze (UF × ano, UF × mês, ano), que permitem
  reprocessar exatamente um arquivo do DATASUS pela interface;
* **asset checks** gerados a partir de ``quality.CHECKS`` (erros bloqueiam a gold);
* **schedules** alinhados ao calendário de publicação de cada fonte;
* **automação declarativa**: silver e gold se atualizam sozinhas quando a bronze muda.

Uso:
    pip install -e ".[dagster]"
    dagster dev            # abre http://localhost:3000
"""

# Sem `from __future__ import annotations`: o Dagster lê as anotações em tempo de execução.

import os
import re
from datetime import date
from pathlib import Path

import dagster as dg
import duckdb
import pandas as pd

from janeiro_branco import config, pipeline, quality, reference
from janeiro_branco.extract import datasus, ibge
from janeiro_branco.extract.sources import REGISTRY, Grain
from janeiro_branco.load import warehouse

# --- resource ---------------------------------------------------------------


class DataLake(dg.ConfigurableResource):
    """Raiz das camadas de dados. Padrão: JB_DATA_DIR ou ./data."""

    data_dir: str = os.environ.get("JB_DATA_DIR", str(config.PROJECT_ROOT / "data"))

    def paths(self) -> config.Paths:
        return config.Paths(root=Path(self.data_dir)).ensure()


# --- partições ----------------------------------------------------------------

ULTIMO_ANO = date.today().year - 1
ANOS_ANUAIS = [str(y) for y in range(2010, ULTIMO_ANO + 1)]
UFS = dg.StaticPartitionsDefinition(list(reference.SIGLAS))

UF_ANO = dg.MultiPartitionsDefinition({"uf": UFS, "ano": dg.StaticPartitionsDefinition(ANOS_ANUAIS)})
ANO = dg.StaticPartitionsDefinition(ANOS_ANUAIS)
UF_MES = dg.MultiPartitionsDefinition(
    {"uf": UFS, "mes": dg.MonthlyPartitionsDefinition(start_date="2018-01-01", end_offset=0)}
)

PARTITIONS = {Grain.UF_YEAR: UF_ANO, Grain.NATIONAL_YEAR: ANO, Grain.UF_MONTH: UF_MES}
POOL_FTP = "datasus_ftp"  # limite de conexões simultâneas ao FTP (ver dagster.yaml)
RETRY = dg.RetryPolicy(max_retries=2, delay=60, backoff=dg.Backoff.EXPONENTIAL)


def _partition_args(grain: Grain, key) -> dict:
    """Traduz a chave de partição do Dagster para os argumentos do extrator."""
    if grain is Grain.NATIONAL_YEAR:
        return {"year": int(key)}
    dims = key.keys_by_dimension
    if grain is Grain.UF_YEAR:
        return {"uf": dims["uf"], "year": int(dims["ano"])}
    y, m = dims["mes"][:7].split("-")
    return {"uf": dims["uf"], "year": int(y), "month": int(m)}


# --- bronze -------------------------------------------------------------------


class BronzeConfig(dg.Config):
    redownload: bool = False  # descarta o .dbc em cache (arquivo republicado pelo DATASUS)


def _bronze_asset(fonte: str) -> dg.AssetsDefinition:
    src = REGISTRY[fonte]

    @dg.asset(
        name=fonte,
        key_prefix="bronze",
        group_name="bronze",
        partitions_def=PARTITIONS[src.grain],
        description=f"{src.description}. Arquivos {src.prefix}…dbc do FTP do DATASUS.",
        pool=POOL_FTP,
        retry_policy=RETRY,
        kinds={"parquet", "ftp"},
    )
    def _asset(context: dg.AssetExecutionContext, config: BronzeConfig, lake: DataLake) -> dg.MaterializeResult:
        kw = _partition_args(src.grain, context.partition_key)
        try:
            out = datasus.extract(src, lake.paths(), force=True, redownload=config.redownload, **kw)
        except datasus.FileNotPublished as err:
            # Não é erro do pipeline: o DATASUS ainda não publicou. Sem retry.
            raise dg.Failure(description=str(err), allow_retries=False) from err
        n = pd.read_parquet(out, columns=["_arquivo"]).shape[0]
        return dg.MaterializeResult(metadata={
            "arquivo": src.filename(kw.get("uf"), kw["year"], kw.get("month")),
            "linhas": n, "parquet": dg.MetadataValue.path(str(out)),
        })

    return _asset


BRONZE_DATASUS = [_bronze_asset(f) for f in REGISTRY]

IBGE_SPECS = {
    "populacao_uf": "População por UF (estimativas + censos 2010/2022)",
    "populacao_idade": "Projeção da população por idade (estrutura etária)",
    "socioeconomico_uf": "Renda domiciliar per capita e Gini (PNAD Contínua)",
    "populacao_municipio": "População por município",
    "municipios": "Nomes dos municípios (API de localidades)",
}


class IbgeConfig(dg.Config):
    municipal: bool = True


@dg.multi_asset(
    specs=[dg.AssetSpec(["bronze", f"ibge_{k}"], description=v, group_name="bronze", kinds={"parquet", "api"},
                        skippable=True) for k, v in IBGE_SPECS.items()],
    retry_policy=RETRY,
)
def bronze_ibge(context: dg.AssetExecutionContext, config: IbgeConfig, lake: DataLake):
    """API SIDRA/IBGE: poucas chamadas grandes, executadas em sequência."""
    p = lake.paths()
    jobs = {
        "populacao_uf": lambda: ibge.extract_population(p),
        "populacao_idade": lambda: ibge.extract_age_structure(p),
        "socioeconomico_uf": lambda: ibge.extract_socioeconomic(p),
    }
    if config.municipal:
        jobs["populacao_municipio"] = lambda: ibge.extract_population(p, nivel="n6")
        jobs["municipios"] = lambda: ibge.extract_municipalities(p)
    for name, fn in jobs.items():
        out = fn()
        yield dg.MaterializeResult(asset_key=["bronze", f"ibge_{name}"],
                                   metadata={"linhas": len(pd.read_parquet(out))})


# --- silver -------------------------------------------------------------------

EAGER = dg.AutomationCondition.eager()


def _silver_asset(fonte: str) -> dg.AssetsDefinition:
    dataset, _ = pipeline.SILVER_MAP[fonte]

    @dg.asset(
        name=dataset, key_prefix="silver", group_name="silver",
        deps=[dg.AssetKey(["bronze", fonte])],
        description=f"Silver de `{fonte}`: limpo, decodificado e tipado (contrato `silver_{dataset}`).",
        automation_condition=EAGER, kinds={"parquet", "pandas"},
    )
    def _asset(lake: DataLake) -> dg.MaterializeResult:
        stats = pipeline.silver_source(fonte, lake.paths())
        return dg.MaterializeResult(metadata=stats)

    return _asset


SILVER_DATASUS = [_silver_asset(f) for f in pipeline.SILVER_MAP]


@dg.asset(
    key=["silver", "cobertura"], group_name="silver",
    deps=[dg.AssetKey(["bronze", f]) for f in pipeline.SILVER_MAP],
    description="Quais fonte/UF/ano/mês foram processados. Evita zeros falsos em recortes parciais.",
    automation_condition=EAGER, kinds={"parquet"},
)
def silver_cobertura(lake: DataLake) -> dg.MaterializeResult:
    cob = pipeline.build_coverage(lake.paths())
    return dg.MaterializeResult(metadata={
        "linhas": len(cob),
        "por_fonte": dg.MetadataValue.json(cob.groupby("fonte").size().to_dict()),
    })


SILVER_IBGE = ["populacao", "estrutura_etaria", "socioeconomico", "populacao_municipio", "municipios"]


@dg.multi_asset(
    specs=[dg.AssetSpec(["silver", d], group_name="silver", skippable=True, kinds={"parquet"},
                        deps=[dg.AssetKey(["bronze", f"ibge_{k}"]) for k in IBGE_SPECS],
                        automation_condition=EAGER) for d in SILVER_IBGE],
)
def silver_ibge(lake: DataLake):
    """Séries populacionais contínuas (interpoladas) e indicadores socioeconômicos."""
    years = set(range(2010, date.today().year + 1))
    for d in pipeline.silver_ibge(lake.paths(), years):
        yield dg.MaterializeResult(asset_key=["silver", d])


# --- gold ---------------------------------------------------------------------

_REF = re.compile(r"\b((?:silver|gold)_[a-z_]+)\b")


def _key(table: str) -> dg.AssetKey:
    """silver_x -> silver/x ; gold_x -> gold/gold_x ; dim_uf é interna ao build."""
    if table.startswith("silver_"):
        return dg.AssetKey(["silver", table.removeprefix("silver_")])
    return dg.AssetKey(["gold", table])


GOLD_SPECS = [
    dg.AssetSpec(
        ["gold", g.name], group_name="gold", description=g.description, kinds={"duckdb", "sql"},
        deps=sorted({_key(t) for t in _REF.findall(g.sql) if t != g.name}, key=lambda k: k.path),
        metadata={"granularidade": ", ".join(g.keys) or "agregado livre"},
        automation_condition=EAGER,
    )
    for g in warehouse.GOLD
]


@dg.multi_asset(specs=GOLD_SPECS, can_subset=False)
def gold(lake: DataLake):
    """Reconstrói o warehouse DuckDB (todas as tabelas gold numa transação lógica)."""
    counts = warehouse.build_gold(lake.paths())
    for name, n in counts.items():
        yield dg.MaterializeResult(asset_key=["gold", name], metadata={"linhas": n})


# --- asset checks (gerados de quality.CHECKS) ---------------------------------


def _check_target(c: quality.Check) -> dg.AssetKey:
    """Tabela gold à qual o check fica associado.

    Os checks consultam o warehouse DuckDB, que só é (re)construído pelo asset
    ``gold``. Por isso todo check mira uma tabela gold — a primeira citada no SQL,
    ou a tabela base de suicídio quando o check olha só para views da silver.
    """
    golds = [t for t in _REF.findall(c.sql) if t.startswith("gold_")]
    return _key(golds[0] if golds else "gold_suicidio_uf_ano")


def _asset_check(c: quality.Check) -> dg.AssetChecksDefinition:
    @dg.asset_check(asset=_check_target(c), name=c.name, description=c.description,
                    blocking=c.severity == "error")
    def _check(lake: DataLake) -> dg.AssetCheckResult:
        with duckdb.connect(str(lake.paths().warehouse), read_only=True) as con:
            df = con.execute(c.sql).df()
        return dg.AssetCheckResult(
            passed=df.empty,
            severity=dg.AssetCheckSeverity.ERROR if c.severity == "error" else dg.AssetCheckSeverity.WARN,
            metadata={"violacoes": len(df),
                      "amostra": dg.MetadataValue.text(df.head(5).to_string(index=False)) if not df.empty
                      else dg.MetadataValue.text("—")},
        )

    return _check


ASSET_CHECKS = [_asset_check(c) for c in quality.CHECKS]


# --- jobs e schedules -----------------------------------------------------------
# Calendário aproximado de publicação no DATASUS/IBGE:
#   SIH/RAAS/CNES: mensal, com ~2–3 meses de defasagem
#   SIM/SINAN:     anual; preliminar ~1 ano depois, final ~2 anos depois
#   IBGE:          estimativas em agosto; PNAD Contínua anual no 2º semestre

job_mensal = dg.define_asset_job(
    "job_bronze_mensal", selection=dg.AssetSelection.assets(*[["bronze", f] for f in ("sih", "raas", "cnes_st", "cnes_lt")]))
job_sim = dg.define_asset_job("job_bronze_sim", selection=dg.AssetSelection.assets(["bronze", "sim"]))
job_sinan = dg.define_asset_job("job_bronze_sinan", selection=dg.AssetSelection.assets(["bronze", "sinan"]))
job_ibge = dg.define_asset_job("job_bronze_ibge", selection=dg.AssetSelection.assets(bronze_ibge))

TZ = "America/Sao_Paulo"
DEFASAGEM_MESES = 3


def mes_alvo(hoje: date, defasagem: int = DEFASAGEM_MESES) -> str:
    idx = hoje.year * 12 + hoje.month - 1 - defasagem
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}-01"


@dg.schedule(job=job_mensal, cron_schedule="0 6 5 * *", execution_timezone=TZ)
def schedule_mensal(context: dg.ScheduleEvaluationContext):
    """Dia 5 de cada mês: busca a competência de 3 meses atrás para todas as UFs."""
    mes = mes_alvo(context.scheduled_execution_time.date())
    for uf in reference.SIGLAS:
        key = dg.MultiPartitionKey({"uf": uf, "mes": mes})
        yield dg.RunRequest(run_key=f"mensal-{uf}-{mes}", partition_key=key)


@dg.schedule(job=job_sim, cron_schedule="0 6 15 3,9 *", execution_timezone=TZ)
def schedule_sim(context: dg.ScheduleEvaluationContext):
    """Março e setembro: (re)baixa os 2 últimos anos do SIM (preliminar e final)."""
    ano = context.scheduled_execution_time.year
    for y in (ano - 2, ano - 1):
        if str(y) in ANOS_ANUAIS:
            for uf in reference.SIGLAS:
                yield dg.RunRequest(run_key=f"sim-{uf}-{y}-{ano}{context.scheduled_execution_time.month}",
                                    partition_key=dg.MultiPartitionKey({"uf": uf, "ano": str(y)}),
                                    run_config={"ops": {"bronze__sim": {"config": {"redownload": True}}}})


@dg.schedule(job=job_sinan, cron_schedule="0 6 15 3,9 *", execution_timezone=TZ)
def schedule_sinan(context: dg.ScheduleEvaluationContext):
    ano = context.scheduled_execution_time.year
    for y in (ano - 2, ano - 1):
        if str(y) in ANOS_ANUAIS:
            yield dg.RunRequest(run_key=f"sinan-{y}-{ano}{context.scheduled_execution_time.month}",
                                partition_key=str(y),
                                run_config={"ops": {"bronze__sinan": {"config": {"redownload": True}}}})


schedule_ibge = dg.ScheduleDefinition(job=job_ibge, cron_schedule="0 6 1 9 *", execution_timezone=TZ)


defs = dg.Definitions(
    assets=[*BRONZE_DATASUS, bronze_ibge, *SILVER_DATASUS, silver_cobertura, silver_ibge, gold],
    asset_checks=ASSET_CHECKS,
    jobs=[job_mensal, job_sim, job_sinan, job_ibge],
    schedules=[schedule_mensal, schedule_sim, schedule_sinan, schedule_ibge],
    resources={"lake": DataLake()},
)
