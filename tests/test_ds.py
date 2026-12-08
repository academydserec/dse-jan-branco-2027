"""Testes da camada de ciência de dados (dados sintéticos, sem rede)."""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("statsmodels")

from janeiro_branco.ds import classifier as clf  # noqa: E402
from janeiro_branco.ds import dataset, forecast, small_area  # noqa: E402

# --- Bayes empírico ---------------------------------------------------------------

def _areas(n=3000, alpha=5.0, beta=5.0, seed=0):
    rng = np.random.default_rng(seed)
    e = rng.lognormal(0.5, 1.2, n)
    theta = rng.gamma(alpha, 1 / beta, n)
    return pd.DataFrame({"obitos": rng.poisson(theta * e), "esperados": e, "theta": theta})


def test_prior_recupera_parametros_simulados():
    prior = small_area.ajustar_prior(*_areas()[["obitos", "esperados"]].to_numpy().T)
    assert prior.media == pytest.approx(1.0, abs=0.05)
    assert prior.variancia == pytest.approx(0.2, abs=0.05)


def test_suavizacao_erra_menos_que_o_bruto_e_encolhe_os_pequenos():
    d = _areas()
    r, _ = small_area.suavizar(d)
    assert ((r["smr_suavizado"] - d["theta"]) ** 2).mean() < ((r["smr_bruto"] - d["theta"]) ** 2).mean()
    pequenos, grandes = r[r["esperados"] < 1], r[r["esperados"] > 10]
    assert pequenos["peso_dados"].mean() < grandes["peso_dados"].mean()
    assert ((r["ic_inf"] <= r["smr_suavizado"]) & (r["smr_suavizado"] <= r["ic_sup"])).all()
    assert r["prob_excesso"].between(0, 1).all()


def test_base_municipal_esperados_somam_observados():
    m = pd.DataFrame({
        "cod_mun": ["1", "1", "2", "2"], "ano": [2022, 2023] * 2, "obitos": [1, 3, 10, 6],
        "populacao": [1000, 1000, 9000, 9000], "nome_municipio": ["A", "A", "B", "B"],
        "sigla_uf": ["AC"] * 4, "regiao": ["Norte"] * 4, "n_caps": [0, 0, 1, 1]})
    b = small_area.base_municipal(m, (2022, 2023))
    assert b["esperados"].sum() == pytest.approx(b["obitos"].sum())
    assert b.set_index("cod_mun").loc["1", "obitos"] == 4


# --- previsão ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def painel():
    rng = np.random.default_rng(1)
    linhas = []
    for i, uf in enumerate(["AA", "BB", "CC", "DD", "EE", "FF"]):
        pop = 1_000_000 * (i + 1)
        for t, ano in enumerate(range(2015, 2024)):
            mu = pop * 6e-5 * (1 + 0.1 * i) * np.exp(0.04 * t)
            linhas.append((uf, ano, rng.poisson(mu), pop))
    return pd.DataFrame(linhas, columns=["sigla_uf", "ano", "obitos", "populacao"])


def test_glm_recupera_tendencia(painel):
    p = forecast.glm_nb(painel, forecast.projetar_populacao(painel, [2024]))
    assert p.attrs["tendencia_anual_pct"] == pytest.approx(4.0, abs=1.0)
    assert (p["ic_inf"] <= p["previsto"]).all() and (p["previsto"] <= p["ic_sup"]).all()


def test_backtest_nao_usa_o_futuro(painel):
    visto = []

    def espiao(treino, alvo):
        visto.append((treino["ano"].max(), alvo["ano"].min()))
        return forecast.ingenuo(treino, alvo)

    forecast.backtest(painel, [2021, 2022], {"espiao": espiao})
    assert all(t < a for t, a in visto)


def test_calibracao_atinge_cobertura_nominal(painel):
    bt = forecast.backtest(painel, [2020, 2021, 2022, 2023], {"glm_nb": forecast.glm_nb})
    alpha = forecast.calibrar_alpha(bt, 0.8)
    assert forecast.cobertura(bt, alpha, 0.8) >= 0.8
    sem = forecast.intervalo_brasil(bt[bt.ano == 2023], alpha)
    com = forecast.intervalo_brasil(bt[bt.ano == 2023], alpha, sd_choque=0.1)
    assert (com["ic_sup"] - com["ic_inf"]).iloc[0] > (sem["ic_sup"] - sem["ic_inf"]).iloc[0]


