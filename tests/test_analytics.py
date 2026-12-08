"""Testes da camada de análise: métricas e acesso ao snapshot."""

import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("scipy")  # dependência do extra [analise]

from janeiro_branco.analytics import metrics  # noqa: E402


def test_taxa_e_variacao():
    assert metrics.taxa(10, 200_000) == pytest.approx(5.0)
    assert metrics.variacao_pct(5, 6) == pytest.approx(20.0)


def test_cagr():
    assert metrics.cagr(100, 121, 2) == pytest.approx(10.0)
    assert math.isnan(metrics.cagr(0, 10, 2))


def test_ic_poisson_conhecido():
    # 10 eventos: IC exato de Garwood = [4.795, 18.39]
    lo, hi = metrics.ic_poisson(10, 1e5)
    assert lo == pytest.approx(4.795, abs=0.01)
    assert hi == pytest.approx(18.39, abs=0.01)
    lo0, hi0 = metrics.ic_poisson(0, 1e5)
    assert lo0 == 0 and hi0 == pytest.approx(3.689, abs=0.01)


def test_ic_poisson_mostra_instabilidade_de_municipio_pequeno():
    lo, hi = metrics.ic_poisson(5, 20_000)
    assert hi / lo > 5  # intervalo enorme: ranking de municípios pequenos é ruído


def test_razao_de_taxas():
    rr, lo, hi = metrics.razao_de_taxas(300, 1e6, 100, 1e6)
    assert rr == pytest.approx(3.0)
    assert lo < 3 < hi


def test_projetar_tendencia_recupera_reta_e_excesso():
    anos = np.arange(2015, 2024)
    y = 5 + 0.2 * (anos - 2015)
    y = np.where(anos >= 2020, y + 1.0, y)  # choque de +1 a partir de 2020
    proj = metrics.projetar_tendencia(pd.DataFrame({"ano": anos, "taxa": y}), "ano", "taxa", range(2015, 2020))
    t = proj.tabela.set_index("ano")
    assert proj.inclinacao_ao_ano == pytest.approx(0.2)
    assert proj.r2 == pytest.approx(1.0)
    assert t.loc[2023, "esperado"] == pytest.approx(6.6)
    assert t.loc[2023, "excesso"] == pytest.approx(1.0)
    assert set(t["periodo"]) == {"referência", "projeção"}


def test_projetar_tendencia_exige_3_anos():
    with pytest.raises(ValueError):
        metrics.projetar_tendencia(pd.DataFrame({"ano": [2018, 2019], "y": [1, 2]}), "ano", "y", [2018, 2019])


def test_correlacao():
    x = np.arange(27)
    r = metrics.correlacao(x, 2 * x + 1)
    assert r["n"] == 27 and r["pearson_r"] == pytest.approx(1.0) and r["spearman_rho"] == pytest.approx(1.0)


def test_indice_prioridade_ordena_pior_primeiro():
    df = pd.DataFrame({"uf": ["A", "B", "C"], "taxa": [10, 5, 1], "caps": [0.5, 1.0, 2.0]})
    idx = metrics.indice_prioridade(df, piores_quando_alto=["taxa"], piores_quando_baixo=["caps"])
    assert idx.tolist() == sorted(idx.tolist(), reverse=True)
    assert idx.iloc[0] == 100.0


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    pd.DataFrame({"regiao": ["Brasil", "Brasil"], "ano": [2022, 2023], "obitos": [10, 12],
                  "populacao": [1e5, 1e5], "taxa_100k": [10.0, 12.0]}).to_parquet(
        tmp_path / "gold_suicidio_regiao_ano.parquet")
    monkeypatch.setenv("JB_SNAPSHOT_DIR", str(tmp_path))
    from janeiro_branco.analytics import data
    data._load.cache_clear()
    return data


def test_snapshot_carregar_e_sql(snapshot):
    assert snapshot.tabelas() == ["gold_suicidio_regiao_ano"]
    assert snapshot.carregar("gold_suicidio_regiao_ano").shape == (2, 5)
    out = snapshot.sql("SELECT MAX(taxa_100k) AS m FROM gold_suicidio_regiao_ano")
    assert out.iloc[0, 0] == 12.0


def test_sql_do_projeto_roda_no_snapshot(snapshot):
    out = snapshot.sql_arquivo("01_panorama_brasil.sql")
    assert out["var_anual_pct"].tolist()[1] == pytest.approx(20.0)
    assert out["indice_base_100"].tolist() == [100.0, 120.0]


def test_snapshot_ausente_explica_como_gerar(snapshot):
    with pytest.raises(FileNotFoundError, match="jb snapshot"):
        snapshot.carregar("nao_existe")


def test_reorientar_geojson_para_d3():
    from janeiro_branco.analytics.data import _area_assinada, reorientar_para_d3
    anti = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]  # externo anti-horário (RFC 7946)
    geo = {"features": [{"geometry": {"type": "MultiPolygon", "coordinates": [[anti]]}}]}
    out = reorientar_para_d3(geo)
    assert _area_assinada(out["features"][0]["geometry"]["coordinates"][0][0]) < 0  # agora horário
