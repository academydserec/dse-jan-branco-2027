"""Previsão de óbitos por suicídio por UF, com backtesting e intervalos de predição.

Série curta (9 anos × 27 UFs): modelos simples e bem validados vencem modelos
sofisticados. Comparamos três candidatos com **validação de origem móvel**
(treina até o ano t, prevê t+1) e só confiamos no que bate os baselines.

* ``ingenuo``      : repete o último ano observado.
* ``tendencia_uf`` : reta por UF sobre a taxa (últimos anos), vezes a população.
* ``glm_nb``       : Binomial Negativa com efeito fixo de UF, tendência linear comum
                     e offset log(população) — compartilha informação entre UFs.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

Modelo = Callable[[pd.DataFrame, pd.DataFrame], pd.DataFrame]


def _ic_nb(media: np.ndarray, alpha: float, nivel: float = 0.8) -> tuple[np.ndarray, np.ndarray]:
    """Quantis da Binomial Negativa (parametrização NB2: var = μ + α μ²)."""
    from scipy import stats
    n = 1 / max(alpha, 1e-8)
    p = n / (n + media)
    q = (1 - nivel) / 2
    return stats.nbinom.ppf(q, n, p), stats.nbinom.ppf(1 - q, n, p)


def ingenuo(treino: pd.DataFrame, alvo: pd.DataFrame) -> pd.DataFrame:
    ult = treino.sort_values("ano").groupby("sigla_uf").tail(1).set_index("sigla_uf")
    # repete a TAXA do último ano (assim a variação de população é respeitada)
    taxa = ult["obitos"] / ult["populacao"]
    pred = alvo["sigla_uf"].map(taxa) * alvo["populacao"]
    disp = _dispersao_empirica(treino)
    lo, hi = _ic_nb(pred.to_numpy(), disp)
    return alvo.assign(previsto=pred.to_numpy(), ic_inf=lo, ic_sup=hi)


def tendencia_uf(treino: pd.DataFrame, alvo: pd.DataFrame, janela: int = 5) -> pd.DataFrame:
    linhas = []
    for uf, g in treino.groupby("sigla_uf"):
        g = g.sort_values("ano").tail(janela)
        b, a = np.polyfit(g["ano"], g["obitos"] / g["populacao"], 1)
        for _, r in alvo[alvo["sigla_uf"] == uf].iterrows():
            linhas.append((r.name, max(a + b * r["ano"], 0) * r["populacao"]))
    pred = pd.Series(dict(linhas)).reindex(alvo.index)
    lo, hi = _ic_nb(pred.to_numpy(), _dispersao_empirica(treino))
    return alvo.assign(previsto=pred.to_numpy(), ic_inf=lo, ic_sup=hi)


def glm_nb(treino: pd.DataFrame, alvo: pd.DataFrame) -> pd.DataFrame:
    t0 = treino["ano"].min()
    d = treino.assign(t=treino["ano"] - t0, log_pop=np.log(treino["populacao"]))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # estima a dispersão α da Binomial Negativa e reajusta o GLM com ela
        nb = smf.negativebinomial("obitos ~ C(sigla_uf) + t", data=d, offset=d["log_pop"]).fit(disp=0, maxiter=200)
        alpha = float(nb.params["alpha"])
        glm = smf.glm("obitos ~ C(sigla_uf) + t", data=d, offset=d["log_pop"],
                      family=sm.families.NegativeBinomial(alpha=alpha)).fit()
    a = alvo.assign(t=alvo["ano"] - t0, log_pop=np.log(alvo["populacao"]))
    pred = glm.predict(a, offset=a["log_pop"]).to_numpy()
    lo, hi = _ic_nb(pred, alpha)
    out = alvo.assign(previsto=pred, ic_inf=lo, ic_sup=hi)
    out.attrs["alpha"] = alpha
    out.attrs["tendencia_anual_pct"] = float((np.exp(glm.params["t"]) - 1) * 100)
    return out


def _dispersao_empirica(treino: pd.DataFrame) -> float:
    """α da NB estimado pela variação ano a ano das contagens dentro de cada UF."""
    g = treino.sort_values("ano").groupby("sigla_uf")["obitos"]
    dif = g.diff().dropna()
    mu = treino["obitos"].mean()
    var = float(dif.var() / 2)
    return max((var - mu) / mu**2, 1e-4)


MODELOS: dict[str, Modelo] = {"ingenuo": ingenuo, "tendencia_uf": tendencia_uf, "glm_nb": glm_nb}


def backtest(df: pd.DataFrame, anos_teste, modelos: dict[str, Modelo] = MODELOS) -> pd.DataFrame:
    """Origem móvel: para cada ano de teste, treina com os anos anteriores e prevê o ano."""
    linhas = []
    for ano in anos_teste:
        treino, alvo = df[df["ano"] < ano], df[df["ano"] == ano]
        for nome, fn in modelos.items():
            p = fn(treino, alvo)
            linhas.append(p.assign(modelo=nome))
    return pd.concat(linhas, ignore_index=True)


def metricas(bt: pd.DataFrame) -> pd.DataFrame:
    """MAE, MAPE e cobertura do intervalo de 80%, por modelo (e no total do Brasil)."""
    bt = bt.assign(erro=bt["previsto"] - bt["obitos"])
    por_uf = bt.groupby("modelo").apply(lambda g: pd.Series({
        "mae_uf": g["erro"].abs().mean(),
        "mape_uf_pct": (g["erro"].abs() / g["obitos"]).mean() * 100,
        "cobertura_ic80_pct": ((g["obitos"] >= g["ic_inf"]) & (g["obitos"] <= g["ic_sup"])).mean() * 100,
    }), include_groups=False)
    br = bt.groupby(["modelo", "ano"])[["previsto", "obitos"]].sum()
    br["erro_pct"] = (br["previsto"] / br["obitos"] - 1) * 100
    por_uf["erro_brasil_medio_pct"] = br.groupby("modelo")["erro_pct"].apply(lambda s: s.abs().mean())
    return por_uf.round(2).sort_values("mae_uf")


def projetar_populacao(df: pd.DataFrame, anos) -> pd.DataFrame:
    """População futura por UF: crescimento médio de 2022→2023 (após o Censo 2022)."""
    ult = df[df["ano"] == df["ano"].max()].set_index("sigla_uf")
    ant = df[df["ano"] == df["ano"].max() - 1].set_index("sigla_uf")
    cresc = (ult["populacao"] / ant["populacao"]).clip(0.98, 1.02)
    linhas = [{"sigla_uf": uf, "ano": a, "populacao": ult.loc[uf, "populacao"] * cresc[uf] ** (a - df["ano"].max())}
              for a in anos for uf in ult.index]
    return pd.DataFrame(linhas)


def cobertura(bt: pd.DataFrame, alpha: float, nivel: float = 0.8) -> float:
    lo, hi = _ic_nb(bt["previsto"].to_numpy(), alpha, nivel)
    return float(((bt["obitos"] >= lo) & (bt["obitos"] <= hi)).mean())


def calibrar_alpha(bt: pd.DataFrame, nivel: float = 0.8) -> float:
    """Menor dispersão α cujo intervalo atinge a cobertura nominal NO BACKTEST.

    O intervalo "de fábrica" do GLM ignora a incerteza dos parâmetros e mudanças de
    regime; calibrar pelo erro fora da amostra é uma forma simples (e honesta) de
    corrigir isso.
    """
    for alpha in np.geomspace(1e-4, 1.0, 400):
        if cobertura(bt, alpha, nivel) >= nivel:
            return float(alpha)
    return 1.0


def com_intervalo(pred: pd.DataFrame, alpha: float, nivel: float = 0.8) -> pd.DataFrame:
    lo, hi = _ic_nb(pred["previsto"].to_numpy(), alpha, nivel)
    return pred.assign(ic_inf=lo, ic_sup=hi)


def choque_comum_sd(bt: pd.DataFrame) -> float:
    """Desvio-padrão do erro NACIONAL (log observado/previsto) no backtest.

    Mede o que move todas as UFs juntas (ex.: 2021–2022), algo que a soma de UFs
    independentes não captura.
    """
    br = bt.groupby("ano")[["obitos", "previsto"]].sum()
    return float(np.sqrt(np.mean(np.log(br["obitos"] / br["previsto"]) ** 2)))


def intervalo_brasil(pred: pd.DataFrame, alpha: float, nivel: float = 0.8, sd_choque: float = 0.0,
                     n_sim: int = 20_000, seed: int = 42) -> pd.DataFrame:
    """Total nacional por simulação: um choque comum lognormal (``sd_choque``) multiplica
    todas as UFs, e cada UF varia em torno disso por uma Binomial Negativa."""
    rng = np.random.default_rng(seed)
    n = 1 / alpha
    linhas = []
    for ano, g in pred.groupby("ano"):
        mu = g["previsto"].to_numpy()
        choque = (rng.lognormal(-sd_choque**2 / 2, sd_choque, size=(n_sim, 1)) if sd_choque
                  else np.ones((n_sim, 1)))
        m = mu * choque  # (n_sim, n_ufs)
        sims = rng.negative_binomial(n, n / (n + m)).sum(axis=1)
        q = (1 - nivel) / 2
        linhas.append({"ano": ano, "previsto": mu.sum(), "ic_inf": np.quantile(sims, q),
                       "ic_sup": np.quantile(sims, 1 - q)})
    return pd.DataFrame(linhas)
