"""Estimação para pequenas áreas: risco municipal suavizado por Bayes empírico.

Problema: em municípios pequenos, 1 óbito a mais muda a taxa em dezenas de pontos;
o ranking de taxas brutas fica dominado por acaso.

Modelo Poisson–Gama (Clayton & Kaldor, 1987):
    O_i | θ_i ~ Poisson(θ_i · E_i)          O = óbitos observados, E = esperados
    θ_i       ~ Gama(α, β)                   θ = risco relativo (SMR verdadeiro)
=> marginalmente O_i ~ Binomial Negativa; α e β estimados por máxima verossimilhança.
Posterior: θ_i | O_i ~ Gama(α + O_i, β + E_i)

Municípios com muita população ficam perto do SMR observado; os pequenos são
"puxados" para a média. A probabilidade posterior P(θ_i > 1) diz se o excesso de
risco é provável — um critério melhor que a posição no ranking.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import optimize, special, stats


@dataclass
class PriorGama:
    alpha: float
    beta: float

    @property
    def media(self) -> float:
        return self.alpha / self.beta

    @property
    def variancia(self) -> float:
        return self.alpha / self.beta**2


def _nll(log_params: np.ndarray, o: np.ndarray, e: np.ndarray) -> float:
    """−log-verossimilhança da Binomial Negativa marginal (O | E, α, β)."""
    a, b = np.exp(log_params)
    ll = (special.gammaln(a + o) - special.gammaln(a) - special.gammaln(o + 1)
          + a * np.log(b / (b + e)) + o * np.log(e / (b + e)))
    return -float(ll.sum())


def ajustar_prior(observados, esperados) -> PriorGama:
    """Máxima verossimilhança de (α, β); chute inicial pelo método dos momentos."""
    o = np.asarray(observados, dtype=float)
    e = np.asarray(esperados, dtype=float)
    smr = o / e
    m = o.sum() / e.sum()
    v = max(np.average((smr - m) ** 2, weights=e) - m / e.mean(), 1e-3)
    x0 = np.log([m**2 / v, m / v])
    res = optimize.minimize(_nll, x0, args=(o, e), method="Nelder-Mead",
                            options={"xatol": 1e-8, "fatol": 1e-8, "maxiter": 5000})
    a, b = np.exp(res.x)
    return PriorGama(float(a), float(b))


def suavizar(df: pd.DataFrame, obs: str = "obitos", esp: str = "esperados",
             limiar: float = 1.0, prior: PriorGama | None = None) -> tuple[pd.DataFrame, PriorGama]:
    """Acrescenta SMR bruto, SMR suavizado, IC 95% posterior e P(θ > limiar)."""
    prior = prior or ajustar_prior(df[obs], df[esp])
    a_post = prior.alpha + df[obs].to_numpy(float)
    b_post = prior.beta + df[esp].to_numpy(float)
    out = df.copy()
    out["smr_bruto"] = df[obs] / df[esp]
    out["smr_suavizado"] = a_post / b_post
    out["ic_inf"] = stats.gamma.ppf(0.025, a_post, scale=1 / b_post)
    out["ic_sup"] = stats.gamma.ppf(0.975, a_post, scale=1 / b_post)
    out["prob_excesso"] = stats.gamma.sf(limiar, a_post, scale=1 / b_post)
    out["peso_dados"] = df[esp] / (df[esp] + prior.beta)  # 0 = só prior, 1 = só dados
    return out, prior


def base_municipal(municipios: pd.DataFrame, anos: tuple[int, int]) -> pd.DataFrame:
    """Agrega ``gold_suicidio_municipio_ano`` num período e calcula os esperados.

    Esperados = população-ano do município × taxa do conjunto no mesmo período
    (padronização indireta pela taxa global; sem ajuste etário por falta de
    população municipal por idade).
    """
    m = municipios[municipios["ano"].between(*anos) & municipios["populacao"].notna()]
    g = m.groupby("cod_mun", as_index=False).agg(
        nome_municipio=("nome_municipio", "first"), sigla_uf=("sigla_uf", "first"),
        regiao=("regiao", "first"), obitos=("obitos", "sum"), pessoa_anos=("populacao", "sum"),
        populacao=("populacao", "last"), n_caps=("n_caps", "max"))
    taxa_global = g["obitos"].sum() / g["pessoa_anos"].sum()
    g["esperados"] = g["pessoa_anos"] * taxa_global
    g.attrs["taxa_global_100k"] = taxa_global * 1e5
    return g[g["esperados"] > 0].reset_index(drop=True)
