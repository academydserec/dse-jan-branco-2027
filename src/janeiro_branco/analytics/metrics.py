"""Métricas e estatísticas usadas nas análises.

Tudo aqui é função pura sobre números/DataFrames, para ser testável e reutilizado
igualmente nos notebooks, no relatório e no dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


def taxa(eventos, populacao, por: float = 1e5):
    """Taxa por ``por`` habitantes (funciona com escalares ou Series)."""
    return np.asarray(eventos, dtype=float) * por / np.asarray(populacao, dtype=float)


def ic_poisson(eventos: int, populacao: float, por: float = 1e5, conf: float = 0.95) -> tuple[float, float]:
    """Intervalo de confiança exato (Garwood) para uma taxa baseada em contagem Poisson.

    Essencial para UFs e municípios pequenos: 5 óbitos em 20 mil habitantes dão
    25/100 mil, mas o IC vai de ~8 a ~58 — o ranking de municípios pequenos é ruído.
    """
    a = 1 - conf
    lo = stats.chi2.ppf(a / 2, 2 * eventos) / 2 if eventos > 0 else 0.0
    hi = stats.chi2.ppf(1 - a / 2, 2 * (eventos + 1)) / 2
    return lo * por / populacao, hi * por / populacao


def razao_de_taxas(e1: int, p1: float, e2: int, p2: float, conf: float = 0.95) -> tuple[float, float, float]:
    """Razão entre duas taxas (grupo 1 / grupo 2) com IC pelo método do log."""
    rr = (e1 / p1) / (e2 / p2)
    se = np.sqrt(1 / e1 + 1 / e2)
    z = stats.norm.ppf(1 - (1 - conf) / 2)
    return rr, rr * np.exp(-z * se), rr * np.exp(z * se)


def variacao_pct(antes, depois):
    return (np.asarray(depois, dtype=float) / np.asarray(antes, dtype=float) - 1) * 100


def cagr(inicio: float, fim: float, anos: int) -> float:
    """Taxa de crescimento anual composta, em %."""
    if inicio <= 0 or anos <= 0:
        return float("nan")
    return ((fim / inicio) ** (1 / anos) - 1) * 100


@dataclass
class Projecao:
    """Resultado de uma projeção de tendência (observado × esperado)."""

    tabela: pd.DataFrame          # ano, observado, esperado, ic_inf, ic_sup, excesso, excesso_pct
    inclinacao_ao_ano: float      # unidades de y por ano, no período de referência
    r2: float

    @property
    def excesso_medio_pct(self) -> float:
        fora = self.tabela[self.tabela["periodo"] == "projeção"]
        return float(fora["excesso_pct"].mean())


def projetar_tendencia(df: pd.DataFrame, x: str, y: str, anos_base, conf: float = 0.95) -> Projecao:
    """Ajusta uma reta (OLS) em ``anos_base`` e projeta para os demais anos.

    É a versão simples de uma série temporal interrompida: "se a tendência de
    2015–2019 tivesse continuado, quanto esperaríamos em 2020–2023?". O intervalo
    é de **predição** (incerteza de um ano novo), não só da reta.
    """
    base = df[df[x].isin(anos_base)].sort_values(x)
    xb, yb = base[x].to_numpy(float), base[y].to_numpy(float)
    n = len(xb)
    if n < 3:
        raise ValueError("são necessários ao menos 3 anos de referência")
    b, a = np.polyfit(xb, yb, 1)
    resid = yb - (a + b * xb)
    s = np.sqrt(resid @ resid / (n - 2))
    r2 = 1 - (resid @ resid) / ((yb - yb.mean()) @ (yb - yb.mean()))
    t = stats.t.ppf(1 - (1 - conf) / 2, n - 2)
    sxx = ((xb - xb.mean()) ** 2).sum()

    out = df[[x, y]].sort_values(x).rename(columns={x: "ano", y: "observado"}).reset_index(drop=True)
    xa = out["ano"].to_numpy(float)
    out["esperado"] = a + b * xa
    half = t * s * np.sqrt(1 + 1 / n + (xa - xb.mean()) ** 2 / sxx)
    out["ic_inf"], out["ic_sup"] = out["esperado"] - half, out["esperado"] + half
    out["excesso"] = out["observado"] - out["esperado"]
    out["excesso_pct"] = out["excesso"] / out["esperado"] * 100
    out["periodo"] = np.where(out["ano"].isin(anos_base), "referência", "projeção")
    return Projecao(out, float(b), float(r2))


def correlacao(x, y) -> dict:
    """Pearson e Spearman com p-valor. Com n = 27 UFs, |r| < ~0,38 não é distinguível de zero."""
    x, y = pd.Series(x, dtype=float), pd.Series(y, dtype=float)
    ok = x.notna() & y.notna()
    x, y = x[ok], y[ok]
    pr, pp = stats.pearsonr(x, y)
    sr, sp = stats.spearmanr(x, y)
    return {"n": int(ok.sum()), "pearson_r": float(pr), "pearson_p": float(pp),
            "spearman_rho": float(sr), "spearman_p": float(sp)}


def indice_prioridade(df: pd.DataFrame, piores_quando_alto: list[str], piores_quando_baixo: list[str]) -> pd.Series:
    """Índice 0–100 de prioridade: média dos percentis (100 = pior em todos).

    Transparente de propósito: cada componente é um percentil entre as UFs, então
    o índice é fácil de explicar e não depende de pesos arbitrários.
    """
    partes = [df[c].rank(pct=True) for c in piores_quando_alto]
    partes += [1 - df[c].rank(pct=True) + 1 / len(df) for c in piores_quando_baixo]
    return (pd.concat(partes, axis=1).mean(axis=1) * 100).round(1)
