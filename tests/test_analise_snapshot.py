"""Testes de ponta a ponta da análise sobre o snapshot versionado (analise/dados).

Garantem que quem clona o repositório consegue rodar SQL, relatório e dashboard.
Pulados se o snapshot não existir ou se as dependências de análise não estiverem instaladas.
"""

from pathlib import Path

import pytest

from janeiro_branco import config
from janeiro_branco.analytics import data

SNAP = config.PROJECT_ROOT / "analise" / "dados"
pytestmark = pytest.mark.skipif(not (SNAP / "_snapshot.json").exists(), reason="snapshot não gerado")


@pytest.fixture(autouse=True)
def usar_snapshot_versionado(monkeypatch):
    monkeypatch.setenv("JB_SNAPSHOT_DIR", str(SNAP))
    data._load.cache_clear()


def test_snapshot_tem_todas_as_tabelas_gold():
    from janeiro_branco.load.warehouse import GOLD
    assert {g.name for g in GOLD} <= set(data.tabelas())
    assert {"mart_suicidio_faixa_etaria", "mart_autoprovocada_faixa_etaria", "dim_uf"} <= set(data.tabelas())


def test_snapshot_cobre_brasil_inteiro():
    cob = data.metadados()["cobertura"]
    assert cob["sim"]["ufs"] == 27 and cob["sinan"]["ufs"] == 27


@pytest.mark.parametrize("arquivo", sorted(p.name for p in (config.PROJECT_ROOT / "analise" / "sql").glob("*.sql")))
def test_consultas_sql_rodam(arquivo):
    df = data.sql_arquivo(arquivo)
    assert len(df) > 0


def test_kpis_coerentes():
    from janeiro_branco.analytics import indicadores as ind
    k = ind.kpis()
    assert 3 < k["taxa_ultimo_ano"] < 15  # taxa nacional plausível (por 100 mil)
    assert k["obitos_ultimo_ano"] > 10_000
    assert k["caps_total"] > 1_000
    assert k["excesso_pos_pandemia_pct"] is not None


def test_relatorio_gera_todas_as_figuras(tmp_path):
    pytest.importorskip("matplotlib")
    from janeiro_branco.analytics import report
    figs = report.gerar_figuras(tmp_path)
    assert len(figs) == len(report.FIGURAS)
    assert all(Path(f).stat().st_size > 10_000 for f in figs)


def test_dashboard_roda_sem_excecoes():
    testing = pytest.importorskip("streamlit.testing.v1")
    app = config.PROJECT_ROOT / "analise" / "dashboard" / "app.py"
    at = testing.AppTest.from_file(str(app), default_timeout=180).run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.metric) == 4
    assert len(at.tabs) == 7