# --- dataset e classificador ------------------------------------------------------

def test_montar_dataset_filtra_e_agrupa():
    base = {"NU_ANO": "2023", "DT_NOTIFIC": "2023-01-01", "DT_OCOR": "2023-01-01", "SG_UF_NOT": "35",
            "SG_UF": "33", "ID_MN_RESI": "330455", "NU_IDADE_N": "4020", "CS_SEXO": "F", "CS_RACA": "4",
            "CS_ESCOL_N": "06", "LOCAL_OCOR": "01", "OUT_VEZES": "1", "LES_AUTOP": "1", "AG_ENVEN": "1",
            "AG_CORTE": "1", "AG_ENFOR": "2", "AG_FORCA": "2", "AG_OBJETO": "2", "AG_FOGO": "2",
            "AG_QUENTE": "2", "AG_OUTROS": "2", "DEF_TRANS": "1", "TRAN_MENT": "1", "EVOLUCAO": ""}
    bronze = pd.DataFrame([base, base | {"LES_AUTOP": "2"}]).astype("string")
    d = dataset.montar(bronze)
    assert len(d) == 1
    r = d.iloc[0]
    assert (r["sigla_uf"], r["regiao"], r["escolaridade"]) == ("RJ", "Sudeste", "Médio completo")
    assert r["n_meios"] == 2 and bool(r["notificada_fora_da_uf"]) and r["transtorno_mental"] == "Sim"
    assert bool(r[dataset.ALVO])
    assert {"cod_mun_res", "idade", "data_notificacao"}.isdisjoint(d.columns)  # minimização


def _sintetico(n=6000, seed=2):
    rng = np.random.default_rng(seed)
    d = {c: rng.choice(["a", "b", "c"], n) for c in dataset.CATEGORICAS}
    d |= {c: rng.random(n) < 0.3 for c in dataset.BINARIAS}
    d |= {"ano": rng.choice(range(2015, 2024), n), "n_meios": rng.integers(1, 3, n)}
    logit = -0.3 + 1.5 * d["meio_corte"] + 0.8 * (d["sexo"] == "a")
    d[dataset.ALVO] = rng.random(n) < 1 / (1 + np.exp(-logit))
    df = pd.DataFrame(d)
    for c in dataset.CATEGORICAS:
        df[c] = df[c].astype("category")
    return df


def test_treino_bate_baseline_e_calibra(tmp_path):
    res = clf.treinar(_sintetico(), amostra_importancia=500)
    m = res.metricas_teste
    assert m.loc["boosting_calibrado", "roc_auc"] > 0.6 > m.loc["baseline", "roc_auc"]
    assert res.importancia.iloc[0]["feature"] in ("meio_corte", "sexo")
    assert set(res.equidade["atributo"]) <= set(clf.GRUPOS_EQUIDADE)
    clf.salvar(res, tmp_path)
    modelo = clf.carregar_modelo(tmp_path)
    x, _ = clf._xy(_sintetico(10))
    p = modelo.predict_proba(x)
    assert ((p >= 0) & (p <= 1)).all()


def test_divisao_temporal_sem_vazamento():
    tr, va, te = clf.dividir(_sintetico())
    assert tr["ano"].max() < va["ano"].min() and va["ano"].max() < te["ano"].min()


def test_erro_de_calibracao():
    y = np.array([0, 1] * 500)
    assert clf.erro_calibracao(y, np.full(1000, 0.5)) < 0.06
    assert clf.erro_calibracao(y, np.full(1000, 0.9)) == pytest.approx(0.4, abs=0.05)


def test_equidade_reporta_grupos_e_ignora_pequenos():
    df = _sintetico(2000)
    p = np.random.default_rng(0).random(len(df))
    eq = clf.equidade(df, p, grupos=["sexo"], min_n=100)
    assert sorted(eq["grupo"]) == ["a", "b", "c"]
    assert eq["selecionados_pct"].between(0, 100).all()
    assert clf.equidade(df, p, grupos=["sexo"], min_n=10**6).empty
