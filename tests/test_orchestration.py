"""Testes da camada Dagster (pulados se o extra [dagster] não estiver instalado)."""

from datetime import date

import pytest

dg = pytest.importorskip("dagster")

from janeiro_branco.extract.sources import Grain  # noqa: E402
from janeiro_branco.orchestration import definitions as d  # noqa: E402
from tests.test_gold import paths  # noqa: E402,F401  (fixture com silver sintética)


def test_definitions_load():
    repo = d.defs.get_repository_def()
    keys = {k.to_user_string() for k in repo.asset_graph.get_all_asset_keys()}
    assert {"bronze/sim", "bronze/sih", "silver/suicidios", "silver/cobertura", "gold/gold_capacidade_uf"} <= keys
    assert len([k for k in keys if k.startswith("gold/")]) == len(d.warehouse.GOLD)


def test_gold_lineage_parsed_from_sql():
    spec = next(s for s in d.GOLD_SPECS if s.key.path[-1] == "gold_capacidade_uf")
    deps = {dep.asset_key.to_user_string() for dep in spec.deps}
    assert {"silver/caps", "silver/leitos", "silver/populacao", "gold/gold_internacoes_uf_ano"} <= deps
    assert "gold/gold_capacidade_uf" not in deps


def test_every_quality_check_targets_gold():
    for c in d.quality.CHECKS:
        assert d._check_target(c).path[0] == "gold"


def test_partition_args():
    k = dg.MultiPartitionKey({"uf": "AC", "mes": "2023-03-01"})
    assert d._partition_args(Grain.UF_MONTH, k) == {"uf": "AC", "year": 2023, "month": 3}
    k = dg.MultiPartitionKey({"uf": "RR", "ano": "2019"})
    assert d._partition_args(Grain.UF_YEAR, k) == {"uf": "RR", "year": 2019}
    assert d._partition_args(Grain.NATIONAL_YEAR, "2021") == {"year": 2021}


def test_mes_alvo_crosses_year():
    assert d.mes_alvo(date(2026, 2, 5)) == "2025-11-01"
    assert d.mes_alvo(date(2026, 12, 5)) == "2026-09-01"


def test_monthly_schedule_requests_all_ufs():
    from datetime import datetime
    ctx = dg.build_schedule_context(scheduled_execution_time=datetime(2026, 2, 5, 6))
    reqs = list(d.schedule_mensal(ctx))
    assert len(reqs) == 27
    assert len({r.run_key for r in reqs}) == 27
    assert reqs[0].partition_key == dg.MultiPartitionKey({"uf": "RO", "mes": "2025-11-01"})


def test_materialize_gold_with_checks(paths):  # noqa: F811
    result = dg.materialize(
        [d.gold, *d.ASSET_CHECKS],
        resources={"lake": d.DataLake(data_dir=str(paths.root))},
    )
    assert result.success
    evals = result.get_asset_check_evaluations()
    assert len(evals) == len(d.quality.CHECKS)
    assert all(e.passed for e in evals if e.severity == dg.AssetCheckSeverity.ERROR)
